import { createApp } from 'vue'
import App from '@/App.vue'
import { registerPlugins } from '@core/utils/plugins'
import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

// Styles
import '@core/scss/template/index.scss'
import '@layouts/styles/index.scss'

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
