import { useState, useMemo, useEffect, useCallback } from 'react'
import { Link, useParams, useSearchParams, useLocation } from 'react-router-dom'
import {
  ResponsiveContainer, ComposedChart, BarChart, Bar, Line,
  Area, XAxis, YAxis, Tooltip, Legend, CartesianGrid, Cell,
} from 'recharts'
import {
  PackageX, Truck, Download,
  TrendingUp, TrendingDown, Minus, Cpu, ArrowRight,
  Plus, Edit2, Trash2, Package, RefreshCw, Boxes,
  AlertCircle, Snowflake, Database,
  CheckCircle, XCircle, Upload,
} from 'lucide-react'
import { useApi, Card, Kpi, Page, Status, Select, Pill } from './ui'
import { usePageMeta } from './seo'
import Breadcrumb from './components/Breadcrumb'
import { productsApi, namesApi, api } from './api'
import ProductModal from './components/ProductModal'
import DeleteConfirm from './components/DeleteConfirm'
import StockModal from './components/StockModal'

// Re-export LiveLab from dedicated file
export { LiveLab } from './LiveLab'

// â"€â"€ Shared helpers â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
const C = { rec: '#0d9488', est: '#8b5cf6', red: '#ef4444', org: '#f97316', blue: '#3b82f6' }
const sd  = d => d?.slice(5)
const num = n => (n == null ? '—' : Math.round(n).toLocaleString())
const flt = (n, d=2) => n == null ? '—' : Number(n).toFixed(d)

const pct  = v => v == null ? '—' : `${Number(v).toFixed(1)}%`

// Inferred category labels — NOT official dataset names. Based on product count distribution.
const CAT_LABELS = {
  0:'Processed Foods', 1:'Specialty Items', 2:'Condiments', 3:'Beverages',
  4:'Fresh Produce',   5:'Dairy & Eggs',    6:'Frozen Foods', 7:'Bakery',
  8:'Snacks',          9:'Organic',        10:'Meat & Seafood', 11:'Personal Care',
  12:'Household',     13:'Baby Products',  14:'Health',      15:'Beverages-Cold',
  16:'Packaged Goods',17:'Deli',           18:'Canned & Jarred', 19:'Alcohol',
  20:'Staples & Grains',21:'Ready Meals',  22:'Confectionery',23:'Pet Food',
  24:'Cleaning',      25:'Paper & Tissue', 26:'Vitamins',    27:'Chilled Ready Meals',
  28:'Toiletries',    29:'Stationery',     30:'Seasonal',    31:'Misc Grocery',
}
const catLabel = (id) => id != null ? (CAT_LABELS[id] || `Cat ${id}`) : '—'

const useMeta  = () => useApi('/meta').data
const useLive  = () => { const { data } = useApi('/health'); return data?.model_connected === true }

const Chart = ({ children, h = 280 }) => (
  <div style={{ height: h }}>
    <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
  </div>
)

const Trend = ({ t, pct }) => {
  const I = t === 'up' ? TrendingUp : t === 'down' ? TrendingDown : Minus
  return (
    <span className={`inline-flex items-center gap-1 font-medium
      ${t === 'up' ? 'text-emerald-600' : t === 'down' ? 'text-red-600' : 'text-slate-500'}`}
      aria-label={`Trend: ${t}, ${pct}%`}>
      <I size={15} aria-hidden="true" />{pct}%
    </span>
  )
}

const DataBadge = ({ source }) => source === 'real_dataset' || source === 'real_predictions' ? (
  <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700 ring-1 ring-blue-200">
    <Database size={12} aria-hidden="true" />Real data — 865 products, 898 stores
  </span>
) : null

const InferredBadge = () => (
  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-700 ring-1 ring-amber-200">
    [inferred labels]
  </span>
)

const InternalLink = ({ to, label }) => (
  <Link to={to} className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 hover:text-emerald-700">
    {label} <ArrowRight size={12} aria-hidden="true" />
  </Link>
)

// â"€â"€ Dashboard â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Dashboard() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const m = useMeta()
  const live = useLive()
  const [days, setDays] = useState('30')
  const { data, error, loading } = useApi('/dashboard', { days })

  return (
    <Page h1="Executive Dashboard" sub="FreshRetailNet-50K · LightGBM Hurdle · Live predictions" demo={!live} pathname={pathname}>
      <Breadcrumb items={[{ label: 'Home', href: '/' }, { label: 'Dashboard' }]} />

      {/* Single filter row */}
      <div className="flex gap-3 items-center flex-wrap">
        <Select label="Range" value={days} onChange={setDays}
          options={[{ v: '7', l: 'Last 7 days' }, { v: '14', l: 'Last 14 days' }, { v: '30', l: 'Last 30 days' }]} />
        {live && (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">
            <Cpu size={12} />Model: LGB Hurdle — live
          </span>
        )}
      </div>

      <Status loading={loading} error={error}>
        {data && <>
          {/* 6 key KPIs in one row */}
          <div className="grid gap-4 sm:grid-cols-3 xl:grid-cols-6">
            <Kpi label="Dataset Products"   value={num(data.kpis.dataset_products)}     icon={Boxes} />
            <Kpi label="Total Records"      value={num(data.kpis.total_records)}        icon={Database} />
            <Kpi label="Stockout Days"      value={num(data.kpis.stockout_events)}      icon={PackageX} tone="red" />
            <Kpi label="Need Restocking"    value={num(data.kpis.restock_needed)}       icon={Truck}    tone="orange" />
            <Kpi label="High Risk"          value={num(data.kpis.high_risk_products)}   icon={PackageX} tone="red" />
            <Kpi label="Out of Stock"       value={num(data.kpis.out_of_stock_products)} icon={Package} tone="orange" />
          </div>

          {/* Two charts side by side */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Daily Recorded Sales (last 30 days)">
              <Chart>
                <ComposedChart data={data.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis dataKey="date" tickFormatter={sd} fontSize={11} />
                  <YAxis fontSize={11} />
                  <Tooltip formatter={v => [num(v), 'Sales']} />
                  <Area dataKey="recorded" name="Recorded sales" fill="#d1fae5" stroke={C.rec} strokeWidth={2} dot={false} />
                </ComposedChart>
              </Chart>
            </Card>
            <Card title="Daily Stockout Count (last 30 days)">
              <Chart>
                <BarChart data={data.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis dataKey="date" tickFormatter={sd} fontSize={11} />
                  <YAxis fontSize={11} />
                  <Tooltip formatter={v => [num(v), 'Products out']} />
                  <Bar dataKey="stockouts" name="Products with stockout" fill={C.red} radius={[3,3,0,0]} />
                </BarChart>
              </Chart>
            </Card>
          </div>

          {/* Three summary lists */}
          <div className="grid gap-4 lg:grid-cols-3">
            <Card title="Top 5 Products by Sales">
              {data.top_products.map(p => (
                <Link key={p.product_id} to="/demand-forecasting"
                  className="flex items-center justify-between py-2 border-b border-slate-100 last:border-0 hover:text-emerald-600">
                  <span className="font-mono text-xs text-slate-500">{p.product_id}</span>
                  <span className="text-sm font-semibold">{num(p.recorded)} units</span>
                </Link>
              ))}
              <div className="pt-2"><InternalLink to="/demand-forecasting" label="Demand forecasting" /></div>
            </Card>
            <Card title="Top 5 Stockout Products">
              {data.frequent_stockouts.map(p => (
                <Link key={p.product_id} to="/hidden-demand-recovery"
                  className="flex items-center justify-between py-2 border-b border-slate-100 last:border-0 hover:text-emerald-600">
                  <span className="font-mono text-xs text-slate-500">{p.product_id}</span>
                  <span className="text-sm font-semibold text-red-600">{p.stockout_pct?.toFixed(1)}%</span>
                </Link>
              ))}
              <div className="pt-2"><InternalLink to="/stockout-analysis" label="Stockout analysis" /></div>
            </Card>
            <Card title="Recent Alerts">
              {data.alerts.map((a, i) => (
                <div key={i} className="flex items-start gap-2 py-2 border-b border-slate-100 last:border-0">
                  <Pill level={a.severity} />
                  <span className="text-xs text-slate-600 leading-snug">{a.message}</span>
                </div>
              ))}
              <div className="pt-2"><InternalLink to="/restocking" label="Intelligent restocking" /></div>
            </Card>
          </div>

          {/* One-line data footnote */}
          <p className="text-xs text-slate-400 text-center">
            {num(data.kpis.total_records)} records · {num(data.kpis.dataset_products)} products · 898 stores · Mar–Jul 2024 · LGB Hurdle Test R²=0.9981
          </p>
        </>}
      </Status>
    </Page>
  )
}

// â"€â"€ Stockout Analysis â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Stockouts() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const live = useLive()
  const [productId, setProductId] = useState('')
  const [topN, setTopN] = useState('50')
  const m = useMeta()
  const { data, error, loading } = useApi('/stockouts', {
    product_id: productId || undefined, limit: topN,
  })

  return (
    <Page h1="Stockout Analysis" sub="Real stockout statistics from 4.85M observations" demo={!live} pathname={pathname}>
      <Breadcrumb items={[{ label: 'Home', href: '/' }, { label: 'Stockout Analysis' }]} />

      <div className="flex flex-wrap gap-3 items-center">
        <Select label="Product" value={productId} onChange={setProductId}
          options={[{ v: '', l: 'All products' }, ...(m?.products || []).slice(0, 100).map(p => ({ v: p.product_id, l: p.name }))]} />
        <Select label="Show top" value={topN} onChange={setTopN}
          options={[{v:'20',l:'Top 20'},{v:'50',l:'Top 50'},{v:'100',l:'Top 100'}]} />
        {data && <DataBadge source={data.data_source} />}
      </div>

      <Status loading={loading} error={error}>
        {data && <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <p className="text-sm text-slate-500">Products with stockouts</p>
              <p className="mt-1 text-2xl font-bold">{num(data.summary.total_products_with_stockouts)}</p>
            </Card>
            <Card>
              <p className="text-sm text-slate-500">Total stockout days</p>
              <p className="mt-1 text-2xl font-bold text-red-600">{num(data.summary.total_stockout_days)}</p>
            </Card>
            <Card>
              <p className="text-sm text-slate-500">Overall stockout rate</p>
              <p className="mt-1 text-2xl font-bold text-orange-600">{data.summary.stockout_rate_pct?.toFixed(2)}%</p>
            </Card>
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card title="Top stockout products by frequency (days out of stock)">
              <Chart h={320}>
                <BarChart data={data.by_product.slice(0,20)} layout="vertical">
                  <XAxis type="number" fontSize={11} />
                  <YAxis type="category" dataKey="product_id" width={80} fontSize={10} />
                  <Tooltip formatter={(v) => [v, 'Stockout days']} />
                  <Bar dataKey="events" name="Stockout days" fill={C.org} radius={3} />
                </BarChart>
              </Chart>
            </Card>

            <Card title="Stockout rate by product (% of days)">
              <Chart h={320}>
                <BarChart data={data.by_product.slice(0,20)} layout="vertical">
                  <XAxis type="number" unit="%" fontSize={11} />
                  <YAxis type="category" dataKey="product_id" width={80} fontSize={10} />
                  <Tooltip formatter={(v) => [`${v}%`, 'Stockout rate']} />
                  <Bar dataKey="stockout_pct" name="Stockout rate %" fill={C.red} radius={3} />
                </BarChart>
              </Chart>
            </Card>
          </div>

          <Card title="Daily stockout trend (last 30 days)">
            <Chart>
              <ComposedChart data={data.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tickFormatter={sd} fontSize={11} />
                <YAxis yAxisId="left" fontSize={11} />
                <YAxis yAxisId="right" orientation="right" fontSize={11} />
                <Tooltip />
                <Legend />
                <Bar yAxisId="left" dataKey="stockout_products" name="Products out" fill={C.red} radius={[3,3,0,0]} />
                <Line yAxisId="right" dataKey="total_stockout_hours" name="Stockout hours" stroke={C.org} dot={false} strokeWidth={2} />
              </ComposedChart>
            </Chart>
          </Card>

          <Card title="All products — stockout summary">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-b">
                  <tr>
                    <th className="pb-2 pr-3">Product ID</th>
                    <th className="pb-2 pr-3">Stockout days</th>
                    <th className="pb-2 pr-3">Stockout hours</th>
                    <th className="pb-2 pr-3">Rate %</th>
                    <th className="pb-2 pr-3">Records</th>
                    <th className="pb-2">Stores</th>
                  </tr>
                </thead>
                <tbody>
                  {data.by_product.map(r => (
                    <tr key={r.product_id} className="border-t border-slate-100 hover:bg-slate-50">
                      <td className="py-2 pr-3">
                        <Link to={`/products/${r.product_id}`} className="font-mono text-xs text-emerald-600 hover:underline">
                          {r.product_id}
                        </Link>
                      </td>
                      <td className="py-2 pr-3 text-red-600 font-medium">{r.events}</td>
                      <td className="py-2 pr-3">{num(r.hours)}</td>
                      <td className="py-2 pr-3">{r.stockout_pct?.toFixed(2)}%</td>
                      <td className="py-2 pr-3">{num(r.total_records)}</td>
                      <td className="py-2">—</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>}
      </Status>
    </Page>
  )
}

// â"€â"€ Hidden Demand Recovery â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Recovery() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const live = useLive()
  const m    = useMeta()
  const [pid, setPid] = useState('')

  const { data, error, loading } = useApi(
    '/recover-demand',
    pid ? { product_id: pid } : {},
    [pid]
  )

  useEffect(() => {
    if (!pid && data?.product_id) {
      setPid(data.product_id)
    }
  }, [data, pid])

  const s = data?.summary

  return (
    <Page h1="Hidden Demand Recovery" sub="ML estimate of demand lost during stockouts" demo={!live} pathname={pathname}>
      <Breadcrumb items={[{ label: 'Home', href: '/' }, { label: 'Hidden Demand Recovery' }]} />

      <div className="rounded-xl border border-amber-100 bg-amber-50/60 p-3 text-xs text-amber-800">
        <strong>Important:</strong> Hidden demand is a <em>model estimate</em>, not observed ground truth. 
        It represents the demand the LGB Hurdle model predicts minus observed sales during stockout periods.
      </div>

      <div className="flex flex-wrap gap-3 items-center">
        <Select label="Product" value={pid || data?.product_id || ''} onChange={setPid}
          options={(m?.products || []).slice(0, 200).map(p => ({ v: p.product_id, l: `${p.product_id} – ${p.name}` }))} />
        {live && <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">
          <Cpu size={13} />LGB Hurdle
        </span>}
      </div>

      <Status loading={loading} error={error}>
        {s && <>
          <dl className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {[
              ['Avg recorded sales/day', flt(s.recorded, 4), 'text-teal-600'],
              ['Stockout hours (est/day)', s.stockout_hours, 'text-red-600'],
              ['Avg hidden demand/day', flt(s.hidden_demand, 4), 'text-violet-600'],
              ['Total estimated demand', flt(s.total_estimated, 4), 'text-slate-900'],
              ['Demand lift %', `+${s.difference_pct}%`, 'text-orange-600'],
            ].map(([l, v, c]) => (
              <Card key={l}>
                <dt className="text-xs text-slate-500">{l}</dt>
                <dd className={`mt-1 text-xl font-bold ${c}`}>{v}</dd>
              </Card>
            ))}
          </dl>

          <Card title={live ? 'Hourly demand profile (ML estimated vs recorded, heuristic distribution)' : 'Hourly demand profile (rolling average estimate)'}>
            <Chart h={320}>
              <ComposedChart data={data?.hours || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="hour" tickFormatter={h => `${h}:00`} fontSize={11} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Legend />
                <Bar  dataKey="recorded"  name="Recorded sales"   fill={C.rec} radius={[3,3,0,0]} />
                <Line dataKey="estimated" name="ML-estimated demand" stroke={C.est} strokeWidth={2.5} strokeDasharray="6 4" dot={false} />
              </ComposedChart>
            </Chart>
            <p className="mt-2 text-xs text-slate-400">{s.note}</p>
            <p className="mt-1 text-xs text-slate-400">
              Stockout rate: {s.stockout_pct}%. 
              Hourly distribution uses typical intra-day demand profile (heuristic).
            </p>
          </Card>
        </>}
      </Status>
    </Page>
  )
}

// â"€â"€ Demand Forecasting â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Forecast() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const live = useLive()
  const m    = useMeta()
  const [pid, setPid]   = useState('prod_38')
  const [days, setDays] = useState('7')

  useEffect(() => {
    if (m?.products?.length > 0 && !m.products.some(p => p.product_id === pid)) {
      setPid(m.products[0].product_id)
    }
  }, [m, pid])

  const { data, error, loading } = useApi('/forecast', { product: pid, days })
  const sumData = useApi('/forecast/summary', { days })
  const sum = sumData.data
  const isLive = data?.mode === 'live'

  const series = data
    ? [
        ...data.history.map(h => ({ date: h.date, recorded: h.recorded })),
        ...data.forecast.map(f => ({ date: f.date, predicted: f.predicted, band: [f.lo, f.hi] })),
      ]
    : []

  return (
    <Page h1="Demand Forecasting" sub="Rolling-average forecast with LGB Hurdle model for in-dataset products" demo={!live} pathname={pathname}>
      <Breadcrumb items={[{ label: 'Home', href: '/' }, { label: 'Demand Forecasting' }]} />

      <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-3 text-xs text-blue-800">
        <strong>Model note:</strong> The LGB Hurdle model is a <em>same-day demand estimator</em> (uses stockout 
        features from the same day). For future forecasting we use a rolling-average baseline with trend adjustment.
        When the model is live, it also generates predictions using inferred features.
      </div>

      <div className="flex flex-wrap gap-3 items-center">
        <Select label="Product" value={pid} onChange={setPid}
          options={(m?.products || []).slice(0, 200).map(p => ({ v: p.product_id, l: p.name }))} />
        <Select label="Horizon" value={days} onChange={setDays}
          options={[{v:'7',l:'7 days'},{v:'14',l:'14 days'},{v:'30',l:'30 days'}]} />
        {isLive && (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">
            <Cpu size={13} />LGB Hurdle
          </span>
        )}
      </div>

      <Status loading={loading} error={error}>
        {data && (
          <Card
            title={`Historical sales + ${days}-day forecast for ${pid}`}
            right={<Trend t={data.trend} pct={data.trend_pct} />}
          >
            <Chart h={340}>
              <ComposedChart data={series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tickFormatter={sd} fontSize={11} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Legend />
                <Area  dataKey="band"      name="Confidence range" fill="#ede9fe" stroke="none" />
                <Line  dataKey="recorded"  name="Recorded sales"   stroke={C.rec} strokeWidth={2.5} dot={false} />
                <Line  dataKey="predicted" name={isLive ? 'ML predicted demand' : 'Rolling-avg forecast'}
                  stroke={C.est} strokeWidth={2.5} strokeDasharray="6 4" dot={false} />
              </ComposedChart>
            </Chart>
            <p className="mt-2 text-xs text-slate-400">{data.forecast_note}</p>
          </Card>
        )}
      </Status>

      <Card title={`All products — ${days}-day forecast (ranked by predicted demand)`}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-slate-500 border-b">
              <tr><th className="pb-2 pr-3">Product ID</th><th className="pb-2 pr-3">Predicted units</th><th className="pb-2 pr-3">Trend</th></tr>
            </thead>
            <tbody>
              {(sum || []).slice(0, 50).map(r => (
                <tr key={r.product_id} className="border-t border-slate-100 hover:bg-slate-50">
                  <td className="py-1.5 pr-3">
                    <Link to={`/products/${r.product_id}`} className="font-mono text-xs text-emerald-600 hover:underline">{r.product_id}</Link>
                  </td>
                  <td className="py-1.5 pr-3 font-medium">{flt(r.total_predicted, 2)}</td>
                  <td className="py-1.5"><Trend t={r.trend} pct={r.trend_pct} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {sum && sum.length > 50 && <p className="mt-2 text-xs text-slate-400">Showing top 50 of {sum.length} products.</p>}
        </div>
      </Card>
    </Page>
  )
}

// â"€â"€ Restocking â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Restock() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const live = useLive()
  const { data, error, loading } = useApi('/restock')
  const [edits, setEdits] = useState({})
  const [flt2, setFlt2]   = useState('All')
  const [search, setSearch] = useState('')

  const rows = useMemo(() => (data?.rows || []).map(r => {
    const x = { ...r, ...edits[r.product_id] }
    const cover = x.current_inventory / Math.max(x.predicted_demand / 7, 0.01)
    const urg = cover < 1 ? 'Critical' : cover < 2 ? 'High' : cover < 4 ? 'Medium' : 'Low'
    return {
      ...x,
      recommended_qty: Math.max(0, Math.round(x.predicted_demand + x.safety_stock - x.current_inventory - x.incoming_inventory)),
      urgency: urg,
      days_cover_calc: Math.round(cover * 10) / 10,
    }
  }), [data, edits])

  const shown = rows.filter(r =>
    (flt2 === 'All' || r.urgency === flt2) &&
    (!search || r.product_id.toLowerCase().includes(search.toLowerCase()) || r.name?.toLowerCase().includes(search.toLowerCase()))
  )

  const setField = (id, k, v) => setEdits(e => ({ ...e, [id]: { ...e[id], [k]: Math.max(0, Number(v) || 0) } }))

  const exportCsv = () => {
    const cols = ['product_id','name','predicted_demand','safety_stock','current_inventory','incoming_inventory','recommended_qty','urgency','days_cover','stores_flagged']
    const csv  = [cols.join(','), ...shown.map(r => cols.map(k => `"${r[k] ?? ''}"`).join(','))].join('\n')
    const a    = document.createElement('a')
    a.href     = URL.createObjectURL(new Blob([csv], {type: 'text/csv'}))
    a.download = 'restocking_recommendations.csv'
    a.click()
  }

  const NumInput = ({ r, k }) => (
    <input type="number" min="0"
      value={edits[r.product_id]?.[k] ?? r[k]}
      onChange={e => setField(r.product_id, k, e.target.value)}
      aria-label={`${k} for ${r.product_id}`}
      className="w-20 rounded border border-slate-200 px-2 py-1 text-sm" />
  )

  return (
    <Page h1="Intelligent Restocking" sub={`Real restock predictions — ${data?.rows?.length ?? 0} products`} demo={!live} pathname={pathname}>
      <Breadcrumb items={[{ label: 'Home', href: '/' }, { label: 'Intelligent Restocking' }]} />

      <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
        <strong>Formula:</strong> Order = max(0, Predicted Demand + Safety Stock âˆ' Current Inventory âˆ' Incoming Inventory).
        Source: <strong>restocking_recommendations.parquet</strong> — {data?.rows?.length ?? 0} products from real dataset predictions.
        Inventory values are editable; recommendations recalculate instantly.
      </div>

      <Status loading={loading} error={error}>
        <Card title="Restocking recommendations" right={
          <div className="flex gap-2 flex-wrap">
            <input value={search} onChange={e => setSearch(e.target.value)}
              placeholder="Search product—¦"
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm" />
            <Select value={flt2} onChange={setFlt2} options={['All','Critical','High','Medium','Low']} />
            <button onClick={exportCsv}
              className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700">
              <Download size={14} />Export CSV
            </button>
          </div>
        }>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-slate-500 border-b">
                <tr>
                  <th className="pb-2 pr-3">Product ID</th>
                  <th className="pb-2 pr-3">Predicted 7d</th>
                  <th className="pb-2 pr-3">Safety stock</th>
                  <th className="pb-2 pr-3">Curr. inv.</th>
                  <th className="pb-2 pr-3">Incoming</th>
                  <th className="pb-2 pr-3">Days cover</th>
                  <th className="pb-2 pr-3">Stores flagged</th>
                  <th className="pb-2 pr-3">Urgency</th>
                  <th className="pb-2">Order qty</th>
                </tr>
              </thead>
              <tbody>
                {shown.slice(0, 200).map(r => (
                  <tr key={r.product_id} className="border-t border-slate-100 hover:bg-slate-50">
                    <td className="py-2 pr-3">
                      <Link to={`/products/${r.product_id}`} className="font-mono text-xs text-emerald-600 hover:underline">{r.product_id}</Link>
                      {r.cold_start && <span className="ml-1 text-xs text-amber-600"><Snowflake size={10} className="inline" /></span>}
                    </td>
                    <td className="py-2 pr-3">{flt(r.predicted_demand, 2)}</td>
                    <td className="py-2 pr-3"><NumInput r={r} k="safety_stock" /></td>
                    <td className="py-2 pr-3"><NumInput r={r} k="current_inventory" /></td>
                    <td className="py-2 pr-3"><NumInput r={r} k="incoming_inventory" /></td>
                    <td className="py-2 pr-3">{r.days_cover_calc ?? r.days_cover}</td>
                    <td className="py-2 pr-3">
                      {r.stores_flagged != null ? `${r.stores_flagged}/${r.total_stores ?? '?'}` : '—'}
                    </td>
                    <td className="py-2 pr-3"><Pill level={r.urgency} /></td>
                    <td className="py-2 font-bold">{r.recommended_qty}</td>
                  </tr>
                ))}
                {!shown.length && (
                  <tr><td colSpan={9} className="py-8 text-center text-slate-400">No products at this filter.</td></tr>
                )}
              </tbody>
            </table>
            {shown.length > 200 && <p className="mt-2 text-xs text-slate-400">Showing first 200 of {shown.length} products.</p>}
          </div>
        </Card>
      </Status>
    </Page>
  )
}

// â"€â"€ Product Explorer â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Products() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const live = useLive()
  const [sp] = useSearchParams()

  const [q, setQ]           = useState(sp.get('q') || '')
  const [cat, setCat]       = useState('')
  const [sourceFilter, setSrc] = useState('')
  const [page, setPage]     = useState(1)
  const LIMIT = 50

  const [modal, setModal]       = useState(null)
  const [selected, setSelected] = useState(null)
  const [actionLoading, setActionLoading] = useState(false)

  const [rows, setRows]     = useState([])
  const [total, setTotal]   = useState(0)
  const [fetchLoading, setFetchLoading] = useState(true)
  const [fetchError, setFetchError]     = useState('')

  const totalPages = Math.ceil(total / LIMIT)

  const fetchProducts = useCallback(async () => {
    setFetchLoading(true); setFetchError('')
    try {
      const params = { page, limit: LIMIT }
      if (q) params.search = q
      if (cat) params.category = cat
      if (sourceFilter) params.source = sourceFilter
      const res = await productsApi.list(params)
      setRows(res.data.items || [])
      setTotal(res.data.total || 0)
    } catch { setFetchError('Failed to load products. Is the backend running?') }
    finally { setFetchLoading(false) }
  }, [q, cat, sourceFilter, page])

  useEffect(() => { fetchProducts() }, [fetchProducts])

  async function handleSave(formData) {
    if (modal === 'add') await productsApi.create(formData)
    else if (modal === 'edit' && selected) await productsApi.update(selected.product_id, formData)
    fetchProducts()
  }
  async function handleDelete() {
    if (!selected) return
    setActionLoading(true)
    try { await productsApi.remove(selected.product_id); setModal(null); setSelected(null); fetchProducts() }
    catch (err) { alert(err?.response?.data?.detail || 'Delete failed') }
    finally { setActionLoading(false) }
  }
  async function handleStockUpdate(qty) {
    if (!selected) return
    await productsApi.updateStock(selected.product_id, qty)
    fetchProducts()
  }

  const urgencyColor = u => ({ Critical:'bg-red-100 text-red-700', High:'bg-orange-100 text-orange-700', Medium:'bg-amber-100 text-amber-700', Low:'bg-green-100 text-green-700' }[u] || 'bg-slate-100 text-slate-700')

  return (
    <Page h1="Product Explorer" sub={`${num(total)} products — ${sourceFilter === 'dataset' ? '865 dataset' : sourceFilter === 'user' ? 'user-added' : '865 dataset + user-added'}`} demo={!live} pathname={pathname}>
      <Breadcrumb items={[{ label: 'Home', href: '/' }, { label: 'Product Explorer' }]} />

      {modal === 'add' || modal === 'edit' ? (
        <ProductModal mode={modal} product={selected}
          onClose={() => { setModal(null); setSelected(null) }} onSave={handleSave} />
      ) : modal === 'delete' && selected ? (
        <DeleteConfirm product={selected} loading={actionLoading}
          onConfirm={handleDelete} onCancel={() => { setModal(null); setSelected(null) }} />
      ) : modal === 'stock' && selected ? (
        <StockModal product={selected}
          onClose={() => { setModal(null); setSelected(null) }} onSave={handleStockUpdate} />
      ) : null}

      <div className="flex flex-wrap gap-3 items-center">
        <input value={q} onChange={e => { setQ(e.target.value); setPage(1) }}
          placeholder="Search product ID or name—¦"
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm min-w-[180px] focus:outline-none focus:ring-2 focus:ring-emerald-500" />
        <Select label="Source" value={sourceFilter} onChange={v => { setSrc(v); setPage(1) }}
          options={[{v:'',l:'All sources'},{v:'dataset',l:'Dataset (865)'},{v:'user',l:'User-added'}]} />
        <button onClick={() => { fetchProducts() }}
          className="flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-sm hover:bg-slate-50">
          <RefreshCw size={14} />Refresh
        </button>
        <button onClick={() => { setSelected(null); setModal('add') }}
          className="ml-auto flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-emerald-700">
          <Plus size={15} />Add Product
        </button>
      </div>

      <p className="text-sm text-slate-500">
        Showing {rows.length} of {num(total)} products
        {totalPages > 1 && ` · Page ${page} of ${totalPages}`}
      </p>

      {fetchLoading ? (
        <div className="flex items-center justify-center py-20 text-slate-400">Loading products—¦</div>
      ) : fetchError ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{fetchError}</div>
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-slate-500 border-b">
                <tr>
                  <th className="pb-2 pr-3">Product ID</th>
                  <th className="pb-2 pr-3">Label</th>
                  <th className="pb-2 pr-3">Category</th>
                  <th className="pb-2 pr-3">Stock</th>
                  <th className="pb-2 pr-3">Stockout %</th>
                  <th className="pb-2 pr-3">7d Forecast</th>
                  <th className="pb-2 pr-3">Total sales</th>
                  <th className="pb-2 pr-3">Urgency</th>
                  <th className="pb-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(r => (
                  <tr key={r.product_id} className="border-t border-slate-100 hover:bg-slate-50">
                    <td className="py-2 pr-3">
                      <Link to={`/products/${r.product_id}`} className="font-mono text-xs text-emerald-600 hover:underline">{r.product_id}</Link>
                      {r.cold_start && <Snowflake size={11} className="inline ml-1 text-amber-500" />}
                    </td>
                    <td className="py-2 pr-3 max-w-[120px] truncate" title={r.display_name || r.label || r.name}>{r.display_name || r.label || r.name || '—'}</td>
                    <td className="py-2 pr-3 text-slate-500">{r.category_id != null ? catLabel(r.category_id) : r.category || '—'}</td>
                    <td className="py-2 pr-3">
                      <span className={r.current_stock === 0 ? 'text-red-600 font-semibold' : r.current_stock < 20 ? 'text-orange-600 font-semibold' : ''}>
                        {r.current_stock ?? '—'}
                      </span>
                    </td>
                    <td className="py-2 pr-3">{r.cold_start ? <span className="text-amber-500 text-xs"><Snowflake size={10} className="inline" /> N/A</span> : `${r.stockout_pct?.toFixed(1) ?? 0}%`}</td>
                    <td className="py-2 pr-3">{r.cold_start ? <span className="text-xs text-amber-600">Est.</span> : flt(r.forecast_7d, 2)}</td>
                    <td className="py-2 pr-3">{r.cold_start ? '—' : flt(r.total_sales, 1)}</td>
                    <td className="py-2 pr-3">
                      <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ${urgencyColor(r.restock_status)}`}>
                        {r.restock_status || 'Low'}
                      </span>
                    </td>
                    <td className="py-2">
                      <div className="flex items-center gap-1">
                        <button title="Edit" onClick={() => { setSelected(r); setModal('edit') }}
                          className="rounded p-1 hover:bg-slate-100 text-slate-500 hover:text-emerald-600"><Edit2 size={14} /></button>
                        <button title="Update stock" onClick={() => { setSelected(r); setModal('stock') }}
                          className="rounded p-1 hover:bg-slate-100 text-slate-500 hover:text-blue-600"><Package size={14} /></button>
                        <button title="Delete" onClick={() => { setSelected(r); setModal('delete') }}
                          className="rounded p-1 hover:bg-slate-100 text-slate-500 hover:text-red-600"><Trash2 size={14} /></button>
                      </div>
                    </td>
                  </tr>
                ))}
                {!rows.length && (
                  <tr><td colSpan={9} className="py-10 text-center text-slate-400">
                    No products found. <button onClick={() => setModal('add')} className="text-emerald-600 underline">Add a product</button>
                  </td></tr>
                )}
              </tbody>
            </table>
          </div>
          {totalPages > 1 && (
            <div className="mt-4 flex items-center justify-between border-t pt-4">
              <button disabled={page <= 1} onClick={() => setPage(p => p-1)} className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-40 hover:bg-slate-50">â† Prev</button>
              <span className="text-sm text-slate-500">Page {page} of {totalPages}</span>
              <button disabled={page >= totalPages} onClick={() => setPage(p => p+1)} className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-40 hover:bg-slate-50">Next â†'</button>
            </div>
          )}
        </Card>
      )}
    </Page>
  )
}

// â"€â"€ Product Detail â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function ProductDetail() {
  const { id } = useParams()
  const { pathname } = useLocation()
  const { data, error, loading } = useApi(`/products/${id}`)
  usePageMeta(pathname, data?.product?.label || data?.product?.name || id)

  const isLive      = data?.forecast?.mode === 'live'
  const isColdStart = data?.forecast?.cold_start === true
  const forecast    = data?.forecast  ?? {}
  const restock     = data?.restock   ?? {}
  const product     = data?.product   ?? {}
  const stats       = data?.stats     ?? {}
  const daily       = data?.daily     ?? []

  return (
    <Status loading={loading} error={error}>
      {data && (
        <Page h1={product.label || product.name || id}
          sub={`${id} · ${catLabel(product.category_id)} · ${product.source === 'dataset' ? '865-product dataset' : 'User-added'}`}
          pathname={pathname}>
          <Breadcrumb items={[{label:'Home',href:'/'},{label:'Product Explorer',href:'/products'},{label:id}]} />

          {isColdStart && (
            <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
              <Snowflake size={18} className="mt-0.5 shrink-0 text-amber-500" />
              <div><strong>Cold-Start Estimate</strong><p className="mt-0.5 text-xs">{forecast.cold_start_note}</p></div>
            </div>
          )}
          {isLive && !isColdStart && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
              <Cpu size={15} />Predictions powered by <strong className="ml-1">LGB Hurdle model</strong>
            </div>
          )}

          {/* KPIs */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card>
              <p className="text-sm text-slate-500">Current stock</p>
              <p className={`mt-1 text-2xl font-bold ${(product.current_stock??0)===0?'text-red-600':(product.current_stock??0)<20?'text-orange-600':'text-slate-900'}`}>
                {product.current_stock ?? '—'} {product.unit || 'units'}
              </p>
            </Card>
            <Card>
              <p className="text-sm text-slate-500">Mean daily sales (dataset)</p>
              <p className="mt-1 text-2xl font-bold">{flt(stats.mean_daily_sales, 4)}</p>
            </Card>
            <Card>
              <p className="text-sm text-slate-500">{isColdStart?'7d estimate (cold start)':isLive?'7d ML forecast':'7d forecast'}</p>
              <p className="mt-1 text-2xl font-bold">
                {forecast.total_predicted != null ? flt(forecast.total_predicted, 2) : '—'}
                {forecast.trend && <span className="ml-2 text-base"><Trend t={forecast.trend} pct={forecast.trend_pct} /></span>}
              </p>
            </Card>
            <Card>
              <p className="text-sm text-slate-500">Restock urgency</p>
              <p className="mt-1 text-xl font-bold">
                {restock.urgency ? <><Pill level={restock.urgency} /> <span className="text-sm font-normal ml-1">order {restock.recommended_qty??0} units</span></> : '—'}
              </p>
            </Card>
          </div>

          {/* Dataset stats */}
          {stats.total_records > 0 && (
            <Card title="Dataset statistics for this product">
              <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4 text-sm">
                {[
                  ['Total records', num(stats.total_records)],
                  ['Total sales',   flt(stats.total_sales, 2)],
                  ['Stockout days', num(stats.stockout_days)],
                  ['Stockout rate', `${stats.stockout_pct?.toFixed(2)}%`],
                  ['Active stores', stats.unique_stores],
                  ['Date range',    `${stats.first_date} â†' ${stats.last_date}`],
                ].map(([l,v]) => (
                  <div key={l}><dt className="text-slate-500 text-xs">{l}</dt><dd className="font-semibold mt-0.5">{v}</dd></div>
                ))}
              </dl>
            </Card>
          )}

          {/* Restock details */}
          {restock.predicted_demand != null && (
            <Card title="Restocking details">
              <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4 text-sm">
                {[
                  ['Current inventory', restock.current_inventory??product.current_stock],
                  ['Predicted demand', flt(restock.predicted_demand,2)],
                  ['Safety stock', restock.safety_stock],
                  ['Recommended order', restock.recommended_qty],
                ].map(([l,v]) => (
                  <div key={l}><dt className="text-slate-500 text-xs">{l}</dt><dd className="text-lg font-bold mt-0.5">{v}</dd></div>
                ))}
              </dl>
              {restock.stores_needing_restock != null && (
                <p className="mt-2 text-xs text-slate-500">
                  {restock.stores_needing_restock} of {restock.total_stores} stores flagged for restocking.
                </p>
              )}
            </Card>
          )}

          {/* Historical chart */}
          {daily.length > 0 ? (
            <Card title="30-day historical sales (aggregated across stores)">
              <Chart>
                <ComposedChart data={daily}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="dt" tickFormatter={sd} fontSize={11} />
                  <YAxis yAxisId="left" fontSize={11} />
                  <YAxis yAxisId="right" orientation="right" fontSize={11} />
                  <Tooltip />
                  <Legend />
                  <Bar  yAxisId="right" dataKey="stockout_hours" name="Stockout hours" fill="#fecaca" radius={[2,2,0,0]} />
                  <Line yAxisId="left"  dataKey="sale_amount"    name="Recorded sales" stroke={C.rec} strokeWidth={2.5} dot={false} />
                </ComposedChart>
              </Chart>
            </Card>
          ) : (
            <Card title="Historical sales">
              <div className="flex items-center gap-3 py-6 text-slate-500">
                <AlertCircle size={20} className="text-amber-400 shrink-0" />
                <p className="text-sm">No historical sales data. {isColdStart ? 'Cold-start product — no training data.' : 'Sales history will appear once data is recorded.'}</p>
              </div>
            </Card>
          )}

          {/* Forecast chart */}
          {forecast.forecast?.length > 0 && (
            <Card title={isColdStart?'Demand estimate (cold start)':isLive?'ML demand forecast':'Demand forecast'}>
              <Chart>
                <ComposedChart data={[
                  ...forecast.history.map(h => ({date:h.date, recorded:h.recorded})),
                  ...forecast.forecast.map(f => ({date:f.date, predicted:f.predicted, band:[f.lo,f.hi]})),
                ]}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tickFormatter={sd} fontSize={11} />
                  <YAxis fontSize={11} />
                  <Tooltip />
                  <Legend />
                  <Area dataKey="band" name="Range" fill="#ede9fe" stroke="none" />
                  <Line dataKey="recorded"  name="Recorded"   stroke={C.rec} strokeWidth={2.5} dot={false} />
                  <Line dataKey="predicted" name={isLive?'ML predicted':isColdStart?'Category avg estimate':'Forecast'}
                    stroke={C.est} strokeWidth={2.5} strokeDasharray="6 4" dot={false} />
                </ComposedChart>
              </Chart>
              {forecast.forecast_note && <p className="mt-2 text-xs text-slate-400">{forecast.forecast_note}</p>}
            </Card>
          )}

          <div className="flex flex-wrap gap-4">
            <InternalLink to="/hidden-demand-recovery" label="Hidden demand recovery" />
            <InternalLink to="/demand-forecasting" label="Demand forecasting" />
            <InternalLink to="/products" label="â† Back to Product Explorer" />
          </div>
        </Page>
      )}
    </Status>
  )
}

// â"€â"€ Model Performance â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Model() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const { data, error, loading } = useApi('/model-metrics')
  const isLive = data?.status === 'live'
  const na  = v => v != null ? v : <span className="text-slate-400">—</span>
  const fmt = v => v != null ? v.toFixed(4) : null

  return (
    <Page h1="Model Performance" sub="Actual saved evaluation results from training" pathname={pathname}>
      <Breadcrumb items={[{label:'Home',href:'/'},{label:'Model Performance'}]} />

      <Status loading={loading} error={error}>
        {data && <>
          {isLive ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 text-sm text-emerald-800 flex items-center gap-2">
              <Cpu size={16} className="shrink-0" />
              <span><strong>{data.message}</strong> · Trained on {data.train_rows?.toLocaleString()} rows · {data.feature_count} features</span>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-violet-300 bg-violet-50/50 p-4 text-sm text-violet-800">{data.message}</div>
          )}

          {isLive && (
            <div className="grid gap-4 sm:grid-cols-4">
              {[
                ['Champion model',    data.best_model,                   'text-emerald-700'],
                ['Validation R²',    fmt(data.comparison?.[0]?.R2),     'text-slate-900'],
                ['Test R²',          fmt(data.comparison?.[0]?.test_R2),'text-slate-900'],
                ['Test WAPE',        fmt(data.comparison?.[0]?.test_WAPE),'text-slate-900'],
              ].map(([l,v,c]) => (
                <Card key={l}><p className="text-sm text-slate-500">{l}</p><p className={`mt-1 text-xl font-bold ${c}`}>{na(v)}</p></Card>
              ))}
            </div>
          )}

          <Card title="Model comparison — validation and test sets">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-b">
                  <tr>
                    <th className="pb-2 pr-3">Model</th>
                    <th className="pb-2 pr-3">Val MAE</th><th className="pb-2 pr-3">Val RMSE</th><th className="pb-2 pr-3">Val WAPE</th><th className="pb-2 pr-3">Val R²</th>
                    {isLive && <><th className="pb-2 pr-3">Test MAE</th><th className="pb-2 pr-3">Test RMSE</th><th className="pb-2 pr-3">Test WAPE</th><th className="pb-2">Test R²</th></>}
                  </tr>
                </thead>
                <tbody>
                  {data.comparison.map(r => (
                    <tr key={r.model} className={`border-t ${r.model === data.best_model ? 'bg-emerald-50 font-semibold' : ''}`}>
                      <td className="py-1.5 pr-3">
                        {r.model}
                        {r.model === data.best_model && <span className="ml-2 rounded-full bg-emerald-100 px-2 py-0.5 text-xs text-emerald-700">Champion</span>}
                      </td>
                      <td>{na(fmt(r.MAE))}</td><td>{na(fmt(r.RMSE))}</td><td>{na(fmt(r.WAPE))}</td><td>{na(fmt(r.R2))}</td>
                      {isLive && <><td>{na(fmt(r.test_MAE))}</td><td>{na(fmt(r.test_RMSE))}</td><td>{na(fmt(r.test_WAPE))}</td><td>{na(fmt(r.test_R2))}</td></>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-xs text-slate-400">R² measures variance explained (not "accuracy"). WAPE = weighted absolute percentage error.</p>
          </Card>

          {isLive && data.feature_importance?.length > 0 && (
            <Card title="Feature importance — LGB Hurdle regressor (top 15 by gain %)">
              <Chart h={320}>
                <BarChart data={[...data.feature_importance].reverse()} layout="vertical" margin={{left:160,right:20}}>
                  <XAxis type="number" unit="%" fontSize={11} />
                  <YAxis type="category" dataKey="feature" width={155} fontSize={11} />
                  <Tooltip formatter={v => [`${v}%`,'Importance']} />
                  <Bar dataKey="importance" name="Gain importance" radius={[0,4,4,0]}>
                    {data.feature_importance.map((_,i) => (
                      <Cell key={i} fill={i === data.feature_importance.length-1?'#10b981':i>=data.feature_importance.length-3?'#34d399':'#6ee7b7'} />
                    ))}
                  </Bar>
                </BarChart>
              </Chart>
            </Card>
          )}
        </>}
      </Status>
    </Page>
  )
}

// â"€â"€ Insights & Alerts â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Insights() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const live = useLive()
  const [t, setT] = useState('All')
  const { data, error, loading } = useApi('/insights', t !== 'All' ? { alert_type: t } : {})
  const types = ['All','High demand','Frequent stockout','Restocking','Unusual demand']
  const list = data?.alerts || []

  return (
    <Page h1="Insights & Alerts" sub={`${list.length} alerts from real dataset`} demo={!live} pathname={pathname}>
      <Breadcrumb items={[{label:'Home',href:'/'},{label:'Insights & Alerts'}]} />

      <div className="flex flex-wrap gap-2" role="group">
        {types.map(x => (
          <button key={x} onClick={() => setT(x)} aria-pressed={t===x}
            className={`rounded-full px-3 py-1 text-sm transition ${t===x?'bg-emerald-600 text-white':'bg-white ring-1 ring-slate-200 hover:bg-slate-50'}`}>
            {x}
          </button>
        ))}
      </div>

      <Status loading={loading} error={error}>
        <div className="space-y-3">
          {list.map((a, i) => (
            <Card key={i}>
              <div className="flex flex-wrap items-center gap-3">
                <Pill level={a.severity} />
                <strong className="text-sm">{a.type}</strong>
                <span className="flex-1 text-sm text-slate-600">{a.message}</span>
                <Link to={`/products/${a.product_id}`} className="text-sm text-emerald-600 hover:underline">Open product</Link>
              </div>
              {a.timestamp && <p className="mt-1 text-xs text-slate-400">{a.timestamp}</p>}
            </Card>
          ))}
          {!list.length && <p className="py-4 text-slate-500 text-sm">No alerts of this type.</p>}
        </div>
      </Status>
    </Page>
  )
}

// â"€â"€ Settings â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€â"€
export function Settings() {
  const { pathname } = useLocation()
  usePageMeta(pathname)
  const h = useApi('/health')
  const st = useApi('/settings/status')
  const metrics = useApi('/model-metrics')
  const [importing, setImporting] = useState(false)
  const [importResult, setImportResult] = useState(null)

  // Product name management state
  const [nameSearch, setNameSearch]   = useState('')
  const [nameResults, setNameResults] = useState([])
  const [nameLoading, setNameLoading] = useState(false)
  const [editPid, setEditPid]         = useState('')
  const [editName, setEditName]       = useState('')
  const [editCat, setEditCat]         = useState('')
  const [editDesc, setEditDesc]       = useState('')
  const [nameSaving, setNameSaving]   = useState(false)
  const [nameSaved, setNameSaved]     = useState('')
  const [csvExporting, setCsvExporting] = useState(false)

  const isConnected = h.data?.model_connected
  const imp = st.data?.import_status || {}
  const m = metrics.data

  async function triggerImport(force = false) {
    setImporting(true)
    try {
      const res = await api.post(`/settings/import?force=${force}`)
      setImportResult(res.data)
    } catch (e) { setImportResult({ error: e.message }) }
    finally { setImporting(false) }
  }

  async function searchNames() {
    setNameLoading(true)
    try {
      const res = await namesApi.search(nameSearch, 20)
      setNameResults(res.data.results || [])
    } catch (e) { setNameResults([]) }
    finally { setNameLoading(false) }
  }

  async function selectForEdit(item) {
    setEditPid(item.product_id)
    setEditName(item.display_name && item.source !== 'id_only' ? item.display_name : '')
    setEditCat('')
    setEditDesc('')
    setNameSaved('')
    // Load full record
    try {
      const res = await namesApi.get(item.product_id)
      const d = res.data
      setEditName(d.custom_name || d.label || d.name || '')
      setEditCat(d.catalogue_description || '')
    } catch {}
  }

  async function saveName() {
    if (!editPid || !editName.trim()) return
    setNameSaving(true)
    try {
      await namesApi.set(editPid, { name: editName.trim(), category_label: editCat, description: editDesc })
      setNameSaved(`Saved "${editName.trim()}" for ${editPid}`)
      await searchNames()
    } catch (e) {
      setNameSaved(`Error: ${e?.response?.data?.detail || e.message}`)
    } finally { setNameSaving(false) }
  }

  async function exportCsv() {
    setCsvExporting(true)
    try {
      const res = await namesApi.export()
      const rows = res.data.rows || []
      const cols = ['product_id','display_name','name_source','category_id','category_label','subcategory_id','status','current_stock','unit','description']
      const csv = [cols.join(','), ...rows.map(r => cols.map(k => `"${r[k] ?? ''}"`).join(','))].join('\n')
      const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([csv],{type:'text/csv'}))
      a.download = 'smartstock_product_catalogue.csv'; a.click()
    } catch {}
    finally { setCsvExporting(false) }
  }

  return (
    <Page h1="Settings" sub="System status, model info, data management, and product catalogue" pathname={pathname}>
      <Breadcrumb items={[{label:'Home',href:'/'},{label:'Settings'}]} />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="System status">
          <Status loading={h.loading} error={h.error}>
            <dl className="grid gap-3 sm:grid-cols-2 text-sm">
              <div><dt className="text-slate-500">API</dt><dd className="font-semibold text-emerald-600">Connected</dd></div>
              <div><dt className="text-slate-500">DB mode</dt><dd className={`font-semibold ${h.data?.db_mode==='mongodb'?'text-emerald-600':'text-amber-600'}`}>{h.data?.db_mode==='mongodb'?'MongoDB':'Local JSON'}</dd></div>
              <div><dt className="text-slate-500">ML model</dt><dd className={`font-semibold ${isConnected?'text-emerald-600':'text-amber-600'}`}>{isConnected?'LGB Hurdle — live':'Not connected'}</dd></div>
              <div><dt className="text-slate-500">Prediction mode</dt><dd className="font-semibold">{h.data?.mode ?? '—'}</dd></div>
              <div><dt className="text-slate-500">Dataset products</dt><dd className="font-semibold">{h.data?.products_dataset ?? '—'}</dd></div>
              <div><dt className="text-slate-500">Stores</dt><dd className="font-semibold">{h.data?.stores ?? '—'}</dd></div>
            </dl>
          </Status>
        </Card>

        <Card title="Model information">
          <Status loading={metrics.loading} error={metrics.error}>
            <dl className="grid gap-3 sm:grid-cols-2 text-sm">
              <div><dt className="text-slate-500">Champion</dt><dd className="font-semibold">{m?.best_model ?? '—'}</dd></div>
              <div><dt className="text-slate-500">Training rows</dt><dd className="font-semibold">{m?.train_rows?.toLocaleString() ?? '—'}</dd></div>
              <div><dt className="text-slate-500">Features</dt><dd className="font-semibold">{m?.feature_count ?? 32}</dd></div>
              <div><dt className="text-slate-500">Val R²</dt><dd className="font-semibold">{m?.comparison?.[0]?.R2?.toFixed(4) ?? '—'}</dd></div>
              <div><dt className="text-slate-500">Test R²</dt><dd className="font-semibold">{m?.comparison?.[0]?.test_R2?.toFixed(4) ?? '—'}</dd></div>
              <div><dt className="text-slate-500">Test WAPE</dt><dd className="font-semibold">{m?.comparison?.[0]?.test_WAPE?.toFixed(4) ?? '—'}</dd></div>
            </dl>
          </Status>
        </Card>
      </div>

      {/* Product Name Management */}
      <Card title="Product Name Management">
        <div className="rounded-xl border border-amber-100 bg-amber-50/60 p-3 text-xs text-amber-800 mb-4">
          <strong>Important:</strong> The FreshRetailNet-50K dataset contains <em>no product names</em> — only anonymous integer IDs.
          You can assign your own display names here. The original product_id integers are preserved internally for ML inference.
          Category labels (shown below) are <em>inferred estimates</em>, not official dataset names.
        </div>

        <div className="flex gap-3 mb-4">
          <input value={nameSearch} onChange={e => setNameSearch(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && searchNames()}
            placeholder="Search by product ID (e.g. prod_38) or assigned name—¦"
            className="flex-1 rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500" />
          <button onClick={searchNames} disabled={nameLoading}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50">
            {nameLoading ? <RefreshCw size={14} className="animate-spin" /> : 'Search'}
          </button>
          <button onClick={exportCsv} disabled={csvExporting}
            className="flex items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm hover:bg-slate-50 disabled:opacity-50">
            <Download size={14} />{csvExporting ? 'Exporting—¦' : 'Export CSV'}
          </button>
        </div>

        {nameResults.length > 0 && (
          <div className="overflow-x-auto mb-4">
            <table className="w-full text-sm">
              <thead className="text-left text-slate-500 border-b">
                <tr><th className="pb-2 pr-3">Product ID</th><th className="pb-2 pr-3">Current display name</th><th className="pb-2 pr-3">Source</th><th className="pb-2">Action</th></tr>
              </thead>
              <tbody>
                {nameResults.map(r => (
                  <tr key={r.product_id} className={`border-t border-slate-100 hover:bg-slate-50 ${editPid===r.product_id?'bg-emerald-50':''}`}>
                    <td className="py-2 pr-3 font-mono text-xs">{r.product_id}</td>
                    <td className="py-2 pr-3">{r.display_name}</td>
                    <td className="py-2 pr-3">
                      <span className={`text-xs rounded-full px-2 py-0.5 ${r.source==='custom_name'?'bg-emerald-100 text-emerald-700':r.source==='dataset_label'?'bg-blue-100 text-blue-700':'bg-slate-100 text-slate-600'}`}>
                        {r.source === 'custom_name' ? 'âœ" Named' : r.source === 'dataset_label' ? 'Dataset' : 'ID only'}
                      </span>
                    </td>
                    <td className="py-2">
                      <button onClick={() => selectForEdit(r)} className="text-xs text-emerald-600 hover:underline">Edit name</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {editPid && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 space-y-3">
            <p className="text-sm font-semibold text-slate-800">Assign name to <code className="bg-white px-2 py-0.5 rounded border text-xs">{editPid}</code></p>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Display name *</label>
                <input value={editName} onChange={e => setEditName(e.target.value)}
                  placeholder="e.g. Whole Milk 1L"
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Category label (optional override)</label>
                <input value={editCat} onChange={e => setEditCat(e.target.value)}
                  placeholder="e.g. Dairy"
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-slate-600 mb-1">Description (optional)</label>
                <input value={editDesc} onChange={e => setEditDesc(e.target.value)}
                  placeholder="Optional product description"
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
              </div>
            </div>
            <div className="flex gap-3 items-center">
              <button onClick={saveName} disabled={nameSaving || !editName.trim()}
                className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50">
                {nameSaving ? 'Saving—¦' : 'Save Name'}
              </button>
              <button onClick={() => { setEditPid(''); setNameSaved('') }}
                className="text-sm text-slate-500 hover:text-slate-700">Cancel</button>
              {nameSaved && <span className="text-xs text-emerald-700 font-medium">{nameSaved}</span>}
            </div>
          </div>
        )}
      </Card>

      <Card title="Dataset import status">
        <Status loading={st.loading} error={st.error}>
          <dl className="grid gap-3 sm:grid-cols-3 text-sm mb-4">
            {[
              ['Dataset products', imp.products_dataset],
              ['User products',    imp.products_user],
              ['Stores',           imp.stores],
              ['Product stats',    imp.product_stats],
              ['Restock summaries',imp.restock_summary],
              ['Pred summaries',   imp.test_pred_summary],
            ].map(([l,v]) => (
              <div key={l}>
                <dt className="text-slate-500 text-xs">{l}</dt>
                <dd className={`font-semibold mt-0.5 ${v>0?'text-emerald-600':'text-amber-600'}`}>{v != null ? num(v) : '—'}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap gap-2 items-center border-t pt-3">
            <button onClick={() => triggerImport(false)} disabled={importing}
              className="flex items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50">
              <Upload size={15} />{importing ? 'Importing—¦' : 'Import (skip if done)'}
            </button>
            <button onClick={() => { if(window.confirm('Re-import all data? This takes 30+ seconds.')) triggerImport(true) }} disabled={importing}
              className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-100 disabled:opacity-50">
              Force re-import
            </button>
            {importResult && (
              <span className="text-xs text-slate-600 ml-2">{JSON.stringify(importResult.stats || importResult)}</span>
            )}
          </div>
        </Status>
      </Card>

      <Card title="Parquet file availability">
        <Status loading={st.loading} error={st.error}>
          <dl className="grid gap-3 sm:grid-cols-2 text-sm">
            {Object.entries(imp.parquet_files || {}).map(([k,v]) => (
              <div key={k} className="flex items-center gap-2">
                {v ? <CheckCircle size={16} className="text-emerald-500" /> : <XCircle size={16} className="text-red-500" />}
                <span>{k}</span>
                <span className={`text-xs ${v?'text-emerald-600':'text-red-600'}`}>{v?'Found':'Not found'}</span>
              </div>
            ))}
          </dl>
        </Status>
      </Card>

      <div className="flex gap-4 flex-wrap">
        <InternalLink to="/model-performance" label="View full model metrics" />
      </div>
    </Page>
  )
}
// ── Predict & Restock ─────────────────────────────────────────────────────────
// The main faculty demo page: select product + store, see ML prediction + restock qty
export function Predict() {
  const { pathname } = useLocation()
  const { data: meta } = useApi('/meta')

  // ── Inputs
  const [productId, setProductId] = useState('')
  const [storeId,   setStoreId]   = useState('')
  const [stock,     setStock]     = useState('')
  const [incoming,  setIncoming]  = useState('0')
  const [leadTime,  setLeadTime]  = useState('7')
  const [safety,    setSafety]    = useState('0')
  const [soHours,   setSoHours]   = useState('0')

  // ── State
  const [features,  setFeatures]  = useState(null)
  const [result,    setResult]    = useState(null)
  const [loading,   setLoading]   = useState(false)
  const [error,     setError]     = useState('')

  // Auto-load features when product changes
  useEffect(() => {
    if (!productId) { setFeatures(null); setResult(null); return }
    fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:8000/api'}/lab/product-features/${productId}`)
      .then(r => r.ok ? r.json() : null)
      .then(d => {
        if (!d) return
        setFeatures(d)
        setStock(String(d.current_stock || 0))
        setSoHours('0')
        setResult(null)
        setError('')
      })
      .catch(() => {})
  }, [productId])

  async function run() {
    if (!productId) { setError('Please select a product.'); return }
    setLoading(true); setError(''); setResult(null)
    const base = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'
    try {
      // Step 1: ML demand estimation
      const estRes = await fetch(`${base}/lab/estimate-demand`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          product_id:    productId,
          stockout_hours: Number(soHours),
          mean_daily_sales: features?.mean_daily_sales || 1,
        }),
      })
      const est = await estRes.json()

      // Step 2: Restock calculation
      const rstRes = await fetch(`${base}/lab/restock-calculator`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          product_id:        productId,
          current_inventory:  Number(stock),
          incoming_inventory: Number(incoming),
          lead_time_days:     Number(leadTime),
          safety_stock:       Number(safety),
          daily_demand:       est?.final_prediction?.demand_pred > 0
                                ? est.final_prediction.demand_pred
                                : 0,
        }),
      })
      const rst = await rstRes.json()

      setResult({ est, rst })
    } catch (e) {
      setError('Request failed — is the backend running?')
    }
    setLoading(false)
  }

  function reset() {
    setProductId(''); setStoreId(''); setStock(''); setIncoming('0')
    setLeadTime('7'); setSafety('0'); setSoHours('0')
    setFeatures(null); setResult(null); setError('')
  }

  const products = (meta?.products || []).filter(p => p.product_id.startsWith('prod_')).slice(0, 200)
  const stores   = (meta?.stores   || []).slice(0, 50)

  const urgencyColor = u => ({
    Critical: 'bg-red-100 text-red-700 border-red-200',
    High:     'bg-orange-100 text-orange-700 border-orange-200',
    Medium:   'bg-amber-100 text-amber-700 border-amber-200',
    Low:      'bg-emerald-100 text-emerald-700 border-emerald-200',
  }[u] || 'bg-slate-100 text-slate-700 border-slate-200')

  return (
    <Page h1="Predict & Restock" sub="Select a product and store — the ML model calculates demand and restock quantity" pathname={pathname}>

      {/* ── Input panel ───────────────────────────────────────────────── */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">

        {/* Product */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1.5 uppercase tracking-wide">
            Product ID *
          </label>
          <select value={productId} onChange={e => setProductId(e.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500">
            <option value="">— select product —</option>
            {products.map(p => (
              <option key={p.product_id} value={p.product_id}>{p.product_id}</option>
            ))}
          </select>
        </div>

        {/* Store */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1.5 uppercase tracking-wide">
            Store ID
          </label>
          <select value={storeId} onChange={e => setStoreId(e.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500">
            <option value="">— select store —</option>
            {stores.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>

        {/* Stockout hours */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1.5 uppercase tracking-wide">
            Stockout hours today (0–24)
          </label>
          <input type="number" min="0" max="24" value={soHours}
            onChange={e => setSoHours(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500" />
        </div>

        {/* Current stock */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1.5 uppercase tracking-wide">
            Current inventory (units)
          </label>
          <input type="number" min="0" value={stock}
            onChange={e => setStock(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
            placeholder="0" />
        </div>

        {/* Incoming */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1.5 uppercase tracking-wide">
            Incoming stock (units)
          </label>
          <input type="number" min="0" value={incoming}
            onChange={e => setIncoming(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500" />
        </div>

        {/* Lead time */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1.5 uppercase tracking-wide">
            Lead time (days)
          </label>
          <input type="number" min="1" value={leadTime}
            onChange={e => setLeadTime(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500" />
        </div>

        {/* Safety stock */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1.5 uppercase tracking-wide">
            Safety stock (units)
          </label>
          <input type="number" min="0" value={safety}
            onChange={e => setSafety(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500" />
        </div>
      </div>

      {/* Product info strip (auto-filled) */}
      {features && (
        <div className="rounded-xl bg-slate-50 border border-slate-200 px-4 py-3 text-xs text-slate-600 flex flex-wrap gap-4">
          <span><b>Avg daily sales:</b> {features.mean_daily_sales?.toFixed(4)} units/store</span>
          <span><b>Stockout rate:</b> {features.stockout_pct?.toFixed(1)}%</span>
          <span><b>Category:</b> {catLabel(features.category_id)}</span>
          <span><b>Dataset product:</b> {features.is_dataset_product ? 'Yes' : 'No'}</span>
        </div>
      )}

      {/* Buttons */}
      <div className="flex gap-3 flex-wrap">
        <button onClick={run} disabled={loading || !productId}
          className="flex items-center gap-2 rounded-lg bg-emerald-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed shadow-sm">
          {loading
            ? <><span className="animate-spin inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full" />Running model…</>
            : '▶  Run Prediction'
          }
        </button>
        <button onClick={reset}
          className="rounded-lg border border-slate-200 px-5 py-2.5 text-sm text-slate-600 hover:bg-slate-50">
          Reset
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* ── Results ───────────────────────────────────────────────────── */}
      {result && (() => {
        const { est, rst } = result
        const pred   = est?.final_prediction?.demand_pred ?? 0
        const pPos   = est?.hurdle_stage1?.p_positive_demand ?? 0
        const cond   = est?.hurdle_stage2?.conditional_demand ?? 0
        const order  = rst?.result?.recommended_order ?? 0
        const urgency = rst?.result?.urgency ?? 'Low'
        const cover  = rst?.result?.days_cover ?? 0
        const steps  = rst?.calculation_steps ?? []
        const isLive = est?.mode === 'live'

        return (
          <div className="space-y-4">
            {/* Model badge */}
            <div className={`flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium border
              ${isLive ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-amber-50 border-amber-200 text-amber-800'}`}>
              <span className={`w-2 h-2 rounded-full ${isLive ? 'bg-emerald-500' : 'bg-amber-500'}`} />
              {isLive ? 'LGB Hurdle model — live prediction' : 'Prediction (model not fully loaded)'}
            </div>

            {/* 4 key result cards */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-200 bg-white p-4 text-center shadow-sm">
                <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">P(demand &gt; 0)</p>
                <p className="text-3xl font-bold text-blue-600">{(pPos * 100).toFixed(1)}%</p>
                <p className="text-xs text-slate-400 mt-1">Stage 1 — Classifier</p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4 text-center shadow-sm">
                <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">Conditional Demand</p>
                <p className="text-3xl font-bold text-violet-600">{cond.toFixed(4)}</p>
                <p className="text-xs text-slate-400 mt-1">Stage 2 — Regressor</p>
              </div>
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-center shadow-sm">
                <p className="text-xs text-emerald-600 uppercase tracking-wide mb-1">Predicted Demand</p>
                <p className="text-3xl font-bold text-emerald-700">{pred.toFixed(4)}</p>
                <p className="text-xs text-emerald-500 mt-1">units / store / day</p>
              </div>
              <div className={`rounded-xl border p-4 text-center shadow-sm ${urgencyColor(urgency)}`}>
                <p className="text-xs uppercase tracking-wide mb-1 font-medium">Restock Order</p>
                <p className="text-3xl font-bold">{order}</p>
                <p className="text-xs mt-1">units · {urgency} urgency</p>
              </div>
            </div>

            {/* Formula */}
            <div className="rounded-xl bg-slate-800 text-slate-100 px-5 py-3 font-mono text-sm">
              <span className="text-slate-400">Hurdle: </span>
              {pPos.toFixed(4)} × {cond.toFixed(4)} = <span className="text-emerald-400 font-bold">{pred.toFixed(4)}</span>
              <span className="text-slate-400 ml-6">Restock: </span>
              max(0, {rst?.inputs?.daily_demand?.toFixed(4) ?? '?'} × {leadTime} + {safety} − {stock} − {incoming}) = <span className="text-orange-400 font-bold">{order}</span>
            </div>

            {/* Step-by-step restock calculation */}
            <div className="grid gap-3 sm:grid-cols-4">
              {steps.map(s => (
                <div key={s.step} className={`rounded-xl border p-4 ${s.step === 4 ? 'border-emerald-300 bg-emerald-50' : 'border-slate-200 bg-white'}`}>
                  <div className="flex items-center gap-2 mb-2">
                    <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-800 text-xs font-bold text-white">{s.step}</span>
                    <span className="text-xs font-semibold text-slate-700">{s.description}</span>
                  </div>
                  <p className="font-mono text-xs text-slate-400">{s.formula}</p>
                  <p className={`text-lg font-bold mt-1 ${s.step === 4 ? 'text-emerald-700' : 'text-slate-900'}`}>{s.result}</p>
                </div>
              ))}
            </div>

            {/* Inventory status */}
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">Inventory Status</p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
                {[
                  ['Current stock',   stock   + ' units'],
                  ['Days of cover',   cover + ' days'],
                  ['Stockout risk',   (rst?.result?.stockout_risk_pct ?? 0) + '%'],
                  ['Demand source',   rst?.inputs?.demand_source ?? '—'],
                ].map(([l, v]) => (
                  <div key={l}>
                    <p className="text-xs text-slate-400">{l}</p>
                    <p className="font-semibold mt-0.5">{v}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )
      })()}

    </Page>
  )
}