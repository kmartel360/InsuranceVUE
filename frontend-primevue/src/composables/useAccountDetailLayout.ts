import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";

export type AccountDetailLayout = "classic" | "new";

const STORAGE_KEY = "icm_account_detail_layout";

function isValidLayout(value: unknown): value is AccountDetailLayout {
  return value === "classic" || value === "new";
}

function readStoredLayout(): AccountDetailLayout {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return isValidLayout(raw) ? raw : "classic";
  } catch {
    return "classic";
  }
}

function writeStoredLayout(mode: AccountDetailLayout): void {
  try {
    localStorage.setItem(STORAGE_KEY, mode);
  } catch {
    // Ignore storage failures in restricted browsing contexts.
  }
}

export function useAccountDetailLayout() {
  const route = useRoute();

  const initialFromQuery = route.query.layout;
  const layoutMode = ref<AccountDetailLayout>(
    isValidLayout(initialFromQuery) ? initialFromQuery : readStoredLayout(),
  );

  if (isValidLayout(initialFromQuery)) {
    writeStoredLayout(initialFromQuery);
  }

  watch(
    () => route.query.layout,
    (next) => {
      if (isValidLayout(next)) {
        layoutMode.value = next;
        writeStoredLayout(next);
      }
    },
  );

  const isNewLayout = computed(() => layoutMode.value === "new");

  function setLayoutMode(mode: AccountDetailLayout) {
    layoutMode.value = mode;
    writeStoredLayout(mode);
  }

  return {
    layoutMode,
    isNewLayout,
    setLayoutMode,
  };
}
