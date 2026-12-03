<template>
  <div class="space-y-4">
    <!-- Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Prospects</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          CRM pipeline &mdash; track leads before converting to clients
        </p>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <Button
          v-if="canImportPdf"
          label="Import PDF"
          icon="pi pi-file-import"
          severity="secondary"
          outlined
          size="small"
          @click="router.push({ name: 'prospect-quote-intake' })"
        />
        <Button
          v-if="canWriteProspects"
          label="New Prospect"
          icon="pi pi-plus"
          size="small"
          @click="showNewProspectDialog = true"
        />
      </div>
    </header>

    <!-- Pipeline Joined Hairline KPI Strip -->
    <section aria-label="Prospect pipeline stages" class="im-kpi-strip grid-cols-2 sm:grid-cols-5">
      <button
        v-for="stage in stages"
        :key="stage.value"
        type="button"
        class="im-kpi-cell cursor-pointer border-0 text-left transition-colors hover:bg-surface-50"
        :class="
          activeStatus === stage.value
            ? 'bg-surface-50! shadow-[inset_0_-2px_0_0_var(--color-navy-900)] dark:shadow-[inset_0_-2px_0_0_var(--p-surface-0)]'
            : ''
        "
        :aria-pressed="activeStatus === stage.value"
        @click="toggleStatus(stage.value)"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            {{ stage.label }}
          </span>
          <span class="h-1.5 w-1.5 shrink-0 rounded-none" :class="stage.dot" />
        </div>
        <div
          class="mt-1 text-2xl font-bold tracking-tight tabular-nums"
          :class="stage.color"
        >
          {{ stageCounts[stage.value] ?? 0 }}
        </div>
      </button>
    </section>

    <!-- Unified Workspace Panel (Filters + Tabs + Ledger) -->
    <section class="im-panel overflow-hidden">
      <!-- Single-Row Filter Toolbar -->
      <div
        class="flex flex-wrap items-center justify-between gap-2.5 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
      >
        <div class="flex flex-wrap items-center gap-2 flex-1 min-w-0">
          <InputText
            v-model="search"
            placeholder="Search name, company…"
            size="small"
            class="w-full sm:w-64"
            aria-label="Search prospects"
            @input="onSearchInput"
          />
          <Select
            v-model="filterSource"
            :options="sourceOptions"
            option-label="label"
            option-value="value"
            placeholder="All sources"
            show-clear
            size="small"
            class="w-40"
            aria-label="Filter by source"
            @change="loadProspects"
          />
          <Button
            v-if="activeStatus || filterSource || search"
            label="Clear"
            icon="pi pi-times"
            severity="secondary"
            text
            size="small"
            @click="clearFilters"
          />
        </div>
        <span class="text-xs text-surface-500 tabular-nums shrink-0">
          {{ prospects.length }} {{ prospects.length === 1 ? "prospect" : "prospects" }}
        </span>
      </div>

      <!-- Tabs -->
      <Tabs v-model:value="activeTab">
        <TabList>
          <Tab value="prospects"><i class="pi pi-user-plus mr-1.5 text-xs" />All Prospects</Tab>
          <Tab value="x-dates"><i class="pi pi-calendar-clock mr-1.5 text-xs" />X-Dates</Tab>
        </TabList>
        <TabPanels class="p-0!">
          <TabPanel value="prospects">
            <!-- Loading -->
            <div v-if="loading" class="flex items-center justify-center py-16">
              <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
            </div>

            <!-- Empty state -->
            <div v-else-if="prospects.length === 0" class="text-center py-16">
              <i class="pi pi-funnel text-3xl text-surface-300 mb-3 block" />
              <p class="text-sm font-semibold text-surface-700 m-0">No prospects found</p>
              <p class="text-xs text-surface-500 m-0 mt-1">Adjust filters or add a new prospect</p>
            </div>

            <!-- Table -->
            <DataTable v-else :value="prospects" size="small" row-hover striped-rows>
              <!-- Name -->
              <Column header="Name">
                <template #body="{ data }: { data: Prospect }">
                  <RouterLink
                    :to="`/accounts/${data.customer_code}`"
                    class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline no-underline"
                  >
                    {{ data.display_name }}
                  </RouterLink>
                  <div class="text-xs text-surface-500 mt-0.5">
                    {{ data.customer_type === "commercial" ? "Commercial" : "Personal" }}
                    <template v-if="primaryEmail(data) || primaryPhone(data)">
                      <span class="sm:hidden tabular-nums">
                        &middot; {{ primaryPhone(data) || primaryEmail(data) }}
                      </span>
                    </template>
                  </div>
                  <div
                    v-if="earliestXDate(data) || data.follow_up_date"
                    class="md:hidden mt-0.5 flex flex-wrap gap-x-2 text-[11px] tabular-nums text-surface-500"
                  >
                    <span v-if="earliestXDate(data)">X-Date {{ earliestXDate(data) }}</span>
                    <span v-if="data.follow_up_date">Due {{ formatDate(data.follow_up_date) }}</span>
                  </div>
                </template>
              </Column>

              <!-- Contact -->
              <Column
                header="Contact"
                header-class="hidden sm:table-cell"
                body-class="hidden sm:table-cell"
              >
                <template #body="{ data }: { data: Prospect }">
                  <div class="text-sm text-surface-700 tabular-nums">
                    {{ primaryEmail(data) || primaryPhone(data) || "—" }}
                  </div>
                </template>
              </Column>

              <!-- Source -->
              <Column
                header="Source"
                header-class="hidden lg:table-cell"
                body-class="hidden lg:table-cell"
              >
                <template #body="{ data }: { data: Prospect }">
                  <span class="text-sm text-surface-500">{{ sourceLabel(data.source) }}</span>
                </template>
              </Column>

              <!-- Status -->
              <Column header="Status">
                <template #body="{ data }: { data: Prospect }">
                  <Tag :severity="statusSeverity(data.status)" :value="statusLabel(data.status)" />
                </template>
              </Column>

              <!-- Assigned to -->
              <Column
                header="Assigned To"
                header-class="hidden lg:table-cell"
                body-class="hidden lg:table-cell"
              >
                <template #body="{ data }: { data: Prospect }">
                  <span class="text-sm text-surface-700">{{ data.assigned_user_name || "—" }}</span>
                </template>
              </Column>

              <!-- LOBs / Quotes -->
              <Column
                header="Quotes"
                header-class="hidden md:table-cell"
                body-class="hidden md:table-cell"
                style="width: 130px"
              >
                <template #body="{ data }: { data: Prospect }">
                  <div v-if="data.quotes && data.quotes.length" class="flex flex-wrap gap-1">
                    <RouterLink
                      v-for="q in data.quotes"
                      :key="q.id"
                      :to="{
                        name: rewritePolicyRoute(q, 'quote-edit'),
                        params: { customerCode: data.customer_code, quoteId: q.id },
                        query: { returnTo: route.fullPath },
                      }"
                      class="text-sm text-primary hover:underline"
                      >{{ q.line_of_business_name }}</RouterLink
                    >
                  </div>
                  <span v-else class="text-surface-300">—</span>
                </template>
              </Column>

              <!-- Earliest X-date -->
              <Column
                header="X-Date"
                header-class="hidden md:table-cell"
                body-class="hidden md:table-cell"
                style="width: 120px"
              >
                <template #body="{ data }: { data: Prospect }">
                  <template v-if="earliestXDate(data)">
                    <span
                      class="text-sm tabular-nums"
                      :class="
                        daysUntilXDate(data) !== null && daysUntilXDate(data)! <= 30
                          ? 'text-amber-800 dark:text-amber-400 font-semibold'
                          : 'text-surface-700'
                      "
                      >{{ earliestXDate(data) }}</span
                    >
                    <div
                      v-if="daysUntilXDate(data) !== null"
                      class="text-[11px] text-surface-400 tabular-nums"
                    >
                      {{ daysUntilXDate(data) }}d remaining
                    </div>
                  </template>
                  <span v-else class="text-surface-300">—</span>
                </template>
              </Column>

              <!-- Follow-up -->
              <Column
                header="Follow-up"
                header-class="hidden lg:table-cell"
                body-class="hidden lg:table-cell"
              >
                <template #body="{ data }: { data: Prospect }">
                  <span
                    v-if="data.follow_up_date"
                    class="text-sm tabular-nums"
                    :class="
                      isPast(data.follow_up_date) && data.status !== 'won' && data.status !== 'lost'
                        ? 'text-red-600 font-semibold'
                        : 'text-surface-700'
                    "
                  >
                    {{ formatDate(data.follow_up_date) }}
                  </span>
                  <span v-else class="text-surface-300">—</span>
                </template>
              </Column>

              <!-- Actions -->
              <Column header="" style="width: 100px">
                <template #body="{ data }: { data: Prospect }">
                  <div class="flex items-center justify-end gap-0.5">
                    <Button
                      icon="pi pi-pencil"
                      text
                      size="small"
                      severity="secondary"
                      class="h-7! w-7!"
                      aria-label="View or edit prospect"
                      v-tooltip.top="'View / Edit'"
                      @click="router.push(`/accounts/${data.customer_code}`)"
                    />
                    <Button
                      v-if="canWriteProspects && data.status !== 'won' && data.status !== 'lost'"
                      icon="pi pi-arrow-right-arrow-left"
                      text
                      size="small"
                      severity="success"
                      class="h-7! w-7!"
                      aria-label="Convert prospect to client"
                      v-tooltip.top="'Convert to client'"
                      @click="confirmConvert(data)"
                    />
                    <Button
                      v-if="canDeleteProspects"
                      icon="pi pi-trash"
                      text
                      size="small"
                      severity="danger"
                      class="h-7! w-7!"
                      aria-label="Delete prospect"
                      v-tooltip.top="'Delete'"
                      @click="confirmDelete(data)"
                    />
                  </div>
                </template>
              </Column>
            </DataTable>
          </TabPanel>

          <TabPanel value="x-dates">
            <div class="p-4">
              <XDatesTab @updated="loadProspects" />
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </section>

    <!-- Convert confirm -->
    <Dialog
      v-model:visible="convertDialog.show"
      header="Convert to Client"
      :style="{ width: '480px', maxWidth: '95vw' }"
      modal
    >
      <div class="space-y-4">
        <p class="text-sm text-surface-700 m-0">
          Convert <strong>{{ convertDialog.prospect?.display_name }}</strong> to a client? This
          simply flips the record's status — no data is copied and existing quotes stay attached.
        </p>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="convertDialog.show = false" />
        <Button
          label="Convert"
          icon="pi pi-check"
          :loading="convertDialog.loading"
          @click="doConvert"
        />
      </template>
    </Dialog>

    <ClientFormDialog
      v-model="showNewProspectDialog"
      :initial-data="null"
      :default-is-prospect="true"
      @saved="onProspectCreated"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onActivated } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Dialog from "primevue/dialog";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import XDatesTab from "@/components/prospects/XDatesTab.vue";
import ClientFormDialog from "@/components/accounts/ClientFormDialog.vue";
import type { Client } from "@/services/accountsApi";
import { accountsApi } from "@/services/accountsApi";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import { isAxiosError } from "axios";
import {
  prospectsApi,
  type Prospect,
  type ProspectStatus,
  type ProspectSource,
} from "@/services/prospectsApi";
import { useAuthStore } from "@/stores/auth";
import { parseLocalDate, todayAppDateIso } from "@/utils/datetime";

const router = useRouter();
const route = useRoute();
const toast = useToast();
const confirm = useConfirm();
const authStore = useAuthStore();
const canPerm = (key: string) =>
  authStore.isAdmin || (typeof authStore.hasPermission === "function" ? authStore.hasPermission(key) : true);
const canWriteProspects = computed(() => canPerm("clients.write"));
const canDeleteProspects = computed(() => canPerm("clients.delete"));
const canImportPdf = computed(() => canPerm("clients.write") && canPerm("policies.write"));

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(false);
const allProspects = ref<Prospect[]>([]);
const search = ref("");
const filterSource = ref<ProspectSource | null>(null);
const activeStatus = ref<ProspectStatus | null>(null);
const showNewProspectDialog = ref(false);
const activeTab = ref<"prospects" | "x-dates">(
  route.query.tab === "x-dates" ? "x-dates" : "prospects",
);
let loadSeq = 0;
let firstActivation = true;

watch(
  () => route.query.tab,
  (tab) => {
    if (tab === "x-dates") activeTab.value = "x-dates";
    else if (tab === "prospects") activeTab.value = "prospects";
  },
);

function onProspectCreated(newClient: Client) {
  router.push(`/accounts/${newClient.customer_code}`);
}

let searchTimer: ReturnType<typeof setTimeout> | null = null;

const convertDialog = ref<{
  show: boolean;
  prospect: Prospect | null;
  loading: boolean;
}>({
  show: false,
  prospect: null,
  loading: false,
});

// ─── Pipeline stages ─────────────────────────────────────────────────────────

const stages = [
  {
    value: "new" as ProspectStatus,
    label: "New",
    color: "text-surface-900",
    dot: "bg-surface-400",
  },
  {
    value: "contacted" as ProspectStatus,
    label: "Contacted",
    color: "text-surface-900",
    dot: "bg-navy-600",
  },
  {
    value: "quoted" as ProspectStatus,
    label: "Quoted",
    color: "text-amber-800 dark:text-amber-400",
    dot: "bg-amber-500",
  },
  {
    value: "won" as ProspectStatus,
    label: "Won",
    color: "text-emerald-700 dark:text-emerald-400",
    dot: "bg-emerald-600",
  },
  {
    value: "lost" as ProspectStatus,
    label: "Lost",
    color: "text-red-600 dark:text-red-400",
    dot: "bg-red-600",
  },
];

const stageCounts = computed(() => {
  const counts: Record<string, number> = {};
  for (const p of allProspects.value) {
    counts[p.status] = (counts[p.status] ?? 0) + 1;
  }
  return counts;
});

const prospects = computed(() =>
  activeStatus.value
    ? allProspects.value.filter((p) => p.status === activeStatus.value)
    : allProspects.value,
);

// ─── Source options ───────────────────────────────────────────────────────────

const sourceOptions = [
  { label: "Referral", value: "referral" },
  { label: "Cold call", value: "cold_call" },
  { label: "Web", value: "web" },
  { label: "Walk-in", value: "walk_in" },
  { label: "Other", value: "other" },
];

// ─── Data loading ─────────────────────────────────────────────────────────────

async function loadProspects() {
  const seq = ++loadSeq;
  loading.value = true;
  try {
    const params: Record<string, unknown> = { per_page: 500 };
    if (filterSource.value) params.source = filterSource.value;
    if (search.value.trim()) params.search = search.value.trim();
    const res = await prospectsApi.list(params as never);
    if (seq !== loadSeq) return;
    allProspects.value = res.data;
  } catch {
    if (seq !== loadSeq) return;
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load prospects",
      life: 3000,
    });
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}

function onSearchInput() {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(loadProspects, 300);
}

function toggleStatus(status: ProspectStatus) {
  activeStatus.value = activeStatus.value === status ? null : status;
}

function clearFilters() {
  search.value = "";
  filterSource.value = null;
  activeStatus.value = null;
  loadProspects();
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function primaryEmail(p: Prospect) {
  return p.emails?.[0]?.email || null;
}
function primaryPhone(p: Prospect) {
  return p.phones?.[0]?.number || null;
}
function formatDate(d: string | null) {
  if (!d) return "";
  const [y, m, day] = d.split("-");
  return `${day}/${m}/${y}`;
}
function isPast(d: string | null) {
  if (!d) return false;
  return d.slice(0, 10) < todayAppDateIso();
}
function sourceLabel(s: string | null) {
  return sourceOptions.find((o) => o.value === s)?.label ?? s ?? "—";
}
function statusLabel(s: ProspectStatus) {
  return stages.find((st) => st.value === s)?.label ?? s;
}
function statusSeverity(
  s: ProspectStatus,
): "success" | "info" | "warn" | "danger" | "secondary" | "contrast" {
  const map: Record<ProspectStatus, "success" | "info" | "warn" | "danger" | "secondary"> = {
    new: "secondary",
    contacted: "info",
    quoted: "warn",
    won: "success",
    lost: "danger",
  };
  return map[s] ?? "secondary";
}

/** Return the earliest upcoming x-date (an open quote's start_date) across all quotes, or null. */
function earliestXDate(p: Prospect): string | null {
  const today = todayAppDateIso();
  const dates = (p.quotes ?? [])
    .map((q) => q.start_date)
    .filter((d): d is string => !!d && d >= today)
    .sort();
  return dates[0] ?? null;
}

function daysUntilXDate(p: Prospect): number | null {
  const xd = earliestXDate(p);
  if (!xd) return null;
  const target = parseLocalDate(xd);
  const todayDate = parseLocalDate(todayAppDateIso());
  if (!target || !todayDate) return null;
  const ms = target.getTime() - todayDate.getTime();
  return Math.round(ms / 86_400_000);
}

// ─── Convert ──────────────────────────────────────────────────────────────────

function confirmConvert(p: Prospect) {
  convertDialog.value = { show: true, prospect: p, loading: false };
}

async function doConvert() {
  const p = convertDialog.value.prospect!;
  convertDialog.value.loading = true;
  try {
    const account = await accountsApi.get(p.id);
    const res = await prospectsApi.convert(p.id, account.version);
    toast.add({
      severity: "success",
      summary: "Converted!",
      detail: `${p.display_name} converted to client ${res.customer_code}`,
      life: 5000,
    });
    convertDialog.value.show = false;
    router.push(`/accounts/${res.customer_code}`);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Conversion failed", life: 3000 });
  } finally {
    convertDialog.value.loading = false;
  }
}

// ─── Delete ───────────────────────────────────────────────────────────────────

function confirmDelete(p: Prospect) {
  confirm.require({
    message: `Delete ${p.display_name}? This cannot be undone.`,
    header: "Delete Prospect",
    icon: "pi pi-exclamation-triangle",
    rejectLabel: "Cancel",
    acceptLabel: "Delete",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await prospectsApi.delete(p.id);
        allProspects.value = allProspects.value.filter((x) => x.id !== p.id);
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: "Prospect removed",
          life: 2000,
        });
      } catch (error: unknown) {
        toast.add({
          severity: "error",
          summary: "Could not delete prospect",
          detail: isAxiosError<{ message?: string }>(error)
            ? (error.response?.data.message ?? error.message)
            : "Delete failed",
          life: 5000,
        });
      }
    },
  });
}

// ─── Init ─────────────────────────────────────────────────────────────────────

onMounted(loadProspects);
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
    return;
  }
  void loadProspects();
});
</script>
