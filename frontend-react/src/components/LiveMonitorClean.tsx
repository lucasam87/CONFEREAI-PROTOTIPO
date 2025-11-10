import React, { useEffect, useRef, useState } from 'react'

const API_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

// Desenha pose (landmarks normalizados x,y em 0..1) no contexto do canvas
function drawPoseOnCanvas(ctx: CanvasRenderingContext2D, posePts: Array<any>, width: number, height: number) {
  if (!posePts || !posePts.length) return

  // conexões básicas entre landmarks (índices MediaPipe comuns)
  const CONNS: Array<[number, number]> = [
    [11, 12], // shoulders
    [11, 13], [13, 15], // left shoulder->elbow->wrist
    [12, 14], [14, 16], // right shoulder->elbow->wrist
    [11, 23], [12, 24], // shoulders -> hips
    [23, 24], // hips
    [23, 25], [25, 27], // left hip->knee->ankle
    [24, 26], [26, 28], // right hip->knee->ankle
  ]

  ctx.save()
  ctx.lineWidth = 2
  ctx.strokeStyle = 'rgba(0,200,255,0.9)'
  ctx.fillStyle = 'rgba(0,200,255,0.9)'

  // desenhar linhas
  for (const [a, b] of CONNS) {
    const pa = posePts[a]
    const pb = posePts[b]
    if (!pa || !pb) continue
    const ax = pa[0] * width
    const ay = pa[1] * height
    const bx = pb[0] * width
    const by = pb[1] * height
    ctx.beginPath()
    ctx.moveTo(ax, ay)
    ctx.lineTo(bx, by)
    ctx.stroke()
  }

  // desenhar pontos
  for (let i = 0; i < posePts.length; i++) {
    const p = posePts[i]
    if (!p) continue
    const x = p[0] * width
    const y = p[1] * height
    ctx.beginPath()
    ctx.arc(x, y, 3, 0, Math.PI * 2)
    ctx.fill()
  }

  ctx.restore()
}

export default function LiveMonitorClean() {
  const [mode, setMode] = useState<'server' | 'local'>('server')
  const [isSimulated, setIsSimulated] = useState<boolean>(true)
  const [showLocalPreview, setShowLocalPreview] = useState<boolean>(true)
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const overlayRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const metricsRef = useRef<any>(null)
  const [eventsLog, setEventsLog] = useState<string[]>([])
  const lastEventsRef = useRef<string[]>([])

  // Detectar eventos simples a partir das métricas/raw_landmarks
  const detectEvents = (m: any): string[] => {
    const events: string[] = []
    if (!m) return events

    // 1) sorriso via smile_score
    const smile = typeof m.smile_score === 'number' ? m.smile_score : (m.metrics?.smile_score ?? 0)
    if (smile && smile > 0.35) events.push('Sorriso detectado')

    // 2) boca aberta
    const mouth = typeof m.mouth_open === 'number' ? m.mouth_open : (m.metrics?.mouth_open ?? 0)
    if (mouth && mouth > 0.4) events.push('Boca aberta')

    // 3) piscada (blink)
    const blink = typeof m.blink === 'number' ? m.blink : (m.metrics?.blink ?? 0)
    if (blink && blink > 0.7) events.push('Piscada')

    // 4) braço erguido (usar pose landmarks: wrist y < shoulder y)
    try {
      const raw = m.raw_landmarks || m.rawLandmarks || m.metrics?.raw_landmarks || null
      if (raw && raw.pose && Array.isArray(raw.pose) && raw.pose.length > 16) {
        const pose = raw.pose
        const leftShoulder = pose[11] // MediaPipe index
        const rightShoulder = pose[12]
        const leftWrist = pose[15]
        const rightWrist = pose[16]
        if (leftWrist && leftShoulder && leftWrist[1] < leftShoulder[1] - 0.03) events.push('Braço esquerdo erguido')
        if (rightWrist && rightShoulder && rightWrist[1] < rightShoulder[1] - 0.03) events.push('Braço direito erguido')
      }
    } catch (e) {
      // ignore
    }

    return events
  }

  useEffect(() => {
    const tick = async () => {
      try {
        const res = await fetch(`${API_URL}/metrics/latest`)
        if (!res.ok) return
        const j = await res.json()
        const m = j.metrics ?? j
        metricsRef.current = m
        // detectar se os dados são simulados (campo 'simulated' ou ausência de raw landmarks)
        const simulatedFlag = !!m.simulated
        const raw = m.raw_landmarks || m.rawLandmarks || m.metrics?.raw_landmarks || null
        const hasRichPose = raw && raw.pose && Array.isArray(raw.pose) && raw.pose.length > 6
        const isReal = !simulatedFlag && hasRichPose
        setIsSimulated(!isReal)

        // se receber dados reais do servidor, mudar automaticamente para modo 'server' para visualização
        if (isReal && mode !== 'server') {
          setMode('server')
        }

        // detectar eventos e atualizar log (mantemos apenas os últimos 20)
        const events = detectEvents(m)
        // se houver mudanças nos eventos, adicionar ao log
        if (events.length || lastEventsRef.current.length) {
          const equal = events.length === lastEventsRef.current.length && events.every((v, i) => v === lastEventsRef.current[i])
          if (!equal) {
            lastEventsRef.current = events
            if (events.length) {
              const ts = new Date().toLocaleTimeString()
              setEventsLog(prev => ([`${ts}: ${events.join(', ')}`].concat(prev)).slice(0, 20))
            }
          }
        }
      } catch (e) {
        // ignore
      }
    }
    tick()
    const iv = setInterval(tick, 1000)
    return () => clearInterval(iv)
  }, [])

  useEffect(() => {
    let raf = 0

    const startLocalStream = async () => {
      try {
        const s = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false })
        streamRef.current = s
        if (videoRef.current) {
          videoRef.current.srcObject = s
          await videoRef.current.play().catch(() => {})
        }
      } catch (e) {
        console.error('getUserMedia failed', e)
      }
    }

    const stopLocalStream = () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t: MediaStreamTrack) => t.stop())
        streamRef.current = null
      }
      if (videoRef.current) videoRef.current.srcObject = null
    }

    if (mode === 'local' || (mode === 'server' && showLocalPreview)) {
      ;(async () => {
        await startLocalStream()

        const draw = () => {
          const v = videoRef.current
          const c = canvasRef.current
          if (v && c) {
            const ctx = c.getContext('2d')
            if (ctx) {
              ctx.drawImage(v, 0, 0, c.width, c.height)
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
                // Se houver raw landmarks do servidor/agente, desenhar linhas do corpo
                try {
                  const raw = (m as any).raw_landmarks || (m as any).rawLandmarks || null
                  if (raw && raw.pose && Array.isArray(raw.pose) && raw.pose.length) {
                    drawPoseOnCanvas(ctx, raw.pose, c.width, c.height)
                  }
                } catch (e) {
                  // ignore drawing errors
                }
                // Draw detected events on the top-right of canvas
                try {
                  const events = detectEvents(m)
                  if (events && events.length) {
                    const tx = c.width - 8
                    ctx.save()
                    ctx.textAlign = 'right'
                    ctx.fillStyle = 'rgba(0,0,0,0.6)'
                    ctx.fillRect(tx - 260, 8, 252, 20 + events.length * 18)
                    ctx.fillStyle = '#ffd'
                    ctx.font = '13px monospace'
                    let ty = 26
                    for (const e of events) {
                      ctx.fillText(e, tx - 8, ty)
                      ty += 18
                    }
                    ctx.restore()
                  }
                } catch (e) {
                  // ignore
                }
              }
            }
          }
          raf = requestAnimationFrame(draw)
        }
        raf = requestAnimationFrame(draw)
      })()
    } else {
      stopLocalStream()
    }

    return () => {
      if (raf) cancelAnimationFrame(raf)
      stopLocalStream()
    }
  }, [mode, showLocalPreview])

  useEffect(() => {
    let iv: number | undefined
    if (mode === 'server') {
      const drawOverlay = () => {
        const c = overlayRef.current
        if (!c) return
        const ctx = c.getContext('2d')
        if (!ctx) return
        ctx.clearRect(0, 0, c.width, c.height)
        const m = metricsRef.current
        if (m) {
          // mostrar status de simulação/reais no overlay
          const simulatedFlag = !!m.simulated
          const raw = (m as any).raw_landmarks || (m as any).rawLandmarks || null
          const hasRichPose = raw && raw.pose && Array.isArray(raw.pose) && raw.pose.length > 6
          const dataLabel = simulatedFlag || !hasRichPose ? 'SIMULADO' : 'REAIS'
          ctx.fillStyle = dataLabel === 'REAIS' ? 'rgba(0,150,0,0.85)' : 'rgba(150,0,0,0.85)'
          ctx.fillRect(c.width - 120, 8, 112, 22)
          ctx.fillStyle = '#fff'
          ctx.font = '13px sans-serif'
          ctx.textAlign = 'center'
          ctx.fillText(dataLabel, c.width - 60, 24)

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
          // desenhar linhas do corpo se disponíveis
          try {
            const raw = (m as any).raw_landmarks || (m as any).rawLandmarks || null
            if (raw && raw.pose && Array.isArray(raw.pose) && raw.pose.length) {
              drawPoseOnCanvas(ctx, raw.pose, c.width, c.height)
            }
          } catch (e) {
            // ignore
          }
          // desenhar eventos detectados no overlay do servidor
          try {
            const events = detectEvents(m)
            if (events && events.length) {
              const tx = c.width - 8
              ctx.save()
              ctx.textAlign = 'right'
              ctx.fillStyle = 'rgba(0,0,0,0.6)'
              ctx.fillRect(tx - 260, c.height - (20 + events.length * 18) - 8, 252, 20 + events.length * 18)
              ctx.fillStyle = '#ffd'
              ctx.font = '13px monospace'
              let ty = c.height - (events.length * 18) - 2
              for (const e of events) {
                ctx.fillText(e, tx - 8, ty)
                ty += 18
              }
              ctx.restore()
            }
          } catch (e) {
            // ignore
          }
        }
      }
      iv = window.setInterval(drawOverlay, 800)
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
        <label style={{ marginLeft: 12, color: '#ddd', fontSize: 13 }}>
          <input type="checkbox" checked={showLocalPreview} onChange={e => setShowLocalPreview(e.target.checked)} /> Mostrar preview local
        </label>
      </div>
      <div style={{ maxWidth: 640, margin: '0 auto 12px', textAlign: 'left' }}>
        <div style={{ background: '#111', color: '#fff', padding: 8, borderRadius: 6, fontFamily: 'monospace', fontSize: 13 }}>
          <strong>Eventos recentes</strong>
          <div style={{ maxHeight: 120, overflow: 'auto', marginTop: 6 }}>
            {eventsLog.length === 0 ? <div style={{ opacity: 0.6 }}>Nenhum evento</div> : eventsLog.map((l, i) => <div key={i}>{l}</div>)}
          </div>
        </div>
      </div>

      <div className="w-full flex justify-center">
        {mode === 'server' ? (
          <div style={{ position: 'relative', display: 'inline-block' }}>
            <video ref={videoRef} width={640} height={480} style={{ display: showLocalPreview ? 'block' : 'none', borderRadius: 6 }} muted playsInline />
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
