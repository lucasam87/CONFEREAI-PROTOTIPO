import React, { useEffect, useState } from 'react'
import MetricCard from '../components/MetricCard'
import MetricsGrid from '../components/MetricsGrid'
import ReportCard from '../components/ReportCard'
import LiveMonitorClean from '../components/LiveMonitorClean'
import { fetchLatestMetrics, fetchAggregatedMetrics, fetchLatestReport } from '../utils/api'

export default function Dashboard() {
  const [latest, setLatest] = useState<any>(null)
  const [series, setSeries] = useState<any[]>([])
  const [report, setReport] = useState<any>(null)

  useEffect(() => {
    let mounted = true
    // Poll latest metrics every 1s
    const tick = async () => {
      const l = await fetchLatestMetrics()
      if (mounted) setLatest(l)
    }
    tick()
    const intv = setInterval(tick, 1000)

    // aggregated every 60s
    const loadAgg = async () => {
      const s = await fetchAggregatedMetrics(60)
      if (mounted) setSeries(s)
    }
    loadAgg()
    const aggInt = setInterval(loadAgg, 60000)

    // report once and poll every 60s
    const loadReport = async () => {
      const r = await fetchLatestReport()
      if (mounted) setReport(r)
    }
    loadReport()
    const repInt = setInterval(loadReport, 60000)

    return () => {
      mounted = false
      clearInterval(intv)
      clearInterval(aggInt)
      clearInterval(repInt)
    }
  }, [])

  return (
    <div className="min-h-screen bg-gray-900 text-gray-200 p-6">
      <header className="mb-6">
        <h1 className="text-3xl font-semibold">ConfereAI - Análise Docente</h1>
        <div className="text-sm text-gray-400">Status de captura: {latest ? '🟢 ativo' : '🔴 parado'}</div>
      </header>

      <section className="mb-6">
        <MetricsGrid latest={latest} />
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-gray-800 rounded p-4">
          <h2 className="text-xl font-medium mb-2">Engagement (últimos 60 min)</h2>
          <div style={{ height: 320 }}>
            <ul>
              {series.slice(-10).map((s, i) => (
                <li key={i} className="text-sm">{s.timestamp} — {s.engagement_score ?? s.attention_score ?? '—'}</li>
              ))}
            </ul>
          </div>
        </div>

        <div className="bg-gray-800 rounded p-4">
          <ReportCard report={report} />
        </div>
      </section>

      <section className="mt-6">
        <div className="bg-gray-800 rounded p-4">
          <h2 className="text-xl font-medium mb-2">Live Monitor</h2>
          <LiveMonitorClean />
        </div>
      </section>
    </div>
  )
}

