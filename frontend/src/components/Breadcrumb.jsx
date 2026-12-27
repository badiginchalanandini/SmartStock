/**
 * Breadcrumb.jsx
 * Renders a visible breadcrumb trail + injects BreadcrumbList JSON-LD.
 * Usage: <Breadcrumb items={[{ label, href }]} />
 * The last item is the current page and rendered as plain text (no link).
 */

const BASE_URL = 'https://smartstock.app'

export default function Breadcrumb({ items = [] }) {
  if (!items.length) return null

  // BreadcrumbList structured data
  const schema = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: items.map((item, i) => ({
      '@type': 'ListItem',
      position: i + 1,
      name: item.label,
      item: item.href ? `${BASE_URL}${item.href}` : undefined,
    })),
  }

  return (
    <>
      {/* Inject BreadcrumbList JSON-LD */}
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(schema) }}
      />

      {/* Visible breadcrumb nav */}
      <nav aria-label="Breadcrumb" className="mb-4">
        <ol className="flex flex-wrap items-center gap-1 text-xs text-slate-500" itemScope itemType="https://schema.org/BreadcrumbList">
          {items.map((item, i) => {
            const isLast = i === items.length - 1
            return (
              <li
                key={i}
                className="flex items-center gap-1"
                itemProp="itemListElement"
                itemScope
                itemType="https://schema.org/ListItem"
              >
                {i > 0 && (
                  <span aria-hidden="true" className="text-slate-300 select-none">/</span>
                )}
                {isLast ? (
                  <span
                    className="font-medium text-slate-700"
                    aria-current="page"
                    itemProp="name"
                  >
                    {item.label}
                  </span>
                ) : (
                  <a
                    href={item.href}
                    className="hover:text-emerald-600 transition-colors"
                    itemProp="item"
                  >
                    <span itemProp="name">{item.label}</span>
                  </a>
                )}
                <meta itemProp="position" content={String(i + 1)} />
              </li>
            )
          })}
        </ol>
      </nav>
    </>
  )
}
