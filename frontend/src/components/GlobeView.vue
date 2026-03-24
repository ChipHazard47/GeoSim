<template>
  <div ref="container" class="globe-container">
    <canvas ref="canvas" class="globe-canvas" />

    <div v-if="loading" class="loading-overlay">
      <div class="loading-spinner" />
      <div class="loading-text">Loading Earth...</div>
    </div>

    <div class="globe-legend">
      <div class="legend-item"><span class="dot red" /> Conflict</div>
      <div class="legend-item"><span class="dot green" /> Positive</div>
      <div class="legend-item"><span class="dot orange" /> Hotspot</div>
    </div>

    <div class="layer-controls">
      <button
        v-for="layer in layers"
        :key="layer.id"
        :class="['layer-btn', { active: activeLayer === layer.id }]"
        @click="activeLayer = layer.id"
      >{{ layer.label }}</button>
    </div>

    <div v-if="tooltip.visible" class="globe-tooltip"
      :style="{ left: tooltip.x + 'px', top: tooltip.y + 'px' }">
      <strong>{{ tooltip.country }}</strong>
      <div v-if="tooltip.value !== undefined">
        {{ activeLayer }}: {{ (tooltip.value * 100).toFixed(0) }}%
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, shallowRef } from 'vue'
import * as THREE from 'three'

const props = defineProps({
  nightMode: { type: Boolean, default: false },
  globeData: { type: Object, default: () => ({}) },
})

const container   = ref(null)
const canvas      = ref(null)
const loading     = ref(true)
const activeLayer = ref('sentiment')
const tooltip     = ref({ visible: false, x: 0, y: 0, country: '', value: undefined })

const layers = [
  { id: 'sentiment', label: 'Sentiment' },
  { id: 'conflict',  label: 'Conflict'  },
  { id: 'economic',  label: 'Economy'   },
]

const renderer    = shallowRef(null)
const scene       = shallowRef(null)
const camera      = shallowRef(null)
const globeMesh   = shallowRef(null)
const markerGroup = shallowRef(null)

let animFrameId = null
let isDragging  = false
let prevMouse   = { x: 0, y: 0 }

// Decide which texture to use based on local hour (6am–8pm = day, else night)
function isNightTime() {
  const hour = new Date().getHours()
  return hour < 6 || hour >= 20
}

const COUNTRY_COORDS = {
  US:[38,-97],  CN:[35,105],  RU:[61,105],  UA:[49,32],
  DE:[51,10],   FR:[46,2],    GB:[55,-3],   IN:[20,77],
  JP:[36,138],  BR:[-14,-51], IL:[31,35],   IR:[32,53],
  KP:[40,127],  KR:[37,128],  TR:[39,35],   SA:[24,45],
  PK:[30,70],   TW:[23,121],  VE:[8,-66],   MX:[23,-102],
  CA:[56,-96],  AU:[-25,133], PL:[52,20],   HU:[47,19],
  BY:[53,28],   SY:[35,38],   ET:[9,40],    SD:[15,30],
  MM:[17,96],   AF:[33,65],   NG:[10,8],    EG:[26,30],
  ZA:[-29,25],  AR:[-34,-64], IT:[42,12],   ES:[40,-4],
  SE:[62,15],   NO:[64,13],   GR:[39,22],   IQ:[33,44],
  LY:[27,17],   YE:[15,48],   SO:[6,46],
}

function latLonToVec3(lat, lon, radius = 1) {
  const phi   = (90 - lat) * (Math.PI / 180)
  const theta = (lon + 180) * (Math.PI / 180)
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
     radius * Math.cos(phi),
     radius * Math.sin(phi) * Math.sin(theta),
  )
}

async function buildScene(w, h) {
  // Renderer
  const ren = new THREE.WebGLRenderer({ canvas: canvas.value, antialias: true, alpha: true })
  ren.setSize(w, h)
  ren.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.value = ren

  // Scene
  const sc = new THREE.Scene()
  scene.value = sc

  // Stars
  const starVerts = []
  for (let i = 0; i < 6000; i++) {
    starVerts.push((Math.random() - 0.5) * 400)
    starVerts.push((Math.random() - 0.5) * 400)
    starVerts.push((Math.random() - 0.5) * 400)
  }
  const starGeo = new THREE.BufferGeometry()
  starGeo.setAttribute('position', new THREE.Float32BufferAttribute(starVerts, 3))
  sc.add(new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0xffffff, size: 0.4 })))

  // Camera
  const cam = new THREE.PerspectiveCamera(42, w / h, 0.1, 1000)
  cam.position.z = 2.5
  camera.value = cam

  // Lighting — brighter for day, dimmer blue-tinted for night
  const night = isNightTime()
  if (night) {
    sc.add(new THREE.AmbientLight(0x8899bb, 8.0))  // bright enough to see cities clearly
  } else {
    sc.add(new THREE.AmbientLight(0xffffff, 0.4))
    const sun = new THREE.DirectionalLight(0xfff5e0, 1.8)
    sun.position.set(5, 3, 5)
    sc.add(sun)
  }

  // Load the correct texture
  const loader  = new THREE.TextureLoader()
  const loadTex = (url) => new Promise((resolve, reject) => loader.load(url, resolve, undefined, reject))

  const texUrl = night ? '/earth_night.jpg' : '/earth_day.jpg'
  let tex
  try {
    tex = await loadTex(texUrl)
    tex.colorSpace = THREE.SRGBColorSpace
  } catch (e) {
    console.warn('Texture load failed:', e)
    tex = new THREE.CanvasTexture(makeFallback(night))
  }

  // Globe mesh — simple MeshPhongMaterial, no shader tricks
  const mat = new THREE.MeshPhongMaterial({
    map:       tex,
    specular:  night ? new THREE.Color(0x000000) : new THREE.Color(0x112244),
    shininess: night ? 0 : 15,
  })

  const mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 80, 80), mat)
  sc.add(mesh)
  globeMesh.value = mesh

  // Atmosphere glow
  sc.add(new THREE.Mesh(
    new THREE.SphereGeometry(1.065, 64, 64),
    new THREE.MeshBasicMaterial({
      color: night ? 0x112233 : 0x2255bb,
      transparent: true, opacity: 0.07, side: THREE.BackSide,
    }),
  ))

  // Markers group
  const mg = new THREE.Group()
  sc.add(mg)
  markerGroup.value = mg

  loading.value = false
}

function makeFallback(night) {
  const c = document.createElement('canvas')
  c.width = 512; c.height = 256
  const ctx = c.getContext('2d')
  if (night) {
    ctx.fillStyle = '#000008'
    ctx.fillRect(0, 0, 512, 256)
    for (let i = 0; i < 600; i++) {
      ctx.fillStyle = `rgba(255,220,100,${0.4 + Math.random() * 0.6})`
      ctx.fillRect(Math.random() * 512, Math.random() * 256, 1, 1)
    }
  } else {
    const g = ctx.createLinearGradient(0, 0, 0, 256)
    g.addColorStop(0, '#0a2a4a'); g.addColorStop(0.5, '#1a5a8a'); g.addColorStop(1, '#0a2a4a')
    ctx.fillStyle = g; ctx.fillRect(0, 0, 512, 256)
    ctx.fillStyle = '#2d5a27'
    ctx.beginPath(); ctx.ellipse(180, 100, 90, 55, 0, 0, Math.PI * 2); ctx.fill()
  }
  return c
}

function colorForValue(value, layer) {
  if (layer === 'sentiment') {
    if (value >  0.2) return new THREE.Color(0x00ee77)
    if (value < -0.2) return new THREE.Color(0xff2222)
    return new THREE.Color(0xffaa00)
  }
  if (layer === 'conflict') {
    return new THREE.Color().setHSL(0, 0.95, 0.25 + Math.min(value, 1) * 0.35)
  }
  if (layer === 'economic') {
    if (value >  0.1) return new THREE.Color(0x00ddbb)
    if (value < -0.1) return new THREE.Color(0xff8833)
    return new THREE.Color(0x667788)
  }
  return new THREE.Color(0x667788)
}

function updateMarkers() {
  if (!markerGroup.value) return
  while (markerGroup.value.children.length) {
    const child = markerGroup.value.children[0]
    child.geometry?.dispose()
    child.material?.dispose()
    markerGroup.value.remove(child)
  }

  const data = props.globeData
  const map =
    activeLayer.value === 'sentiment' ? (data.sentiment_map || {}) :
    activeLayer.value === 'conflict'  ? (data.conflict_map  || {}) :
                                         (data.economic_map  || {})
  const hotspots = new Set(data.hotspot_countries || [])

  for (const [code, value] of Object.entries(map)) {
    const coords = COUNTRY_COORDS[code]
    if (!coords) continue
    const [lat, lon] = coords
    const pos   = latLonToVec3(lat, lon, 1.02)
    const color = colorForValue(value, activeLayer.value)
    const h     = Math.max(0.012, Math.abs(value) * 0.14)

    const spike = new THREE.Mesh(
      new THREE.CylinderGeometry(0.004, 0.007, h, 6),
      new THREE.MeshBasicMaterial({ color }),
    )
    spike.position.copy(pos)
    spike.lookAt(new THREE.Vector3(0, 0, 0))
    spike.rotateX(Math.PI / 2)
    spike.position.addScaledVector(pos.clone().normalize(), h / 2)
    markerGroup.value.add(spike)

    if (hotspots.has(code)) {
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(0.022, 0.030, 20),
        new THREE.MeshBasicMaterial({ color: 0xff6600, side: THREE.DoubleSide, transparent: true, opacity: 0.85 }),
      )
      ring.position.copy(latLonToVec3(lat, lon, 1.022))
      ring.lookAt(new THREE.Vector3(0, 0, 0))
      markerGroup.value.add(ring)
    }
  }
}

function animate() {
  animFrameId = requestAnimationFrame(animate)
  if (!renderer.value || !scene.value || !camera.value) return

  if (!isDragging) {
    if (globeMesh.value)   globeMesh.value.rotation.y   += 0.0008
    if (markerGroup.value) markerGroup.value.rotation.y += 0.0008
  }

  renderer.value.render(scene.value, camera.value)
}

function onResize() {
  if (!renderer.value || !camera.value || !container.value) return
  const w = container.value.clientWidth
  const h = container.value.clientHeight
  camera.value.aspect = w / h
  camera.value.updateProjectionMatrix()
  renderer.value.setSize(w, h)
}

function onMouseDown(e) {
  isDragging = true
  prevMouse = { x: e.clientX, y: e.clientY }
}

function onMouseMove(e) {
  if (!isDragging) return
  const dx = (e.clientX - prevMouse.x) * 0.005
  const dy = (e.clientY - prevMouse.y) * 0.003
  for (const mesh of [globeMesh.value, markerGroup.value]) {
    if (!mesh) continue
    mesh.rotation.y += dx
    mesh.rotation.x = Math.max(-0.8, Math.min(0.8, mesh.rotation.x + dy))
  }
  prevMouse = { x: e.clientX, y: e.clientY }
}

function onMouseUp() { isDragging = false }

function onWheel(e) {
  if (!camera.value) return
  camera.value.position.z = Math.max(1.3, Math.min(5.0, camera.value.position.z + e.deltaY * 0.002))
}

onMounted(async () => {
  const w = container.value.clientWidth
  const h = container.value.clientHeight
  await buildScene(w, h)
  animate()
  window.addEventListener('resize', onResize)
  canvas.value.addEventListener('mousedown', onMouseDown)
  canvas.value.addEventListener('wheel', onWheel, { passive: true })
  window.addEventListener('mousemove', onMouseMove)
  window.addEventListener('mouseup', onMouseUp)
})

onUnmounted(() => {
  cancelAnimationFrame(animFrameId)
  window.removeEventListener('resize', onResize)
  window.removeEventListener('mousemove', onMouseMove)
  window.removeEventListener('mouseup', onMouseUp)
  renderer.value?.dispose()
})

watch(() => props.globeData, () => updateMarkers(), { deep: true })
watch(activeLayer, () => updateMarkers())
</script>

<style scoped>
.globe-container {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
  background: radial-gradient(ellipse at center, #060d1f 0%, #010208 100%);
}

.globe-canvas {
  width: 100%;
  height: 100%;
  display: block;
  cursor: grab;
}
.globe-canvas:active { cursor: grabbing; }

.loading-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  background: rgba(1, 2, 8, 0.85);
  z-index: 50;
}

.loading-spinner {
  width: 36px; height: 36px;
  border: 3px solid rgba(0, 100, 255, 0.2);
  border-top-color: #0088ff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
.loading-text {
  font-size: 12px; color: #446688;
  font-family: 'JetBrains Mono', monospace;
}
@keyframes spin { to { transform: rotate(360deg); } }

.globe-legend {
  position: absolute;
  bottom: 24px;
  left: 210px;
  background: rgba(0, 6, 20, 0.8);
  border: 1px solid rgba(0, 100, 220, 0.25);
  border-radius: 8px;
  padding: 8px 14px;
  display: flex;
  gap: 14px;
  font-size: 11px;
  color: #7a9ab0;
  backdrop-filter: blur(8px);
  font-family: 'JetBrains Mono', monospace;
}
.legend-item { display: flex; align-items: center; gap: 5px; }
.dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.dot.red    { background: #ff3333; box-shadow: 0 0 4px #ff3333; }
.dot.green  { background: #00ee77; box-shadow: 0 0 4px #00cc66; }
.dot.orange { background: #ff6600; box-shadow: 0 0 4px #ff6600; }

.layer-controls {
  position: absolute;
  top: 16px; right: 16px;
  display: flex; flex-direction: column; gap: 5px;
}
.layer-btn {
  background: rgba(0, 6, 20, 0.82);
  border: 1px solid rgba(0, 100, 220, 0.25);
  color: #4a6888;
  padding: 6px 14px; border-radius: 6px;
  font-size: 10px; font-family: 'JetBrains Mono', monospace;
  cursor: pointer; transition: all 0.2s;
  backdrop-filter: blur(6px); letter-spacing: 0.04em;
}
.layer-btn:hover { border-color: #0077dd; color: #88aacc; }
.layer-btn.active {
  background: rgba(0, 60, 180, 0.35);
  border-color: #0088ff; color: #7ab8ff;
}

.globe-tooltip {
  position: absolute;
  background: rgba(0, 4, 16, 0.95);
  border: 1px solid #0055aa;
  border-radius: 6px; padding: 8px 12px;
  font-size: 11px; font-family: 'JetBrains Mono', monospace;
  color: #aaccdd; pointer-events: none;
  transform: translate(12px, -50%);
  white-space: nowrap; backdrop-filter: blur(8px);
}
</style>
