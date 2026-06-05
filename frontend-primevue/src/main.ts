import { createApp } from 'vue'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import ConfirmationService from 'primevue/confirmationservice'
import Tooltip from 'primevue/tooltip'
import VueApexCharts from 'vue3-apexcharts'
import { AppTheme } from '@/plugins/theme'
import { hideSplashScreen, setStatusBarLight } from '@/composables/useCapacitor'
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

app.mount('#app')

// Restore saved theme preference (applies .app-dark to <html> if needed)
useTheme()

// Hide splash screen and set status bar once app is mounted
setStatusBarLight()
hideSplashScreen()
