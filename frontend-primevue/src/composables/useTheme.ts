/**
 * useTheme — dark/light mode toggle backed by localStorage.
 * Syncs the `.app-dark` class on <html> which drives both PrimeVue
 * (darkModeSelector: '.app-dark') and Tailwind (@custom-variant dark).
 */
import { computed } from "vue";
import { useColorMode } from "@vueuse/core";

export type ColorMode = "light" | "dark" | "auto";

const mode = useColorMode({
  selector: "html",
  attribute: "class",
  storageKey: "im-color-mode",
  modes: {
    light: "",
    dark: "app-dark",
  },
});

export function useTheme() {
  const isDark = computed(
    () =>
      mode.value === "dark" ||
      (mode.value === "auto" && window.matchMedia("(prefers-color-scheme: dark)").matches),
  );

  function toggle() {
    mode.value = isDark.value ? "light" : "dark";
  }

  function setMode(m: ColorMode) {
    mode.value = m;
  }

  return { mode, isDark, toggle, setMode };
}
