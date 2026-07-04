<template>
  <div class="p-6">
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Prospects</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          CRM pipeline — track leads before converting to clients
        </p>
      </div>
      <div class="flex items-center gap-2">
        <Button
          label="Import PDF"
          icon="pi pi-file-import"
          severity="secondary"
          outlined
          @click="showPdfImport = true"
        />
        <Button label="New Prospect" icon="pi pi-plus" @click="router.push('/prospects/new')" />
      </div>
    </div>

    <!-- Pipeline KPI strip -->
    <div class="grid grid-cols-5 gap-3 mb-6">
      <div
        v-for="stage in stages"
        :key="stage.value"
        class="bg-white rounded-xl border border-surface-200 p-4 cursor-pointer transition-all"
        :class="
          activeStatus === stage.value
            ? 'ring-2 ring-primary border-primary'
            : 'hover:border-surface-300'
        "
        @click="toggleStatus(stage.value)"
      >
        <div class="text-xs uppercase tracking-wide text-surface-400">{{ stage.label }}</div>
        <div class="text-2xl font-bold mt-1" :class="stage.color">
          {{ stageCounts[stage.value] ?? 0 }}
        </div>
      </div>
    </div>

    <!-- Filters row -->
    <div class="flex items-end gap-3 mb-4 flex-wrap">
      <div class="flex-1 min-w-50">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Search</label
        >
        <InputText
          v-model="search"
          placeholder="Name, company…"
          class="w-full"
          @input="onSearchInput"
        />
      </div>
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Source</label
        >
        <Select
          v-model="filterSource"
          :options="sourceOptions"
          option-label="label"
          option-value="value"
          placeholder="All sources"
          show-clear
          class="w-44"
          @change="loadProspects"
        />
      </div>
      <Button
        v-if="activeStatus || filterSource || search"
        label="Clear"
        icon="pi pi-times"
        severity="secondary"
        text
        @click="clearFilters"
      />
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center py-20">
      <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
    </div>

    <!-- Empty state -->
    <div v-else-if="prospects.length === 0" class="text-center py-20">
      <i class="pi pi-funnel text-5xl text-surface-300 mb-4 block" />
      <p class="text-sm font-semibold text-surface-700 m-0">No prospects found</p>
      <p class="text-sm text-surface-400 m-0 mt-1">Adjust filters or add a new prospect</p>
    </div>

    <!-- Table -->
    <DataTable v-else :value="prospects" size="small" row-hover striped-rows>
      <!-- Name -->
      <Column header="Name">
        <template #body="{ data }: { data: Prospect }">
          <RouterLink
            :to="`/prospects/${data.id}/edit`"
            class="text-sm font-semibold text-primary hover:underline"
          >
            {{ data.display_name }}
          </RouterLink>
          <div class="text-xs text-surface-500 mt-0.5">
            {{ data.customer_type === "commercial" ? "Commercial" : "Personal" }}
          </div>
        </template>
      </Column>

      <!-- Contact -->
      <Column header="Contact">
        <template #body="{ data }: { data: Prospect }">
          <div class="text-sm text-surface-700">
            {{ primaryEmail(data) || primaryPhone(data) || "—" }}
          </div>
        </template>
      </Column>

      <!-- Source -->
      <Column header="Source">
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
      <Column header="Assigned To">
        <template #body="{ data }: { data: Prospect }">
          <span class="text-sm text-surface-700">{{ data.assigned_user_name || "—" }}</span>
        </template>
      </Column>

      <!-- LOBs / Quotes -->
      <Column header="Quotes" style="width: 130px">
        <template #body="{ data }: { data: Prospect }">
          <div v-if="data.quotes && data.quotes.length" class="flex flex-wrap gap-1">
            <span
              v-for="q in data.quotes"
              :key="q.id"
              class="text-[10px] uppercase font-semibold px-1.5 py-0.5 rounded"
              :class="quoteStatusClass(q.status)"
            >{{ q.lob }}</span>
          </div>
          <span v-else class="text-surface-300">—</span>
        </template>
      </Column>

      <!-- Earliest X-date -->
      <Column header="X-Date" style="width: 120px">
        <template #body="{ data }: { data: Prospect }">
          <template v-if="earliestXDate(data)">
            <span
              class="text-sm"
              :class="daysUntilXDate(data) !== null && daysUntilXDate(data)! <= 30
                ? 'text-orange-600 font-semibold'
                : 'text-surface-700'"
            >{{ earliestXDate(data) }}</span>
            <div v-if="daysUntilXDate(data) !== null" class="text-[10px] text-surface-400">
              {{ daysUntilXDate(data) }}d remaining
            </div>
          </template>
          <span v-else class="text-surface-300">—</span>
        </template>
      </Column>

      <!-- Follow-up -->
      <Column header="Follow-up">
        <template #body="{ data }: { data: Prospect }">
          <span
            v-if="data.follow_up_date"
            class="text-sm"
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
          <div class="flex items-center gap-1">
            <Button
              icon="pi pi-pencil"
              text
              rounded
              size="small"
              v-tooltip.top="'Edit'"
              @click="router.push(`/prospects/${data.id}/edit`)"
            />
            <Button
              v-if="data.status !== 'won' && data.status !== 'lost'"
              icon="pi pi-arrow-right-arrow-left"
              text
              rounded
              size="small"
              severity="success"
              v-tooltip.top="'Convert to client'"
              @click="confirmConvert(data)"
            />
            <Button
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip.top="'Delete'"
              @click="confirmDelete(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <!-- Convert confirm -->
    <Dialog
      v-model:visible="convertDialog.show"
      header="Convert to Client"
      :style="{ width: '480px' }"
      modal
    >
      <div class="space-y-4">
        <p class="text-sm text-surface-700 m-0">
          Convert <strong>{{ convertDialog.prospect?.display_name }}</strong> to a new client?
        </p>

        <!-- Quote selection -->
        <div v-if="convertDialog.prospect?.quotes?.length">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Carry forward as policy quotes:
          </p>
          <div class="space-y-2">
            <label
              v-for="q in convertDialog.prospect.quotes"
              :key="q.id"
              class="flex items-center gap-3 p-3 rounded-lg border border-surface-200 cursor-pointer hover:bg-surface-50"
            >
              <Checkbox v-model="convertDialog.selectedQuoteIds" :value="q.id" />
              <div class="min-w-0">
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ q.lob.toUpperCase() }}
                  <span v-if="q.current_insurer" class="font-normal text-surface-500"> · {{ q.current_insurer }}</span>
                </p>
                <p class="text-xs text-surface-500 m-0">
                  <span v-if="q.x_date">X-date: {{ q.x_date }} · </span>
                  <span v-if="q.quoted_premium">Quoted: ${{ Number(q.quoted_premium).toFixed(2) }}</span>
                </p>
              </div>
            </label>
          </div>
        </div>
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

    <ProspectPdfImportDialog v-model="showPdfImport" @hide="loadProspects" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Dialog from "primevue/dialog";
import Checkbox from "primevue/checkbox";
import ProspectPdfImportDialog from "@/components/prospects/ProspectPdfImportDialog.vue";
import {
  prospectsApi,
  type Prospect,
  type ProspectStatus,
  type ProspectSource,
} from "@/services/prospectsApi";

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(false);
const prospects = ref<Prospect[]>([]);
const search = ref("");
const filterSource = ref<ProspectSource | null>(null);
const activeStatus = ref<ProspectStatus | null>(null);
const showPdfImport = ref(false);

let searchTimer: ReturnType<typeof setTimeout> | null = null;

const convertDialog = ref<{
  show: boolean;
  prospect: Prospect | null;
  loading: boolean;
  selectedQuoteIds: number[];
}>({
  show: false,
  prospect: null,
  loading: false,
  selectedQuoteIds: [],
});

// ─── Pipeline stages ─────────────────────────────────────────────────────────

const stages = [
  { value: "new" as ProspectStatus, label: "New", color: "text-surface-700" },
  { value: "contacted" as ProspectStatus, label: "Contacted", color: "text-blue-600" },
  { value: "quoted" as ProspectStatus, label: "Quoted", color: "text-amber-600" },
  { value: "won" as ProspectStatus, label: "Won", color: "text-emerald-600" },
  { value: "lost" as ProspectStatus, label: "Lost", color: "text-red-500" },
];

const stageCounts = computed(() => {
  const counts: Record<string, number> = {};
  for (const p of prospects.value) {
    counts[p.status] = (counts[p.status] ?? 0) + 1;
  }
  return counts;
});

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
  loading.value = true;
  try {
    const params: Record<string, unknown> = { per_page: 500 };
    if (activeStatus.value) params.status = activeStatus.value;
    if (filterSource.value) params.source = filterSource.value;
    if (search.value.trim()) params.search = search.value.trim();
    const res = await prospectsApi.list(params as never);
    prospects.value = res.data;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load prospects",
      life: 3000,
    });
  } finally {
    loading.value = false;
  }
}

function onSearchInput() {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(loadProspects, 300);
}

function toggleStatus(status: ProspectStatus) {
  activeStatus.value = activeStatus.value === status ? null : status;
  loadProspects();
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
  return new Date(d) < new Date();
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

/** Return the earliest upcoming x_date across all quotes, or null. */
function earliestXDate(p: Prospect): string | null {
  const today = new Date().toISOString().slice(0, 10);
  const dates = (p.quotes ?? [])
    .map((q) => q.x_date)
    .filter((d): d is string => !!d && d >= today)
    .sort();
  return dates[0] ?? null;
}

function daysUntilXDate(p: Prospect): number | null {
  const xd = earliestXDate(p);
  if (!xd) return null;
  const ms = new Date(xd).getTime() - new Date().setHours(0, 0, 0, 0);
  return Math.round(ms / 86_400_000);
}

function quoteStatusClass(status: string): string {
  if (status === "accepted") return "bg-emerald-100 text-emerald-700";
  if (status === "presented") return "bg-amber-100 text-amber-700";
  if (status === "declined" || status === "expired") return "bg-red-100 text-red-700";
  return "bg-surface-100 text-surface-600";
}

// ─── Convert ──────────────────────────────────────────────────────────────────

function confirmConvert(p: Prospect) {
  convertDialog.value = { show: true, prospect: p, loading: false, selectedQuoteIds: [] };
}

async function doConvert() {
  const p = convertDialog.value.prospect!;
  convertDialog.value.loading = true;
  try {
    const res = await prospectsApi.convert(p.id, {
      quote_ids: convertDialog.value.selectedQuoteIds,
    });
    const detail = res.seeded_policies?.length
      ? `${p.display_name} → client ${res.customer_code} (${res.seeded_policies.length} policy quote(s) created)`
      : `${p.display_name} converted → client ${res.customer_code}`;
    toast.add({ severity: "success", summary: "Converted!", detail, life: 5000 });
    convertDialog.value.show = false;
    router.push(`/clients/${res.customer_code}`);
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
        prospects.value = prospects.value.filter((x) => x.id !== p.id);
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: "Prospect removed",
          life: 2000,
        });
      } catch {
        toast.add({ severity: "error", summary: "Error", detail: "Delete failed", life: 3000 });
      }
    },
  });
}

// ─── Init ─────────────────────────────────────────────────────────────────────

onMounted(loadProspects);
onActivated(loadProspects);
</script>
