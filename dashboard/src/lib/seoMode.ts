/**
 * SEO mode shared by Seed Finder and Gap Scan.
 *
 * - "emd": exact-match-domain topical authority (the original process).
 * - "local": local SEO for a local site serving one demography (service
 *   area). Seed finding is fine-tuned for local intent, and Gap Scan
 *   competitor search happens inside that demography.
 */
export type SeoMode = 'emd' | 'local'

/** Competitor search regions (search_locale country codes). */
export const SEARCH_REGIONS: Array<{ value: string; label: string }> = [
  { value: 'us', label: 'United States' },
  { value: 'gb', label: 'United Kingdom' },
  { value: 'ca', label: 'Canada' },
  { value: 'au', label: 'Australia' },
  { value: 'in', label: 'India' },
  { value: 'de', label: 'Germany' },
  { value: 'fr', label: 'France' },
]
