<template>
  <div class="panel" :class="{ night: nightMode }">
    <div class="panel-header">
      <div class="header-left">
        <span class="panel-icon">&#x1F9E0;</span>
        <span class="panel-title">Swarm Debates</span>
        <span class="badge">{{ debates.length }}</span>
      </div>
      <div class="header-right">
        <span class="round-label">Round {{ swarmRound }}</span>
        <span class="status-dot" :class="{ active: swarmRunning }" />
      </div>
    </div>

    <div class="faction-consensus" v-if="Object.keys(factionConsensus).length">
      <div class="section-label">Faction Stances</div>
      <div class="faction-list">
        <div
          v-for="(stance, faction) in factionConsensus"
          :key="faction"
          class="faction-item"
        >
          <span class="faction-name">{{ faction }}</span>
          <span class="faction-stance">{{ stance }}</span>
        </div>
      </div>
    </div>

    <div class="debate-feed">
      <div class="section-label">Live Debates</div>
      <div
        v-for="debate in debates"
        :key="debate.round"
        class="debate-card"
        :class="{ expanded: expandedDebate === debate.round }"
        @click="toggleDebate(debate.round)"
      >
        <div class="debate-header">
          <span class="round-badge">R{{ debate.round }}</span>
          <span class="debate-topic">{{ debate.topic }}</span>
          <span class="timestamp">{{ formatTime(debate.timestamp) }}</span>
        </div>
        <div class="debate-agents" v-if="debate.agents_involved?.length">
          <span
            v-for="agent in debate.agents_involved.slice(0, 4)"
            :key="agent"
            class="agent-chip"
          >{{ agent }}</span>
          <span v-if="debate.agents_involved.length > 4" class="agent-chip more">
            +{{ debate.agents_involved.length - 4 }}
          </span>
        </div>
        <div v-if="expandedDebate === debate.round" class="debate-transcript">
          {{ debate.transcript }}
        </div>
      </div>

      <div v-if="debates.length === 0" class="empty-state">
        Waiting for first debate round...
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  debates: { type: Array, default: () => [] },
  factionConsensus: { type: Object, default: () => ({}) },
  swarmRound: { type: Number, default: 0 },
  swarmRunning: { type: Boolean, default: false },
  nightMode: { type: Boolean, default: false },
})

const expandedDebate = ref(null)

function toggleDebate(round) {
  expandedDebate.value = expandedDebate.value === round ? null : round
}

function formatTime(iso) {
  if (!iso) return ''
  try {
    const d = new Date(iso)
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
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
}

.header-left, .header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel-icon { font-size: 16px; }
.panel-title { font-size: 13px; font-weight: 600; color: #7ab8ff; }

.badge {
  background: rgba(0, 100, 255, 0.3);
  color: #7ab8ff;
  padding: 2px 7px;
  border-radius: 10px;
  font-size: 10px;
}

.round-label { font-size: 11px; color: #556677; }

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #334;
}
.status-dot.active {
  background: #00dd88;
  box-shadow: 0 0 6px #00dd88;
  animation: pulse 2s infinite;
}
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.section-label {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: #446688;
  padding: 10px 16px 4px;
}

.faction-consensus {
  border-bottom: 1px solid rgba(0, 100, 200, 0.2);
  max-height: 160px;
  overflow-y: auto;
}

.faction-list {
  padding: 4px 12px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.faction-item {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  font-size: 11px;
}

.faction-name {
  flex-shrink: 0;
  color: #5599dd;
  font-weight: 600;
  min-width: 120px;
}

.faction-stance {
  color: #8a9ab0;
  line-height: 1.4;
}

.debate-feed {
  flex: 1;
  overflow-y: auto;
  padding-bottom: 10px;
}

.debate-card {
  margin: 4px 12px;
  padding: 10px 12px;
  background: rgba(0, 20, 50, 0.6);
  border: 1px solid rgba(0, 80, 180, 0.25);
  border-radius: 6px;
  cursor: pointer;
  transition: border-color 0.2s;
}

.debate-card:hover {
  border-color: rgba(0, 120, 255, 0.5);
}

.debate-card.expanded {
  border-color: rgba(0, 120, 255, 0.6);
  background: rgba(0, 30, 70, 0.8);
}

.debate-header {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex-wrap: wrap;
}

.round-badge {
  background: rgba(0, 80, 200, 0.4);
  color: #5599ff;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 10px;
  flex-shrink: 0;
}

.debate-topic {
  flex: 1;
  color: #ccd8e8;
  line-height: 1.4;
  font-size: 11px;
}

.timestamp {
  font-size: 10px;
  color: #3a4a5a;
  flex-shrink: 0;
}

.debate-agents {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;
}

.agent-chip {
  background: rgba(0, 60, 140, 0.4);
  color: #6688aa;
  padding: 1px 7px;
  border-radius: 4px;
  font-size: 10px;
}

.agent-chip.more {
  background: rgba(60, 60, 60, 0.4);
  color: #556677;
}

.debate-transcript {
  margin-top: 10px;
  padding: 10px;
  background: rgba(0, 10, 30, 0.6);
  border-radius: 4px;
  color: #8a9ab0;
  white-space: pre-wrap;
  line-height: 1.6;
  font-size: 11px;
  max-height: 300px;
  overflow-y: auto;
}

.empty-state {
  padding: 40px 16px;
  text-align: center;
  color: #2a3a4a;
  font-style: italic;
}

/* Scrollbars */
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(0, 80, 180, 0.4); border-radius: 2px; }
</style>
