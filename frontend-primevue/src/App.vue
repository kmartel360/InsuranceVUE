<template>
  <RouterView />
  <ApiErrorDialog />
</template>

<script setup lang="ts">
import { onMounted } from "vue";
import ApiErrorDialog from "@/components/ApiErrorDialog.vue";
import { useTheme } from "@/composables/useTheme";
import { setStatusBarLight, setStatusBarDark } from "@/composables/useCapacitor";

// Apply correct status bar colour once the Capacitor bridge is ready
onMounted(() => {
  const { isDark } = useTheme();
  if (isDark.value) setStatusBarDark();
  else setStatusBarLight();
});
</script>
