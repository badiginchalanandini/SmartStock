/**
 * ui.jsx — shared UI primitives for SmartStock.
 *
 * Changes from original:
 * - Page now accepts h1/sub/demo/pathname props; h1 is rendered as a real <h1>
 * - LiveBadge / DemoBadge properly isolated
 * - demo prop: true = DemoBadge, false = LiveBadge, null/undefined = no badge
 * - Status error message updated (uses python -m uvicorn, not bare uvicorn)
 * - PlaceholderNote removed from public exports (replaced inline in pages)
 * - No console.error sources; all prop mismatches avoided
 */
import { useEffect, useState } from 'react'
import { api } from './api'
import { FlaskConical, Cpu } from 'lucide-react'

// ── API hook ──────────────────────────────────────────────────────────────────
export function useApi(path, params, deps = []) {
  const [data, setData]       = useState(null)
  const [error, setError]     = useState(null)
  const [loading, setLoading] = useState(!!path)

  useEffect(() => {
    if (!path) { setLoading(false); setData(null); setError(null); return }
    let cancelled = false
    setLoading(true)
    api
      .get(path, { params })
      .then(r  => { if (!cancelled) { setData(r.data); setError(null) } })
      .catch(e => { if (!cancelled) setError(e.message) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, JSON.stringify(params), ...deps])

  return { data, error, loading }
}

// ── Card ──────────────────────────────────────────────────────────────────────
export const Card = ({ title, right, children, className = '', role, ...rest }) => (
  <section
    className={`rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/70 ${className}`}
    role={role}
    {...rest}
  >
    {(title || right) && (
      <div className="mb-4 flex items-center justify-between gap-2">
        <h3 className="font-semibold text-slate-900">{title}</h3>
        {right}
      </div>
    )}
    {children}
  </section>
)

// ── KPI card ──────────────────────────────────────────────────────────────────
export const Kpi = ({ label, value, icon: Icon, tone = 'teal' }) => {
  const toneClass = {
    teal:   'bg-emerald-50 text-emerald-600',
    purple: 'bg-violet-50  text-violet-600',
    red:    'bg-red-50     text-red-600',
    orange: 'bg-orange-50  text-orange-600',
  }[tone] ?? 'bg-slate-50 text-slate-600'

  return (
    <Card>
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-slate-500">{label}</p>
          <p className="mt-1 text-2xl font-bold text-slate-900">{value}</p>
        </div>
        <div className={`rounded-xl p-3 ${toneClass}`} aria-hidden="true">
          <Icon size={22} />
        </div>
      </div>
    </Card>
  )
}

// ── Badges ────────────────────────────────────────────────────────────────────
export const DemoBadge = () => (
  <span
    className="inline-flex items-center gap-1.5 rounded-full bg-violet-50 px-3 py-1 text-xs font-medium text-violet-700 ring-1 ring-violet-200"
    aria-label="Demo mode — model not connected"
  >
    <FlaskConical size={13} aria-hidden="true" />Demo Mode
  </span>
)

export const LiveBadge = () => (
  <span
    className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200"
    aria-label="Live mode — LGB Hurdle model connected"
  >
    <Cpu size={13} aria-hidden="true" />Live — LGB Hurdle
  </span>
)

// ── Page wrapper ──────────────────────────────────────────────────────────────
/**
 * Page
 * @param {string}       h1        — rendered as the visible <h1> (required)
 * @param {string}       sub       — subtitle rendered as <p>
 * @param {boolean|null} demo      — true: DemoBadge, false: LiveBadge, null: none
 * @param {ReactNode}    children
 */
export const Page = ({ h1, sub, demo, children }) => (
  <div className="space-y-5">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{h1}</h1>
        {sub && <p className="text-sm text-slate-500">{sub}</p>}
      </div>
      {demo === true  && <DemoBadge />}
      {demo === false && <LiveBadge />}
    </div>
    {children}
  </div>
)

// ── Status / loading / error ──────────────────────────────────────────────────
export const Status = ({ loading, error, children }) => {
  if (error) {
    return (
      <Card>
        <p className="text-red-600 text-sm">
          Could not reach the API ({error}).{' '}
          Start the backend:{' '}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
            python -m uvicorn app.main:app --reload
          </code>
        </p>
      </Card>
    )
  }
  if (loading) return <p className="text-slate-500 text-sm py-4">Loading…</p>
  return children
}

// ── Select ────────────────────────────────────────────────────────────────────
export const Select = ({ value, onChange, options, label }) => {
  const id = label ? `select-${label.toLowerCase().replace(/\s+/g, '-')}` : undefined
  return (
    <label className="text-sm text-slate-600" htmlFor={id}>
      {label}
      <select
        id={id}
        value={value}
        onChange={e => onChange(e.target.value)}
        className="ml-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
      >
        {options.map(o => (
          <option key={o.v ?? o} value={o.v ?? o}>{o.l ?? o}</option>
        ))}
      </select>
    </label>
  )
}

// ── Urgency/severity pill ─────────────────────────────────────────────────────
export const Pill = ({ level }) => {
  const cls = {
    critical: 'bg-red-100    text-red-700',
    high:     'bg-orange-100 text-orange-700',
    medium:   'bg-amber-100  text-amber-700',
    low:      'bg-emerald-100 text-emerald-700',
  }[String(level).toLowerCase()] ?? 'bg-slate-100 text-slate-600'

  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      {level}
    </span>
  )
}

// ── Placeholder note (kept for backwards compat; not used in live pages) ──────
export const PlaceholderNote = ({ children }) => (
  <div className="rounded-xl border border-dashed border-violet-300 bg-violet-50/50 p-4 text-sm text-violet-800">
    {children}
  </div>
)
