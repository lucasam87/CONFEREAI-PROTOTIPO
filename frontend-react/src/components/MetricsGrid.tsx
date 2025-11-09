import React from 'react'
import MetricCard from './MetricCard'

export default function MetricsGrid({ latest }: { latest: any }) {
  const metrics = latest?.metrics ?? {}
  const keys = Object.keys(metrics).slice(0, 6)
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
      {keys.map((k) => (
        <MetricCard key={k} name={k} value={Math.round((metrics[k] ?? 0) * 100) / 100} />
      ))}
    </div>
  )
}
