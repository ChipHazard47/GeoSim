<template>
  <div class="panel" :class="{ night: nightMode }">
    <div class="panel-header">
      <div class="header-left">
        <span class="panel-icon">&#x1F4AC;</span>
        <span class="panel-title">Oracle Query</span>
      </div>
    </div>

    <div class="query-area">
      <div class="query-examples">
        <div class="ex-label">Example queries:</div>
        <button
          v-for="ex in examples"
          :key="ex"
          class="ex-btn"
          @click="question = ex"
        >{{ ex }}</button>
      </div>

      <div class="input-row">
        <textarea
          v-model="question"
          class="query-input"
          placeholder="Ask any geopolitical prediction... e.g. 'What happens if China invades Taiwan in the next 6 months?'"
          rows="3"
          @keydown.ctrl.enter="submit"
        />
        <button
          class="submit-btn"
          :class="{ loading: isLoading }"
          :disabled="isLoading || !question.trim()"
          @click="submit"
        >
          <span v-if="!isLoading">&#x25B6; Ask</span>
          <span v-else class="spinner">&#x25CC;</span>
        </button>
      </div>
      <div class="hint">Ctrl+Enter to submit</div>
    </div>

    <div class="response-area" v-if="response || isLoading">
      <div class="response-header">
        <span class="response-label">Oracle Response</span>
        <button v-if="response" class="copy-btn" @click="copyResponse">&#x1F4CB; Copy</button>
      </div>
      <div class="response-text" ref="responseEl">
        <span v-if="response">{{ response }}</span>
        <span v-else class="thinking">Oracle is thinking<span class="dots" /></span>
      </div>
    </div>

    <div class="history-area" v-if="history.length">
      <div class="section-label">Recent Queries</div>
      <div
        v-for="(item, i) in history.slice().reverse()"
        :key="i"
        class="history-item"
        @click="restoreHistory(item)"
      >
        <div class="hist-question">{{ item.question }}</div>
        <div class="hist-time">{{ formatRelative(item.timestamp) }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { streamQuery } from '../api/geo.js'

const props = defineProps({
  nightMode: { type: Boolean, default: false },
})

const question = ref('')
const response = ref('')
const isLoading = ref(false)
const history = ref([])
const responseEl = ref(null)

const examples = [
  'Will the US-China trade war escalate in the next month?',
  'What is the most likely geopolitical black swan in 2025?',
  'How will the Russia-Ukraine conflict evolve in the next year?',
  'Which emerging markets are at highest risk of currency crisis?',
  'What technology will most disrupt global power balance in 5 years?',
]

let stopStream = null

function submit() {
  if (!question.value.trim() || isLoading.value) return

  // Stop any ongoing stream
  if (stopStream) stopStream()

  const q = question.value.trim()
  response.value = ''
  isLoading.value = true

  stopStream = streamQuery(
    q,
    (token) => {
      response.value += token
      // Auto-scroll
      if (responseEl.value) {
        responseEl.value.scrollTop = responseEl.value.scrollHeight
      }
    },
    () => {
      isLoading.value = false
      history.value.push({
        question: q,
        answer: response.value,
        timestamp: new Date().toISOString(),
      })
      if (history.value.length > 10) history.value.shift()
    },
    (err) => {
      isLoading.value = false
      response.value += `\n[Error: ${err}]`
    }
  )
}

function copyResponse() {
  navigator.clipboard.writeText(response.value).catch(() => {})
}

function restoreHistory(item) {
  question.value = item.question
  response.value = item.answer
}

function formatRelative(iso) {
  if (!iso) return ''
  try {
    const diff = Date.now() - new Date(iso).getTime()
    const mins = Math.floor(diff / 60000)
    if (mins < 1) return 'just now'
    if (mins < 60) return `${mins}m ago`
    return `${Math.floor(mins / 60)}h ago`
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

.header-left { display: flex; align-items: center; gap: 8px; }
.panel-icon { font-size: 16px; }
.panel-title { font-size: 13px; font-weight: 600; color: #7ab8ff; }

.query-area {
  padding: 14px;
  border-bottom: 1px solid rgba(0, 80, 180, 0.2);
  flex-shrink: 0;
}

.query-examples {
  margin-bottom: 10px;
}

.ex-label {
  font-size: 10px;
  color: #334455;
  margin-bottom: 6px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.ex-btn {
  display: block;
  width: 100%;
  text-align: left;
  background: rgba(0, 20, 50, 0.6);
  border: 1px solid rgba(0, 60, 140, 0.3);
  color: #5577aa;
  padding: 5px 10px;
  border-radius: 4px;
  font-size: 10px;
  font-family: inherit;
  cursor: pointer;
  margin-bottom: 4px;
  transition: all 0.15s;
}
.ex-btn:hover {
  border-color: rgba(0, 100, 220, 0.5);
  color: #88aacc;
  background: rgba(0, 30, 70, 0.8);
}

.input-row {
  display: flex;
  gap: 8px;
}

.query-input {
  flex: 1;
  background: rgba(0, 15, 40, 0.8);
  border: 1px solid rgba(0, 80, 180, 0.4);
  border-radius: 6px;
  color: #ccd8e8;
  padding: 10px 12px;
  font-family: inherit;
  font-size: 12px;
  resize: vertical;
  min-height: 64px;
  outline: none;
  transition: border-color 0.2s;
}
.query-input:focus {
  border-color: rgba(0, 130, 255, 0.7);
}
.query-input::placeholder { color: #2a3a4a; }

.submit-btn {
  background: rgba(0, 80, 200, 0.5);
  border: 1px solid rgba(0, 120, 255, 0.5);
  color: #7ab8ff;
  padding: 10px 18px;
  border-radius: 6px;
  font-size: 12px;
  font-family: inherit;
  cursor: pointer;
  transition: all 0.2s;
  align-self: flex-end;
  white-space: nowrap;
}
.submit-btn:hover:not(:disabled) {
  background: rgba(0, 100, 240, 0.6);
  border-color: #0088ff;
}
.submit-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.submit-btn.loading {
  animation: rotate 1s linear infinite;
}

@keyframes rotate {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.spinner { display: inline-block; animation: rotate 1s linear infinite; }
.hint { font-size: 10px; color: #223344; margin-top: 6px; }

.response-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-height: 0;
}

.response-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 14px;
  border-bottom: 1px solid rgba(0, 80, 180, 0.2);
  flex-shrink: 0;
}

.response-label {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: #446688;
}

.copy-btn {
  background: transparent;
  border: 1px solid rgba(0, 80, 180, 0.3);
  color: #446688;
  padding: 3px 8px;
  border-radius: 4px;
  font-size: 10px;
  cursor: pointer;
  transition: all 0.15s;
}
.copy-btn:hover { border-color: #0088ff; color: #88aacc; }

.response-text {
  flex: 1;
  overflow-y: auto;
  padding: 14px;
  color: #b0c8d8;
  line-height: 1.7;
  white-space: pre-wrap;
  font-size: 12px;
}

.thinking { color: #334455; font-style: italic; }

.dots::after {
  content: '...';
  animation: dots 1.5s infinite;
}

@keyframes dots {
  0%, 33% { content: '.'; }
  34%, 66% { content: '..'; }
  67%, 100% { content: '...'; }
}

.history-area {
  border-top: 1px solid rgba(0, 80, 180, 0.2);
  max-height: 150px;
  overflow-y: auto;
  flex-shrink: 0;
}

.section-label {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: #334455;
  padding: 8px 14px 4px;
}

.history-item {
  padding: 7px 14px;
  border-bottom: 1px solid rgba(0, 40, 80, 0.3);
  cursor: pointer;
  transition: background 0.15s;
}
.history-item:hover { background: rgba(0, 30, 70, 0.5); }

.hist-question { color: #5577aa; font-size: 11px; }
.hist-time { color: #2a3a4a; font-size: 10px; margin-top: 2px; }

::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(0, 80, 180, 0.4); border-radius: 2px; }
</style>
