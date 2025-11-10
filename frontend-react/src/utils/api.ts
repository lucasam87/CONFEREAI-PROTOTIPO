const API_URL = (import.meta as any).env.VITE_API_URL || 'http://localhost:8000'
const DEFAULT_TEACHER = (import.meta as any).env.VITE_TEACHER_ID || 'TCH001'

export async function fetchLatestMetrics() {
  try {
    const res = await fetch(`${API_URL}/metrics/latest`)
    if (!res.ok) return null
    return await res.json()
  } catch (e) {
    return null
  }
}

export async function fetchAggregatedMetrics(minutes = 120) {
  try {
    const res = await fetch(`${API_URL}/metrics/aggregated?minutes=${minutes}`)
    if (!res.ok) return []
    const j = await res.json()
    return j.series || []
  } catch (e) {
    return []
  }
}

export async function fetchLatestReport() {
  try {
    const teacher = DEFAULT_TEACHER
    const res = await fetch(`${API_URL}/reports/latest?teacher_id=${encodeURIComponent(teacher)}`)
    if (!res.ok) return null
    return await res.json()
  } catch (e) {
    return null
  }
}
