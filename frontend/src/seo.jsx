/**
 * seo.jsx
 * Per-route metadata: document.title, meta description, canonical, OG tags.
 * No external dependency — plain DOM manipulation in a useEffect.
 */
import { useEffect } from 'react'

const SITE = 'SmartStock'
const BASE_URL = 'https://smartstock.app'
const DEFAULT_OG_IMAGE = `${BASE_URL}/og-image.svg`

/** All route metadata in one place. Key = pathname slug. */
export const ROUTE_META = {
  '/': {
    title: `Executive Dashboard — ${SITE}`,
    description:
      'Monitor recorded sales, hidden demand, stockout events and restocking needs across all stores in one executive dashboard.',
    h1: 'Executive Dashboard',
    sub: 'Sales, hidden demand and stockouts at a glance',
  },
  '/stockout-analysis': {
    title: `Stockout Analysis — ${SITE}`,
    description:
      'See which products went out of stock, for how long, and when — with hourly heatmaps and duration breakdowns by store.',
    h1: 'Stockout Analysis',
    sub: 'Where, when and how long products are unavailable',
  },
  '/hidden-demand-recovery': {
    title: `Hidden Demand Recovery — ${SITE}`,
    description:
      'Estimate the true demand lost during stockout hours using the LightGBM Hurdle model trained on 4.5 million retail records.',
    h1: 'Hidden Demand Recovery',
    sub: 'Estimate the sales lost while a product was out of stock',
  },
  '/demand-forecasting': {
    title: `Demand Forecasting — ${SITE}`,
    description:
      'Forecast daily product demand for the next 7, 14 or 30 days with confidence intervals from the LightGBM Hurdle model (Val R² 0.9962).',
    h1: 'Demand Forecasting',
    sub: 'ML-powered daily demand predictions per product',
  },
  '/restocking': {
    title: `Intelligent Restocking — ${SITE}`,
    description:
      'Get automated restocking recommendations with urgency tiers — Critical, High, Medium, Low — based on predicted demand and current inventory.',
    h1: 'Intelligent Restocking',
    sub: 'Edit inventory values — recommendations recalculate instantly',
  },
  '/products': {
    title: `Product Explorer — ${SITE}`,
    description:
      'Search, filter and compare all products by category, store, stockout frequency and 7-day demand forecast.',
    h1: 'Product Explorer',
    sub: 'Search, filter and open any product',
  },
  '/model-performance': {
    title: `Model Performance — ${SITE}`,
    description:
      'Real validation and test metrics for all five trained models — LGB Hurdle, LGB Direct, Random Forest, LGB Tuned and XGBoost — plus feature importance.',
    h1: 'Model Performance',
    sub: 'Real metrics from the trained LGB Hurdle champion model',
  },
  '/insights': {
    title: `Insights & Alerts — ${SITE}`,
    description:
      'Rule-based alerts for frequent stockouts, unusual demand spikes, restocking urgency and high-demand products across all stores.',
    h1: 'Insights & Alerts',
    sub: 'Transparent, rule-based alerts across all stores',
  },
  '/settings': {
    title: `Settings — ${SITE}`,
    description:
      'Check API connection status, model connection state and configure the SmartStock environment.',
    h1: 'Settings',
    sub: 'API connection and model status',
  },
  '/live-lab': {
    title: `SmartStock Live Lab — ${SITE}`,
    description:
      'Interactive ML demonstration: run live LGB Hurdle predictions, test stockout scenarios, and calculate restocking quantities using real trained models.',
    h1: 'SmartStock Live Lab',
    sub: 'Interactive ML demonstration — real model, real data, real predictions',
  },
}

/** Set or create a <meta> tag by attribute selector. */
function setMeta(attr, value, content) {
  let el = document.querySelector(`meta[${attr}="${value}"]`)
  if (!el) {
    el = document.createElement('meta')
    el.setAttribute(attr, value)
    document.head.appendChild(el)
  }
  el.setAttribute('content', content)
}

/** Set or create a <link> tag. */
function setLink(rel, href) {
  let el = document.querySelector(`link[rel="${rel}"]`)
  if (!el) {
    el = document.createElement('link')
    el.setAttribute('rel', rel)
    document.head.appendChild(el)
  }
  el.setAttribute('href', href)
}

/**
 * usePageMeta(pathname, productName?)
 * Call inside each page component with the current route pathname.
 * Optionally pass a productName to override the h1/title for product detail pages.
 */
export function usePageMeta(pathname, productName = null) {
  useEffect(() => {
    const meta = ROUTE_META[pathname] ?? ROUTE_META['/']
    const title = productName ? `${productName} — ${SITE}` : meta.title
    const description = meta.description
    const canonical = `${BASE_URL}${pathname === '/' ? '' : pathname}`

    // <title>
    document.title = title

    // <meta name>
    setMeta('name', 'description', description)

    // Canonical
    setLink('canonical', canonical)

    // Open Graph
    setMeta('property', 'og:title', title)
    setMeta('property', 'og:description', description)
    setMeta('property', 'og:url', canonical)
    setMeta('property', 'og:image', DEFAULT_OG_IMAGE)

    // Twitter
    setMeta('name', 'twitter:title', title)
    setMeta('name', 'twitter:description', description)
    setMeta('name', 'twitter:image', DEFAULT_OG_IMAGE)
  }, [pathname, productName])
}

/** Returns h1 + sub for the current route (used by Page component). */
export function getRouteMeta(pathname) {
  return ROUTE_META[pathname] ?? { h1: 'SmartStock', sub: '' }
}
