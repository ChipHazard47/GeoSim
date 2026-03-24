<template>
  <div class="app" :class="{ night: nightMode }">
    <!-- Top nav bar -->
    <nav class="topbar">
      <div class="topbar-left">
        <span class="app-logo">&#x1F310;</span>
        <span class="app-name">GeoSim</span>
        <span class="app-sub">Geopolitical Intelligence System</span>
      </div>
      <div class="topbar-center">
        <div class="status-cluster">
          <span class="status-item" :class="{ ok: swarmRunning }">
            <span class="dot" />
            Swarm {{ systemStatus.swarm?.agent_count || 0 }}
          </span>
          <span class="status-item" :class="{ ok: !!systemStatus.ingestion?.last_updated }">
            <span class="dot" />
            {{ systemStatus.ingestion?.news_count || 0 }} news
          </span>
          <span class="status-item">
            <span class="dot ok-static" />
            R{{ swarmRound }}
          </span>
        </div>
      </div>
      <div class="topbar-right">
        <button
          v-for="panel in panels"
          :key="panel.id"
          :class="['panel-toggle', { active: openPanel === panel.id }]"
          @click="togglePanel(panel.id)"
          :title="panel.label"
        >
          <span v-html="panel.icon" />
          <span class="toggle-label">{{ panel.label }}</span>
        </button>
        <button class="night-toggle" @click="nightMode = !nightMode" :title="nightMode ? 'Day mode' : 'Night mode'">
          <span v-if="nightMode">&#x2600;&#xFE0F;</span>
          <span v-else>&#x1F319;</span>
        </button>
      </div>
    </nav>

    <!-- Main content -->
    <div class="main-area">
      <GlobeView
        class="globe-fill"
        :nightMode="nightMode"
        :globeData="globeData"
      />

      <!-- Trends ribbon -->
      <div class="trends-ribbon" v-if="trends.length">
        <div class="ribbon-header">Trending</div>
        <div
          v-for="(t, i) in trends.slice(0, 8)"
          :key="i"
          class="trend-item"
          :class="t.category"
        >
          <span class="trend-cat">{{ (t.category || '').slice(0, 3).toUpperCase() }}</span>
          <span class="trend-name">{{ t.topic }}</span>
          <span class="trend-score">{{ t.score }}</span>
        </div>
      </div>

      <!-- Slide-out panel -->
      <transition name="panel-slide">
        <div v-if="openPanel" class="floating-panel" :class="{ night: nightMode }">
          <button class="panel-close" @click="openPanel = null" title="Close">&#x2715;</button>
          <DebatesPanel
            v-if="openPanel === 'debates'"
            :debates="debates"
            :factionConsensus="factionConsensus"
            :swarmRound="swarmRound"
            :swarmRunning="swarmRunning"
            :nightMode="nightMode"
          />
          <PredictionsPanel
            v-else-if="openPanel === 'predictions'"
            :predictions="predictions"
            :nightMode="nightMode"
          />
          <StocksPanel
            v-else-if="openPanel === 'stocks'"
            :nightMode="nightMode"
          />
          <QueryPanel
            v-else-if="openPanel === 'query'"
            :nightMode="nightMode"
          />
        </div>
      </transition>
    </div>

    <MarketTicker :market="market" :crypto="crypto" :nightMode="nightMode" />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import GlobeView from './components/GlobeView.vue'
import DebatesPanel from './components/DebatesPanel.vue'
import PredictionsPanel from './components/PredictionsPanel.vue'
import QueryPanel from './components/QueryPanel.vue'
import StocksPanel from './components/StocksPanel.vue'
import MarketTicker from './components/MarketTicker.vue'
import { getStatus, getGlobeData, getMarket, getDebates, getPredictions } from './api/geo.js'

const nightMode = ref(true)
const openPanel = ref(null)
const globeData = ref({})
const systemStatus = ref({ swarm: {}, ingestion: {} })
const predictions = ref({})
const debates = ref([])
const factionConsensus = ref({})
const swarmRound = ref(0)
const swarmRunning = ref(false)
const market = ref({})
const crypto = ref({})
const trends = ref([])

const panels = [
  { id: 'debates',     label: 'Swarm',   icon: '&#x1F9E0;' },
  { id: 'predictions', label: 'Predict', icon: '&#x1F52E;' },
  { id: 'stocks',      label: 'Stocks',  icon: '&#x1F4C8;' },
  { id: 'query',       label: 'Oracle',  icon: '&#x1F4AC;' },
]

function togglePanel(id) {
  openPanel.value = openPanel.value === id ? null : id
}

async function fetchAll() {
  try {
    const [statusRes, globeRes, marketRes, debatesRes, predsRes] = await Promise.allSettled([
      getStatus(), getGlobeData(), getMarket(), getDebates(), getPredictions(),
    ])
    if (statusRes.status === 'fulfilled') {
      systemStatus.value = statusRes.value.data
      swarmRound.value = statusRes.value.data.swarm?.round || 0
      swarmRunning.value = statusRes.value.data.swarm?.running || false
    }
    if (globeRes.status === 'fulfilled') {
      globeData.value = globeRes.value.data
      trends.value = globeRes.value.data.trends || []
    }
    if (marketRes.status === 'fulfilled') {
      market.value = marketRes.value.data.market || {}
      crypto.value = marketRes.value.data.crypto || {}
    }
    if (debatesRes.status === 'fulfilled') {
      debates.value = debatesRes.value.data.debates || []
      const fc = {}
      debates.value.forEach(d => Object.assign(fc, d.faction_stances || {}))
      factionConsensus.value = fc
    }
    if (predsRes.status === 'fulfilled') {
      predictions.value = predsRes.value.data
    }
  } catch (e) {
    console.warn('Fetch error:', e)
  }
}

let intervals = []
onMounted(() => {
  fetchAll()
  intervals.push(setInterval(fetchAll, 15000))
})
onUnmounted(() => intervals.forEach(clearInterval))
</script>

<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;600;700&family=Space+Grotesk:wght@400;600&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 100%; height: 100%; overflow: hidden; }
#app { width: 100%; height: 100%; overflow: hidden; }

body {
  font-family: 'JetBrains Mono', monospace;
  background: #020408;
  color: #c8d8e8;
}

button { font-family: inherit; }

::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(0, 80, 180, 0.4); border-radius: 2px; }
</style>

<style scoped>
.app {
  width: 100vw;
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: #020408;
  overflow: hidden;
}

/* ── Topbar ── */
.topbar {
  height: 48px;
  display: flex;
  align-items: center;
  padding: 0 16px;
  gap: 12px;
  background: rgba(0, 6, 20, 0.98);
  border-bottom: 1px solid rgba(0, 80, 180, 0.4);
  flex-shrink: 0;
  z-index: 200;
}

.topbar-left { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.app-logo { font-size: 20px; }
.app-name {
  font-size: 15px;
  font-weight: 700;
  color: #7ab8ff;
  letter-spacing: 0.06em;
  font-family: 'Space Grotesk', sans-serif;
}
.app-sub {
  font-size: 10px;
  color: #2a3a4a;
  text-transform: uppercase;
  letter-spacing: 0.1em;
}

.topbar-center { flex: 1; display: flex; justify-content: center; }
.status-cluster { display: flex; gap: 18px; align-items: center; }
.status-item {
  display: flex; align-items: center; gap: 5px;
  font-size: 10px; color: #2a3a4a;
}
.status-item.ok { color: #4a7a9a; }

.dot {
  width: 6px; height: 6px; border-radius: 50%;
  background: #1a2a3a;
}
.status-item.ok .dot {
  background: #00dd88;
  box-shadow: 0 0 5px #00cc77;
  animation: pulse 2.5s infinite;
}
.dot.ok-static {
  background: #0077cc;
  box-shadow: 0 0 5px #0066bb;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.35; }
}

.topbar-right { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }

.panel-toggle {
  display: flex; align-items: center; gap: 5px;
  background: rgba(0, 15, 40, 0.8);
  border: 1px solid rgba(0, 70, 160, 0.35);
  color: #3a5a7a;
  padding: 5px 12px;
  border-radius: 6px;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.2s;
}
.panel-toggle:hover { border-color: rgba(0, 120, 255, 0.5); color: #88aacc; }
.panel-toggle.active {
  background: rgba(0, 50, 150, 0.5);
  border-color: #0088ff;
  color: #7ab8ff;
}
.toggle-label { font-size: 11px; }

.night-toggle {
  background: rgba(0, 15, 40, 0.8);
  border: 1px solid rgba(0, 70, 160, 0.35);
  color: #7ab8ff;
  width: 32px; height: 32px;
  border-radius: 50%;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
  display: flex; align-items: center; justify-content: center;
}
.night-toggle:hover { border-color: #0088ff; background: rgba(0, 40, 100, 0.5); }

/* ── Main area ── */
.main-area {
  flex: 1;
  position: relative;
  overflow: hidden;
}

.globe-fill {
  position: absolute;
  inset: 0;
}

/* ── Trends ribbon ── */
.trends-ribbon {
  position: absolute;
  left: 16px;
  top: 16px;
  width: 176px;
  background: rgba(2, 6, 18, 0.88);
  border: 1px solid rgba(0, 70, 160, 0.28);
  border-radius: 8px;
  backdrop-filter: blur(10px);
  z-index: 20;
  overflow: hidden;
}

.ribbon-header {
  padding: 7px 12px 5px;
  font-size: 9px;
  text-transform: uppercase;
  letter-spacing: 0.12em;
  color: #334466;
  border-bottom: 1px solid rgba(0, 70, 160, 0.2);
}

.trend-item {
  display: flex; align-items: center; gap: 6px;
  padding: 5px 12px;
  font-size: 10px;
  border-bottom: 1px solid rgba(0, 30, 70, 0.3);
}
.trend-item:last-child { border-bottom: none; }

.trend-cat { font-size: 9px; font-weight: 700; min-width: 26px; color: #334455; }
.trend-item.conflict .trend-cat { color: #993333; }
.trend-item.politics .trend-cat { color: #6644aa; }
.trend-item.economics .trend-cat { color: #aa7700; }
.trend-item.technology .trend-cat { color: #007799; }

.trend-name {
  flex: 1; color: #5a7a8a;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.trend-score { color: #1a2a3a; font-size: 9px; }

/* ── Floating panel ── */
.floating-panel {
  position: absolute;
  top: 0; right: 0;
  width: 390px;
  height: 100%;
  background: rgba(2, 8, 22, 0.97);
  border-left: 1px solid rgba(0, 100, 220, 0.3);
  z-index: 100;
  backdrop-filter: blur(14px);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.panel-close {
  position: absolute;
  top: 11px; right: 52px;
  width: 24px; height: 24px;
  border-radius: 50%;
  background: rgba(0, 20, 60, 0.9);
  border: 1px solid rgba(0, 80, 180, 0.4);
  color: #446688;
  font-size: 11px;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer;
  z-index: 10;
  transition: all 0.15s;
}
.panel-close:hover {
  background: rgba(180, 0, 0, 0.4);
  border-color: #cc2222;
  color: #ffaaaa;
}

.panel-slide-enter-active,
.panel-slide-leave-active { transition: transform 0.28s cubic-bezier(0.4,0,0.2,1), opacity 0.28s; }
.panel-slide-enter-from,
.panel-slide-leave-to { transform: translateX(100%); opacity: 0; }
</style>
