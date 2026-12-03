<template>
  <div class="space-y-4">
    <!-- ── Header & Window Controls ───────────────────────────────────────── -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Renewals</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          {{ headerSubtitle }}
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <!-- Window segmented control -->
        <div
          class="inline-flex items-center rounded border border-surface-200 bg-surface-100 p-0.5"
          role="group"
          aria-label="Renewal window"
        >
          <button
            v-for="opt in filterOptions"
            :key="opt.value"
            type="button"
            class="cursor-pointer rounded-[2px] border-none px-3 py-1.5 text-xs font-medium transition-colors"
            :class="
              activeFilter === opt.value
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="activeFilter === opt.value"
            @click="selectWindow(opt.value)"
          >
            {{ opt.label }}
          </button>
        </div>

        <!-- Month stepper (when in Month mode) -->
        <div
          v-if="activeFilter === 'month'"
          class="inline-flex items-center rounded border border-surface-200 bg-surface-0 px-1 py-0.5"
        >
          <Button
            icon="pi pi-chevron-left"
            text
            size="small"
            severity="secondary"
            class="h-7! w-7!"
            aria-label="Previous month"
            @click="stepSelectedMonth(-1)"
          />
          <span class="min-w-[7.5rem] text-center text-xs font-semibold text-surface-900 tabular-nums">
            {{ selectedMonthLabel }}
          </span>
          <Button
            icon="pi pi-chevron-right"
            text
            size="small"
            severity="secondary"
            class="h-7! w-7!"
            aria-label="Next month"
            @click="stepSelectedMonth(1)"
          />
        </div>

        <Button
          icon="pi pi-refresh"
          severity="secondary"
          outlined
          size="small"
          aria-label="Refresh renewals"
          :loading="loading"
          @click="loadRenewals"
        />
      </div>
    </header>

    <!-- ── Loading Skeleton ───────────────────────────────────────────────── -->
    <div v-if="loading && !loaded" class="space-y-4">
      <div class="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <Skeleton v-for="i in 5" :key="i" height="5.5rem" border-radius="2px" />
      </div>
      <Skeleton height="22rem" border-radius="2px" />
    </div>

    <!-- ── Error State ────────────────────────────────────────────────────── -->
    <div
      v-else-if="error"
      class="im-panel flex flex-col items-center justify-center gap-3 py-14 text-surface-500"
    >
      <i class="pi pi-exclamation-circle text-3xl text-red-500" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button
        label="Retry"
        icon="pi pi-refresh"
        size="small"
        severity="secondary"
        outlined
        @click="loadRenewals"
      />
    </div>

    <!-- ── Main Content ───────────────────────────────────────────────────── -->
    <template v-else>
      <!-- 1. Five-Cell Joined Hairline KPI Strip -->
      <section
        aria-label="Renewal summary"
        class="im-kpi-strip grid-cols-2 md:grid-cols-3 xl:grid-cols-5"
      >
        <div class="bg-surface-0 px-4 py-3.5">
          <div class="flex items-center justify-between gap-2">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Expiring
            </span>
            <span
              v-if="hasActiveFilters"
              class="text-[10px] font-medium text-surface-400"
            >
              filtered
            </span>
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
            {{ kpiTerms.length }}
          </div>
          <div class="mt-1 truncate text-xs tabular-nums">
            <span v-if="urgentPendingCount > 0" class="font-semibold text-amber-700">
              {{ urgentPendingCount }} due ≤ 14d
            </span>
            <span v-else class="text-surface-500">
              {{ pendingCount }} pending outreach
            </span>
          </div>
        </div>

        <div class="bg-surface-0 px-4 py-3.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Premium at Risk
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
            {{ fmtShort(totalPremium) }}
          </div>
          <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
            {{ kpiTerms.length ? `Avg ${fmtShort(totalPremium / kpiTerms.length)} / policy` : "—" }}
          </div>
        </div>

        <div class="bg-surface-0 px-4 py-3.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Commission at Risk
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
            {{ fmtShort(totalAtRiskCommission) }}
          </div>
          <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
            {{ fmtFullCurrency(totalAtRiskCommission) }} est.
          </div>
        </div>

        <div class="bg-surface-0 px-4 py-3.5">
          <div class="flex items-center justify-between gap-2">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Pipeline Progress
            </span>
            <span class="text-[11px] font-semibold tabular-nums text-surface-500">
              {{ actionedPct }}%
            </span>
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
            {{ actionedCount }}
            <span class="text-sm font-normal text-surface-400">/ {{ kpiTerms.length }}</span>
          </div>
          <div class="mt-2 h-1.5 w-full overflow-hidden rounded-[2px] bg-surface-100">
            <div
              class="h-full bg-primary transition-all"
              :style="{ width: `${actionedPct}%` }"
            />
          </div>
        </div>

        <div class="bg-surface-0 px-4 py-3.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Marked Renewed
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-emerald-700">
            {{ renewedCount }}
          </div>
          <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
            {{ quotedCount }} quoted · {{ contactedCount }} contacted
          </div>
        </div>
      </section>

      <!-- 2. Unified Pipeline Card (Filters + Table) -->
      <div class="im-panel overflow-hidden">
        <!-- Toolbar -->
        <div
          class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
        >
          <!-- Status & urgency filter pills -->
          <div
            class="flex flex-wrap items-center gap-1.5"
            role="group"
            aria-label="Filter renewal status"
          >
            <button
              v-for="pill in statusPills"
              :key="pill.value"
              type="button"
              :aria-pressed="statusFilter === pill.value"
              class="inline-flex items-center gap-1.5 rounded-[2px] border px-2 py-1 text-xs font-medium transition-colors cursor-pointer"
              :class="
                statusFilter === pill.value
                  ? 'border-navy-900 bg-navy-900 text-white font-semibold dark:border-surface-0 dark:bg-surface-0 dark:text-surface-900'
                  : pill.value === 'urgent' && pill.count > 0
                    ? 'border-amber-200 bg-amber-50 text-amber-800 hover:border-amber-300 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-300'
                    : 'border-surface-200 bg-surface-0 text-surface-700 hover:bg-surface-100 hover:text-surface-900'
              "
              @click="statusFilter = pill.value"
            >
              <span>{{ pill.label }}</span>
              <span
                class="rounded-[2px] px-1 py-0.5 text-[10px] leading-none font-semibold tabular-nums"
                :class="
                  statusFilter === pill.value
                    ? 'bg-white/20 text-white dark:bg-surface-900/20 dark:text-surface-900'
                    : pill.value === 'urgent' && pill.count > 0
                      ? 'bg-amber-600 text-white'
                      : 'border border-surface-200 bg-surface-50 text-surface-600'
                "
              >
                {{ pill.count }}
              </span>
            </button>
          </div>

          <!-- Search + dropdown filters -->
          <div class="flex flex-wrap items-center gap-2">
            <IconField>
              <InputIcon class="pi pi-search" />
              <InputText
                v-model="search"
                placeholder="Search client, policy #, insurer…"
                size="small"
                class="w-56"
              />
            </IconField>
            <Select
              v-if="uniqueInsurers.length > 1"
              v-model="selectedInsurer"
              :options="uniqueInsurers"
              show-clear
              placeholder="All Insurers"
              size="small"
              class="w-40"
            />
            <Select
              v-if="uniqueLobs.length > 1"
              v-model="selectedLob"
              :options="uniqueLobs"
              show-clear
              placeholder="All Lines"
              size="small"
              class="w-40"
            />
            <Button
              v-if="hasActiveFilters"
              label="Clear"
              size="small"
              severity="secondary"
              text
              @click="clearFilters"
            />
          </div>
        </div>

        <!-- Empty State -->
        <div
          v-if="filteredTerms.length === 0"
          class="flex flex-col items-center justify-center gap-2 py-16 px-4 text-center"
        >
          <i class="pi pi-calendar-times text-3xl text-surface-300" />
          <p class="m-0 text-sm font-semibold text-surface-800">
            {{ terms.length === 0 ? "No renewals in this window" : "No renewals match your filters" }}
          </p>
          <p class="m-0 text-xs text-surface-500">
            {{
              terms.length === 0
                ? "Policies expiring in this period will appear here automatically."
                : "Try clearing your search or status filter."
            }}
          </p>
          <Button
            v-if="hasActiveFilters"
            label="Clear filters"
            size="small"
            severity="secondary"
            outlined
            class="mt-1"
            @click="clearFilters"
          />
        </div>

        <!-- DataTable -->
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
          <Column header="Client" sortable sort-field="client_name" class="min-w-0 md:min-w-[170px]">
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <div class="min-w-0">
                <RouterLink
                  :to="`/accounts/${encodeURIComponent(data.customer_code)}`"
                  class="block text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate"
                >
                  {{ data.client_name || data.customer_code }}
                </RouterLink>
                <span class="hidden md:inline text-xs text-surface-400 tabular-nums">{{
                  data.customer_code
                }}</span>
                <!-- Compact mobile summary (hidden on desktop where full columns render) -->
                <div class="mt-0.5 space-y-0.5 md:hidden">
                  <div class="text-xs text-surface-600 truncate tabular-nums">
                    <span class="font-semibold text-primary">
                      {{ data.policy_number || `Policy ${data.id}` }}
                    </span>
                    <template v-if="data.line_of_business">
                      &middot; {{ data.line_of_business }}
                    </template>
                    <template v-if="data.insurance_company">
                      &middot; {{ data.insurance_company }}
                    </template>
                  </div>
                  <div class="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] tabular-nums">
                    <span class="font-medium text-surface-700">{{
                      formatDate(data.expiry_date)
                    }}</span>
                    <span class="font-semibold" :class="expiryUrgencyClass(data.expiry_date)">
                      {{ expiryCountdownLabel(data.expiry_date) }}
                    </span>
                    <span v-if="data.premium != null" class="font-semibold text-surface-900">
                      &middot; {{ fmtFullCurrency(data.premium) }}
                    </span>
                    <span
                      class="sm:hidden inline-flex items-center gap-1 rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0 text-[10px] font-semibold text-surface-700"
                    >
                      <span
                        class="h-1.5 w-1.5 rounded-none shrink-0"
                        :class="statusDotClass(data.renewal_status)"
                      />
                      {{ statusLabel(data.renewal_status) }}
                    </span>
                  </div>
                </div>
              </div>
            </template>
          </Column>

          <Column
            header="Policy"
            sortable
            sort-field="policy_number"
            header-class="hidden md:table-cell"
            body-class="hidden md:table-cell"
            style="min-width: 175px"
          >
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <div class="flex items-start gap-2 min-w-0">
                <div
                  class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-surface-600"
                >
                  <i :class="lobIcon(data)" class="text-xs" />
                </div>
                <div class="min-w-0">
                  <RouterLink
                    :to="policyDetailRoute(data)"
                    class="block text-sm font-semibold text-primary hover:underline truncate tabular-nums"
                  >
                    {{ data.policy_number || `Policy ${data.id}` }}
                  </RouterLink>
                  <span class="block text-xs text-surface-500 truncate">
                    {{ data.line_of_business || "—" }}
                  </span>
                </div>
              </div>
            </template>
          </Column>

          <Column
            header="Insurer"
            sortable
            sort-field="insurance_company"
            header-class="hidden lg:table-cell"
            body-class="hidden lg:table-cell"
            style="min-width: 135px"
          >
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <span class="text-sm text-surface-700">{{ data.insurance_company || "—" }}</span>
            </template>
          </Column>

          <Column
            header="Expiry"
            sortable
            sort-field="expiry_date"
            header-class="hidden md:table-cell"
            body-class="hidden md:table-cell"
            style="min-width: 135px"
          >
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <div class="space-y-0.5 tabular-nums">
                <div class="text-sm font-medium text-surface-800">
                  {{ formatDate(data.expiry_date) }}
                </div>
                <span
                  class="inline-block text-[11px] font-semibold"
                  :class="expiryUrgencyClass(data.expiry_date)"
                >
                  {{ expiryCountdownLabel(data.expiry_date) }}
                </span>
              </div>
            </template>
          </Column>

          <Column
            header="Premium"
            sortable
            sort-field="premium"
            header-class="hidden lg:table-cell text-right"
            body-class="hidden lg:table-cell"
            style="min-width: 115px"
          >
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <div class="text-right tabular-nums">
                <span v-if="data.premium != null" class="text-sm font-semibold text-surface-900">
                  {{ fmtFullCurrency(data.premium) }}
                </span>
                <span v-else class="text-surface-300">—</span>
              </div>
            </template>
          </Column>

          <Column
            header="Commission"
            sortable
            sort-field="at_risk_commission"
            header-class="hidden xl:table-cell text-right"
            body-class="hidden xl:table-cell"
            style="min-width: 115px"
          >
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <div class="text-right tabular-nums">
                <span
                  v-if="data.at_risk_commission != null"
                  class="text-sm font-semibold text-primary"
                >
                  {{ fmtFullCurrency(data.at_risk_commission) }}
                </span>
                <span v-else class="text-surface-300">—</span>
              </div>
            </template>
          </Column>

          <Column
            header="Status"
            header-class="hidden sm:table-cell"
            body-class="hidden sm:table-cell"
            style="min-width: 145px"
          >
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <Select
                :model-value="data.renewal_status"
                :options="statusOptionsForRow(data)"
                option-label="label"
                option-value="value"
                size="small"
                class="w-36"
                :disabled="!canWriteRenewals || savingStatusIds.has(data.id)"
                @change="(event: { value: string }) => updateStatus(data, event.value)"
              >
                <template #value="{ value }">
                  <span class="inline-flex items-center gap-1.5 text-xs font-semibold">
                    <span
                      class="h-1.5 w-1.5 rounded-none shrink-0"
                      :class="statusDotClass(value)"
                    />
                    <span>{{ statusLabel(value) }}</span>
                  </span>
                </template>
                <template #option="{ option }">
                  <span class="inline-flex items-center gap-2 text-xs">
                    <span
                      class="h-1.5 w-1.5 rounded-none shrink-0"
                      :class="statusDotClass(option.value)"
                    />
                    <span>{{ option.label }}</span>
                  </span>
                </template>
              </Select>
            </template>
          </Column>

          <Column header="Actions" style="width: 13.5rem">
            <template #body="{ data }: { data: RewriteRenewalTerm }">
              <div class="flex items-center justify-end gap-1">
                <Button
                  v-if="canStartRenewal"
                  label="Renew"
                  icon="pi pi-refresh"
                  size="small"
                  :loading="loadingRenewalId === data.id"
                  :disabled="loadingRenewalId !== null"
                  @click="openRenewalDialog(data)"
                />
                <Button
                  v-if="canSendEmail"
                  icon="pi pi-envelope"
                  size="small"
                  severity="secondary"
                  text
                  class="h-7! w-7!"
                  aria-label="Email renewal reminder"
                  v-tooltip.top="'Email renewal reminder'"
                  @click="openRenewalEmail(data)"
                />
                <Button
                  v-if="canWriteRenewals"
                  icon="pi pi-ban"
                  size="small"
                  severity="secondary"
                  text
                  class="h-7! w-7!"
                  :disabled="savingStatusIds.has(data.id) || data.renewal_status === 'non_renewed'"
                  aria-label="Mark non-renewed"
                  v-tooltip.top="'Mark Non-Renewed (pipeline only)'"
                  @click="updateStatus(data, 'non_renewed')"
                />
                <Button
                  icon="pi pi-arrow-right"
                  size="small"
                  severity="secondary"
                  text
                  class="h-7! w-7!"
                  aria-label="Open policy details"
                  v-tooltip.top="'Open policy details'"
                  @click="openPolicyDetail(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </div>
    </template>

    <RewritePolicyActionDialog
      v-if="showRenewalDialog && selectedPolicy"
      :policy="selectedPolicy"
      :customer-code="selectedCustomerCode"
      action="renew"
      @renewed="onPolicyRenewed"
      @saved="onRenewalSaved"
      @close="closeRenewalDialog"
    />

    <EmailComposerDialog
      v-if="showRenewalEmailDialog && emailRenewalTerm"
      v-model:visible="showRenewalEmailDialog"
      :customer-code="emailRenewalTerm.customer_code"
      :client-name="emailRenewalTerm.client_name || emailRenewalTerm.customer_code"
      :initial-to="emailRenewalTo"
      :policy-id="emailRenewalTerm.id"
      default-category="renewal"
      initial-template-key="renewal"
      :header-title="`Email Renewal — ${emailRenewalTerm.client_name || emailRenewalTerm.customer_code}`"
      @sent="onRenewalEmailSent"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import EmailComposerDialog from "@/components/email/EmailComposerDialog.vue";
import RewritePolicyActionDialog from "@/modules/policy-rewrite/components/RewritePolicyActionDialog.vue";
import { accountsApi } from "@/services/accountsApi";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import {
  canInitiateRenewal,
  canRenewPolicy,
  canWritePolicy,
} from "@/modules/policy-rewrite/services/renewalEligibility";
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
import { fmtDateShort, todayAppDateIso } from "@/utils/datetime";

type WindowFilter = "month" | "30" | "60" | "90";
type StatusFilter = "all" | "urgent" | "pending" | "contacted" | "quoted" | "renewed" | "closed";

const toast = useToast();
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const canWriteRenewals = computed(() => canWritePolicy(auth));
const canStartRenewal = computed(() => canInitiateRenewal(auth));
const canSendEmail = computed(() =>
  typeof auth.hasPermission === "function" ? auth.hasPermission("clients.write") : false,
);

const filterOptions: Array<{ label: string; value: WindowFilter }> = [
  { label: "By Month", value: "month" },
  { label: "30 Days", value: "30" },
  { label: "60 Days", value: "60" },
  { label: "90 Days", value: "90" },
];

const editableStatusOptions: Array<{ label: string; value: RewriteRenewalStatus }> = [
  { label: "Pending", value: "pending" },
  { label: "Contacted", value: "contacted" },
  { label: "Quoted", value: "quoted" },
  { label: "Lost", value: "lost" },
  { label: "Non-Renewed", value: "non_renewed" },
];

function statusOptionsForRow(term: RewriteRenewalTerm) {
  if (term.renewal_status === "renewed") {
    return [
      ...editableStatusOptions.slice(0, 3),
      { label: "Renewed", value: "renewed" as RewriteRenewalStatus },
      ...editableStatusOptions.slice(3),
    ];
  }
  return editableStatusOptions;
}

function getCurrentMonth(): string {
  return todayAppDateIso().slice(0, 7);
}

const activeFilter = ref<WindowFilter>("month");
const selectedMonth = ref(getCurrentMonth());
const terms = ref<RewriteRenewalTerm[]>([]);
const loading = ref(false);
const loaded = ref(false);
const error = ref("");

const search = ref("");
const statusFilter = ref<StatusFilter>("all");
const selectedInsurer = ref<string | null>(null);
const selectedLob = ref<string | null>(null);

const savingStatusIds = ref(new Set<number>());
const loadingRenewalId = ref<number | null>(null);
const showRenewalDialog = ref(false);
const selectedPolicy = ref<PolicyRewriteLineQuote | null>(null);
const selectedCustomerCode = ref("");
let requestId = 0;

const selectedMonthLabel = computed(() => {
  const [yearStr, monthStr] = selectedMonth.value.split("-");
  const y = Number(yearStr);
  const m = Number(monthStr);
  if (!Number.isFinite(y) || !Number.isFinite(m) || m < 1 || m > 12) return selectedMonth.value;
  return new Date(y, m - 1, 1).toLocaleDateString("en-CA", { month: "short", year: "numeric" });
});

const headerSubtitle = computed(() => {
  if (activeFilter.value === "month") {
    return `Policies expiring in ${selectedMonthLabel.value}`;
  }
  return `Policies expiring in the next ${activeFilter.value} days`;
});

function parseIsoDateUtcMs(iso: string): number | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!match) return null;
  return Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
}

function daysUntilExpiry(expiryIso: string): number | null {
  if (!expiryIso) return null;
  const todayMs = parseIsoDateUtcMs(todayAppDateIso());
  const targetMs = parseIsoDateUtcMs(expiryIso);
  if (todayMs === null || targetMs === null) return null;
  return Math.round((targetMs - todayMs) / (24 * 60 * 60 * 1000));
}

function isUrgentRenewal(term: RewriteRenewalTerm): boolean {
  const days = daysUntilExpiry(term.expiry_date);
  return (
    days !== null &&
    days <= 14 &&
    (term.renewal_status === "pending" ||
      term.renewal_status === "contacted" ||
      term.renewal_status === "quoted")
  );
}

const uniqueInsurers = computed(() =>
  [
    ...new Set(terms.value.map((term) => term.insurance_company).filter(Boolean) as string[]),
  ].sort(),
);

const uniqueLobs = computed(() =>
  [...new Set(terms.value.map((term) => term.line_of_business).filter(Boolean) as string[])].sort(),
);

const hasActiveFilters = computed(
  () =>
    statusFilter.value !== "all" ||
    search.value.trim().length > 0 ||
    selectedInsurer.value !== null ||
    selectedLob.value !== null,
);

const statusPills = computed<Array<{ value: StatusFilter; label: string; count: number }>>(() => [
  { value: "all", label: "All", count: terms.value.length },
  {
    value: "urgent",
    label: "Due ≤ 14d",
    count: terms.value.filter(isUrgentRenewal).length,
  },
  {
    value: "pending",
    label: "Pending",
    count: terms.value.filter((t) => t.renewal_status === "pending").length,
  },
  {
    value: "contacted",
    label: "Contacted",
    count: terms.value.filter((t) => t.renewal_status === "contacted").length,
  },
  {
    value: "quoted",
    label: "Quoted",
    count: terms.value.filter((t) => t.renewal_status === "quoted").length,
  },
  {
    value: "renewed",
    label: "Renewed",
    count: terms.value.filter((t) => t.renewal_status === "renewed").length,
  },
  {
    value: "closed",
    label: "Lost / Non-Renewed",
    count: terms.value.filter(
      (t) => t.renewal_status === "lost" || t.renewal_status === "non_renewed",
    ).length,
  },
]);

const filteredTerms = computed(() => {
  const q = search.value.trim().toLowerCase();
  return terms.value.filter((term) => {
    if (statusFilter.value === "urgent" && !isUrgentRenewal(term)) return false;
    if (
      statusFilter.value === "pending" ||
      statusFilter.value === "contacted" ||
      statusFilter.value === "quoted" ||
      statusFilter.value === "renewed"
    ) {
      if (term.renewal_status !== statusFilter.value) return false;
    }
    if (
      statusFilter.value === "closed" &&
      term.renewal_status !== "lost" &&
      term.renewal_status !== "non_renewed"
    ) {
      return false;
    }
    if (selectedInsurer.value && term.insurance_company !== selectedInsurer.value) return false;
    if (selectedLob.value && term.line_of_business !== selectedLob.value) return false;
    if (q) {
      const haystack = [
        term.client_name,
        term.customer_code,
        term.policy_number,
        term.insurance_company,
        term.line_of_business,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });
});

// KPIs reflect the active filtered slice so numbers always match the visible table
const kpiTerms = computed(() => (hasActiveFilters.value ? filteredTerms.value : terms.value));

const totalPremium = computed(() =>
  kpiTerms.value.reduce((sum, term) => sum + (Number(term.premium) || 0), 0),
);
const totalAtRiskCommission = computed(() =>
  kpiTerms.value.reduce((sum, term) => sum + (Number(term.at_risk_commission) || 0), 0),
);
const actionedCount = computed(
  () => kpiTerms.value.filter((term) => term.renewal_status !== "pending").length,
);
const pendingCount = computed(
  () => kpiTerms.value.filter((term) => term.renewal_status === "pending").length,
);
const urgentPendingCount = computed(() => kpiTerms.value.filter(isUrgentRenewal).length);
const contactedCount = computed(
  () => kpiTerms.value.filter((term) => term.renewal_status === "contacted").length,
);
const quotedCount = computed(
  () => kpiTerms.value.filter((term) => term.renewal_status === "quoted").length,
);
const renewedCount = computed(
  () => kpiTerms.value.filter((term) => term.renewal_status === "renewed").length,
);
const actionedPct = computed(() =>
  kpiTerms.value.length > 0 ? Math.round((actionedCount.value / kpiTerms.value.length) * 100) : 0,
);

function clearFilters() {
  statusFilter.value = "all";
  search.value = "";
  selectedInsurer.value = null;
  selectedLob.value = null;
}

function syncRouteQuery() {
  const query: Record<string, string> =
    activeFilter.value === "month"
      ? { month: selectedMonth.value }
      : { window: activeFilter.value };
  void router.replace({ query });
}

function selectWindow(next: WindowFilter) {
  if (activeFilter.value === next) return;
  activeFilter.value = next;
  clearFilters();
  syncRouteQuery();
  void loadRenewals();
}

function stepSelectedMonth(delta: -1 | 1) {
  const [yearStr, monthStr] = selectedMonth.value.split("-");
  const y = Number(yearStr) || new Date().getFullYear();
  const m = Number(monthStr) || new Date().getMonth() + 1;
  const next = new Date(y, m - 1 + delta, 1);
  selectedMonth.value = `${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, "0")}`;
  clearFilters();
  syncRouteQuery();
  void loadRenewals();
}

function lobIcon(term: RewriteRenewalTerm): string {
  const lob = (term.line_of_business || "").toLowerCase();
  const cov = (term.coverage_type || term.contract_type || "").toLowerCase();
  if (cov === "auto" || cov === "garage_auto" || lob.includes("auto") || lob.includes("fleet"))
    return "pi pi-car";
  if (cov === "home" || lob.includes("home") || lob.includes("tenant") || lob.includes("condo"))
    return "pi pi-home";
  if (cov === "commercial" || cov === "form") return "pi pi-building";
  return "pi pi-shield";
}

function expiryCountdownLabel(expiryIso: string): string {
  const days = daysUntilExpiry(expiryIso);
  if (days === null) return "";
  if (days < 0) return `Expired ${Math.abs(days)}d ago`;
  if (days === 0) return "Expires today";
  if (days === 1) return "Expires tomorrow";
  return `In ${days}d`;
}

function expiryUrgencyClass(expiryIso: string): string {
  const days = daysUntilExpiry(expiryIso);
  if (days === null) return "text-surface-400";
  if (days <= 0) return "text-red-600";
  if (days <= 14) return "text-amber-700";
  return "text-surface-400";
}

function statusLabel(value: string): string {
  if (value === "renewed") return "Renewed";
  return editableStatusOptions.find((o) => o.value === value)?.label ?? value;
}

function statusDotClass(value: string): string {
  switch (value) {
    case "pending":
      return "bg-amber-500";
    case "contacted":
      return "bg-navy-400";
    case "quoted":
      return "bg-navy-700";
    case "renewed":
      return "bg-emerald-500";
    case "lost":
    case "non_renewed":
      return "bg-surface-400";
    default:
      return "bg-surface-300";
  }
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
    if (currentRequest === requestId) {
      terms.value = result.terms;
      loaded.value = true;
    }
  } catch (cause: unknown) {
    if (currentRequest === requestId) {
      error.value = errorMessage(cause, "Failed to load renewals.");
    }
  } finally {
    if (currentRequest === requestId) loading.value = false;
  }
}

function isRenewalStatus(value: string): value is RewriteRenewalStatus {
  return editableStatusOptions.some((option) => option.value === value);
}

async function updateStatus(term: RewriteRenewalTerm, value: string) {
  if (!isRenewalStatus(value) || savingStatusIds.value.has(term.id)) return;
  if (term.renewal_status === value) return;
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
          ? "Marked non-renewed in pipeline; policy coverage unchanged."
          : `Status updated to ${statusLabel(value)}.`,
      life: 2500,
    });
  } catch (cause: unknown) {
    term.renewal_status = previousStatus;
    toast.add({
      severity: "error",
      summary: "Could not save status",
      detail: errorMessage(cause, "Renewal status could not be saved."),
      life: 4500,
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

function openPolicyDetail(term: RewriteRenewalTerm) {
  void router.push(policyDetailRoute(term));
}

async function openRenewalDialog(term: RewriteRenewalTerm) {
  if (loadingRenewalId.value !== null) return;
  loadingRenewalId.value = term.id;
  try {
    const loadedQuote = await policyRewriteApi.getQuote<
      RewriteAutoContract | Record<string, unknown>
    >(term.customer_code, term.id);
    if (!canRenewPolicy(loadedQuote)) {
      toast.add({
        severity: "warn",
        summary: "Cannot renew policy",
        detail: "This policy cannot be renewed in its current state. Reloading renewals.",
        life: 3500,
      });
      await loadRenewals();
      return;
    }
    selectedPolicy.value = loadedQuote;
    selectedCustomerCode.value = term.customer_code;
    showRenewalDialog.value = true;
  } catch (cause: unknown) {
    toast.add({
      severity: "error",
      summary: "Could not load policy",
      detail: errorMessage(cause, "The policy could not be loaded for renewal."),
      life: 4500,
    });
  } finally {
    loadingRenewalId.value = null;
  }
}

const showRenewalEmailDialog = ref(false);
const emailRenewalTerm = ref<RewriteRenewalTerm | null>(null);
const emailRenewalTo = ref("");
let emailLookupSeq = 0;

async function openRenewalEmail(term: RewriteRenewalTerm) {
  const seq = ++emailLookupSeq;
  emailRenewalTerm.value = term;
  emailRenewalTo.value = "";
  try {
    const account = await accountsApi.get(term.customer_code);
    if (seq !== emailLookupSeq) return;
    emailRenewalTo.value = account.primary_email ?? account.emails?.[0]?.email ?? "";
  } catch {
    if (seq !== emailLookupSeq) return;
    // Non-fatal — broker can enter recipient manually
  }
  showRenewalEmailDialog.value = true;
}

async function onRenewalEmailSent() {
  if (!canWriteRenewals.value) return;
  const captured = emailRenewalTerm.value;
  if (!captured) return;
  const latest = terms.value.find((row) => row.id === captured.id) ?? captured;
  if (latest.renewal_status === "pending") {
    await updateStatus(latest, "contacted");
  }
}

function closeRenewalDialog() {
  showRenewalDialog.value = false;
  selectedPolicy.value = null;
}

function onPolicyRenewed(renewal: PolicyRewriteLineQuote) {
  toast.add({
    severity: "success",
    summary: "Policy renewed",
    detail: renewal.policy_number
      ? `${renewal.policy_number} renewal term issued.`
      : "Renewal term issued.",
    life: 3000,
  });
}

async function onRenewalSaved() {
  notifyWorkQueueUpdated();
  await loadRenewals();
}

function formatDate(value: string): string {
  return fmtDateShort(value);
}

function fmtFullCurrency(value: number): string {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(
    Number(value) || 0,
  );
}

function fmtShort(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  const amount = Number(value);
  const sign = amount < 0 ? "-" : "";
  const abs = Math.abs(amount);
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(1)}M`;
  if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
  return `${sign}$${abs.toFixed(0)}`;
}

function syncFilterFromRouteQuery(): boolean {
  const windowParam = route.query.window;
  const monthParam = route.query.month;
  let changed = false;
  if (windowParam === "30" || windowParam === "60" || windowParam === "90") {
    if (activeFilter.value !== windowParam) {
      activeFilter.value = windowParam;
      changed = true;
    }
  } else if (typeof monthParam === "string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(monthParam)) {
    if (activeFilter.value !== "month" || selectedMonth.value !== monthParam) {
      activeFilter.value = "month";
      selectedMonth.value = monthParam;
      changed = true;
    }
  }
  return changed;
}

watch(
  () => [route.query.month, route.query.window],
  () => {
    if (syncFilterFromRouteQuery()) {
      clearFilters();
      void loadRenewals();
    }
  },
);

onMounted(() => {
  syncFilterFromRouteQuery();
  void loadRenewals();
});

let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else {
    if (syncFilterFromRouteQuery()) clearFilters();
    void loadRenewals();
  }
});
</script>
