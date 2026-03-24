import axios from 'axios'

const BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001'

const api = axios.create({ baseURL: BASE, timeout: 30000 })

export const getStatus = () => api.get('/api/geo/status')
export const getGlobeData = () => api.get('/api/geo/globe')
export const getMarket = () => api.get('/api/geo/market')
export const getSwarm = () => api.get('/api/geo/swarm')
export const getDebates = () => api.get('/api/geo/debates')
export const getPredictions = () => api.get('/api/geo/predictions')
export const getPredictionHistory = (limit = 10) => api.get(`/api/geo/predictions/history?limit=${limit}`)
export const getNews = (category = null, limit = 50) => {
  const params = new URLSearchParams({ limit })
  if (category) params.set('category', category)
  return api.get(`/api/geo/news?${params}`)
}
export const postQuery = (question) => api.post('/api/geo/query', { question })
export const getStocks = () => api.get('/api/geo/stocks')
export const getStockDebates = () => api.get('/api/geo/stocks/debates')
export const getStockHistory = (limit = 5) => api.get(`/api/geo/stocks/history?limit=${limit}`)
export const getStockRaw = (ticker) => api.get(`/api/geo/stocks/raw?ticker=${ticker}`)

export function streamQuery(question, onToken, onDone, onError) {
  const url = `${BASE}/api/geo/query/stream?question=${encodeURIComponent(question)}`
  const es = new EventSource(url)
  es.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      if (data.done) {
        onDone && onDone()
        es.close()
      } else if (data.error) {
        onError && onError(data.error)
        es.close()
      } else if (data.token) {
        onToken && onToken(data.token)
      }
    } catch (e) {
      onError && onError(e.message)
      es.close()
    }
  }
  es.onerror = () => {
    onError && onError('Connection error')
    es.close()
  }
  return () => es.close()
}
