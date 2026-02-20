import { createApp } from 'vue'
import { createPinia } from 'pinia'
// Import frappe-ui components directly to avoid barrel scanning lowlight/highlight.js
// (frappe-ui package.json exports block prevents deep 'frappe-ui/src/...' imports)
import Button from '../node_modules/frappe-ui/src/components/Button/Button.vue'
import Badge from '../node_modules/frappe-ui/src/components/Badge/Badge.vue'
import LoadingIndicator from '../node_modules/frappe-ui/src/components/LoadingIndicator.vue'
import Dialog from '../node_modules/frappe-ui/src/components/Dialog/Dialog.vue'
// frappe-ui base styles
import '../node_modules/frappe-ui/src/style.css'
import VueApexCharts from 'vue3-apexcharts'
import router from './router'
import App from './App.vue'
import './style.css'

const app = createApp(App)

// Register frappe-ui components globally
app.component('Button', Button)
app.component('Badge', Badge)
app.component('Spinner', LoadingIndicator)
app.component('Dialog', Dialog)

app.use(createPinia())
app.use(router)
app.component('VueApexCharts', VueApexCharts)

app.mount('#app')

