import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'

const ChartPlot = lazy(() => import('./ChartPlot.jsx'))

const API_BASE = (() => {
  const env = import.meta.env.VITE_API_URL?.replace(/\/$/, '')
  if (env) return env
  if (import.meta.env.DEV) return ''
  return 'http://127.0.0.1:5000'
})()

function apiUrl(path) {
  const p = path.startsWith('/') ? path : `/${path}`
  return API_BASE ? `${API_BASE}${p}` : p
}

async function fetchJson(url) {
  const parseResponse = async (res) => {
    const text = await res.text()
    const start = text.trimStart()
    if (start.startsWith('<')) {
      const hint =
        API_BASE ||
        (typeof window !== 'undefined'
          ? `${window.location.origin} (Vite → Flask on :5000)`
          : '')
      throw new Error(
        `Server returned HTML (not JSON). Check ${hint || 'API'} — run python app.py in backend/. Request: ${url}`
      )
    }
    let data
    try {
      data = JSON.parse(text)
    } catch {
      throw new Error(`Invalid JSON from ${url}: ${text.slice(0, 100)}…`)
    }
    if (!res.ok) {
      throw new Error(data?.error || data?.message || `HTTP ${res.status}`)
    }
    return data
  }

  const tryFetch = async (u) => {
    const res = await fetch(u)
    return parseResponse(res)
  }

  try {
    return await tryFetch(url)
  } catch (err) {
    const msg = String(err?.message ?? err)
    const networkFail =
      err instanceof TypeError &&
      (msg.includes('fetch') ||
        msg.includes('Failed to fetch') ||
        msg.includes('NetworkError'))
    if (import.meta.env.DEV && url.startsWith('/') && networkFail) {
      const fallback = `http://127.0.0.1:5000${url}`
      try {
        return await tryFetch(fallback)
      } catch {
        throw new Error(
          `Failed to fetch API (${url}). Start Flask: cd backend && python app.py — then open http://127.0.0.1:5000/api/health in this browser.`
        )
      }
    }
    if (networkFail) {
      throw new Error(
        `Failed to fetch API. Start Flask in backend/ (python app.py) and confirm http://127.0.0.1:5000/api/health loads.`
      )
    }
    throw err
  }
}

async function fetchJsonPost(url, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  })
  const text = await res.text()
  let data
  try {
    data = JSON.parse(text)
  } catch {
    throw new Error(text.slice(0, 200))
  }
  if (!res.ok) {
    throw new Error(data?.error || data?.message || `HTTP ${res.status}`)
  }
  return data
}

function qs(filters) {
  const p = new URLSearchParams()
  p.set('city', filters.city)
  p.set('order_type', filters.orderType)
  p.set('weather', filters.weather)
  return p.toString()
}

function patchLayout(layout) {
  if (!layout) return layout
  const tick = { color: '#64748b' }
  return {
    ...layout,
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    font: { ...layout.font, color: '#334155', family: 'system-ui, sans-serif' },
    title: layout.title
      ? {
          ...layout.title,
          font: {
            ...layout.title.font,
            color: '#0f172a',
            size: layout.title.font?.size ?? 14,
          },
        }
      : layout.title,
    xaxis: layout.xaxis
      ? {
          ...layout.xaxis,
          gridcolor: 'rgba(148,163,184,0.35)',
          tickfont: tick,
          title:
            typeof layout.xaxis.title === 'object'
              ? { ...layout.xaxis.title, font: { color: '#475569' } }
              : layout.xaxis.title,
        }
      : layout.xaxis,
    yaxis: layout.yaxis
      ? {
          ...layout.yaxis,
          gridcolor: 'rgba(148,163,184,0.35)',
          tickfont: tick,
          title:
            typeof layout.yaxis.title === 'object'
              ? { ...layout.yaxis.title, font: { color: '#475569' } }
              : layout.yaxis.title,
        }
      : layout.yaxis,
    legend: layout.legend
      ? { ...layout.legend, font: { color: '#334155' } }
      : layout.legend,
  }
}

function Section({ n, title, subtitle, children }) {
  return (
    <section className="mt-14 scroll-mt-6 border-t border-slate-800 pt-10">
      <div className="mb-6">
        <p className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
          Section {n}
        </p>
        <h2 className="mt-1 text-xl font-semibold text-white">{title}</h2>
        {subtitle ? (
          <p className="mt-1 text-sm text-slate-400">{subtitle}</p>
        ) : null}
      </div>
      {children}
    </section>
  )
}

function KpiCard({ label, value, hint, hintGood }) {
  const hintCls =
    hintGood === true
      ? 'text-emerald-600'
      : hintGood === false
        ? 'text-rose-600'
        : 'text-slate-500'
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-semibold tracking-tight text-slate-900">
        {value}
      </p>
      {hint ? <p className={`mt-2 text-sm font-medium ${hintCls}`}>{hint}</p> : null}
    </div>
  )
}

function ChartCard({ figure, tall }) {
  const boxH = tall ? 'h-[380px]' : 'h-[320px]'
  if (!figure || figure.data == null) {
    return (
      <div
        className={`flex items-center justify-center rounded-2xl border border-slate-200 bg-white p-4 shadow-sm ${boxH}`}
      >
        <p className="text-slate-500">Loading chart…</p>
      </div>
    )
  }
  if (!Array.isArray(figure.data) || figure.data.length === 0) {
    const raw = figure.layout?.annotations?.[0]?.text
    const msg =
      typeof raw === 'string' && raw.trim()
        ? raw
        : 'No chart data for this filter.'
    return (
      <div
        className={`flex items-center justify-center rounded-2xl border border-slate-200 bg-white p-4 shadow-sm ${boxH}`}
      >
        <p className="max-w-sm text-center text-sm text-slate-600">{msg}</p>
      </div>
    )
  }
  const layout = patchLayout(figure.layout)
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
      <div className={`plotly-chart-host ${boxH}`}>
        <Suspense
          fallback={
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              Loading chart…
            </div>
          }
        >
          <ChartPlot
            data={figure.data}
            layout={{
              ...layout,
              autosize: true,
              margin: layout.margin ?? { l: 48, r: 24, t: 48, b: 48 },
            }}
            config={{ responsive: true, displayModeBar: false }}
            style={{ width: '100%', height: '100%' }}
            useResizeHandler
          />
        </Suspense>
      </div>
    </div>
  )
}

export default function Dashboard() {
  const [filters, setFilters] = useState({
    city: 'All',
    orderType: 'All',
    weather: 'All',
  })
  const [meta, setMeta] = useState(null)
  const [kpis, setKpis] = useState(null)
  const [charts, setCharts] = useState({})
  const [rankings, setRankings] = useState([])
  const [insights, setInsights] = useState([])
  const [health, setHealth] = useState(null)

  const [predictForm, setPredictForm] = useState({
    prep_time_min: 18,
    distance_km: 5,
    weather_conditions: 'Sunny',
    city_type: 'Metropolitan',
    traffic_density: 'Medium',
    festival: 'No',
    multiple_deliveries: 0,
    vehicle_condition: 1,
    delivery_time_min: '',
  })
  const [predictResult, setPredictResult] = useState(null)
  const [predictLoading, setPredictLoading] = useState(false)

  const [groqOut, setGroqOut] = useState('')
  const [groqExtra, setGroqExtra] = useState('')
  const [groqLoading, setGroqLoading] = useState(false)

  const [recs, setRecs] = useState(null)
  const [recOpen, setRecOpen] = useState(false)
  const [err, setErr] = useState(null)

  const q = useMemo(() => qs(filters), [filters])

  const loadAll = useCallback(async () => {
    setErr(null)
    try {
      const [
        metaRes,
        kpiRes,
        heatRes,
        corrRes,
        distRes,
        restRes,
        effRes,
        hourRes,
        rateRes,
        trafficRes,
        weatherRes,
        delayCatRes,
        sentimentRes,
        rankRes,
        insRes,
        healthRes,
      ] = await Promise.all([
        fetchJson(apiUrl('/api/meta')),
        fetchJson(apiUrl(`/api/kpis?${q}`)),
        fetchJson(apiUrl(`/api/charts/correlation_heatmap?${q}`)),
        fetchJson(apiUrl(`/api/charts/correlation?${q}`)),
        fetchJson(apiUrl(`/api/charts/distance?${q}`)),
        fetchJson(apiUrl(`/api/charts/restaurants?${q}`)),
        fetchJson(apiUrl(`/api/charts/restaurant_efficiency?${q}`)),
        fetchJson(apiUrl(`/api/charts/hour?${q}`)),
        fetchJson(apiUrl(`/api/charts/rating_dist?${q}`)),
        fetchJson(apiUrl(`/api/charts/traffic_impact?${q}`)),
        fetchJson(apiUrl(`/api/charts/weather_impact?${q}`)),
        fetchJson(apiUrl(`/api/charts/delay_categories?${q}`)),
        fetchJson(apiUrl(`/api/charts/sentiment?${q}`)),
        fetchJson(apiUrl(`/api/analytics/restaurant_rankings?${q}`)),
        fetchJson(apiUrl(`/api/insights?${q}`)),
        fetchJson(apiUrl('/api/health')),
      ])
      setMeta(metaRes)
      setKpis(kpiRes)
      setCharts({
        heatmap: heatRes,
        correlation: corrRes,
        distance: distRes,
        restaurants: restRes,
        efficiency: effRes,
        hour: hourRes,
        rating_dist: rateRes,
        traffic: trafficRes,
        weather: weatherRes,
        delay_categories: delayCatRes,
        sentiment: sentimentRes,
      })
      setRankings(rankRes.rankings ?? [])
      setInsights(insRes.insights ?? [])
      setHealth(healthRes)
    } catch (e) {
      setErr(e.message ?? String(e))
    }
  }, [q])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  async function runPredict(e) {
    e.preventDefault()
    setPredictLoading(true)
    setPredictResult(null)
    try {
      const payload = {
        prep_time_min: Number(predictForm.prep_time_min),
        distance_km: Number(predictForm.distance_km),
        weather_conditions: predictForm.weather_conditions,
        city_type: predictForm.city_type,
        traffic_density: predictForm.traffic_density,
        festival: predictForm.festival,
        multiple_deliveries: Number(predictForm.multiple_deliveries),
        vehicle_condition: Number(predictForm.vehicle_condition),
      }
      if (predictForm.delivery_time_min !== '' && predictForm.delivery_time_min != null) {
        payload.delivery_time_min = Number(predictForm.delivery_time_min)
      }
      const out = await fetchJsonPost(apiUrl('/api/ml/predict'), payload)
      setPredictResult(out)
    } catch (er) {
      setPredictResult({ error: er.message ?? String(er) })
    } finally {
      setPredictLoading(false)
    }
  }

  async function runGroq() {
    setGroqLoading(true)
    setGroqOut('')
    try {
      const j = await fetchJsonPost(apiUrl(`/api/insights/groq?${q}`), {
        extra_context: groqExtra,
      })
      setGroqOut(j.text ?? '')
    } catch (er) {
      setGroqOut(er.message ?? String(er))
    } finally {
      setGroqLoading(false)
    }
  }

  async function loadRecommendations() {
    setRecOpen(true)
    setRecs(null)
    try {
      const j = await fetchJson(apiUrl(`/api/ml/recommendations?${q}`))
      setRecs(j.recommendations ?? [])
    } catch {
      setRecs(['Could not load recommendations.'])
    }
  }

  const orderCount = meta?.order_count ?? kpis?.order_count ?? '—'

  const deliveryHint =
    kpis != null
      ? `${kpis.vs_target_delivery_min >= 0 ? '↑' : '↓'} ${Math.abs(kpis.vs_target_delivery_min)} min vs target (35 min)`
      : ''
  const deliveryGood =
    kpis != null ? kpis.vs_target_delivery_min <= 0 : undefined

  const ratingHint =
    kpis != null
      ? `${kpis.pseudo_rating_trend_vs_split <= 0 ? '↓' : '↑'} ${Math.abs(kpis.pseudo_rating_trend_vs_split)} vs split`
      : ''
  const ratingGood =
    kpis != null ? kpis.pseudo_rating_trend_vs_split >= 0 : undefined

  const delayPctHint =
    kpis != null ? `Orders not “On Time” under current filters` : ''

  const satHint =
    kpis != null
      ? `(rating × 20, 0–100 scale)`
      : ''

  const selectCls =
    'rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 shadow-sm focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-100'

  const citiesNoAll = (meta?.cities ?? []).filter((c) => c !== 'All')
  const weatherNoAll = (meta?.weather ?? []).filter((w) => w !== 'All')

  return (
    <div
      className="min-h-screen bg-slate-950 pb-24 text-slate-100"
      style={{
        minHeight: '100vh',
        backgroundColor: '#020617',
        color: '#f8fafc',
      }}
    >
      <div className="mx-auto max-w-7xl px-4 pt-10 sm:px-6 lg:px-8">
        <header className="flex flex-col gap-6 lg:flex-row lg:items-start lg:justify-between">
          <div className="text-balance">
            <h1
              className="text-3xl font-semibold tracking-tight text-white"
              style={{ color: '#ffffff', margin: 0 }}
            >
              Food Delivery Delay &amp; Rating Analysis
            </h1>
            <p className="mt-2 text-slate-400">
              {orderCount} orders · ML bundle{' '}
              {health?.ml_bundle ? (
                <span className="text-emerald-400">ready</span>
              ) : (
                <span className="text-amber-400">missing — POST /api/ml/train_bundle</span>
              )}{' '}
              · Groq{' '}
              {health?.groq_configured ? (
                <span className="text-emerald-400">API key set</span>
              ) : (
                <span className="text-slate-500">set GROQ_API_KEY for AI insights</span>
              )}
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <label className="flex flex-col gap-1 text-xs text-slate-400">
              City type
              <select
                className={selectCls}
                value={filters.city}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, city: e.target.value }))
                }
              >
                {(meta?.cities ?? ['All']).map((c) => (
                  <option key={c} value={c}>
                    {c === 'All' ? 'All areas' : c}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-slate-400">
              Order type
              <select
                className={selectCls}
                value={filters.orderType}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, orderType: e.target.value }))
                }
              >
                {(meta?.order_types ?? ['All']).map((c) => (
                  <option key={c} value={c}>
                    {c === 'All' ? 'All types' : c}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-slate-400">
              Weather
              <select
                className={selectCls}
                value={filters.weather}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, weather: e.target.value }))
                }
              >
                {(meta?.weather ?? ['All']).map((c) => (
                  <option key={c} value={c}>
                    {c === 'All' ? 'All conditions' : c}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </header>

        {err ? (
          <div className="mt-6 rounded-xl border border-rose-800 bg-rose-950/50 px-4 py-3 text-rose-200">
            <strong className="font-semibold">API error:</strong> {err}
          </div>
        ) : null}

        {/* Section 1 — KPI Overview */}
        <Section
          n={1}
          title="KPI overview"
          subtitle="Headline delivery and satisfaction metrics for the filtered slice."
        >
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              label="Average delivery time"
              value={kpis ? `${kpis.avg_delivery_time_min} min` : '—'}
              hint={deliveryHint}
              hintGood={deliveryGood}
            />
            <KpiCard
              label="Average rating"
              value={kpis ? `${kpis.avg_customer_rating} / 5` : '—'}
              hint={ratingHint}
              hintGood={ratingGood}
            />
            <KpiCard
              label="Delay %"
              value={kpis ? `${kpis.delay_pct}%` : '—'}
              hint={delayPctHint}
              hintGood={kpis != null ? kpis.delay_pct <= 40 : undefined}
            />
            <KpiCard
              label="Satisfaction score"
              value={kpis ? `${kpis.satisfaction_score}` : '—'}
              hint={satHint}
              hintGood={kpis != null ? kpis.satisfaction_score >= 50 : undefined}
            />
          </div>
        </Section>

        {/* Section 2 — Delay Analytics */}
        <Section
          n={2}
          title="Delay analytics"
          subtitle="Traffic, weather, categories, and intraday delay patterns."
        >
          <div className="grid gap-6 lg:grid-cols-2">
            <ChartCard figure={charts.traffic} tall />
            <ChartCard figure={charts.weather} tall />
            <ChartCard figure={charts.delay_categories} tall />
            <ChartCard figure={charts.hour} tall />
          </div>
        </Section>

        {/* Section 3 — Customer Satisfaction */}
        <Section
          n={3}
          title="Customer satisfaction"
          subtitle="Correlation heatmap, ratings, distance effect, and satisfaction levels."
        >
          <div className="grid gap-6 lg:grid-cols-2">
            <ChartCard figure={charts.heatmap} tall />
            <ChartCard figure={charts.correlation} tall />
            <ChartCard figure={charts.rating_dist} />
            <ChartCard figure={charts.distance} tall />
            <ChartCard figure={charts.sentiment} />
          </div>
        </Section>

        {/* Section 4 — Restaurant Performance */}
        <Section
          n={4}
          title="Restaurant performance"
          subtitle="Prep delays, efficiency scatter, and composite rankings."
        >
          <div className="grid gap-6 lg:grid-cols-2">
            <ChartCard figure={charts.restaurants} tall />
            <ChartCard figure={charts.efficiency} tall />
          </div>
          <div className="mt-6 overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full text-left text-sm text-slate-700">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Restaurant</th>
                  <th className="px-4 py-3">Orders</th>
                  <th className="px-4 py-3">Avg prep</th>
                  <th className="px-4 py-3">Avg delivery</th>
                  <th className="px-4 py-3">Avg rating</th>
                  <th className="px-4 py-3">Efficiency</th>
                </tr>
              </thead>
              <tbody>
                {rankings.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                      Loading rankings…
                    </td>
                  </tr>
                ) : (
                  rankings.map((r) => (
                    <tr key={r.restaurant_name} className="border-b border-slate-100">
                      <td className="px-4 py-2 font-medium">{r.restaurant_name}</td>
                      <td className="px-4 py-2">{r.orders}</td>
                      <td className="px-4 py-2">{r.avg_prep_min} min</td>
                      <td className="px-4 py-2">{r.avg_delivery_min} min</td>
                      <td className="px-4 py-2">{r.avg_rating}</td>
                      <td className="px-4 py-2">{r.efficiency_score}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Section>

        {/* Section 5 — ML Predictions */}
        <Section
          n={5}
          title="ML predictions"
          subtitle="Real-time estimates: delivery time (XGB), rating (XGB), delay severity (Random Forest)."
        >
          <div className="grid gap-8 lg:grid-cols-2">
            <form
              onSubmit={runPredict}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
            >
              <h3 className="text-lg font-semibold text-slate-900">
                Prediction inputs
              </h3>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  Prep (min)
                  <input
                    type="number"
                    className={selectCls}
                    value={predictForm.prep_time_min}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        prep_time_min: e.target.value,
                      }))
                    }
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  Distance (km)
                  <input
                    type="number"
                    step="0.1"
                    className={selectCls}
                    value={predictForm.distance_km}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        distance_km: e.target.value,
                      }))
                    }
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  Weather
                  <select
                    className={selectCls}
                    value={predictForm.weather_conditions}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        weather_conditions: e.target.value,
                      }))
                    }
                  >
                    {weatherNoAll.map((w) => (
                      <option key={w} value={w}>
                        {w}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  City type
                  <select
                    className={selectCls}
                    value={predictForm.city_type}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        city_type: e.target.value,
                      }))
                    }
                  >
                    {citiesNoAll.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  Traffic
                  <select
                    className={selectCls}
                    value={predictForm.traffic_density}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        traffic_density: e.target.value,
                      }))
                    }
                  >
                    {(meta?.traffic_density ?? []).map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  Festival
                  <select
                    className={selectCls}
                    value={predictForm.festival}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        festival: e.target.value,
                      }))
                    }
                  >
                    {(meta?.festivals ?? ['No', 'Yes']).map((x) => (
                      <option key={x} value={x}>
                        {x}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  Multi-stop count
                  <input
                    type="number"
                    min={0}
                    className={selectCls}
                    value={predictForm.multiple_deliveries}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        multiple_deliveries: e.target.value,
                      }))
                    }
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs text-slate-500">
                  Vehicle condition (0–2)
                  <input
                    type="number"
                    min={0}
                    max={meta?.vehicle_condition_max ?? 2}
                    className={selectCls}
                    value={predictForm.vehicle_condition}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        vehicle_condition: e.target.value,
                      }))
                    }
                  />
                </label>
                <label className="col-span-full flex flex-col gap-1 text-xs text-slate-500">
                  Optional: actual / assumed delivery (min) — overrides rating model only
                  <input
                    type="number"
                    placeholder="Leave empty to use predicted delivery"
                    className={selectCls}
                    value={predictForm.delivery_time_min}
                    onChange={(e) =>
                      setPredictForm((p) => ({
                        ...p,
                        delivery_time_min: e.target.value,
                      }))
                    }
                  />
                </label>
              </div>
              <button
                type="submit"
                disabled={predictLoading}
                className="mt-6 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                {predictLoading ? 'Running models…' : 'Run prediction'}
              </button>
            </form>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold text-slate-900">Outputs</h3>
              {!predictResult ? (
                <p className="mt-4 text-slate-500">
                  Submit the form to see predicted delivery time, rating, and severity.
                </p>
              ) : predictResult.error ? (
                <p className="mt-4 text-rose-600">{predictResult.error}</p>
              ) : (
                <ul className="mt-4 space-y-3 text-slate-700">
                  <li>
                    <strong>Predicted delivery</strong>:{' '}
                    {predictResult.predicted_delivery_time_min} min
                  </li>
                  <li>
                    <strong>Predicted rating</strong>:{' '}
                    {predictResult.predicted_customer_rating} / 5
                  </li>
                  <li>
                    <strong>Severity class</strong>:{' '}
                    {predictResult.predicted_delay_severity}{' '}
                    <span className="text-slate-500">
                      (confidence {predictResult.severity_confidence})
                    </span>
                  </li>
                  {predictResult.used_delivery_override ? (
                    <li className="text-sm text-amber-700">
                      Rating used your optional delivery override.
                    </li>
                  ) : null}
                </ul>
              )}
            </div>
          </div>
        </Section>

        {/* Section 6 — Smart Insights */}
        <Section
          n={6}
          title="Smart insights"
          subtitle="Data-backed bullets plus Groq AI (server-side key). Rule-based ML suggestions in a modal."
        >
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold text-slate-900">
                Dataset insights
              </h3>
              <ul className="mt-4 list-disc space-y-2 pl-5 text-slate-600">
                {insights.length === 0 && !err ? (
                  <li className="text-slate-400">Loading…</li>
                ) : (
                  insights.map((t) => (
                    <li key={t}>{t}</li>
                  ))
                )}
              </ul>
              <button
                type="button"
                onClick={loadRecommendations}
                className="mt-6 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
              >
                ML rule recommendations (XGB importance)
              </button>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold text-slate-900">
                Groq AI recommendations
              </h3>
              <p className="mt-2 text-sm text-slate-500">
                Set <code className="rounded bg-slate-100 px-1">GROQ_API_KEY</code> before{' '}
                <code className="rounded bg-slate-100 px-1">python app.py</code>. Optional
                context below is sent with current KPIs.
              </p>
              <textarea
                className="mt-4 w-full rounded-xl border border-slate-200 p-3 text-sm text-slate-800"
                rows={4}
                placeholder="e.g. Focus on dinner peak 7–9pm; budget for rider incentives…"
                value={groqExtra}
                onChange={(e) => setGroqExtra(e.target.value)}
              />
              <button
                type="button"
                disabled={groqLoading}
                onClick={runGroq}
                className="mt-3 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {groqLoading ? 'Calling Groq…' : 'Generate AI operational plan'}
              </button>
              {groqOut ? (
                <div className="mt-4 whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm text-slate-800">
                  {groqOut}
                </div>
              ) : null}
            </div>
          </div>
        </Section>

        {recOpen ? (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
            <div className="max-h-[80vh] w-full max-w-lg overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
              <div className="flex items-start justify-between gap-4">
                <h3 className="text-lg font-semibold text-slate-900">
                  Rule-based recommendations
                </h3>
                <button
                  type="button"
                  className="text-slate-400 hover:text-slate-700"
                  onClick={() => setRecOpen(false)}
                  aria-label="Close"
                >
                  ✕
                </button>
              </div>
              <ul className="mt-4 list-disc space-y-3 pl-5 text-slate-600">
                {recs == null ? (
                  <li className="text-slate-400">Loading…</li>
                ) : (
                  recs.map((t) => <li key={t}>{t}</li>)
                )}
              </ul>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  )
}
