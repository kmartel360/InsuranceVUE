import { createApp } from 'vue'
import App from '@/App.vue'
import { registerPlugins } from '@core/utils/plugins'
import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

// Styles
import '@core/scss/template/index.scss'
import '@layouts/styles/index.scss'

// Fix for passive event listener warnings
// Make touch/wheel event listeners passive by default
const addEventListenerOriginal = EventTarget.prototype.addEventListener
EventTarget.prototype.addEventListener = function (
  type: string,
  listener: EventListenerOrEventListenerObject,
  options?: boolean | AddEventListenerOptions
): void {
  const passiveEvents = ['touchstart', 'touchmove', 'wheel', 'mousewheel']
  if (passiveEvents.includes(type)) {
    if (typeof options === 'object' && options.passive === undefined) {
      options.passive = true
    } else if (typeof options === 'undefined' || typeof options === 'boolean') {
      options = { capture: options || false, passive: true }
    }
  }
  return addEventListenerOriginal.call(this, type, listener, options)
}

// Configure axios globally
axios.defaults.baseURL = API_BASE_URL || ''

// Add auth token to all requests
axios.interceptors.request.use(
  config => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    
    // Add X-Operator header for audit logging
    const operator = localStorage.getItem('operator') || 'system'
    config.headers['X-Operator'] = operator
    
    return config
  },
  error => Promise.reject(error)
)

// Create vue app
const app = createApp(App)

// Register plugins
registerPlugins(app)

// Mount vue app
app.mount('#app')
