<template>
  <div class="panel" :class="{ night: nightMode }">
    <div class="panel-header">
      <div class="header-left">
        <span class="panel-icon">&#x1F52E;</span>
        <span class="panel-title">Predictions</span>
      </div>
      <div class="header-right">
        <span v-if="predictions.generated_at" class="gen-time">
          Updated {{ formatRelative(predictions.generated_at) }}
        </span>
        <span v-else class="gen-time loading">Generating...</span>
      </div>
    </div>

    <!-- Time horizon tabs -->
    <div class="horizon-tabs">
      <button
        v-for="h in horizons"
        :key="h.key"
        :class="['horizon-tab', { active: activeHorizon === h.key }]"
        @click="activeHorizon = h.key"
      >
        {{ h.label }}
      </button>
    </div>

    <!-- Predictions list -->
    <div class="pred-list">
      <div
        v-for="(pred, i) in activePredictions"
        :key="i"
        class="pred-card"
        :class="categoryClass(pred.category)"
      >
        <div class="pred-header">
          <span class="pred-category">{{ pred.category?.toUpperCase() }}</span>
          <span class="pred-regions">{{ (pred.regions || []).join(' · ') }}</span>
          <div class="prob-bar-wrap">
            <div class="prob-bar" :style="{ width: (pred.probability || 0) + '%', background: probColor(pred.probability) }" />
            <span class="prob-label">{{ pred.probability }}%</span>
          </div>
        </div>
        <div class="pred-text">{{ pred.prediction }}</div>
        <div v-if="pred.rationale" class="pred-rationale">{{ pred.rationale }}</div>
      </div>

      <div v-if="activePredictions.length === 0" class="empty-state">
        <div class="empty-icon">&#x23F3;</div>
        <div>Predictions generating...</div>
        <div class="empty-sub">First cycle runs after data ingestion</div>
      </div>
    </div>

    <!-- Round indicator -->
    <div class="footer">
      <span>Round {{ predictions.round || 0 }}</span>
      <span>{{ activePredictions.length }} predictions</span>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  predictions: { type: Object, default: () => ({}) },
  nightMode: { type: Boolean, default: false },
})

const horizons = [
  { key: '1_week', label: '1 Week' },
  { key: '1_month', label: '1 Month' },
  { key: '1_year', label: '1 Year' },
  { key: '5_years', label: '5 Years' },
  { key: '10_years', label: '10 Years' },
]

const activeHorizon = ref('1_week')

const activePredictions = computed(() => {
  return props.predictions[activeHorizon.value] || []
})

function categoryClass(cat) {
  const map = {
    conflict: 'cat-conflict',
    politics: 'cat-politics',
    economics: 'cat-economics',
    technology: 'cat-technology',
    social: 'cat-social',
  }
  return map[cat] || ''
}

function probColor(prob) {
  if (!prob) return '#334455'
  if (prob >= 75) return '#ff4444'
  if (prob >= 50) return '#ffaa00'
  if (prob >= 25) return '#4488ff'
  return '#336655'
}

function formatRelative(iso) {
  if (!iso) return ''
  try {
    const diff = Date.now() - new Date(iso).getTime()
    const mins = Math.floor(diff / 60000)
    if (mins < 1) return 'just now'
    if (mins < 60) return `${mins}m ago`
    const hrs = Math.floor(mins / 60)
    if (hrs < 24) return `${hrs}h ago`
    return `${Math.floor(hrs / 24)}d ago`
  } catch {
    return ''
  }
}
</script>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: rgba(4, 12, 28, 0.95);
  color: #c8d8e8;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  overflow: hidden;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid rgba(0, 100, 200, 0.3);
  background: rgba(0, 30, 80, 0.5);
  flex-shrink: 0;
}

.header-left, .header-right { display: flex; align-items: center; gap: 8px; }
.panel-icon { font-size: 16px; }
.panel-title { font-size: 13px; font-weight: 600; color: #7ab8ff; }

.gen-time { font-size: 10px; color: #446688; }
.gen-time.loading { color: #ff9900; }

.horizon-tabs {
  display: flex;
  gap: 0;
  border-bottom: 1px solid rgba(0, 80, 180, 0.3);
  flex-shrink: 0;
}

.horizon-tab {
  flex: 1;
  padding: 8px 4px;
  background: transparent;
  border: none;
  border-right: 1px solid rgba(0, 80, 180, 0.2);
  color: #446688;
  font-size: 10px;
  font-family: inherit;
  cursor: pointer;
  transition: all 0.2s;
}
.horizon-tab:last-child { border-right: none; }
.horizon-tab:hover { background: rgba(0, 50, 120, 0.3); color: #88aacc; }
.horizon-tab.active {
  background: rgba(0, 60, 160, 0.4);
  color: #7ab8ff;
  font-weight: 600;
}

.pred-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pred-card {
  padding: 12px;
  background: rgba(0, 15, 40, 0.7);
  border-radius: 6px;
  border-left: 3px solid rgba(0, 80, 200, 0.5);
  transition: border-color 0.2s;
}

.cat-conflict { border-left-color: #cc2222; }
.cat-politics { border-left-color: #8855ff; }
.cat-economics { border-left-color: #ffaa00; }
.cat-technology { border-left-color: #00bbff; }
.cat-social { border-left-color: #00cc88; }

.pred-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.pred-category {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: #446688;
  background: rgba(0, 40, 80, 0.8);
  padding: 2px 6px;
  border-radius: 3px;
}

.pred-regions {
  font-size: 10px;
  color: #5577aa;
  flex: 1;
}

.prob-bar-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.prob-bar {
  height: 4px;
  border-radius: 2px;
  min-width: 2px;
  max-width: 60px;
  transition: width 0.4s;
}

.prob-label {
  font-size: 11px;
  font-weight: 600;
  color: #aabbcc;
  min-width: 28px;
  text-align: right;
}

.pred-text {
  color: #c8d8e8;
  line-height: 1.5;
  font-size: 12px;
  margin-bottom: 6px;
}

.pred-rationale {
  color: #5a7a8a;
  font-size: 10px;
  line-height: 1.4;
  font-style: italic;
}

.empty-state {
  padding: 40px 20px;
  text-align: center;
  color: #2a3a4a;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.empty-icon { font-size: 32px; }
.empty-sub { font-size: 10px; color: #1a2a3a; }

.footer {
  padding: 8px 16px;
  border-top: 1px solid rgba(0, 80, 180, 0.2);
  display: flex;
  justify-content: space-between;
  font-size: 10px;
  color: #334455;
  flex-shrink: 0;
}

::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(0, 80, 180, 0.4); border-radius: 2px; }
</style>
