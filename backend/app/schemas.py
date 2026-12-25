import uuid
from datetime import datetime, date
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, EmailStr, Field, field_validator
from urllib.parse import urlparse


# ── Auth ──────────────────────────────────────────────────────
class UserRegister(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: Optional[str]
    plan: str
    is_active: bool = False
    status: str = "pending_proof"
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RegisterResponse(BaseModel):
    message: str
    status: str
    email: str
    full_name: Optional[str] = None


class PaymentProofResponse(BaseModel):
    message: str
    status: str
    email: str


class RegistrationStatusResponse(BaseModel):
    email: str
    full_name: Optional[str] = None
    status: str
    is_active: bool
    has_proof: bool
    uploaded_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None


class AdminLogin(BaseModel):
    admin_id: str
    password: str


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str = "superadmin"
    admin_id: str


class AdminUserRequestOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: Optional[str] = None
    status: str
    is_active: bool
    has_payment_proof: bool
    payment_proof_filename: Optional[str] = None
    payment_proof_url: Optional[str] = None
    payment_proof_uploaded_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AdminRejectBody(BaseModel):
    reason: Optional[str] = None


# ── Projects ──────────────────────────────────────────────────
class ProjectCreate(BaseModel):
    name: str
    domain: str
    own_domain: Optional[str] = None
    scan_frequency: str = "once"
    url_filter_patterns: Optional[List[str]] = None
    target_keywords: Optional[List[str]] = None
    search_locale: str = "us"
    seo_mode: str = "emd"
    local_area: Optional[str] = None
    audit_summary: Optional[str] = None

    @field_validator("domain")
    @classmethod
    def clean_domain(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v:
            raise ValueError("Domain is required")
        if not v.startswith(("http://", "https://")):
            v = "https://" + v
        parsed = urlparse(v)
        if not parsed.netloc:
            raise ValueError("Enter a valid domain or URL")
        return v

    @field_validator("own_domain")
    @classmethod
    def clean_own_domain(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return None
        v = v.strip().rstrip("/")
        if not v:
            return None
        if not v.startswith(("http://", "https://")):
            v = "https://" + v
        parsed = urlparse(v)
        if not parsed.netloc:
            raise ValueError("Enter a valid own domain or URL")
        return v

    @field_validator("url_filter_patterns")
    @classmethod
    def clean_string_list(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        cleaned = [item.strip() for item in v if item and item.strip()]
        return cleaned or None

    @field_validator("target_keywords")
    @classmethod
    def clean_target_keywords(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        from nlp.keywords import normalize_seed_keywords
        return normalize_seed_keywords(v) or None


class ProjectOut(BaseModel):
    id: uuid.UUID
    name: str
    domain: str
    own_domain: Optional[str]
    scan_frequency: str
    url_filter_patterns: Optional[List[str]]
    target_keywords: Optional[List[str]]
    audit_summary: Optional[str] = None
    search_locale: str
    seo_mode: str = "emd"
    local_area: Optional[str] = None
    status: str
    urls_found: int
    urls_processed: int
    urls_failed: int
    total_keywords: int
    created_at: datetime
    last_scanned_at: Optional[datetime]

    class Config:
        from_attributes = True


class ProjectStats(BaseModel):
    total_urls: int
    scraped_urls: int
    failed_urls: int
    pending_urls: int
    total_keywords: int
    unique_keyword_types: dict


class ProjectSourceOut(BaseModel):
    source_type: str
    source_domain: Optional[str]
    urls_found: int
    scraped_urls: int
    failed_urls: int
    pending_urls: int


# ── Scan ──────────────────────────────────────────────────────
class ScanJobOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    status: str
    celery_task_id: Optional[str]
    error_message: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class ScanProgress(BaseModel):
    status: str
    urls_found: int
    urls_processed: int
    urls_failed: int
    current_url: Optional[str] = None
    percent: float = 0.0


# ── Keywords ──────────────────────────────────────────────────
class KeywordSourceOut(BaseModel):
    url: str
    source_type: str
    source_domain: Optional[str]


class KeywordOut(BaseModel):
    id: uuid.UUID
    phrase: str
    keyword_type: str
    frequency: int
    competitor_pages: int = 0
    search_volume: Optional[int]
    difficulty: Optional[float]
    seo_recommendation: Optional[str] = None
    source_urls: List[str] = Field(default_factory=list)
    sources: List[KeywordSourceOut] = Field(default_factory=list)
    created_at: datetime

    # 4-Tier Classification
    tier: Optional[str] = None
    sub_silo_id: Optional[int] = None
    cluster_group_id: Optional[str] = None
    article_title: Optional[str] = None
    h_tags: Optional[List[str]] = None
    merged_from: Optional[List[str]] = None

    class Config:
        from_attributes = True


class KeywordListResponse(BaseModel):
    items: List[KeywordOut]
    total: int
    page: int
    page_size: int
    pages: int


class SaveKeywordRequest(BaseModel):
    notes: Optional[str] = None

class KeywordBulkSaveRequest(BaseModel):
    keyword_ids: List[uuid.UUID]
    notes: Optional[str] = None

class KeywordBulkDeleteRequest(BaseModel):
    keyword_ids: List[uuid.UUID]

class KeywordBankBulkActionRequest(BaseModel):
    keyword_bank_ids: List[uuid.UUID]
    action: Literal["mark_done", "mark_not_done", "delete"]


class ArticleDraftOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    keyword_id: uuid.UUID
    keyword_phrase: str
    status: str
    title: Optional[str]
    content_markdown: Optional[str]
    audit_score: Optional[float]
    generation_attempts: int
    research_summary: Optional[dict]
    audit_feedback: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ArticleListResponse(BaseModel):
    items: List[ArticleDraftOut]


class WebsiteIntentRequest(BaseModel):
    keyword: str
    manual_competitors: Optional[List[str]] = []
    short_mode: bool = False


class WebsiteIntentResponse(BaseModel):
    intent: str
    competitors: List[str]


class WebsitePromptGenerateRequest(BaseModel):
    keyword: str
    intent: str
    competitors: List[str]


class WebsitePromptGenerateResponse(BaseModel):
    prompt: str
    attempts: int
    audit_score: int | None


# ── URLs ──────────────────────────────────────────────────────
class UrlOut(BaseModel):
    id: uuid.UUID
    url: str
    source_type: str
    source_domain: Optional[str]
    status: str
    error_reason: Optional[str]
    h1: Optional[str]
    word_count: Optional[int]
    readability_score: Optional[float]
    publish_date: Optional[date]
    scraped_at: Optional[datetime]
    retry_count: int

    class Config:
        from_attributes = True
