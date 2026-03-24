<template>
  <div class="ticker-bar" :class="{ night: nightMode }">
    <div class="ticker-track" ref="track">
      <div class="ticker-items" :style="{ animationDuration: tickerDuration + 's' }">
        <template v-for="item in displayItems" :key="item.key">
          <span class="ticker-item" :class="item.cls">
            <span class="ticker-symbol">{{ item.symbol }}</span>
            <span class="ticker-price">{{ item.price }}</span>
            <span class="ticker-change">{{ item.change }}</span>
          </span>
          <span class="divider">&#x2502;</span>
        </template>
        <!-- Duplicate for seamless loop -->
        <template v-for="item in displayItems" :key="'dup-' + item.key">
          <span class="ticker-item" :class="item.cls">
            <span class="ticker-symbol">{{ item.symbol }}</span>
            <span class="ticker-price">{{ item.price }}</span>
            <span class="ticker-change">{{ item.change }}</span>
          </span>
          <span class="divider">&#x2502;</span>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  market: { type: Object, default: () => ({}) },
  crypto: { type: Object, default: () => ({}) },
  nightMode: { type: Boolean, default: false },
})

const displayItems = computed(() => {
  const items = []

  for (const [symbol, data] of Object.entries(props.market)) {
    const change = data.change_pct ?? 0
    const sign = change >= 0 ? '+' : ''
    items.push({
      key: symbol,
      symbol,
      price: formatPrice(data.price),
      change: `${sign}${change.toFixed(2)}%`,
      cls: change >= 0 ? 'up' : 'down',
    })
  }

  for (const [coin, data] of Object.entries(props.crypto)) {
    const change = data.change_24h ?? 0
    const sign = change >= 0 ? '+' : ''
    items.push({
      key: coin,
      symbol: coin.toUpperCase(),
      price: `$${data.price?.toLocaleString(undefined, { maximumFractionDigits: 0 })}`,
      change: `${sign}${change.toFixed(1)}%`,
      cls: change >= 0 ? 'up' : 'down',
    })
  }

  return items
})

const tickerDuration = computed(() => Math.max(20, displayItems.value.length * 3))

function formatPrice(price) {
  if (!price) return 'N/A'
  if (price >= 1000) return price.toLocaleString(undefined, { maximumFractionDigits: 0 })
  return price.toFixed(4)
}
</script>

<style scoped>
.ticker-bar {
  width: 100%;
  height: 28px;
  background: rgba(0, 8, 22, 0.95);
  border-top: 1px solid rgba(0, 80, 180, 0.3);
  overflow: hidden;
  flex-shrink: 0;
}

.ticker-track {
  width: 100%;
  height: 100%;
  overflow: hidden;
}

.ticker-items {
  display: inline-flex;
  align-items: center;
  height: 100%;
  white-space: nowrap;
  animation: scroll linear infinite;
}

@keyframes scroll {
  from { transform: translateX(0); }
  to { transform: translateX(-50%); }
}

.ticker-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 0 8px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
}

.ticker-symbol {
  color: #6688aa;
  font-weight: 600;
}

.ticker-price {
  color: #aabbcc;
}

.ticker-item.up .ticker-change { color: #00cc66; }
.ticker-item.down .ticker-change { color: #ff4444; }

.divider {
  color: rgba(0, 80, 180, 0.3);
  font-size: 10px;
}
</style>
