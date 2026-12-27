/**
 * router.jsx
 * Canonical route configuration for SmartStock.
 * All slugs are clean, lowercase, hyphenated — no /forecast, /restock etc.
 * Legacy short paths redirect to the canonical slug.
 */
import { lazy, Suspense } from 'react'
import { Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { usePageMeta } from './seo'
import * as P from './pages'

// ── Loading fallback ──────────────────────────────────────────────────────────
function PageSpinner() {
  return (
    <div className="flex min-h-[40vh] items-center justify-center">
      <span className="text-slate-500 text-sm">Loading…</span>
    </div>
  )
}

// ── 404 page ─────────────────────────────────────────────────────────────────
export function NotFound() {
  const { pathname } = useLocation()
  usePageMeta('/404')

  return (
    <main className="flex min-h-[60vh] flex-col items-center justify-center gap-6 text-center px-4">
      {/* Structured data for the 404 */}
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify({
            '@context': 'https://schema.org',
            '@type': 'WebPage',
            name: 'Page Not Found',
            url: `https://smartstock.app${pathname}`,
          }),
        }}
      />

      {/* Visual */}
      <div className="flex h-24 w-24 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="8" x2="12" y2="12" />
          <line x1="12" y1="16" x2="12.01" y2="16" />
        </svg>
      </div>

      <div>
        <h1 className="text-5xl font-bold text-slate-900">404</h1>
        <p className="mt-2 text-lg font-semibold text-slate-700">Page not found</p>
        <p className="mt-1 text-sm text-slate-500 max-w-sm">
          The page <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">{pathname}</code> does not exist.
          It may have moved or the URL is incorrect.
        </p>
      </div>

      <nav className="flex flex-wrap justify-center gap-3" aria-label="Recovery links">
        <a href="/" className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700">
          Go to Dashboard
        </a>
        <a href="/hidden-demand-recovery" className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
          Hidden Demand Recovery
        </a>
        <a href="/demand-forecasting" className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
          View Forecasts
        </a>
      </nav>
    </main>
  )
}

// ── Route table ───────────────────────────────────────────────────────────────
// Keep strictly the 5 core inventory management routes
export const ROUTES = [
  { path: '/',                       element: <P.Dashboard /> },
  { path: '/hidden-demand-recovery', element: <P.Recovery /> },
  { path: '/stockout-analysis',      element: <P.Stockouts /> },
  { path: '/demand-forecasting',     element: <P.Forecast /> },
  { path: '/restocking',             element: <P.Restock /> },
]

// Legacy / removed route redirects
const LEGACY = {
  '/stockouts':         '/stockout-analysis',
  '/recovery':          '/hidden-demand-recovery',
  '/forecast':          '/demand-forecasting',
  '/restock':           '/restocking',
  '/products':          '/',
  '/predict':           '/restocking',
  '/model':             '/',
  '/model-performance': '/',
  '/insights':          '/',
  '/settings':          '/',
}

export function AppRoutes() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <Routes>
        {/* Canonical routes */}
        {ROUTES.map(({ path, element }) => (
          <Route key={path} path={path} element={element} />
        ))}

        {/* Legacy redirects — permanent 301 semantics via replace */}
        {Object.entries(LEGACY).map(([from, to]) => (
          <Route key={from} path={from} element={<Navigate to={to} replace />} />
        ))}

        {/* 404 catch-all */}
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  )
}
