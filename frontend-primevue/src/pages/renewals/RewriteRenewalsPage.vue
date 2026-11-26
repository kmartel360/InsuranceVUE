<template>
  <div class="p-6 space-y-5">
    <div>
      <h2 class="text-xl font-semibold text-surface-900 m-0">Renewals</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">Pipeline view of upcoming policy renewals</p>
    </div>

    <div class="flex flex-wrap items-center gap-3">
      <SelectButton
        v-model="activeFilter"
        :options="filterOptions"
        option-label="label"
        option-value="value"
        @change="onFilterChange"
      />
      <div v-if="activeFilter === 'month'" class="flex items-center gap-2">
        <InputText v-model="selectedMonth" type="month" class="w-44" @change="loadRenewals" />
        <Button label="Load" icon="pi pi-search" size="small" @click="loadRenewals" />
      </div>
    </div>

    <div v-if="loading" class="space-y-4">
      <div class="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <Skeleton v-for="i in 5" :key="i" height="6rem" />
      </div>
      <Skeleton height="22rem" />
    </div>
    <Message v-else-if="error" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ error }}</span>
        <Button
          label="Retry"
          icon="pi pi-refresh"
          size="small"
          severity="secondary"
          @click="loadRenewals"
        />
      </div>
    </Message>

    <template v-else>
      <div class="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <Card class="!shadow-sm">
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Expiring</p>
            <p class="text-2xl font-bold text-surface-700 m-0 mt-1">{{ terms.length }}</p>
          </template>
        </Card>
        <Card class="!shadow-sm">
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Premium at Risk</p>
            <p class="text-2xl font-bold text-surface-900 m-0 mt-1">{{ fmtShort(totalPremium) }}</p>
          </template>
        </Card>
        <Card class="!shadow-sm">
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Commission at Risk</p>
            <p class="text-2xl font-bold text-primary m-0 mt-1">
              {{ fmtShort(totalAtRiskCommission) }}
            </p>
          </template>
        </Card>
        <Card class="!shadow-sm">
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Actioned</p>
            <p class="text-2xl font-bold text-blue-600 m-0 mt-1">{{ actionedCount }}</p>
            <p class="text-xs text-surface-400 m-0">of {{ terms.length }}</p>
          </template>
        </Card>
        <Card class="!shadow-sm">
          <template #content>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Renewed</p>
            <p class="text-2xl font-bold text-emerald-600 m-0 mt-1">{{ renewedCount }}</p>
          </template>
        </Card>
      </div>

      <div
        v-if="uniqueInsurers.length > 0 || uniqueLobs.length > 0"
        class="flex flex-wrap gap-2 items-center"
      >
        <span class="text-xs text-surface-400 uppercase tracking-wide mr-1">Filter:</span>
        <button
          v-for="insurer in uniqueInsurers"
          :key="`ins-${insurer}`"
          class="text-xs px-2.5 py-1 rounded-full border transition-colors cursor-pointer"
          :class="
            activeInsurers.includes(insurer)
              ? 'bg-primary text-white border-primary'
              : 'bg-surface-0 text-surface-700 border-surface-300 hover:border-primary'
          "
          @click="toggleInsurer(insurer)"
        >
          {{ insurer }}
        </button>
        <div v-if="uniqueInsurers.length && uniqueLobs.length" class="w-px h-4 bg-surface-200" />
        <button
          v-for="lob in uniqueLobs"
          :key="`lob-${lob}`"
          class="text-xs px-2.5 py-1 rounded-full border transition-colors cursor-pointer"
          :class="
            activeLobs.includes(lob)
              ? 'bg-primary text-white border-primary'
              : 'bg-surface-0 text-surface-700 border-surface-300 hover:border-primary'
          "
          @click="toggleLob(lob)"
        >
          {{ lob }}
        </button>
        <button
          v-if="activeInsurers.length || activeLobs.length"
          class="text-xs text-surface-500 hover:text-surface-700 ml-1 cursor-pointer"
          @click="clearFilters"
        >
          Clear ×
        </button>
      </div>

      <div v-if="filteredTerms.length === 0" class="text-center py-20">
        <i class="pi pi-calendar-times text-5xl text-surface-300 mb-4 block" />
        <p class="text-sm font-semibold text-surface-700 m-0">No renewals found</p>
        <p class="text-sm text-surface-500 m-0 mt-1">Try adjusting your filter</p>
      </div>

      <DataTable
        v-else
        :value="filteredTerms"
        data-key="id"
        size="small"
        row-hover
        striped-rows
        sort-field="expiry_date"
        :sort-order="1"
        paginator
        :rows="25"
        :rows-per-page-options="[25, 50, 100]"
      >
        <Column header="Policy #" sortable sort-field="policy_number" style="min-width: 130px">
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <RouterLink
              :to="policyDetailRoute(data)"
              class="text-sm font-semibold text-primary hover:underline"
            >
              {{ data.policy_number || `Policy ${data.id}` }}
            </RouterLink>
          </template>
        </Column>
        <Column header="Client" sortable sort-field="client_name" style="min-width: 160px">
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <RouterLink
              :to="`/accounts/${data.customer_code}`"
              class="text-sm font-semibold text-primary hover:underline"
            >
              {{ data.client_name || data.customer_code }}
            </RouterLink>
          </template>
        </Column>
        <Column
          header="Line of Business"
          sortable
          sort-field="line_of_business"
          style="min-width: 130px"
        >
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <span class="text-sm text-surface-700">{{ data.line_of_business || "—" }}</span>
          </template>
        </Column>
        <Column header="Insurer" sortable sort-field="insurance_company" style="min-width: 140px">
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <span class="text-sm text-surface-700">{{ data.insurance_company || "—" }}</span>
          </template>
        </Column>
        <Column header="Expiry" sortable sort-field="expiry_date" style="min-width: 110px">
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <span class="text-sm text-surface-700">{{ formatDate(data.expiry_date) }}</span>
          </template>
        </Column>
        <Column header="Premium" sortable sort-field="premium" style="min-width: 120px">
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <span v-if="data.premium != null" class="text-sm font-semibold text-surface-900">
              ${{ formatCurrency(data.premium) }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>
        <Column
          header="Commission"
          sortable
          sort-field="at_risk_commission"
          style="min-width: 120px"
        >
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <span v-if="data.at_risk_commission != null" class="text-sm font-semibold text-primary">
              ${{ formatCurrency(data.at_risk_commission) }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>
        <Column header="Pipeline Status" style="min-width: 165px">
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <Select
              :model-value="data.renewal_status"
              :options="statusOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              :disabled="savingStatusIds.has(data.id)"
              :pt="{ root: { class: 'h-8' }, label: { class: 'text-sm py-1.5' } }"
              @change="(event: { value: string }) => updateStatus(data, event.value)"
            />
          </template>
        </Column>
        <Column header="Actions" style="width: 13rem">
          <template #body="{ data }: { data: RewriteRenewalTerm }">
            <div class="flex gap-2">
              <Button
                v-if="canWriteRenewals"
                label="Renew"
                icon="pi pi-refresh"
                size="small"
                :loading="loadingRenewalId === data.id"
                :disabled="loadingRenewalId !== null"
                @click="openRenewalDialog(data)"
              />
              <Button
                label="Non-Renew"
                icon="pi pi-times-circle"
                size="small"
                severity="warning"
                outlined
                :disabled="savingStatusIds.has(data.id)"
                title="Marks the rewrite renewal pipeline only; coverage and transactions are unchanged"
                @click="updateStatus(data, 'non_renewed')"
              />
            </div>
          </template>
        </Column>

        <template #empty>
          <div class="text-center py-8 text-sm text-surface-500">No renewals found</div>
        </template>
      </DataTable>
    </template>

    <RewritePolicyActionDialog
      v-if="showRenewalDialog && selectedPolicy"
      :policy="selectedPolicy"
      :customer-code="selectedCustomerCode"
      action="renew"
      @saved="onRenewalSaved"
      @close="closeRenewalDialog"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import SelectButton from "primevue/selectbutton";
import Skeleton from "primevue/skeleton";
import RewritePolicyActionDialog from "@/modules/policy-rewrite/components/RewritePolicyActionDialog.vue";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import { canRenewPolicy, canWritePolicy } from "@/modules/policy-rewrite/services/renewalEligibility";
import {
  policyRewriteApi,
  type PolicyRewriteLineQuote,
  type RewriteAutoContract,
} from "@/services/policyRewriteApi";
import {
  policyRewriteRenewalsApi,
  type RewriteRenewalStatus,
  type RewriteRenewalTerm,
} from "@/services/policyRewriteRenewalsApi";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";
import { useAuthStore } from "@/stores/auth";
import { fmtDateShort } from "@/utils/datetime";

const toast = useToast();
const route = useRoute();
const auth = useAuthStore();
const canWriteRenewals = computed(() => canWritePolicy(auth));

const filterOptions = [
  { label: "This Month", value: "month" },
  { label: "30 Days", value: "30" },
  { label: "60 Days", value: "60" },
  { label: "90 Days", value: "90" },
];
const statusOptions: { label: string; value: RewriteRenewalStatus }[] = [
  { label: "Pending", value: "pending" },
  { label: "Contacted", value: "contacted" },
  { label: "Quoted", value: "quoted" },
  { label: "Renewed", value: "renewed" },
  { label: "Lost", value: "lost" },
  { label: "Non-Renewed", value: "non_renewed" },
];

function getCurrentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

const activeFilter = ref<"month" | "30" | "60" | "90">("month");
const selectedMonth = ref(getCurrentMonth());
const terms = ref<RewriteRenewalTerm[]>([]);
const loading = ref(false);
const error = ref("");
const activeInsurers = ref<string[]>([]);
const activeLobs = ref<string[]>([]);
const savingStatusIds = ref(new Set<number>());
const loadingRenewalId = ref<number | null>(null);
const showRenewalDialog = ref(false);
const selectedPolicy = ref<PolicyRewriteLineQuote | null>(null);
const selectedCustomerCode = ref("");
let requestId = 0;

const totalPremium = computed(() =>
  terms.value.reduce((sum, term) => sum + (Number(term.premium) || 0), 0),
);
const totalAtRiskCommission = computed(() =>
  terms.value.reduce((sum, term) => sum + (Number(term.at_risk_commission) || 0), 0),
);
const actionedCount = computed(
  () => terms.value.filter((term) => term.renewal_status !== "pending").length,
);
const renewedCount = computed(
  () => terms.value.filter((term) => term.renewal_status === "renewed").length,
);
const uniqueInsurers = computed(() =>
  [
    ...new Set(terms.value.map((term) => term.insurance_company).filter(Boolean) as string[]),
  ].sort(),
);
const uniqueLobs = computed(() =>
  [...new Set(terms.value.map((term) => term.line_of_business).filter(Boolean) as string[])].sort(),
);
const filteredTerms = computed(() => {
  let result = terms.value;
  if (activeInsurers.value.length) {
    result = result.filter(
      (term) => term.insurance_company && activeInsurers.value.includes(term.insurance_company),
    );
  }
  if (activeLobs.value.length) {
    result = result.filter(
      (term) => term.line_of_business && activeLobs.value.includes(term.line_of_business),
    );
  }
  return result;
});

function clearFilters() {
  activeInsurers.value = [];
  activeLobs.value = [];
}
function toggleInsurer(insurer: string) {
  activeInsurers.value = activeInsurers.value.includes(insurer)
    ? activeInsurers.value.filter((value) => value !== insurer)
    : [...activeInsurers.value, insurer];
}
function toggleLob(lob: string) {
  activeLobs.value = activeLobs.value.includes(lob)
    ? activeLobs.value.filter((value) => value !== lob)
    : [...activeLobs.value, lob];
}
function onFilterChange() {
  clearFilters();
  if (activeFilter.value !== "month") void loadRenewals();
}

function errorMessage(cause: unknown, fallback: string): string {
  if (cause && typeof cause === "object" && "response" in cause) {
    const response = cause.response as { data?: { message?: string } } | undefined;
    if (response?.data?.message) return response.data.message;
  }
  return cause instanceof Error ? cause.message : fallback;
}

async function loadRenewals() {
  const currentRequest = ++requestId;
  loading.value = true;
  error.value = "";
  try {
    const result =
      activeFilter.value === "month"
        ? await policyRewriteRenewalsApi.list({ month: selectedMonth.value })
        : await policyRewriteRenewalsApi.list({ window: activeFilter.value });
    if (currentRequest === requestId) terms.value = result.terms;
  } catch (cause: unknown) {
    if (currentRequest === requestId) {
      error.value = errorMessage(cause, "Failed to load rewrite renewals.");
    }
  } finally {
    if (currentRequest === requestId) loading.value = false;
  }
}

function isRenewalStatus(value: string): value is RewriteRenewalStatus {
  return statusOptions.some((option) => option.value === value);
}
async function updateStatus(term: RewriteRenewalTerm, value: string) {
  if (!isRenewalStatus(value) || savingStatusIds.value.has(term.id)) return;
  const previousStatus = term.renewal_status;
  term.renewal_status = value;
  savingStatusIds.value = new Set(savingStatusIds.value).add(term.id);
  try {
    const updated = await policyRewriteRenewalsApi.updateStatus(term.id, {
      version: term.version,
      renewal_status: value,
    });
    term.version = updated.version;
    term.renewal_status = updated.renewal_status;
    notifyWorkQueueUpdated();
    toast.add({
      severity: "success",
      summary: "Updated",
      detail:
        value === "non_renewed"
          ? "Rewrite pipeline marked non-renewed; policy coverage was not changed."
          : "Rewrite pipeline status saved.",
      life: 3000,
    });
  } catch (cause: unknown) {
    term.renewal_status = previousStatus;
    toast.add({
      severity: "error",
      summary: "Could not save status",
      detail: errorMessage(cause, "Rewrite renewal status could not be saved."),
      life: 5000,
    });
    if (
      cause &&
      typeof cause === "object" &&
      "response" in cause &&
      (cause.response as { status?: number } | undefined)?.status === 409
    ) {
      await loadRenewals();
    }
  } finally {
    const next = new Set(savingStatusIds.value);
    next.delete(term.id);
    savingStatusIds.value = next;
  }
}

function policyDetailRoute(term: RewriteRenewalTerm) {
  return {
    name: rewritePolicyRoute(
      {
        coverage_type: term.coverage_type ?? "auto",
        ...(term.contract_type ? { contract_type: term.contract_type } : {}),
      },
      "detail",
    ),
    params: { customerCode: term.customer_code, quoteId: term.id },
  };
}

async function openRenewalDialog(term: RewriteRenewalTerm) {
  if (loadingRenewalId.value !== null) return;
  loadingRenewalId.value = term.id;
  try {
    const loaded = await policyRewriteApi.getQuote<RewriteAutoContract | Record<string, unknown>>(
      term.customer_code,
      term.id,
    );
    if (!canRenewPolicy(loaded)) {
      toast.add({
        severity: "warn",
        summary: "Cannot renew policy",
        detail: "This policy cannot be renewed in its current state. Reloading renewals.",
        life: 4000,
      });
      await loadRenewals();
      return;
    }
    selectedPolicy.value = loaded;
    selectedCustomerCode.value = term.customer_code;
    showRenewalDialog.value = true;
  } catch (cause: unknown) {
    toast.add({
      severity: "error",
      summary: "Could not load rewrite policy",
      detail: errorMessage(cause, "The rewrite policy could not be loaded for renewal."),
      life: 5000,
    });
  } finally {
    loadingRenewalId.value = null;
  }
}
function closeRenewalDialog() {
  showRenewalDialog.value = false;
  selectedPolicy.value = null;
}
async function onRenewalSaved() {
  notifyWorkQueueUpdated();
  await loadRenewals();
}

function formatDate(value: string): string {
  return fmtDateShort(value);
}
function formatCurrency(value: number): string {
  return Number(value).toLocaleString("en-CA", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}
function fmtShort(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  const amount = Number(value);
  if (amount >= 1_000_000) return `$${(amount / 1_000_000).toFixed(1)}M`;
  if (amount >= 1_000) return `$${(amount / 1_000).toFixed(0)}K`;
  return `$${amount.toFixed(0)}`;
}

function loadInitialFilter() {
  const window = route.query.window;
  if (window === "30" || window === "60" || window === "90") {
    activeFilter.value = window;
  }
}
onMounted(() => {
  loadInitialFilter();
  void loadRenewals();
});
onActivated(() => void loadRenewals());
</script>
