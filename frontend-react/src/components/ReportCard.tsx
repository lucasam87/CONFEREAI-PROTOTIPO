import React from 'react'

export default function ReportCard({ report }: { report: any }) {
  if (!report) return <div>Carregando relatório...</div>
  return (
    <div>
      <h3 className="text-lg font-semibold mb-2">Resumo de Interpretação da IA</h3>
      <div className="text-sm text-gray-300 mb-2">{report.timestamp} — <strong>{report.teacher_id}</strong></div>
      <div className="bg-gray-900 border border-gray-700 rounded p-3 text-gray-200">{report.summary_text}</div>
    </div>
  )
}
