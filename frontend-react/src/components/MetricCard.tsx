import React from 'react'

export default function MetricCard({ name, value }: { name: string; value: any }) {
  return (
    <div className="bg-gray-800 rounded p-4">
      <div className="text-sm text-gray-400">{name}</div>
      <div className="text-2xl font-bold">{value ?? '—'}</div>
    </div>
  )
}
