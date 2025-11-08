function el(id){return document.getElementById(id)}

async function sendMetrics(){
  const apiUrl = el('apiUrl').value.replace(/\/$/, '')
  const url = apiUrl + '/metrics'
  const token = el('apiToken').value.trim()
  const payload = {
    timestamp: new Date().toISOString(),
    teacher_id: el('teacherId').value,
    metrics: {
      posture_score: parseFloat(el('posture').value) || 0,
      gesture_intensity: parseFloat(el('gesture').value) || 0,
      movement_activity: parseFloat(el('movement').value) || 0,
      facial_expressiveness: parseFloat(el('face').value) || 0,
    }
  }
  const headers = {'Content-Type':'application/json'}
  if(token) headers['Authorization'] = 'Bearer ' + token

  try{
    const r = await fetch(url, {method:'POST', headers, body: JSON.stringify(payload)})
    const text = await r.text()
    el('sendResult').innerText = `HTTP ${r.status}: ${text}`
  }catch(e){
    el('sendResult').innerText = 'Erro: '+ e.toString()
  }
}

async function getLatest(){
  const apiUrl = el('apiUrl').value.replace(/\/$/, '')
  const teacher = el('reportTeacherId').value
  const url = apiUrl + '/reports/latest?teacher_id=' + encodeURIComponent(teacher)
  try{
    const r = await fetch(url)
    const data = await r.text()
    el('output').innerText = `HTTP ${r.status}:\n${data}`
  }catch(e){
    el('output').innerText = 'Erro: '+e.toString()
  }
}

async function getHistory(){
  const apiUrl = el('apiUrl').value.replace(/\/$/, '')
  const teacher = el('reportTeacherId').value
  const url = apiUrl + '/reports/history?teacher_id=' + encodeURIComponent(teacher)
  try{
    const r = await fetch(url)
    const data = await r.text()
    el('output').innerText = `HTTP ${r.status}:\n${data}`
  }catch(e){
    el('output').innerText = 'Erro: '+e.toString()
  }
}

el('sendMetrics').addEventListener('click', sendMetrics)
el('getLatest').addEventListener('click', getLatest)
el('getHistory').addEventListener('click', getHistory)

// --- Webcam / Live monitor ---
let localStream = null
let rafId = null
let pollIntervalId = null
let mpPose = null
let mpCamera = null

async function startWebcam(){
  const video = el('localVideo')
  const canvas = el('overlay')
  if(!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia){
    alert('getUserMedia não suportado neste navegador')
    return
  }

  try{
    localStream = await navigator.mediaDevices.getUserMedia({video:{facingMode:'user'}, audio:false})
    video.srcObject = localStream
    await video.play()

    // ajustar canvas ao tamanho do vídeo
    canvas.width = video.videoWidth || 640
    canvas.height = video.videoHeight || 480

    const ctx = canvas.getContext('2d')

    // Se MediaPipe estiver disponível, inicializar Pose e Camera util
    if(window.Pose && window.Camera){
      if(!mpPose){
        mpPose = new window.Pose({locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/pose/${file}`})
        mpPose.setOptions({modelComplexity: 1, smoothLandmarks: true, minDetectionConfidence: 0.5, minTrackingConfidence: 0.5})
        mpPose.onResults((results) => {
          // desenhar frame de fundo e landmarks
          ctx.save()
          ctx.clearRect(0,0,canvas.width,canvas.height)
          if(results.image){
            // opcional: desenhar imagem no canvas (se quiser ver vídeo no canvas)
            // ctx.drawImage(results.image, 0, 0, canvas.width, canvas.height)
          }
          // desenhar conectar e pontos de pose
          try{
            if(results.poseLandmarks){
              if(window.drawConnectors) window.drawConnectors(ctx, results.poseLandmarks, window.POSE_CONNECTIONS, {color: '#00FF00', lineWidth: 2})
              if(window.drawLandmarks) window.drawLandmarks(ctx, results.poseLandmarks, {color: '#FF0000', lineWidth: 1})
            }
          }catch(e){
            // ignorar erros de desenho
          }

          // desenhar painel de métricas sobre o canvas
          const m = window.__confere_last_metrics
          if(m && m.metrics){
            ctx.fillStyle = 'rgba(0,0,0,0.6)'
            ctx.fillRect(8,8,220,80)
            ctx.fillStyle = '#fff'
            ctx.font = '14px Arial'
            ctx.fillText('Posture: ' + (m.metrics.posture_score ?? '-') , 16, 30)
            ctx.fillText('Gesture: ' + (m.metrics.gesture_intensity ?? '-') , 16, 50)
            ctx.fillText('Engagement: ' + (m.engagement_score ?? '-') , 16, 70)
          }

          ctx.restore()
        })
      }

      // Iniciar câmera MediaPipe que chama mpPose.send({image: video}) a cada frame
      if(!mpCamera){
        mpCamera = new window.Camera(video, {
          onFrame: async () => { try{ await mpPose.send({image: video}) }catch(e){} },
          width: canvas.width,
          height: canvas.height,
        })
      }
      // start camera (inicia o loop)
      try{ await mpCamera.start() }catch(e){ /* ignore */ }

    }else{
      // fallback: desenhar placeholder em loop
      function draw(){
        ctx.clearRect(0,0,canvas.width,canvas.height)
        ctx.strokeStyle = 'rgba(0,200,80,0.9)'
        ctx.lineWidth = 2
        ctx.strokeRect(2,2,canvas.width-4,canvas.height-4)

        const m = window.__confere_last_metrics
        if(m && m.metrics){
          ctx.fillStyle = 'rgba(0,0,0,0.6)'
          ctx.fillRect(8,8,220,80)
          ctx.fillStyle = '#fff'
          ctx.font = '14px Arial'
          ctx.fillText('Posture: ' + (m.metrics.posture_score ?? '-') , 16, 30)
          ctx.fillText('Gesture: ' + (m.metrics.gesture_intensity ?? '-') , 16, 50)
          ctx.fillText('Engagement: ' + (m.engagement_score ?? '-') , 16, 70)
        }

        rafId = requestAnimationFrame(draw)
      }
      draw()
    }

    // iniciar polling de métricas a cada 1s
    pollMetrics()
    pollIntervalId = setInterval(pollMetrics, 1000)

  }catch(e){
    alert('Falha ao abrir webcam: ' + e.toString())
  }
}

function stopWebcam(){
  if(localStream){
    localStream.getTracks().forEach(t => t.stop())
    localStream = null
  }
  const video = el('localVideo')
  video.pause()
  video.srcObject = null
  if(rafId) cancelAnimationFrame(rafId)
  if(pollIntervalId) clearInterval(pollIntervalId)
}

async function pollMetrics(){
  try{
    const apiUrl = el('apiUrl').value.replace(/\/$/, '')
    const token = el('apiToken').value.trim()
    const url = apiUrl + '/metrics/latest'
    const headers = {}
    if(token) headers['Authorization'] = 'Bearer ' + token

    const r = await fetch(url, {headers})
    if(!r.ok){
      // mostrar erro leve
      el('liveMetrics').innerText = `HTTP ${r.status}`
      return
    }
    const data = await r.json()
    window.__confere_last_metrics = data
    renderMetrics(data)
  }catch(e){
    // silencioso: exibir erro no painel
    el('liveMetrics').innerText = 'Erro fetch metrics: ' + e.toString()
  }
}

function renderMetrics(data){
  if(!data || !data.metrics){
    el('liveMetrics').innerText = 'Nenhuma métrica disponível.'
    return
  }
  const m = data.metrics
  const html = []
  html.push(`<div><strong>teacher_id:</strong> ${data.teacher_id || '-'} </div>`)
  html.push(`<div><strong>timestamp:</strong> ${data.timestamp || '-'} </div>`)
  html.push('<div style="margin-top:8px">')
  function bar(name, val){
    const pct = Math.round((val || 0) * 100)
    return `<div style="margin-bottom:6px"><div style="font-size:13px">${name}: ${pct}</div><div style="background:#eee;height:10px;width:100%"><div style="background:#3b82f6;height:10px;width:${pct}%"></div></div></div>`
  }
  html.push(bar('Posture Score', m.posture_score))
  html.push(bar('Gesture Intensity', m.gesture_intensity))
  if(typeof m.movement_activity !== 'undefined') html.push(bar('Movement Activity', m.movement_activity))
  if(typeof m.facial_expressiveness !== 'undefined') html.push(bar('Facial Expressiveness', m.facial_expressiveness))
  html.push('</div>')
  el('liveMetrics').innerHTML = html.join('')
}

el('startCam').addEventListener('click', startWebcam)
el('stopCam').addEventListener('click', stopWebcam)
