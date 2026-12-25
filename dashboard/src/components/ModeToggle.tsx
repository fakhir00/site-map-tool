import { Globe2, MapPin } from 'lucide-react'
import { cn } from '../lib/utils'
import type { SeoMode } from '../lib/seoMode'

type ModeToggleProps = {
  mode: SeoMode
  onChange: (mode: SeoMode) => void
  disabled?: boolean
  className?: string
}

/**
 * EMD / Local segmented toggle.
 * EMD = exact-match-domain topical authority (original process).
 * Local = local SEO inside one demography (service area).
 */
export function ModeToggle({ mode, onChange, disabled, className }: ModeToggleProps) {
  const options: Array<{ value: SeoMode; label: string; hint: string; icon: typeof Globe2 }> = [
    { value: 'emd', label: 'EMD', hint: 'Exact-match domain', icon: Globe2 },
    { value: 'local', label: 'Local', hint: 'Local demography', icon: MapPin },
  ]

  return (
    <div
      role="radiogroup"
      aria-label="SEO mode"
      className={cn(
        'inline-flex rounded-2xl border border-line bg-raised/80 p-1.5 shadow-input backdrop-blur',
        className,
      )}
    >
      {options.map(({ value, label, hint, icon: Icon }) => {
        const active = mode === value
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={active}
            disabled={disabled}
            onClick={() => onChange(value)}
            className={cn(
              'flex items-center gap-2.5 rounded-xl px-5 py-2.5 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-glow-amber/40 disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
              active
                ? 'bg-glow-amber text-on-accent shadow-[0_8px_24px_rgba(245,165,36,0.35)]'
                : 'text-muted hover:bg-overlay/5 hover:text-ink',
            )}
          >
            <Icon className="h-4.5 w-4.5 shrink-0" />
            <span className="leading-tight">
              <span className="block text-sm font-bold">{label}</span>
              <span className={cn('block text-[11px] font-medium', active ? 'text-on-accent/70' : 'text-muted/80')}>
                {hint}
              </span>
            </span>
          </button>
        )
      })}
    </div>
  )
}
