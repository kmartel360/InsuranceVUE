import { createApp } from 'vue'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import ConfirmationService from 'primevue/confirmationservice'
import Tooltip from 'primevue/tooltip'
import VueApexCharts from 'vue3-apexcharts'
// Tabs family — PrimeVueResolver only handles 'tabs'/'tab', not tablist/tabpanels
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import { AppTheme } from '@/plugins/theme'
import { hideSplashScreen } from '@/composables/useCapacitor'
import { useTheme } from '@/composables/useTheme'

import App from './App.vue'
import router from './router'
import './assets/main.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.use(PrimeVue, {
  theme: {
    preset: AppTheme,
    options: {
      prefix: 'p',
      darkModeSelector: '.app-dark',
      cssLayer: {
        name: 'primevue',
        order: 'theme, base, primevue',
      },
    },
  },
})

app.use(ToastService)
app.use(ConfirmationService)
app.use(VueApexCharts)
app.directive('tooltip', Tooltip)

// Register Tabs family globally (resolver doesn't handle tablist/tabpanels)
app.component('Tabs', Tabs)
app.component('TabList', TabList)
app.component('Tab', Tab)
app.component('TabPanels', TabPanels)
app.component('TabPanel', TabPanel)

app.mount('#app')

// Restore saved theme preference (applies .app-dark to <html> if needed)
useTheme()

// Hide splash screen once app is mounted
hideSplashScreen()
