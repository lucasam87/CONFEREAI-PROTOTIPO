import React, { useEffect, useRef, useState } from 'react'

const API_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

export default function LiveMonitor() {
  const [mode, setMode] = useState<'server' | 'local'>('server')
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)

  useEffect(() => {
    if (mode === 'local') {
      // start local webcam
      (async () => {
        try {
          const s = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false })
          streamRef.current = s
          if (videoRef.current) {
            videoRef.current.srcObject = s
            videoRef.current.play().catch(() => {})
            const overlayRef = useRef<HTMLCanvasElement | null>(null)
            const streamRef = useRef<MediaStream | null>(null)
            const metricsRef = useRef<any>(null)
          // draw loop
          import React, { useEffect, useRef, useState } from 'react'

          const API_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

          export default function LiveMonitor() {
            const [mode, setMode] = useState<'server' | 'local'>('server')
            const videoRef = useRef<HTMLVideoElement | null>(null)
            const canvasRef = useRef<HTMLCanvasElement | null>(null) // used for drawing frames + overlay
            const overlayRef = useRef<HTMLCanvasElement | null>(null) // overlay for server image
            const streamRef = useRef<MediaStream | null>(null)
            const metricsRef = useRef<any>(null)

            // Poll /metrics/latest every 1s and store latest metrics
            useEffect(() => {
              const tick = async () => {
                try {
                  const res = await fetch(`${API_URL}/metrics/latest`)
                  if (!res.ok) return
                  const j = await res.json()
                  metricsRef.current = j.metrics ?? j
                } catch (e) {
                  // ignore
                }
              }
              tick()
              const iv = setInterval(tick, 1000)
              return () => clearInterval(iv)
            }, [])

            // Local webcam handling and draw loop
            useEffect(() => {
              let raf = 0
              if (mode === 'local') {
                ;(async () => {
                  try {
                    const s = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false })
                    streamRef.current = s
                    if (videoRef.current) {
                      videoRef.current.srcObject = s
                      await videoRef.current.play().catch(() => {})
                    }

                    const draw = () => {
                      const v = videoRef.current
                      const c = canvasRef.current
                      if (v && c) {
                        const ctx = c.getContext('2d')
                        if (ctx) {
                          ctx.drawImage(v, 0, 0, c.width, c.height)
                          // overlay: timestamp + latest metrics
                          ctx.fillStyle = 'rgba(0,0,0,0.45)'
                          ctx.fillRect(8, 8, 260, 28)
                          ctx.fillStyle = '#fff'
                          ctx.font = '14px sans-serif'
                          ctx.fillText(new Date().toLocaleTimeString(), 14, 28)

                          const m = metricsRef.current
                          if (m) {
                            ctx.fillStyle = 'rgba(0,0,0,0.35)'
                            ctx.fillRect(8, 42, 260, 120)
                            ctx.fillStyle = '#bcd'
                            ctx.font = '13px monospace'
                            let y = 60
                            for (const k of Object.keys(m).slice(0, 6)) {
                              const v = m[k]
                              ctx.fillText(`${k}: ${typeof v === 'number' ? Number(v).toFixed(3) : String(v)}`, 14, y)
                              y += 18
                            }
                          }
                        }
                      }
                      raf = requestAnimationFrame(draw)
                    }
                    raf = requestAnimationFrame(draw)
                  } catch (e) {
                    console.error('getUserMedia failed', e)
                  }
                })()
              } else {
                // stop local webcam
                if (streamRef.current) {
                  streamRef.current.getTracks().forEach((t) => t.stop())
                  streamRef.current = null
                }
                if (videoRef.current) {
                  videoRef.current.srcObject = null
                }
              }

              return () => {
                if (raf) cancelAnimationFrame(raf)
                if (streamRef.current) {
                  streamRef.current.getTracks().forEach((t) => t.stop())
                  streamRef.current = null
                }
              }
            }, [mode])

            // Server overlay draw loop (draw metrics on top of MJPEG image)
            useEffect(() => {
              let iv: number | undefined
              if (mode === 'server') {
                const drawOverlay = () => {
                  const c = overlayRef.current
                  if (!c) return
                  const ctx = c.getContext('2d')
                  if (!ctx) return
                  // clear
                  ctx.clearRect(0, 0, c.width, c.height)
                  // draw box + metrics
                  const m = metricsRef.current
                  if (m) {
                    ctx.fillStyle = 'rgba(0,0,0,0.45)'
                    ctx.fillRect(8, 8, 260, 28 + Math.min(6, Object.keys(m).length) * 18)
                    ctx.fillStyle = '#fff'
                    ctx.font = '14px sans-serif'
                    ctx.fillText(new Date().toLocaleTimeString(), 14, 26)
                    ctx.font = '13px monospace'
                    let y = 46
                    for (const k of Object.keys(m).slice(0, 6)) {
                      const v = m[k]
                      ctx.fillText(`${k}: ${typeof v === 'number' ? Number(v).toFixed(3) : String(v)}`, 14, y)
                      y += 18
                    }
                  }
                }
                // update overlay every 800ms
                iv = window.setInterval(drawOverlay, 800)
                // initial draw
                drawOverlay()
              }
              return () => {
                if (iv) clearInterval(iv)
                const c = overlayRef.current
                if (c) {
                  const ctx = c.getContext('2d')
                  ctx?.clearRect(0, 0, c.width, c.height)
                }
              }
            }, [mode])

            return (
              <div>
                <div className="mb-3">
                  <button
                    className={`px-3 py-1 rounded mr-2 ${mode === 'server' ? 'bg-green-600' : 'bg-gray-700'}`}
                    onClick={() => setMode('server')}
                  >
                    Usar feed do servidor
                  </button>
                  <button
                    className={`px-3 py-1 rounded ${mode === 'local' ? 'bg-green-600' : 'bg-gray-700'}`}
                    onClick={() => setMode('local')}
                  >
                    Usar webcam local
                  </button>
                </div>

                <div className="w-full flex justify-center">
                  {mode === 'server' ? (
                    <div style={{ position: 'relative', display: 'inline-block' }}>
                      <img src={`${API_URL}/video_feed`} alt="server video feed" width={640} height={480} style={{ display: 'block', borderRadius: 6 }} />
                      <canvas ref={overlayRef} width={640} height={480} style={{ position: 'absolute', left: 0, top: 0, pointerEvents: 'none' }} />
                    </div>
                  ) : (
                    <div>
                      <video ref={videoRef} style={{ display: 'none' }} />
                      <canvas ref={canvasRef} width={640} height={480} style={{ borderRadius: 6 }} />
                    </div>
                  )}
                </div>
              </div>
            )
          }
                  ctx.fillStyle = '#fff'
