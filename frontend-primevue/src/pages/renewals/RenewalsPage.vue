<template>
  <div class="p-6 space-y-5">
    <!-- ── Header ──────────────────────────────────────────────────────────── -->
    <div>
      <h2 class="text-xl font-semibold text-surface-900 m-0">Renewals</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">Pipeline view of upcoming policy renewals</p>
    </div>

    <!-- ── Quick filter toolbar ────────────────────────────────────────────── -->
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

    <!-- ── Loading ─────────────────────────────────────────────────────────── -->
    <div v-if="loading" class="flex items-center justify-center py-20">
      <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
    </div>

    <template v-else>
      <!-- ── KPI row ───────────────────────────────────────────────────────── -->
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

      <!-- ── Filter chips ──────────────────────────────────────────────────── -->
      <div
        v-if="uniqueInsurers.length > 0 || uniqueLobs.length > 0"
        class="flex flex-wrap gap-2 items-center"
      >
        <span class="text-xs text-surface-400 uppercase tracking-wide mr-1">Filter:</span>
        <button
          v-for="ins in uniqueInsurers"
          :key="'ins-' + ins"
          class="text-xs px-2.5 py-1 rounded-full border transition-colors cursor-pointer"
          :class="
            activeInsurers.includes(ins)
              ? 'bg-primary text-white border-primary'
              : 'bg-surface-0 text-surface-700 border-surface-300 hover:border-primary'
          "
          @click="toggleInsurer(ins)"
        >
          {{ ins }}
        </button>
        <div v-if="uniqueInsurers.length && uniqueLobs.length" class="w-px h-4 bg-surface-200" />
        <button
          v-for="lob in uniqueLobs"
          :key="'lob-' + lob"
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
          class="text-xs text-surface-400 hover:text-surface-700 ml-1 cursor-pointer"
          @click="clearFilters"
        >
          Clear ×
        </button>
      </div>

      <!-- ── Empty state ───────────────────────────────────────────────────── -->
      <div v-if="filteredTerms.length === 0" class="text-center py-20">
        <i class="pi pi-calendar-times text-5xl text-surface-300 mb-4 block" />
        <p class="text-sm font-semibold text-surface-700 m-0">No renewals found</p>
        <p class="text-sm text-surface-400 m-0 mt-1">Try adjusting your filter</p>
      </div>

      <!-- ── Table ─────────────────────────────────────────────────────────── -->
      <DataTable
        v-else
        :value="filteredTerms"
        size="small"
        row-hover
        striped-rows
        sort-field="expiry_date"
        :sort-order="1"
        paginator
        :rows="25"
        :rows-per-page-options="[25, 50, 100]"
      >
        <!-- Policy # -->
        <Column header="Policy #" sortable sort-field="policy_number" style="min-width: 130px">
          <template #body="{ data }: { data: RenewalTerm }">
            <span class="text-sm font-semibold text-surface-900">{{ data.policy_number }}</span>
          </template>
        </Column>

        <!-- Client -->
        <Column header="Client" sortable sort-field="client_name" style="min-width: 160px">
          <template #body="{ data }: { data: RenewalTerm }">
            <RouterLink
              :to="`/accounts/${data.customer_code}`"
              class="text-sm font-semibold text-primary hover:underline"
            >
              {{ data.client_name || data.customer_code }}
            </RouterLink>
          </template>
        </Column>

        <!-- LOB -->
        <Column
          header="Line of Business"
          sortable
          sort-field="line_of_business"
          style="min-width: 130px"
        >
          <template #body="{ data }: { data: RenewalTerm }">
            <span class="text-sm text-surface-700">{{ data.line_of_business || "—" }}</span>
          </template>
        </Column>

        <!-- Insurer -->
        <Column header="Insurer" sortable sort-field="insurance_company" style="min-width: 140px">
          <template #body="{ data }: { data: RenewalTerm }">
            <span class="text-sm text-surface-700">{{ data.insurance_company || "—" }}</span>
          </template>
        </Column>

        <!-- Expiry -->
        <Column header="Expiry" sortable sort-field="expiry_date" style="min-width: 110px">
          <template #body="{ data }: { data: RenewalTerm }">
            <span class="text-sm text-surface-700">{{ formatDate(data.expiry_date) }}</span>
          </template>
        </Column>

        <!-- Premium -->
        <Column header="Premium" sortable sort-field="premium" style="min-width: 120px">
          <template #body="{ data }: { data: RenewalTerm }">
            <span v-if="data.premium != null" class="text-sm font-semibold text-surface-900">
              ${{ formatCurrency(data.premium) }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>

        <!-- Commission at Risk -->
        <Column
          header="Commission"
          sortable
          sort-field="at_risk_commission"
          style="min-width: 120px"
        >
          <template #body="{ data }: { data: RenewalTerm }">
            <span v-if="data.at_risk_commission != null" class="text-sm font-semibold text-primary">
              ${{ formatCurrency(data.at_risk_commission) }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>

        <!-- Renewal Status -->
        <Column header="Pipeline Status" style="min-width: 165px">
          <template #body="{ data }: { data: RenewalTerm }">
            <Select
              :model-value="data.renewal_status"
              :options="statusOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              :pt="{ root: { class: 'h-8' }, label: { class: 'text-xs py-1.5' } }"
              @change="(e: { value: string }) => updateStatus(data, e.value)"
            />
          </template>
        </Column>

        <!-- Actions -->
        <Column header="Actions" style="width: 13rem">
          <template #body="{ data }: { data: RenewalTerm }">
            <div class="flex gap-2">
              <Button
                label="Renew"
                icon="pi pi-refresh"
                size="small"
                @click="openRenewalDialog(data)"
              />
              <Button
                label="Non-Renew"
                icon="pi pi-times-circle"
                size="small"
                severity="warning"
                outlined
                @click="openNonRenewDialog(data)"
              />
            </div>
          </template>
        </Column>

        <template #empty>
          <div class="text-center py-8 text-sm text-surface-400">No renewals found</div>
        </template>
      </DataTable>
    </template>

    <!-- ── Policy Action Dialog ─────────────────────────────────────────────── -->
    <PolicyActionDialog
      v-model="showActionDialog"
      :policy="selectedPolicy"
      :action="selectedAction"
      :client-customer-code="selectedCustomerCode"
      @success="onActionSuccess"
      @error="onActionError"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from "vue";
import { useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import SelectButton from "primevue/selectbutton";
import Select from "primevue/select";
import Card from "primevue/card";
import PolicyActionDialog from "@/components/policies/PolicyActionDialog.vue";
import { api } from "@/services/api";
import type { Policy } from "@/services/clientsApi";

// ─── Types ────────────────────────────────────────────────────────────────────

type RenewalStatus = "pending" | "contacted" | "quoted" | "renewed" | "lost" | "non_renewed";

interface RenewalTerm {
  id: number;
  policy_number: string;
  customer_code: string;
  client_name?: string;
  expiry_date: string;
  start_date?: string;
  line_of_business?: string;
  line_of_business_id?: number;
  insurance_company?: string;
  insurance_company_id?: number;
  premium?: number;
  commission_rate?: number;
  commission_agreement_id?: number | null;
  at_risk_commission?: number | null;
  renewal_status: RenewalStatus;
}

type PolicyAction = "renewal" | "non_renew";

// ─── Setup ────────────────────────────────────────────────────────────────────

const toast = useToast();
const route = useRoute();

// ─── Filter config ────────────────────────────────────────────────────────────

const filterOptions = [
  { label: "This Month", value: "month" },
  { label: "30 Days", value: "30" },
  { label: "60 Days", value: "60" },
  { label: "90 Days", value: "90" },
];

const statusOptions: { label: string; value: RenewalStatus }[] = [
  { label: "Pending", value: "pending" },
  { label: "Contacted", value: "contacted" },
  { label: "Quoted", value: "quoted" },
  { label: "Renewed", value: "renewed" },
  { label: "Lost", value: "lost" },
  { label: "Non-Renewed", value: "non_renewed" },
];

// ─── State ────────────────────────────────────────────────────────────────────

function getCurrentMonth(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

const activeFilter = ref<string>("month");
const selectedMonth = ref(getCurrentMonth());
const terms = ref<RenewalTerm[]>([]);
const loading = ref(false);
const activeInsurers = ref<string[]>([]);
const activeLobs = ref<string[]>([]);

const showActionDialog = ref(false);
const selectedPolicy = ref<Policy | null>(null);
const selectedCustomerCode = ref<string>("");
const selectedAction = ref<PolicyAction>("renewal");

// ─── Computed ─────────────────────────────────────────────────────────────────

// Premium/commission arrive from the API as numeric-strings (Decimal serialization),
// so values must be coerced with Number() before summing — otherwise `+` concatenates
// strings instead of adding, silently producing NaN once formatted.
const totalPremium = computed(() =>
  terms.value.reduce((sum, t) => sum + (Number(t.premium) || 0), 0),
);

const totalAtRiskCommission = computed(() =>
  terms.value.reduce((sum, t) => sum + (Number(t.at_risk_commission) || 0), 0),
);

const actionedCount = computed(
  () => terms.value.filter((t) => t.renewal_status !== "pending").length,
);

const renewedCount = computed(
  () => terms.value.filter((t) => t.renewal_status === "renewed").length,
);

const uniqueInsurers = computed(() =>
  [...new Set(terms.value.map((t) => t.insurance_company).filter(Boolean) as string[])].sort(),
);

const uniqueLobs = computed(() =>
  [...new Set(terms.value.map((t) => t.line_of_business).filter(Boolean) as string[])].sort(),
);

const filteredTerms = computed(() => {
  let result = terms.value;
  if (activeInsurers.value.length) {
    result = result.filter(
      (t) => t.insurance_company && activeInsurers.value.includes(t.insurance_company),
    );
  }
  if (activeLobs.value.length) {
    result = result.filter(
      (t) => t.line_of_business && activeLobs.value.includes(t.line_of_business),
    );
  }
  return result;
});

// ─── Filter helpers ───────────────────────────────────────────────────────────

function onFilterChange() {
  clearFilters();
  if (activeFilter.value !== "month") loadRenewals();
}

function toggleInsurer(ins: string) {
  activeInsurers.value = activeInsurers.value.includes(ins)
    ? activeInsurers.value.filter((i) => i !== ins)
    : [...activeInsurers.value, ins];
}

function toggleLob(lob: string) {
  activeLobs.value = activeLobs.value.includes(lob)
    ? activeLobs.value.filter((l) => l !== lob)
    : [...activeLobs.value, lob];
}

function clearFilters() {
  activeInsurers.value = [];
  activeLobs.value = [];
}

// ─── Data loading ─────────────────────────────────────────────────────────────

async function loadRenewals() {
  loading.value = true;
  try {
    const params: Record<string, string> =
      activeFilter.value === "month"
        ? { month: selectedMonth.value }
        : { window: activeFilter.value };
    const res = await api.get("/renewals", { params });
    terms.value = (res.data.data?.terms ?? res.data.terms) || [];
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load renewals",
      life: 4000,
    });
    terms.value = [];
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  const w = route.query.window as string | undefined;
  if (w && ["30", "60", "90"].includes(w)) {
    activeFilter.value = w;
  }
  loadRenewals();
});
onActivated(loadRenewals);

// ─── Status update ────────────────────────────────────────────────────────────

async function updateStatus(term: RenewalTerm, newStatus: string) {
  const prev = term.renewal_status;
  term.renewal_status = newStatus as RenewalStatus;
  try {
    await api.patch(`/renewals/${term.id}/status`, { renewal_status: newStatus });
    toast.add({
      severity: "success",
      summary: "Updated",
      detail: "Pipeline status saved",
      life: 2500,
    });
  } catch {
    term.renewal_status = prev;
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to update status",
      life: 4000,
    });
  }
}

// ─── Dialog helpers ───────────────────────────────────────────────────────────

function buildPolicy(term: RenewalTerm): Policy {
  return {
    id: term.id,
    policy_number: term.policy_number,
    line_of_business: term.line_of_business ?? null,
    line_of_business_id: term.line_of_business_id ?? null,
    insurance_company: term.insurance_company ?? null,
    insurance_company_id: term.insurance_company_id ?? null,
    lob_coverage_type: null,
    coverage_template_id: null,
    start_date: term.start_date ?? null,
    expiry_date: term.expiry_date,
    term_type: null,
    issued_at: null,
    premium: term.premium != null ? String(term.premium) : null,
    latest_premium: term.premium != null ? String(term.premium) : null,
    is_active: true,
    policy_status: "active",
    cancellation_date: null,
    billing_type: "",
    commission_rate: term.commission_rate != null ? String(term.commission_rate) : null,
    actual_commission: null,
    commission_agreement_id: term.commission_agreement_id ?? null,
    created_at: null,
    updated_at: null,
    version: 1,
    is_renewal: false,
  };
}

function openRenewalDialog(term: RenewalTerm) {
  selectedPolicy.value = buildPolicy(term);
  selectedCustomerCode.value = term.customer_code;
  selectedAction.value = "renewal";
  showActionDialog.value = true;
}

function openNonRenewDialog(term: RenewalTerm) {
  selectedPolicy.value = buildPolicy(term);
  selectedCustomerCode.value = term.customer_code;
  selectedAction.value = "non_renew";
  showActionDialog.value = true;
}

async function onActionSuccess() {
  showActionDialog.value = false;
  const label =
    selectedAction.value === "renewal" ? "Renewal created" : "Policy marked as non-renewal";
  toast.add({ severity: "success", summary: "Done", detail: label, life: 3000 });
  await loadRenewals();
}

function onActionError(msg: string) {
  toast.add({ severity: "error", summary: "Action Failed", detail: msg, life: 5000 });
}

// ─── Formatters ───────────────────────────────────────────────────────────────

function formatDate(dateStr?: string): string {
  if (!dateStr) return "—";
  const d = dateStr.includes("T") ? new Date(dateStr) : new Date(dateStr + "T00:00:00");
  return d.toLocaleDateString("en-CA");
}

function formatCurrency(amount?: number): string {
  return Number(amount ?? 0).toLocaleString("en-CA", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function fmtShort(amount: number | string | null | undefined): string {
  const n = Number(amount);
  if (!isFinite(n)) return "—";
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(0)}K`;
  return `$${n.toFixed(0)}`;
}
</script>
