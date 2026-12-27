/**
 * LiveLab.jsx — SmartStock Interactive Live Lab
 *
 * A demonstration-ready page where faculty can:
 * 1. Select a real product and explore its features
 * 2. Run the LGB Hurdle model for demand estimation
 * 3. Simulate stockout scenarios
 * 4. Run the restocking calculator with step-by-step output
 *
 * Every result comes from actual backend API calls — no React-side calculations.
 */
import { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip,
  CartesianGrid, Cell, RadialBarChart, RadialBar, Legend,
} from 'recharts'
import {
  Cpu, Play, RefreshCw, Package, TrendingUp, AlertTriangle,
  CheckCircle, XCircle, Info, ChevronRight, Boxes, Truck,
  Zap, FlaskConical, ArrowRight, Snowflake,
} from 'lucide-react'
import { labApi, namesApi } from './api'
import { useApi, Card, Kpi, Page, Status, Select, Pill } from './ui'
import Breadcrumb from './components/Breadcrumb'

// ── Helpers ───────────────────────────────────────────────────────────────────
const flt = (v, d = 4) => v == null ? '—' : Number(v).toFixed(d)
const pct  = v => v == null ? '—' : `${Number(v).toFixed(1)}%`
const num  = n => n == null ? '—' : Math.round(n).toLocaleString()

const TEAL   = '#0d9488'
const VIOLET = '#8b5cf6'
const RED    = '#ef4444'
const AMBER  = '#f59e0b'
const BLUE   = '#3b82f6'

const StatusChip = ({ ok, label }) => (
  <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold
    ${ok ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'}`}>
    {ok ? <CheckCircle size={11} /> : <XCircle size={11} />}{label}
  </span>
)

const StepCard = ({ step, title, formula, result, highlight }) => (
  <div className={`rounded-xl border p-4 ${highlight ? 'border-emerald-300 bg-emerald-50' : 'border-slate-200 bg-white'}`}>
    <div className="flex items-center gap-2 mb-2">
      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-slate-800 text-xs font-bold text-white">{step}</span>
      <span className="text-sm font-semibold text-slate-800">{title}</span>
    </div>
    <p className="font-mono text-xs text-slate-500 mb-1">{formula}</p>
    <p className={`text-lg font-bold ${highlight ? 'text-emerald-700' : 'text-slate-900'}`}>{result}</p>
  </div>
)

const InfoBox = ({ children, variant = 'info' }) => {
  const cls = {
    info:    'border-blue-200 bg-blue-50 text-blue-800',
    warning: 'border-amber-200 bg-amber-50 text-amber-800',
    success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    error:   'border-red-200 bg-red-50 text-red-700',
  }[variant]
  return (
    <div className={`rounded-xl border p-3 text-xs ${cls}`}>{children}</div>
  )
}

// ── Main Component ────────────────────────────────────────────────────────────
export function LiveLab() {
  const { data: health } = useApi('/health')
  const { data: meta }   = useApi('/meta')
  const modelLive = health?.model_connected === true

  // ── Selected product ──────────────────────────────────────────────────────
  const [pid, setPid]       = useState('prod_38')
  const [features, setFeatures] = useState(null)
  const [loadingFeatures, setLoadingFeatures] = useState(false)

  // ── Panel state ───────────────────────────────────────────────────────────
  const [activePanel, setActivePanel] = useState('demand')   // demand|scenario|restock

  // ── Demand estimation ─────────────────────────────────────────────────────
  const [so_hours, setSoHours]           = useState(0)
  const [discount, setDiscount]          = useState(0)
  const [holiday, setHoliday]            = useState(0)
  const [activity, setActivity]          = useState(0)
  const [temperature, setTemperature]    = useState(20)
  const [demandResult, setDemandResult]  = useState(null)
  const [demandLoading, setDemandLoading] = useState(false)
  const [demandError, setDemandError]    = useState('')

  // ── Scenario ──────────────────────────────────────────────────────────────
  const [scenario, setScenario]          = useState('normal')
  const [scenarioResult, setScenarioResult] = useState(null)
  const [scenarioLoading, setScenarioLoading] = useState(false)

  // ── Restock calculator ────────────────────────────────────────────────────
  const [currInv, setCurrInv]       = useState(50)
  const [incomingInv, setIncomingInv] = useState(0)
  const [leadTime, setLeadTime]     = useState(7)
  const [safetySk, setSafetySk]     = useState(5)
  const [manualDemand, setManualDemand] = useState('')
  const [restockResult, setRestockResult] = useState(null)
  const [restockLoading, setRestockLoading] = useState(false)

  // ── Load product features when pid changes ────────────────────────────────
  const loadFeatures = useCallback(async () => {
    if (!pid) return
    setLoadingFeatures(true)
    try {
      const res = await labApi.features(pid)
      setFeatures(res.data)
      setTemperature(Math.round(res.data.mean_temperature || 20))
      setSoHours(0)
      setDemandResult(null)
      setScenarioResult(null)
      setRestockResult(null)
      setCurrInv(res.data.current_stock || 50)
    } catch (e) {
      setFeatures(null)
    } finally {
      setLoadingFeatures(false)
    }
  }, [pid])

  useEffect(() => { loadFeatures() }, [loadFeatures])

  // ── Run demand estimation ─────────────────────────────────────────────────
  async function runDemandEstimation() {
    if (!modelLive) { setDemandError('LGB Hurdle model not loaded.'); return }
    setDemandLoading(true); setDemandError(''); setDemandResult(null)
    try {
      const payload = {
        product_id:    pid,
        stockout_hours: Number(so_hours),
        discount:       Number(discount),
        holiday_flag:   Number(holiday),
        activity_flag:  Number(activity),
        avg_temperature: Number(temperature),
        mean_daily_sales: features?.mean_daily_sales || 1,
      }
      const res = await labApi.estimate(payload)
      setDemandResult(res.data)
    } catch (e) {
      setDemandError(e?.response?.data?.detail || e.message || 'Estimation failed')
    } finally {
      setDemandLoading(false)
    }
  }

  // ── Run scenario ──────────────────────────────────────────────────────────
  async function runScenario() {
    setScenarioLoading(true); setScenarioResult(null)
    try {
      const res = await labApi.scenario({ product_id: pid, scenario })
      setScenarioResult(res.data)
    } catch (e) {
      setScenarioResult({ error: e?.response?.data?.detail || e.message })
    } finally {
      setScenarioLoading(false)
    }
  }

  // ── Run restock calculator ────────────────────────────────────────────────
  async function runRestock() {
    setRestockLoading(true); setRestockResult(null)
    try {
      const payload = {
        product_id:        pid,
        current_inventory:  Number(currInv),
        incoming_inventory: Number(incomingInv),
        lead_time_days:     Number(leadTime),
        safety_stock:       Number(safetySk),
        daily_demand:       manualDemand ? Number(manualDemand) : 0,
        is_whatif:          !!manualDemand,
      }
      const res = await labApi.restock(payload)
      setRestockResult(res.data)
    } catch (e) {
      setRestockResult({ error: e?.response?.data?.detail || e.message })
    } finally {
      setRestockLoading(false)
    }
  }

  function resetAll() {
    setSoHours(0); setDiscount(0); setHoliday(0); setActivity(0)
    setDemandResult(null); setScenarioResult(null); setRestockResult(null)
    setScenario('normal'); setManualDemand('')
    if (features) {
      setTemperature(Math.round(features.mean_temperature || 20))
      setCurrInv(features.current_stock || 50)
    }
  }

  const products = meta?.products?.filter(p => p.product_id.startsWith('prod_')) || []

  const panelBtns = [
    { id: 'demand',   label: 'Demand Estimation',    Icon: Cpu },
    { id: 'scenario', label: 'Stockout Scenarios',   Icon: FlaskConical },
    { id: 'restock',  label: 'Restock Calculator',   Icon: Truck },
  ]

  return (
    <Page h1="SmartStock Live Lab" sub="Interactive ML demonstration — real model, real data, real predictions" pathname="/live-lab">
      <Breadcrumb items={[{ label: 'Home', href: '/' }, { label: 'Live Lab' }]} />

      {/* Status bar */}
      <div className="flex flex-wrap gap-3 items-center rounded-xl border border-slate-200 bg-slate-50 px-4 py-3">
        <StatusChip ok={modelLive} label={modelLive ? 'LGB Hurdle — Live' : 'Model not loaded'} />
        <StatusChip ok={!!health?.dataset_imported} label={`${health?.products_dataset ?? 0} dataset products`} />
        <StatusChip ok={health?.db_mode === 'mongodb' || !!health?.db_mode} label={health?.db_mode === 'mongodb' ? 'MongoDB' : 'Local store'} />
        {!modelLive && (
          <span className="text-xs text-amber-700">⚠ Model not loaded — demand estimation unavailable. Other features still work.</span>
        )}
      </div>

      {/* Product selector */}
      <Card title="Step 1 — Select a product">
        <div className="flex flex-wrap gap-4 items-end">
          <div className="flex-1 min-w-[200px]">
            <label className="block text-xs font-medium text-slate-600 mb-1">Dataset product (prod_N)</label>
            <select value={pid} onChange={e => setPid(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500">
              {products.slice(0, 100).map(p => (
                <option key={p.product_id} value={p.product_id}>{p.product_id}</option>
              ))}
            </select>
          </div>
          <button onClick={loadFeatures} disabled={loadingFeatures}
            className="flex items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm hover:bg-slate-50 disabled:opacity-50">
            <RefreshCw size={14} className={loadingFeatures ? 'animate-spin' : ''} />Load
          </button>
          <button onClick={resetAll}
            className="flex items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm hover:bg-slate-50 text-slate-600">
            Reset All
          </button>
        </div>

        {features && (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ['Product ID',       features.product_id],
              ['Dataset int ID',   features.product_id_int],
              ['Category',         `Cat ${features.category_id}`],
              ['Mean daily sales', flt(features.mean_daily_sales, 4)],
              ['Current stock',    features.current_stock],
              ['Stockout rate',    pct(features.stockout_pct)],
              ['Avg temperature',  `${flt(features.mean_temperature, 1)}°C`],
              ['Avg humidity',     `${flt(features.mean_humidity, 1)}%`],
            ].map(([l,v]) => (
              <div key={l} className="rounded-lg bg-slate-50 px-3 py-2">
                <p className="text-xs text-slate-500">{l}</p>
                <p className="font-semibold text-sm mt-0.5">{v}</p>
              </div>
            ))}
          </div>
        )}
        {features && (
          <div className="mt-3">
            <InfoBox>
              <strong>Dataset product:</strong> {features.display_name} · 
              Internal integer ID used by ML model: <code className="bg-blue-100 px-1 rounded">{features.product_id_int}</code>.
              The model was trained on these numeric IDs — the display name does not affect predictions.
            </InfoBox>
          </div>
        )}
      </Card>

      {/* Panel selector */}
      <div className="flex gap-2 flex-wrap">
        {panelBtns.map(({ id, label, Icon }) => (
          <button key={id} onClick={() => setActivePanel(id)}
            className={`flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition
              ${activePanel === id
                ? 'bg-slate-900 text-white shadow-sm'
                : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'}`}>
            <Icon size={16} />{label}
          </button>
        ))}
      </div>

      {/* ── PANEL: Demand Estimation ─────────────────────────────────────── */}
      {activePanel === 'demand' && (
        <Card title="Step 2 — LGB Hurdle Demand Estimation">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 mb-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Stockout hours (0–24)</label>
              <input type="range" min="0" max="24" step="1" value={so_hours}
                onChange={e => setSoHours(Number(e.target.value))}
                className="w-full accent-emerald-500" />
              <div className="flex justify-between text-xs text-slate-400 mt-1">
                <span>0h (fully stocked)</span>
                <span className="font-semibold text-slate-700">{so_hours}h</span>
                <span>24h (full stockout)</span>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Discount (0–1)</label>
              <input type="number" min="0" max="1" step="0.1" value={discount}
                onChange={e => setDiscount(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Temperature (°C)</label>
              <input type="number" value={temperature} onChange={e => setTemperature(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div className="flex items-center gap-4">
              <label className="flex items-center gap-2 text-sm cursor-pointer">
                <input type="checkbox" checked={holiday === 1} onChange={e => setHoliday(e.target.checked ? 1 : 0)}
                  className="accent-emerald-500" />
                Holiday flag
              </label>
              <label className="flex items-center gap-2 text-sm cursor-pointer">
                <input type="checkbox" checked={activity === 1} onChange={e => setActivity(e.target.checked ? 1 : 0)}
                  className="accent-emerald-500" />
                Promotion / activity
              </label>
            </div>
          </div>

          <div className="flex gap-3">
            <button onClick={runDemandEstimation} disabled={demandLoading || !modelLive || !features}
              className="flex items-center gap-2 rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed">
              <Play size={16} className={demandLoading ? 'animate-pulse' : ''} />
              {demandLoading ? 'Running model…' : 'Run Demand Estimation'}
            </button>
            {!modelLive && <span className="text-xs text-amber-600 self-center">Model not loaded — start the backend with model files present</span>}
          </div>

          {demandError && <InfoBox variant="error" >{demandError}</InfoBox>}

          {demandResult && demandResult.mode === 'live' && (
            <div className="mt-4 space-y-4">
              <InfoBox variant="success">
                <strong>Prediction complete</strong> — LGB Hurdle model ran successfully.
                All values below are from the actual trained model, not simulated.
              </InfoBox>

              {/* Hurdle explanation */}
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-center">
                  <p className="text-xs text-blue-600 font-medium">Stage 1 — Classifier</p>
                  <p className="text-2xl font-bold text-blue-800 mt-1">{pct(demandResult.hurdle_stage1?.p_positive_demand * 100)}</p>
                  <p className="text-xs text-blue-600 mt-1">P(demand &gt; 0)</p>
                </div>
                <div className="rounded-xl border border-violet-200 bg-violet-50 p-4 text-center">
                  <p className="text-xs text-violet-600 font-medium">Stage 2 — Regressor</p>
                  <p className="text-2xl font-bold text-violet-800 mt-1">{flt(demandResult.hurdle_stage2?.conditional_demand, 4)}</p>
                  <p className="text-xs text-violet-600 mt-1">E[demand | demand &gt; 0]</p>
                </div>
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-center">
                  <p className="text-xs text-emerald-600 font-medium">Final Prediction</p>
                  <p className="text-3xl font-bold text-emerald-800 mt-1">{flt(demandResult.final_prediction?.demand_pred, 4)}</p>
                  <p className="text-xs text-emerald-600 mt-1">units (daily demand)</p>
                </div>
              </div>

              <Card title="">
                <p className="font-mono text-sm text-center text-slate-700 py-2">
                  {demandResult.final_prediction?.formula}
                </p>
              </Card>

              <p className="text-sm text-slate-600 bg-slate-50 rounded-xl p-3">
                {demandResult.final_prediction?.explanation}
              </p>

              {/* Feature importance */}
              {demandResult.feature_importance_top10?.length > 0 && (
                <Card title="Top 10 feature importance (gain %) for this prediction">
                  <div style={{height:220}}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={demandResult.feature_importance_top10} layout="vertical" margin={{left:140,right:20}}>
                        <XAxis type="number" unit="%" fontSize={11} />
                        <YAxis type="category" dataKey="feature" width={135} fontSize={11} />
                        <Tooltip formatter={v => [`${v}%`, 'Importance']} />
                        <Bar dataKey="importance_pct" radius={[0,4,4,0]}>
                          {demandResult.feature_importance_top10.map((f, i) => (
                            <Cell key={i} fill={i === 0 ? '#10b981' : i < 3 ? '#34d399' : '#6ee7b7'} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">
                    Current value of top feature ({demandResult.feature_importance_top10[0]?.feature}):
                    {' '}<strong>{demandResult.feature_importance_top10[0]?.current_value}</strong>
                  </p>
                </Card>
              )}

              {/* Features used */}
              <details className="rounded-xl border border-slate-200">
                <summary className="px-4 py-3 text-sm font-medium cursor-pointer hover:bg-slate-50">
                  View all 32 feature values used in this prediction
                </summary>
                <div className="p-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
                  {Object.entries(demandResult.features_used || {}).map(([k, v]) => (
                    <div key={k} className="rounded-lg bg-slate-50 px-3 py-2">
                      <p className="text-xs text-slate-400 font-mono">{k}</p>
                      <p className="text-sm font-semibold">{v}</p>
                    </div>
                  ))}
                </div>
              </details>
            </div>
          )}
        </Card>
      )}

      {/* ── PANEL: Stockout Scenarios ─────────────────────────────────────── */}
      {activePanel === 'scenario' && (
        <Card title="Step 2 — Stockout Scenario Comparison">
          <InfoBox variant="warning">
            <strong>Simulation mode:</strong> These scenarios use synthetic stockout inputs fed to the actual LGB Hurdle model.
            Results show how different stockout levels affect demand estimation — not historical records.
          </InfoBox>

          <div className="mt-4 grid gap-3 sm:grid-cols-4">
            {[
              { key: 'normal',  label: 'Normal',         hours: '0h',  color: 'border-emerald-300 bg-emerald-50',  desc: 'Fully stocked' },
              { key: 'partial', label: 'Partial',        hours: '4h',  color: 'border-amber-300 bg-amber-50',      desc: '4 hours out' },
              { key: 'severe',  label: 'Severe',         hours: '12h', color: 'border-orange-300 bg-orange-50',    desc: '12 hours out' },
              { key: 'full',    label: 'Full stockout',  hours: '24h', color: 'border-red-300 bg-red-50',          desc: 'All day out' },
            ].map(s => (
              <button key={s.key} onClick={() => setScenario(s.key)}
                className={`rounded-xl border-2 p-4 text-left transition
                  ${scenario === s.key ? s.color + ' shadow-sm' : 'border-slate-200 bg-white hover:bg-slate-50'}`}>
                <p className="font-semibold text-sm">{s.label}</p>
                <p className="text-xl font-bold mt-1">{s.hours}</p>
                <p className="text-xs text-slate-500 mt-0.5">{s.desc}</p>
              </button>
            ))}
          </div>

          <div className="mt-4 flex gap-3">
            <button onClick={runScenario} disabled={scenarioLoading || !features}
              className="flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50">
              <FlaskConical size={16} className={scenarioLoading ? 'animate-pulse' : ''} />
              {scenarioLoading ? 'Running…' : 'Run Scenario'}
            </button>
          </div>

          {scenarioResult && !scenarioResult.error && (
            <div className="mt-4 space-y-4">
              <InfoBox variant="warning">{scenarioResult.simulation_note}</InfoBox>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  ['Stockout hours',    scenarioResult.inputs?.stockout_hours + 'h', AMBER],
                  ['Recorded sales est.', flt(scenarioResult.results?.recorded_sales_estimate, 4), TEAL],
                  ['Total demand est.', flt(scenarioResult.results?.total_demand_estimate, 4), BLUE],
                  ['Hidden demand est.', flt(scenarioResult.results?.hidden_demand_estimate, 4), VIOLET],
                ].map(([l, v, c]) => (
                  <div key={l} className="rounded-xl border border-slate-200 p-4 text-center">
                    <p className="text-xs text-slate-500">{l}</p>
                    <p className="text-2xl font-bold mt-1" style={{color:c}}>{v}</p>
                  </div>
                ))}
              </div>

              <Card title="">
                <div className="flex items-center justify-center gap-2 py-3">
                  <div className="text-center">
                    <p className="text-xs text-slate-500">Demand lost to stockout</p>
                    <p className="text-3xl font-bold text-red-600">{pct(scenarioResult.results?.demand_loss_pct)}</p>
                  </div>
                  <div className="text-center ml-6">
                    <p className="text-xs text-slate-500">Estimation mode</p>
                    <p className="font-semibold">{scenarioResult.results?.ml_mode}</p>
                  </div>
                </div>
              </Card>

              {/* Comparison bar chart */}
              {scenarioResult.hurdle_detail && (
                <Card title="Hurdle model breakdown for this scenario">
                  <div style={{height:140}}>
                    <ResponsiveContainer>
                      <BarChart data={[
                        {name:'P(demand>0)', value: scenarioResult.hurdle_detail.hurdle_stage1?.p_positive_demand},
                        {name:'Conditional demand', value: scenarioResult.hurdle_detail.hurdle_stage2?.conditional_demand},
                        {name:'Final prediction', value: scenarioResult.hurdle_detail.final_prediction?.demand_pred},
                      ]}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="name" fontSize={11} />
                        <YAxis fontSize={11} />
                        <Tooltip />
                        <Bar dataKey="value" radius={[4,4,0,0]}>
                          <Cell fill={BLUE} />
                          <Cell fill={VIOLET} />
                          <Cell fill={TEAL} />
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="text-xs text-slate-400 mt-2">
                    Formula: {scenarioResult.hurdle_detail.final_prediction?.formula}
                  </p>
                </Card>
              )}
            </div>
          )}

          {scenarioResult?.error && <InfoBox variant="error">{scenarioResult.error}</InfoBox>}
        </Card>
      )}

      {/* ── PANEL: Restock Calculator ─────────────────────────────────────── */}
      {activePanel === 'restock' && (
        <Card title="Step 2 — Restocking Calculator">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 mb-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Current inventory</label>
              <input type="number" min="0" value={currInv} onChange={e => setCurrInv(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Incoming stock</label>
              <input type="number" min="0" value={incomingInv} onChange={e => setIncomingInv(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Lead time (days)</label>
              <input type="number" min="1" value={leadTime} onChange={e => setLeadTime(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Safety stock</label>
              <input type="number" min="0" value={safetySk} onChange={e => setSafetySk(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Daily demand override <span className="text-slate-400">(optional — uses ML if blank)</span>
              </label>
              <input type="number" min="0" step="0.01" value={manualDemand}
                onChange={e => setManualDemand(e.target.value)}
                placeholder="Leave blank to use ML prediction"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm" />
            </div>
          </div>

          <div className="text-sm text-slate-600 bg-slate-50 rounded-xl p-3 mb-4 font-mono">
            Order = max(0, Daily_demand × Lead_time + Safety_stock − Current_inventory − Incoming_inventory)
          </div>

          <button onClick={runRestock} disabled={restockLoading || !features}
            className="flex items-center gap-2 rounded-lg bg-orange-500 px-5 py-2.5 text-sm font-medium text-white hover:bg-orange-600 disabled:opacity-50">
            <Truck size={16} className={restockLoading ? 'animate-pulse' : ''} />
            {restockLoading ? 'Calculating…' : 'Calculate Restocking Quantity'}
          </button>

          {restockResult && !restockResult.error && (
            <div className="mt-4 space-y-4">
              {restockResult.is_whatif && (
                <InfoBox variant="warning">
                  {restockResult.whatif_note}
                </InfoBox>
              )}
              {!restockResult.is_whatif && (
                <InfoBox variant="info">
                  Daily demand sourced from: <strong>{restockResult.inputs?.demand_source}</strong>
                  {restockResult.inputs?.demand_source === 'ml_prediction' && ' (LGB Hurdle restock prediction from eval set)'}
                  {restockResult.inputs?.demand_source === 'historical_average' && ' (mean of historical daily sales)'}
                </InfoBox>
              )}

              {/* Step-by-step */}
              <div className="grid gap-3 sm:grid-cols-2">
                {restockResult.calculation_steps?.map(s => (
                  <StepCard key={s.step}
                    step={s.step}
                    title={s.description}
                    formula={s.formula}
                    result={s.result}
                    highlight={s.step === 4}
                  />
                ))}
              </div>

              {/* Result */}
              <div className={`rounded-2xl border-2 p-5 text-center
                ${restockResult.result?.urgency === 'Critical' ? 'border-red-300 bg-red-50'
                : restockResult.result?.urgency === 'High'     ? 'border-orange-300 bg-orange-50'
                : restockResult.result?.urgency === 'Medium'   ? 'border-amber-300 bg-amber-50'
                :                                                 'border-emerald-300 bg-emerald-50'}`}>
                <p className="text-sm font-medium text-slate-600 mb-1">Recommended order quantity</p>
                <p className="text-5xl font-bold text-slate-900">{restockResult.result?.recommended_order}</p>
                <p className="text-sm text-slate-500 mt-1">units</p>
                <div className="flex justify-center gap-4 mt-3">
                  <Pill level={restockResult.result?.urgency} />
                  <span className="text-sm text-slate-600">{restockResult.result?.days_cover} days cover</span>
                  <span className="text-sm text-slate-600">Risk: {restockResult.result?.stockout_risk_pct}%</span>
                </div>
              </div>
            </div>
          )}

          {restockResult?.error && <InfoBox variant="error">{restockResult.error}</InfoBox>}
        </Card>
      )}

      {/* Workflow overview */}
      <Card title="Complete SmartStock workflow">
        <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
          {[
            { label: 'Product selection', icon: Boxes },
            { label: 'Historical data', icon: TrendingUp },
            { label: 'Hidden demand (LGB Hurdle)', icon: Cpu },
            { label: 'Demand forecast', icon: TrendingUp },
            { label: 'Restock recommendation', icon: Truck },
          ].map(({ label, icon: Icon }, i, arr) => (
            <span key={label} className="flex items-center gap-1">
              <span className="flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1">
                <Icon size={13} className="text-emerald-600" />{label}
              </span>
              {i < arr.length - 1 && <ArrowRight size={14} className="text-slate-400 mx-1" />}
            </span>
          ))}
        </div>
        <p className="mt-3 text-xs text-slate-400">
          All predictions use the LGB Hurdle model (Val R²=0.9962, Test R²=0.9980, trained on 4.5M rows).
          Product IDs are anonymous integers from the FreshRetailNet-50K dataset.
        </p>
      </Card>
    </Page>
  )
}
