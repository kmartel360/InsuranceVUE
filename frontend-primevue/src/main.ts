// build: 2026.08.06-r1
import { createApp } from "vue";
import { createPinia } from "pinia";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import ConfirmationService from "primevue/confirmationservice";
import Tooltip from "primevue/tooltip";
import VueApexCharts from "vue3-apexcharts";
// PrimeVue v4 components not handled by PrimeVueResolver (which still maps v3 names)
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import ToggleSwitch from "primevue/toggleswitch";
import { AppTheme } from "@/plugins/theme";
import { hideSplashScreen, registerAndroidBackButton } from "@/composables/useCapacitor";
import { useTheme } from "@/composables/useTheme";

import App from "./App.vue";
import router from "./router";
import "./assets/main.css";
import { showApiError } from "@/utils/globalErrorHandler";

const app = createApp(App);

app.config.errorHandler = (err, _instance, info) => {
  const message = err instanceof Error ? err.message : String(err);
  console.error("[Vue errorHandler]", info, err);
  showApiError(undefined, window.location.pathname, `${message} (${info})`);
};

window.addEventListener("error", (event) => {
  const message = event.message || "Unexpected runtime error";
  if (message.includes("ResizeObserver loop")) return;
  console.error("[window.error]", message, event.error);
});

window.addEventListener("unhandledrejection", (event) => {
  const reason = event.reason;
  // Axios API rejections are already handled by the response interceptor
  if (reason && typeof reason === "object" && ("isAxiosError" in reason || "type" in reason)) {
    return;
  }
  const message = reason instanceof Error ? reason.message : String(reason ?? "Unhandled rejection");
  console.error("[window.unhandledrejection]", reason);
  showApiError(undefined, window.location.pathname, message);
});

app.use(createPinia());
app.use(router);

app.use(PrimeVue, {
  theme: {
    preset: AppTheme,
    options: {
      prefix: "p",
      darkModeSelector: ".app-dark",
      cssLayer: {
        name: "primevue",
        order: "theme, base, primevue",
      },
    },
  },
});

app.use(ToastService);
app.use(ConfirmationService);
app.use(VueApexCharts);
app.directive("tooltip", Tooltip);

// Register PrimeVue v4 components globally (resolver doesn't handle v4 renames)
app.component("Tabs", Tabs);
app.component("TabList", TabList);
app.component("Tab", Tab);
app.component("TabPanels", TabPanels);
app.component("TabPanel", TabPanel);
app.component("Select", Select);
app.component("DatePicker", DatePicker);
app.component("ToggleSwitch", ToggleSwitch);

app.mount("#app");

// Restore saved theme preference (applies .app-dark to <html> if needed)
useTheme();

// Wire Android hardware/gesture back button when running inside Capacitor
void registerAndroidBackButton(router);

// Hide splash screen once app is mounted
void hideSplashScreen();
