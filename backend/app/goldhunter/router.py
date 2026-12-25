from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
import re
import uuid
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

from app.database import get_db
from app.auth.jwt import get_current_user
from app.models import User, GoldHunterScan
from app.goldhunter.scraper import fetch_url_content
from nlp.openrouter import generate_gold_hunter_seeds
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/goldhunter", tags=["goldhunter"])

class ScanRequest(BaseModel):
    url: str
    # "emd" = exact-match-domain process (original). "local" = fine-tuned
    # local-SEO copy for a local site serving one demography (local_area).
    mode: str = "emd"
    local_area: Optional[str] = None
    search_locale: str = "us"

class SeedModel(BaseModel):
    keyword: str
    justification: str

class ScanResponse(BaseModel):
    id: uuid.UUID
    input_url: str
    audit_summary: Optional[str]
    seeds: Optional[List[SeedModel]]
    mode: str = "emd"
    local_area: Optional[str] = None
    search_locale: str = "us"
    created_at: datetime


def _area_tokens(local_area: str | None) -> set[str]:
    """Demography words that mark a seed as local (city/area names)."""
    if not local_area:
        return set()
    return {
        token for token in re.findall(r"[a-z0-9]+", local_area.lower())
        if len(token) >= 3
    }


def _is_local_relevant_seed(
    keyword: str,
    audit_primary: str,
    local_area: str | None,
    audit_data: dict | None,
) -> bool:
    """Local safety net: keep seeds tied to the service or the demography.

    The local prompt already fences seeds to service x demography; this only
    drops seeds that mention neither the area nor any audited service term,
    so location-modified seeds are never rejected by EMD entity rules.
    """
    words = set(re.findall(r"[a-z0-9]+", keyword.lower()))
    if not words:
        return False
    if words & _area_tokens(local_area):
        return True
    if "near" in words and "me" in words:
        return True
    # No local signal: a bare service seed can still localize in Gap Scan,
    # but national shopping/DIY/career queries never belong to a demography.
    national_markers = {
        "brands", "brand", "diy", "salary", "salaries", "jobs", "career",
        "wholesale", "amazon", "walmart", "coupon", "coupons",
    }
    if words & national_markers or "how to" in keyword.lower():
        return False
    service_terms: set[str] = set()
    sources = [audit_primary]
    if isinstance(audit_data, dict):
        sources.extend(str(s) for s in (audit_data.get("services") or []))
        sources.extend(str(s) for s in (audit_data.get("capabilities") or []))
    for source in sources:
        service_terms |= {
            token for token in re.findall(r"[a-z0-9]+", source.lower())
            if len(token) >= 3
        }
    service_terms -= _area_tokens(local_area)
    return bool(words & service_terms)


def _local_fallback_candidates(
    audit_data: dict,
    audit_primary: str,
    local_area: str | None,
) -> list[str]:
    """Local discovery angles used only if the AI returned fewer than 3 seeds."""
    area = (local_area or "").strip()
    area_tokens = _area_tokens(area)
    primary_service = " ".join(
        word for word in audit_primary.split()
        if word.lower().strip(",") not in area_tokens
    ).strip() or audit_primary
    candidates = [audit_primary]
    candidates.extend(str(item) for item in (audit_data.get("content_opportunities") or []))
    for service in (audit_data.get("services") or [])[:4]:
        service = str(service).strip()
        if service and area:
            candidates.append(f"{service} {area}")
    if primary_service and area:
        candidates.extend([
            f"best {primary_service} in {area}",
            f"{primary_service} near me",
            f"emergency {primary_service} {area}",
        ])
    return candidates


def _ensure_local_modifier(keyword: str, local_area: str | None) -> str:
    """Append the demography to a fallback seed that carries no local signal."""
    area = (local_area or "").strip()
    if not area:
        return keyword
    words = set(re.findall(r"[a-z0-9]+", keyword.lower()))
    if words & _area_tokens(area) or ("near" in words and "me" in words):
        return keyword
    return f"{keyword} {area}"


@router.post("/scan", response_model=ScanResponse)
async def scan_gold_hunter(
    req: ScanRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if not req.url:
        raise HTTPException(status_code=400, detail="URL is required")

    mode = "local" if (req.mode or "").strip().lower() == "local" else "emd"
    local_area = (req.local_area or "").strip() or None
    search_locale = (req.search_locale or "us").strip().lower() or "us"
    if mode == "local" and not local_area:
        raise HTTPException(
            status_code=400,
            detail="Local mode needs a service area / demography (e.g. 'Spartanburg, SC').",
        )

    # 1. Ensure URL has a scheme
    target_url = req.url
    if not target_url.startswith(("http://", "https://")):
        target_url = f"https://{target_url}"

    # 2. Fetch URL visible content
    url_content = await fetch_url_content(target_url)
    if not url_content:
        raise HTTPException(status_code=400, detail="Failed to fetch or extract content from the provided URL. Ensure it's a valid website.")

    # 2. Call the AI Agent (EMD process, or its fine-tuned local copy)
    result = await generate_gold_hunter_seeds(
        target_url,
        url_content,
        mode=mode,
        local_area=local_area,
        search_locale=search_locale,
    )
    if not result:
        raise HTTPException(status_code=500, detail="AI generation failed.")

    audit_data = result.get("audit_summary", "")
    if isinstance(audit_data, dict):
        audit_data = dict(audit_data)
        audit_data.pop("competitor_profile", None)
    audit_summary = audit_data
    if isinstance(audit_summary, dict):
        import json
        audit_summary = json.dumps(audit_summary, indent=2)

    from nlp.keywords import (
        is_topic_relevant_keyword, normalize_seed_keywords, seed_keyword_terms,
        site_scope_terms,
    )
    normalized_seeds = []
    for item in result.get("seeds", []) or []:
        if not isinstance(item, dict):
            continue
        for keyword in normalize_seed_keywords([item.get("keyword", "")]):
            if any(seed["keyword"] == keyword for seed in normalized_seeds):
                continue
            normalized_seeds.append({
                "keyword": keyword,
                "justification": str(item.get("justification") or "Selected from the Gold Hunter audit."),
            })

    audit_primary = ""
    if isinstance(audit_data, dict):
        primary_values = normalize_seed_keywords([str(audit_data.get("primary_keyword") or "")])
        audit_primary = primary_values[0] if primary_values else ""
    if mode == "local":
        normalized_seeds = [
            seed for seed in normalized_seeds
            if _is_local_relevant_seed(
                seed["keyword"], audit_primary, local_area,
                audit_data if isinstance(audit_data, dict) else None,
            )
        ]
    elif audit_primary:
        primary_terms = seed_keyword_terms([audit_primary]) | {
            f"__scope__{term}" for term in site_scope_terms(
                audit_primary,
                audit_data if isinstance(audit_data, dict) else None,
            )
        }
        normalized_seeds = [
            seed for seed in normalized_seeds
            if is_topic_relevant_keyword(seed["keyword"], [audit_primary], primary_terms)
        ]

    # The gap scan needs multiple discovery angles. If a provider truncates its
    # JSON, complete the set from the audited primary topic and opportunities.
    if len(normalized_seeds) < 3 and isinstance(audit_data, dict):
        primary_keyword = audit_primary
        if mode == "local":
            audit_candidates = _local_fallback_candidates(
                audit_data, audit_primary, local_area,
            )
        else:
            audit_candidates = [
                primary_keyword,
                *(audit_data.get("content_opportunities") or []),
                *([f"{primary_keyword} guide", f"best {primary_keyword}"] if primary_keyword else []),
            ]
        for candidate in audit_candidates:
            values = normalize_seed_keywords([str(candidate)])
            if not values:
                continue
            keyword = values[0]
            if mode == "local":
                keyword = _ensure_local_modifier(keyword, local_area)
            elif primary_keyword and not is_topic_relevant_keyword(
                keyword, [primary_keyword], seed_keyword_terms([primary_keyword])
            ):
                keyword = f"{primary_keyword} {keyword}"
            if any(seed["keyword"] == keyword for seed in normalized_seeds):
                continue
            normalized_seeds.append({
                "keyword": keyword,
                "justification": "Derived from the audited primary topic and content opportunities to provide a distinct, relevant gap-discovery angle.",
            })
            if len(normalized_seeds) >= 3:
                break
    normalized_seeds = normalized_seeds[:5]
    if len(normalized_seeds) < 3:
        raise HTTPException(status_code=502, detail="Gold Hunter could not produce the required 3 relevant seed keywords. Please retry the audit.")

    # 3. Save to database
    scan = GoldHunterScan(
        user_id=current_user.id,
        input_url=target_url,
        audit_summary=audit_summary,
        seeds=normalized_seeds,
        mode=mode,
        local_area=local_area if mode == "local" else None,
        search_locale=search_locale,
    )
    db.add(scan)
    await db.commit()
    await db.refresh(scan)

    return scan

@router.get("/history", response_model=List[ScanResponse])
async def get_scan_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(GoldHunterScan).where(GoldHunterScan.user_id == current_user.id).order_by(desc(GoldHunterScan.created_at))
    result = await db.execute(query)
    scans = result.scalars().all()
    return scans
