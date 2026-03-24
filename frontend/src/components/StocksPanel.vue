<template>
  <div class="panel" :class="{ night: nightMode }">
    <!-- Header -->
    <div class="panel-header">
      <div class="header-left">
        <span class="panel-icon">📈</span>
        <span class="panel-title">AI Stock Picks</span>
        <span class="regime-badge" :class="regimeClass">{{ regime }}</span>
      </div>
      <div class="header-right">
        <span class="gen-time" v-if="picks.generated_at">{{ formatRelative(picks.generated_at) }}</span>
        <span class="gen-time loading" v-else>Analysing market...</span>
        <span class="round-label">R{{ picks.round || 0 }}</span>
      </div>
    </div>

    <!-- Market swarm bar -->
    <div class="swarm-bar" v-if="picks.market_swarm">
      <span class="swarm-label">Market Swarm</span>
      <span class="swarm-agents">{{ picks.market_swarm.agent_count || 500 }} agents</span>
      <div class="faction-chips">
        <span
          v-for="(counts, faction) in topFactions"
          :key="faction"
          class="faction-chip"
          :class="factionBiasClass(counts)"
          :title="`${faction}: ${counts.bullish}B / ${counts.bearish}Bear`"
        >
          {{ faction.split(' ')[0] }}
          <span class="bias-dot" :class="factionBiasClass(counts)" />
        </span>
      </div>
    </div>

    <!-- Macro notes -->
    <div class="macro-notes" v-if="picks.macro_notes">
      <span class="macro-label">Macro</span>
      <span class="macro-text">{{ picks.macro_notes }}</span>
    </div>

    <!-- Tabs -->
    <div class="tabs">
      <button :class="['tab', { active: tab === 'picks' }]" @click="tab = 'picks'">Top Picks</button>
      <button :class="['tab', { active: tab === 'debates' }]" @click="tab = 'debates'; loadDebates()">Swarm Debates</button>
    </div>

    <!-- Picks list -->
    <div v-if="tab === 'picks'" class="picks-list">
      <div v-if="sortedPicks.length === 0" class="empty-state">
        <div class="empty-icon">⏳</div>
        <div>Stock analysis running...</div>
        <div class="empty-sub">~2 min after startup</div>
      </div>

      <div
        v-for="(pick, i) in sortedPicks"
        :key="pick.ticker"
        class="pick-card"
        :class="[manipClass(pick.manipulation_alert), { expanded: expandedPick === pick.ticker }]"
        @click="expandedPick = expandedPick === pick.ticker ? null : pick.ticker"
      >
        <!-- Card header row -->
        <div class="pick-top">
          <div class="pick-rank">#{{ i + 1 }}</div>
          <div class="pick-id">
            <span class="pick-ticker">{{ pick.ticker }}</span>
            <span class="pick-name">{{ pick.company_name || pick.ticker }}</span>
          </div>
          <div class="pick-price-block">
            <span class="pick-price">${{ pick.current_price ?? pick.entry_zone?.split('-')[0] ?? '—' }}</span>
            <span class="pick-change" :class="(pick.change_pct ?? 0) >= 0 ? 'pos' : 'neg'">
              {{ (pick.change_pct ?? 0) >= 0 ? '+' : '' }}{{ (pick.change_pct ?? 0).toFixed(2) }}%
            </span>
          </div>
          <div class="pick-confidence">
            <div class="conf-bar-wrap">
              <div class="conf-bar" :style="{ width: pick.confidence + '%', background: confColor(pick.confidence) }" />
            </div>
            <span class="conf-pct">{{ pick.confidence }}%</span>
          </div>
          <div class="pick-direction" :class="pick.direction === 'LONG' ? 'long' : 'short'">
            {{ pick.direction }}
          </div>
        </div>

        <!-- Compact info row -->
        <div class="pick-mid">
          <span class="pick-sector-tag">{{ pick.sector }}</span>
          <span class="price-zone">Entry: <strong>{{ pick.entry_zone }}</strong></span>
          <span class="target">Target: <strong class="green">{{ pick.target }}</strong></span>
          <span class="stop">Stop: <strong class="red">{{ pick.stop_loss }}</strong></span>
          <span class="timeframe">{{ pick.timeframe }}</span>
          <span v-if="pick.manipulation_alert && pick.manipulation_alert !== 'NONE'"
            class="manip-badge" :class="'manip-' + pick.manipulation_alert.toLowerCase()">
            ⚠ {{ pick.manipulation_alert }}
          </span>
        </div>

        <!-- Expanded detail -->
        <div v-if="expandedPick === pick.ticker" class="pick-detail">
          <div class="detail-section">
            <div class="detail-label">Thesis</div>
            <div class="detail-text">{{ pick.thesis }}</div>
          </div>

          <div class="detail-section" v-if="pick.geopolitical_angle">
            <div class="detail-label">Geopolitical Angle</div>
            <div class="detail-text geo-angle">{{ pick.geopolitical_angle }}</div>
          </div>

          <div class="detail-row" v-if="pick.catalysts?.length">
            <div class="detail-label">Catalysts</div>
            <div class="catalyst-chips">
              <span v-for="c in pick.catalysts" :key="c" class="cat-chip green">{{ c }}</span>
            </div>
          </div>

          <div class="detail-row" v-if="pick.risk_factors?.length">
            <div class="detail-label">Risks</div>
            <div class="catalyst-chips">
              <span v-for="r in pick.risk_factors" :key="r" class="cat-chip red">{{ r }}</span>
            </div>
          </div>

          <div class="detail-row" v-if="pick.pattern_confluence?.length">
            <div class="detail-label">Patterns</div>
            <div class="catalyst-chips">
              <span v-for="p in pick.pattern_confluence" :key="p" class="cat-chip blue">{{ p }}</span>
            </div>
          </div>

          <div class="detail-section" v-if="pick.manipulation_detail && pick.manipulation_alert !== 'NONE'">
            <div class="detail-label manip-label">⚠ Manipulation Analysis</div>
            <div class="detail-text manip-text">{{ pick.manipulation_detail }}</div>
          </div>

          <!-- Sparkline from raw data -->
          <div class="sparkline-wrap" v-if="sparklines[pick.ticker]">
            <canvas :ref="el => sparklineRefs[pick.ticker] = el" class="sparkline" width="340" height="50" />
          </div>
        </div>
      </div>
    </div>

    <!-- Debates tab -->
    <div v-if="tab === 'debates'" class="debates-list">
      <div v-if="!debates.length" class="empty-state">
        <div class="empty-icon">🤝</div>
        <div>Market debate pending...</div>
      </div>
      <div v-for="d in debates" :key="d.round" class="debate-card">
        <div class="debate-header">
          <span class="round-badge">R{{ d.round }}</span>
          <span class="regime-tag" :class="d.market_regime">{{ d.market_regime }}</span>
          <span class="timestamp">{{ formatRelative(d.timestamp) }}</span>
        </div>
        <div class="debate-body">{{ d.transcript }}</div>
      </div>
    </div>

    <!-- Footer -->
    <div class="footer">
      <span>{{ sortedPicks.length }} picks</span>
      <span class="disclaimer">⚠ Not financial advice. Educational use only.</span>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { getStocks, getStockDebates, getStockRaw } from '../api/geo.js'

const props = defineProps({
  nightMode: { type: Boolean, default: false },
})

const picks      = ref({})
const debates    = ref([])
const tab        = ref('picks')
const expandedPick = ref(null)
const sparklines = ref({})
const sparklineRefs = ref({})

const sortedPicks = computed(() => {
  const list = picks.value?.picks || []
  return [...list].sort((a, b) => (b.confidence || 0) - (a.confidence || 0))
})

const regime = computed(() => picks.value?.market_regime || 'loading')

const regimeClass = computed(() => ({
  'regime-bull': regime.value === 'bull',
  'regime-bear': regime.value === 'bear',
  'regime-uncertain': regime.value === 'uncertain' || regime.value === 'loading',
}))

const topFactions = computed(() => {
  const bias = picks.value?.market_swarm?.faction_bias || {}
  const entries = Object.entries(bias).slice(0, 5)
  return Object.fromEntries(entries)
})

function factionBiasClass(counts) {
  if (!counts) return 'neutral'
  const { bullish = 0, bearish = 0 } = counts
  if (bullish > bearish * 1.5) return 'bull'
  if (bearish > bullish * 1.5) return 'bear'
  return 'neutral'
}

function confColor(pct) {
  if (pct >= 80) return '#00ee77'
  if (pct >= 65) return '#ffaa00'
  if (pct >= 50) return '#4488ff'
  return '#888888'
}

function manipClass(alert) {
  if (!alert || alert === 'NONE') return ''
  if (alert === 'HIGH')   return 'manip-high'
  if (alert === 'MEDIUM') return 'manip-medium'
  return 'manip-low'
}

function formatRelative(iso) {
  if (!iso) return ''
  try {
    const diff = Date.now() - new Date(iso).getTime()
    const mins = Math.floor(diff / 60000)
    if (mins < 1) return 'just now'
    if (mins < 60) return `${mins}m ago`
    return `${Math.floor(mins / 60)}h ago`
  } catch { return '' }
}

async function loadStocks() {
  try {
    const res = await getStocks()
    picks.value = res.data
  } catch (e) {
    console.warn('Stock fetch error:', e)
  }
}

async function loadDebates() {
  try {
    const res = await getStockDebates()
    debates.value = res.data.debates || []
  } catch (e) {
    console.warn('Debates fetch error:', e)
  }
}

// Draw sparkline when expanded
watch(expandedPick, async (ticker) => {
  if (!ticker) return
  await nextTick()
  try {
    const res = await getStockRaw(ticker)
    const history = res.data?.history || []
    if (!history.length) return
    sparklines.value[ticker] = history

    await nextTick()
    const canvas = sparklineRefs.value[ticker]
    if (!canvas) return

    const ctx = canvas.getContext('2d')
    const w = canvas.width, h = canvas.height
    const min = Math.min(...history)
    const max = Math.max(...history)
    const range = max - min || 1

    ctx.clearRect(0, 0, w, h)
    ctx.beginPath()
    history.forEach((price, i) => {
      const x = (i / (history.length - 1)) * w
      const y = h - ((price - min) / range) * (h - 8) - 4
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)
    })

    const isUp = history[history.length - 1] >= history[0]
    ctx.strokeStyle = isUp ? '#00ee77' : '#ff4444'
    ctx.lineWidth = 1.5
    ctx.stroke()

    // Fill under line
    ctx.lineTo(w, h)
    ctx.lineTo(0, h)
    ctx.closePath()
    ctx.fillStyle = isUp ? 'rgba(0,238,119,0.08)' : 'rgba(255,68,68,0.08)'
    ctx.fill()
  } catch (e) {
    console.warn('Sparkline error:', e)
  }
})

onMounted(() => {
  loadStocks()
  setInterval(loadStocks, 30000)
})
</script>

<style scoped>
.panel {
  display: flex; flex-direction: column;
  height: 100%;
  background: rgba(4, 12, 28, 0.96);
  color: #c8d8e8;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  overflow: hidden;
}

/* Header */
.panel-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid rgba(0, 100, 200, 0.3);
  background: rgba(0, 20, 60, 0.5);
  flex-shrink: 0;
}
.header-left, .header-right { display: flex; align-items: center; gap: 8px; }
.panel-icon { font-size: 15px; }
.panel-title { font-size: 13px; font-weight: 600; color: #7ab8ff; }

.regime-badge {
  padding: 2px 8px; border-radius: 10px; font-size: 10px; font-weight: 700;
  letter-spacing: 0.06em; text-transform: uppercase;
}
.regime-bull { background: rgba(0,200,80,0.2); color: #00ee77; border: 1px solid #00cc66; }
.regime-bear { background: rgba(220,0,0,0.2); color: #ff4444; border: 1px solid #cc2222; }
.regime-uncertain { background: rgba(255,160,0,0.15); color: #ffaa00; border: 1px solid #cc8800; }

.gen-time { font-size: 10px; color: #446688; }
.gen-time.loading { color: #ff9900; }
.round-label { font-size: 10px; color: #334455; }

/* Swarm bar */
.swarm-bar {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  padding: 6px 14px;
  border-bottom: 1px solid rgba(0, 60, 140, 0.2);
  background: rgba(0, 10, 30, 0.4);
  flex-shrink: 0;
}
.swarm-label { font-size: 9px; color: #334455; text-transform: uppercase; letter-spacing: 0.1em; }
.swarm-agents { font-size: 10px; color: #446688; }
.faction-chips { display: flex; gap: 4px; flex-wrap: wrap; }
.faction-chip {
  font-size: 9px; padding: 2px 7px; border-radius: 4px;
  background: rgba(0, 30, 70, 0.6); color: #446688;
  border: 1px solid rgba(0, 60, 140, 0.3);
  display: flex; align-items: center; gap: 4px;
}
.bias-dot { width: 5px; height: 5px; border-radius: 50%; }
.faction-chip.bull .bias-dot { background: #00ee77; }
.faction-chip.bear .bias-dot { background: #ff4444; }
.faction-chip.neutral .bias-dot { background: #ffaa00; }

/* Macro notes */
.macro-notes {
  display: flex; gap: 8px; align-items: flex-start;
  padding: 7px 14px;
  border-bottom: 1px solid rgba(0, 60, 140, 0.2);
  background: rgba(0, 8, 24, 0.5);
  flex-shrink: 0;
}
.macro-label {
  font-size: 9px; color: #334455; text-transform: uppercase;
  letter-spacing: 0.1em; flex-shrink: 0; margin-top: 1px;
}
.macro-text { font-size: 10px; color: #5a7a8a; line-height: 1.5; }

/* Tabs */
.tabs {
  display: flex; border-bottom: 1px solid rgba(0, 60, 140, 0.3);
  flex-shrink: 0;
}
.tab {
  flex: 1; padding: 8px; background: transparent;
  border: none; color: #334455; font-size: 11px; font-family: inherit;
  cursor: pointer; transition: all 0.15s;
  border-right: 1px solid rgba(0, 60, 140, 0.2);
}
.tab:last-child { border-right: none; }
.tab:hover { background: rgba(0, 40, 100, 0.3); color: #88aacc; }
.tab.active { background: rgba(0, 50, 140, 0.4); color: #7ab8ff; font-weight: 600; }

/* Picks list */
.picks-list {
  flex: 1; overflow-y: auto; padding: 6px;
  display: flex; flex-direction: column; gap: 5px;
}

.pick-card {
  background: rgba(0, 12, 32, 0.8);
  border: 1px solid rgba(0, 70, 160, 0.25);
  border-radius: 6px; padding: 10px 12px;
  cursor: pointer; transition: border-color 0.15s;
}
.pick-card:hover { border-color: rgba(0, 110, 220, 0.5); }
.pick-card.expanded { border-color: rgba(0, 130, 255, 0.6); background: rgba(0, 18, 46, 0.9); }
.pick-card.manip-high   { border-left: 3px solid #ff2222; }
.pick-card.manip-medium { border-left: 3px solid #ffaa00; }
.pick-card.manip-low    { border-left: 3px solid #4488ff; }

.pick-top {
  display: flex; align-items: center; gap: 8px; margin-bottom: 6px;
}
.pick-rank { font-size: 10px; color: #334455; min-width: 18px; flex-shrink: 0; }

.pick-id {
  display: flex; flex-direction: column; gap: 1px; min-width: 90px; flex: 1;
}
.pick-ticker { font-size: 13px; font-weight: 700; color: #7ab8ff; line-height: 1.2; }
.pick-name   { font-size: 9px; color: #3a5a72; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 140px; }

.pick-price-block {
  display: flex; flex-direction: column; align-items: flex-end; gap: 1px; flex-shrink: 0;
}
.pick-price  { font-size: 13px; font-weight: 600; color: #ccdde8; }
.pick-change { font-size: 10px; font-weight: 600; }
.pick-change.pos { color: #00ee77; }
.pick-change.neg { color: #ff4444; }

.pick-sector-tag {
  font-size: 9px; color: #2a4a5a; background: rgba(0,50,80,0.4);
  padding: 1px 6px; border-radius: 3px; border: 1px solid rgba(0,70,100,0.3);
  white-space: nowrap;
}

.conf-bar-wrap { width: 60px; height: 4px; background: rgba(0,40,80,0.6); border-radius: 2px; overflow: hidden; }
.conf-bar { height: 100%; border-radius: 2px; transition: width 0.4s; }
.conf-pct { font-size: 11px; font-weight: 600; color: #aabbcc; min-width: 32px; text-align: right; }

.pick-direction {
  font-size: 10px; font-weight: 700; padding: 2px 7px;
  border-radius: 4px; letter-spacing: 0.05em;
}
.pick-direction.long  { background: rgba(0,200,80,0.15); color: #00ee77; border: 1px solid #00aa55; }
.pick-direction.short { background: rgba(220,0,0,0.15); color: #ff4444; border: 1px solid #aa2222; }

.pick-mid {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  font-size: 10px; color: #5a7a8a;
}
.pick-mid strong { color: #aabbcc; }
.pick-mid .green { color: #00ee77; }
.pick-mid .red   { color: #ff4444; }
.timeframe { color: #334455; }

.manip-badge {
  padding: 1px 7px; border-radius: 4px; font-size: 9px; font-weight: 700;
}
.manip-high   { background: rgba(220,0,0,0.2); color: #ff4444; }
.manip-medium { background: rgba(255,160,0,0.15); color: #ffaa00; }
.manip-low    { background: rgba(0,80,220,0.15); color: #4499ff; }

/* Expanded detail */
.pick-detail { margin-top: 10px; border-top: 1px solid rgba(0, 60, 140, 0.2); padding-top: 10px; }

.detail-section { margin-bottom: 8px; }
.detail-row { margin-bottom: 6px; display: flex; gap: 8px; align-items: flex-start; flex-wrap: wrap; }
.detail-label {
  font-size: 9px; text-transform: uppercase; letter-spacing: 0.1em;
  color: #334455; margin-bottom: 3px;
}
.detail-text { font-size: 11px; color: #8a9ab0; line-height: 1.5; }
.geo-angle { color: #6688aa; font-style: italic; }
.manip-label { color: #cc6600; }
.manip-text { color: #aa7700; }

.catalyst-chips { display: flex; gap: 4px; flex-wrap: wrap; }
.cat-chip {
  font-size: 9px; padding: 2px 7px; border-radius: 4px;
}
.cat-chip.green { background: rgba(0,200,80,0.12); color: #00cc66; border: 1px solid rgba(0,180,70,0.3); }
.cat-chip.red   { background: rgba(220,0,0,0.12); color: #cc3333; border: 1px solid rgba(200,0,0,0.3); }
.cat-chip.blue  { background: rgba(0,100,220,0.12); color: #4488ff; border: 1px solid rgba(0,80,200,0.3); }

.sparkline-wrap { margin-top: 10px; }
.sparkline { display: block; border-radius: 3px; background: rgba(0,10,28,0.5); }

/* Debates tab */
.debates-list { flex: 1; overflow-y: auto; padding: 8px; display: flex; flex-direction: column; gap: 8px; }
.debate-card {
  background: rgba(0, 12, 32, 0.7); border: 1px solid rgba(0, 60, 140, 0.25);
  border-radius: 6px; padding: 10px 12px;
}
.debate-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.round-badge {
  background: rgba(0, 70, 180, 0.3); color: #4488ff;
  padding: 1px 6px; border-radius: 4px; font-size: 10px;
}
.regime-tag {
  font-size: 9px; font-weight: 700; text-transform: uppercase;
  padding: 1px 6px; border-radius: 4px;
}
.regime-tag.bull { color: #00ee77; background: rgba(0,200,80,0.12); }
.regime-tag.bear { color: #ff4444; background: rgba(220,0,0,0.12); }
.regime-tag.uncertain { color: #ffaa00; background: rgba(255,160,0,0.12); }
.timestamp { font-size: 10px; color: #2a3a4a; margin-left: auto; }
.debate-body { font-size: 10px; color: #6a8a9a; line-height: 1.6; white-space: pre-wrap; max-height: 200px; overflow-y: auto; }

/* Empty state */
.empty-state {
  padding: 40px 20px; text-align: center; color: #2a3a4a;
  display: flex; flex-direction: column; align-items: center; gap: 8px;
}
.empty-icon { font-size: 28px; }
.empty-sub { font-size: 10px; color: #1a2a3a; }

/* Footer */
.footer {
  padding: 7px 16px; border-top: 1px solid rgba(0, 60, 140, 0.2);
  display: flex; justify-content: space-between; align-items: center;
  font-size: 10px; color: #334455; flex-shrink: 0;
}
.disclaimer { color: #2a3a2a; font-size: 9px; }

::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(0, 80, 180, 0.4); border-radius: 2px; }
</style>
