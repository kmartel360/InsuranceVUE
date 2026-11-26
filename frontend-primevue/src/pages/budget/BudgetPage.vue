<template>
  <div class="p-4 sm:p-6 space-y-4">
    <!-- Header -->
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Budget &amp; Tax</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Track monthly cash flow, remaining budget, debt payoff, and Ontario tax estimates
        </p>
      </div>
    </div>

    <Message v-if="earningsError" severity="warn" :closable="false">
      {{ earningsError }}
    </Message>

    <Tabs :value="activeTab" @update:value="onTabChange">
      <TabList>
        <Tab value="budget">
          <span class="inline-flex items-center gap-1.5">
            <i class="pi pi-wallet text-xs" />
            Budget
          </span>
        </Tab>
        <Tab value="debt">
          <span class="inline-flex items-center gap-1.5">
            <i class="pi pi-credit-card text-xs" />
            Debt Payoff
          </span>
        </Tab>
        <Tab value="tax">
          <span class="inline-flex items-center gap-1.5">
            <i class="pi pi-calculator text-xs" />
            Tax Estimator
          </span>
        </Tab>
      </TabList>

      <TabPanels>
        <TabPanel value="budget">
          <div class="pt-3">
            <BudgetWorkspace
              :budgets="budgets"
              :earnings-monthly="earningsMonthly"
              :loading="loadingBudgets"
              :year="selectedYear"
              :month="selectedMonth"
              :period-mode="periodMode"
              :year-options="yearOptions"
              :tax-category-options="taxCategoryOptions"
              :tax-set-aside-enabled="taxSetAsideEnabled"
              :tax-set-aside-pct="taxSetAsidePct"
              @update:year="onYearChange"
              @update:month="selectedMonth = $event"
              @update:period-mode="periodMode = $event"
              @update:tax-set-aside-enabled="taxSetAsideEnabled = $event"
              @update:tax-set-aside-pct="taxSetAsidePct = $event"
              @reload="loadBudgets"
              @patched="onBudgetPatched"
              @open-tax-estimator="onTabChange('tax')"
            />
          </div>
        </TabPanel>

        <TabPanel value="debt">
          <div class="pt-3">
            <DebtPayoffPanel
              :debts="debts"
              :budget-surplus="monthlyBudgetSurplus"
              @reload="loadDebts"
            />
          </div>
        </TabPanel>

        <TabPanel value="tax">
          <div class="pt-3">
            <TaxEstimatorPage v-if="activeTab === 'tax'" />
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, getCurrentInstance, onMounted, ref, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Message from "primevue/message";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import {
  budgetApi,
  debtApi,
  type Budget,
  type Debt,
  type TaxCategoryOption,
} from "@/services/budgetApi";
import {
  policyRewriteAnalyticsApi,
  type RewriteEarningsMonthly,
} from "@/services/policyRewriteAnalyticsApi";
import { computeBudgetCashFlow, type BudgetPeriodMode } from "./budgetMath";
import BudgetWorkspace from "./components/BudgetWorkspace.vue";
import DebtPayoffPanel from "./components/DebtPayoffPanel.vue";

const TaxEstimatorPage = defineAsyncComponent(
  () => import("@/pages/tax/TaxEstimatorPage.vue"),
);

type BudgetTab = "budget" | "debt" | "tax";
const VALID_TABS: BudgetTab[] = ["budget", "debt", "tax"];
const TAX_SET_ASIDE_STORAGE_KEY = "icm_budget_tax_set_aside";

const CURRENT_YEAR = new Date().getFullYear();
const yearOptions = Array.from({ length: 6 }, (_, i) => CURRENT_YEAR - 2 + i);

const toast = useToast();

// Access vue-router safely so shallowMount unit tests without a router plugin still work cleanly.
const instance = getCurrentInstance();
const router = instance?.appContext.config.globalProperties.$router as
  | { replace: (to: { query: Record<string, string> }) => Promise<unknown> }
  | undefined;
const route = computed(
  () =>
    instance?.appContext.config.globalProperties.$route as
      | { query?: Record<string, unknown> }
      | undefined,
);

function parseTab(raw: unknown): BudgetTab {
  if (typeof raw === "string" && VALID_TABS.includes(raw as BudgetTab)) {
    return raw as BudgetTab;
  }
  return "budget";
}

function loadTaxSetAsidePrefs(): { enabled: boolean; pct: number } {
  try {
    const raw = localStorage.getItem(TAX_SET_ASIDE_STORAGE_KEY);
    if (!raw) return { enabled: false, pct: 25 };
    const parsed = JSON.parse(raw) as { enabled?: unknown; pct?: unknown };
    const pct = Number(parsed.pct);
    return {
      enabled: Boolean(parsed.enabled),
      pct: Number.isFinite(pct) && pct >= 0 && pct <= 60 ? pct : 25,
    };
  } catch {
    return { enabled: false, pct: 25 };
  }
}

const initialTaxPrefs = loadTaxSetAsidePrefs();

const activeTab = ref<BudgetTab>(parseTab(route.value?.query?.tab));
const selectedYear = ref(CURRENT_YEAR);
const selectedMonth = ref(new Date().getMonth() + 1);
const periodMode = ref<BudgetPeriodMode>("month");
const taxSetAsideEnabled = ref(initialTaxPrefs.enabled);
const taxSetAsidePct = ref(initialTaxPrefs.pct);

const budgets = ref<Budget[]>([]);
const loadingBudgets = ref(false);
const earningsMonthly = ref<RewriteEarningsMonthly[]>([]);
const earningsError = ref("");
const taxCategoryOptions = ref<TaxCategoryOption[]>([]);
const debts = ref<Debt[]>([]);

watch([taxSetAsideEnabled, taxSetAsidePct], ([enabled, pct]) => {
  try {
    localStorage.setItem(TAX_SET_ASIDE_STORAGE_KEY, JSON.stringify({ enabled, pct }));
  } catch {
    /* ignore storage failures */
  }
});

watch(
  () => route.value?.query?.tab,
  (raw) => {
    if (raw !== undefined) {
      activeTab.value = parseTab(raw);
    }
  },
);

function onTabChange(next: string | number) {
  const tab = parseTab(next);
  activeTab.value = tab;
  if (router) {
    const query: Record<string, string> = tab === "budget" ? {} : { tab };
    void router.replace({ query });
  }
}

const monthlyBudgetSurplus = computed(() => {
  const flow = computeBudgetCashFlow({
    budgets: budgets.value,
    earningsMonthly: earningsMonthly.value,
    year: selectedYear.value,
    month: selectedMonth.value,
    mode: "month",
    taxSetAsideEnabled: taxSetAsideEnabled.value,
    taxSetAsidePct: taxSetAsidePct.value,
  });
  return Math.max(0, flow.remainingAfterBudget);
});

function normalizeBudget(raw: Budget & { monthly?: Budget["monthly_amounts"] }): Budget {
  return {
    ...raw,
    budget_type: raw.budget_type ?? "expense",
    monthly_amounts: raw.monthly_amounts ?? raw.monthly ?? [],
  };
}

async function loadEarnings() {
  earningsError.value = "";
  try {
    const res = await policyRewriteAnalyticsApi.getEarnings(selectedYear.value);
    earningsMonthly.value = res.monthly;
  } catch {
    earningsError.value =
      "Commission income could not be refreshed. Budget actuals may be out of date.";
  }
}

async function loadBudgets() {
  loadingBudgets.value = true;
  try {
    const res = await budgetApi.getAll({ include_monthly: true });
    const raw = (res.data as unknown as { data?: Budget[] })?.data ?? res.data ?? [];
    budgets.value = (Array.isArray(raw) ? raw : []).map((b) =>
      normalizeBudget(b as Budget & { monthly?: Budget["monthly_amounts"] }),
    );
    await loadEarnings();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load budgets.",
      life: 3000,
    });
  } finally {
    loadingBudgets.value = false;
  }
}

async function loadTaxCategories() {
  try {
    const res = await budgetApi.getTaxCategories();
    taxCategoryOptions.value = res.data ?? [];
  } catch {
    /* non-critical */
  }
}

async function loadDebts() {
  try {
    const res = await debtApi.list();
    debts.value = (res.data ?? []).map((d) => ({
      ...d,
      balance: Number(d.balance),
      interest_rate: Number(d.interest_rate),
      minimum_payment: Number(d.minimum_payment),
      credit_limit:
        d.credit_limit !== null && d.credit_limit !== undefined ? Number(d.credit_limit) : null,
    }));
  } catch {
    /* non-critical */
  }
}

function onYearChange(nextYear: number) {
  if (nextYear === selectedYear.value) return;
  selectedYear.value = nextYear;
  void loadEarnings();
}

function onBudgetPatched(updated: Budget) {
  const normalized = normalizeBudget(updated as Budget & { monthly?: Budget["monthly_amounts"] });
  const idx = budgets.value.findIndex((b) => b.id === normalized.id);
  if (idx !== -1) {
    budgets.value = [
      ...budgets.value.slice(0, idx),
      normalized,
      ...budgets.value.slice(idx + 1),
    ];
  } else {
    void loadBudgets();
  }
}

onMounted(async () => {
  await Promise.all([loadBudgets(), loadTaxCategories(), loadDebts()]);
});

defineExpose({
  selectedYear,
  earningsMonthly,
  earningsError,
  loadEarnings,
});
</script>
