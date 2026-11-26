<template>
  <div class="space-y-4">
    <!-- ── Page header ───────────────────────────────────────────────────── -->
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">To-Do &amp; Activities</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Pending financials, open activities, renewals within 20 days, and prospect X-dates
        </p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <!-- View toggle -->
        <div class="flex rounded-lg border border-surface-200 overflow-hidden text-sm">
          <button
            :class="[
              'px-3 py-1.5 flex items-center gap-1.5 transition-colors cursor-pointer',
              viewMode === 'queue'
                ? 'bg-primary text-white'
                : 'bg-surface-0 text-surface-700 hover:bg-surface-50',
            ]"
            @click="setViewMode('queue')"
          >
            <i class="pi pi-inbox text-xs" /> To-Do Queue
          </button>
          <button
            :class="[
              'px-3 py-1.5 flex items-center gap-1.5 transition-colors border-l border-surface-200 cursor-pointer',
              viewMode === 'calendar'
                ? 'bg-primary text-white'
                : 'bg-surface-0 text-surface-700 hover:bg-surface-50',
            ]"
            @click="setViewMode('calendar')"
          >
            <i class="pi pi-calendar text-xs" /> Calendar
          </button>
          <button
            :class="[
              'px-3 py-1.5 flex items-center gap-1.5 transition-colors border-l border-surface-200 cursor-pointer',
              viewMode === 'list'
                ? 'bg-primary text-white'
                : 'bg-surface-0 text-surface-700 hover:bg-surface-50',
            ]"
            @click="setViewMode('list')"
          >
            <i class="pi pi-list text-xs" /> All Activities
          </button>
        </div>

        <template v-if="viewMode !== 'queue'">
          <Button
            label="Export .ics"
            icon="pi pi-download"
            severity="secondary"
            size="small"
            v-tooltip.top="
              'Download activities as iCal — import into Google Calendar, Outlook, Apple Calendar'
            "
            :loading="exporting"
            @click="exportIcs"
          />
          <Button
            label="Import .ics"
            icon="pi pi-upload"
            severity="secondary"
            size="small"
            v-tooltip.top="'Overlay an external .ics calendar on the grid'"
            @click="importFileRef?.click()"
          />
          <input
            ref="importFileRef"
            type="file"
            accept=".ics"
            class="hidden"
            @change="onImportFile"
          />
        </template>

        <Button label="New Activity" icon="pi pi-plus" @click="openCreate()" />
      </div>
    </div>

    <!-- ── Unified To-Do Queue View ──────────────────────────────────────── -->
    <WorkQueuePanel
      v-if="viewMode === 'queue'"
      ref="workQueueRef"
      :initial-filter="queueFilter"
      @filter-change="onQueueFilterChange"
      @edit-activity="openEditById"
    />

    <!-- ── Filters (Calendar & List views) ───────────────────────────────── -->
    <Card v-if="viewMode !== 'queue'" class="shadow-sm!">
      <template #content>
        <div class="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Status</label
            >
            <Select
              v-model="filters.status"
              :options="statusOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              @change="applyFilters"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Type</label
            >
            <Select
              v-model="filters.activity_type"
              :options="typeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              @change="applyFilters"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Priority</label
            >
            <Select
              v-model="filters.priority"
              :options="priorityOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              @change="applyFilters"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Client Code</label
            >
            <InputText
              v-model="filters.client_customer_code"
              placeholder="e.g. ABC001"
              class="w-full"
              @keyup.enter="applyFilters"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Search Title</label
            >
            <IconField>
              <InputIcon class="pi pi-search" />
              <InputText
                v-model="filters.search"
                placeholder="Search…"
                class="w-full"
                @keyup.enter="applyFilters"
              />
            </IconField>
          </div>
        </div>

        <!-- Imported calendar indicator -->
        <div
          v-if="hasImportedCalendar"
          class="mt-3 flex items-center gap-3 p-3 bg-violet-50 rounded-lg border border-violet-200"
        >
          <i class="pi pi-calendar text-violet-600" />
          <span class="text-sm text-violet-700">
            Overlaying external calendar: <span class="font-semibold">{{ importedFileName }}</span>
            <span class="text-xs text-violet-500 ml-1">(purple events)</span>
          </span>
          <Button label="Clear" size="small" severity="secondary" text @click="clearImport" />
        </div>

        <!-- Google Calendar indicator -->
        <div
          v-if="gcalConnected"
          class="mt-3 flex items-center gap-3 p-3 bg-green-50 rounded-lg border border-green-200"
        >
          <i class="pi pi-google text-green-700" />
          <span class="text-sm text-green-800 flex-1">
            Google Calendar connected
            <span v-if="gcalEmail" class="font-semibold ml-1">{{ gcalEmail }}</span>
            <span class="text-xs text-green-600 ml-1">(green events)</span>
          </span>
          <span v-if="gcalLastSynced" class="text-xs text-green-600 shrink-0">
            Synced {{ gcalLastSyncedLabel }}
          </span>
          <span class="text-xs text-green-500 shrink-0">· auto-syncs every 5 min</span>
          <RouterLink
            to="/account-settings?tab=integrations"
            class="text-xs text-green-700 underline shrink-0"
          >
            Manage connection
          </RouterLink>
        </div>

        <!-- List mode bulk actions -->
        <div
          v-if="viewMode === 'list' && selected.length"
          class="mt-3 flex items-center gap-3 p-3 bg-surface-50 rounded-lg border border-surface-200"
        >
          <span class="text-sm text-surface-700">
            <span class="font-semibold text-surface-900">{{ selected.length }}</span> selected
          </span>
          <Button
            v-if="canBulkClose"
            label="Close Selected"
            icon="pi pi-check"
            size="small"
            severity="success"
            @click="bulkClose"
          />
          <Button
            v-if="canBulkOpen"
            label="Reopen Selected"
            icon="pi pi-refresh"
            size="small"
            severity="warn"
            @click="bulkOpen"
          />
          <Button label="Clear" size="small" severity="secondary" text @click="selected = []" />
        </div>
      </template>
    </Card>

    <!-- ── Calendar View ─────────────────────────────────────────────────── -->
    <template v-if="viewMode === 'calendar'">
      <Card class="shadow-sm!">
        <template #content>
          <FullCalendar ref="calendarRef" :options="calendarOptions" class="icm-calendar" />
        </template>
      </Card>

      <!-- Unscheduled activities -->
      <Card v-if="unscheduledActivities.length > 0" class="shadow-sm!">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
            Unscheduled
            <span class="text-xs text-surface-400 font-normal normal-case ml-2"
              >(open, no follow-up date set)</span
            >
          </span>
        </template>
        <template #content>
          <div class="flex flex-wrap gap-2">
            <div
              v-for="a in unscheduledActivities"
              :key="a.id"
              class="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-surface-200 bg-surface-50 cursor-pointer hover:bg-surface-100 transition-colors"
              @click="openEdit(a)"
            >
              <span :class="['w-2 h-2 rounded-full shrink-0', priorityDotClass(a.priority)]" />
              <span class="text-sm font-semibold text-surface-900">{{ a.title }}</span>
              <span v-if="a.client_name" class="text-xs text-surface-500">{{ a.client_name }}</span>
            </div>
          </div>
        </template>
      </Card>
    </template>

    <!-- ── List View ─────────────────────────────────────────────────────── -->
    <template v-else-if="viewMode === 'list'">
      <Card class="shadow-sm!">
        <template #content>
          <DataTable
            v-model:selection="selected"
            :value="activities"
            :loading="loading"
            size="small"
            data-key="id"
            :row-class="() => 'cursor-pointer'"
            @row-click="onRowClick"
          >
            <template #empty>
              <div class="text-sm text-surface-400 py-8 text-center">No activities found</div>
            </template>

            <Column selection-mode="multiple" style="width: 44px" />

            <Column field="created_at" header="Created" style="width: 140px">
              <template #body="{ data }">
                <span class="text-sm text-surface-700">{{ fmtDateTime(data.created_at) }}</span>
              </template>
            </Column>

            <Column field="activity_type" header="Type" style="width: 160px">
              <template #body="{ data }">
                <span class="text-sm text-surface-700">
                  {{ data.related_document_category || typeLabel(data.activity_type) }}
                </span>
              </template>
            </Column>

            <Column header="Client" style="min-width: 140px">
              <template #body="{ data }">
                <RouterLink
                  v-if="data.client_customer_code"
                  :to="`/accounts/${data.client_customer_code}`"
                  class="text-sm font-semibold text-primary hover:underline"
                  @click.stop
                >
                  {{ data.client_name || data.client_customer_code }}
                </RouterLink>
                <span v-else class="text-surface-300">—</span>
              </template>
            </Column>

            <Column field="title" header="Title" style="min-width: 200px">
              <template #body="{ data }">
                <span class="text-sm font-semibold text-surface-900">{{ data.title }}</span>
              </template>
            </Column>

            <Column header="Policy" style="width: 140px">
              <template #body="{ data }">
                <span v-if="data.related_policy_number" class="text-sm text-surface-700">
                  {{ data.related_policy_number }}
                </span>
                <span v-else class="text-surface-300">—</span>
              </template>
            </Column>

            <Column field="priority" header="Priority" style="width: 100px">
              <template #body="{ data }">
                <Tag
                  :value="data.priority?.toUpperCase()"
                  :severity="prioritySeverity(data.priority)"
                />
              </template>
            </Column>

            <Column field="status" header="Status" style="width: 100px">
              <template #body="{ data }">
                <Tag
                  :value="data.status === 'open' ? 'Open' : 'Closed'"
                  :severity="data.status === 'open' ? 'success' : 'secondary'"
                  class="cursor-pointer"
                  @click.stop="toggleStatus(data)"
                />
              </template>
            </Column>

            <Column field="follow_up_date" header="Follow Up" style="width: 120px">
              <template #body="{ data }">
                <span
                  v-if="data.follow_up_date"
                  :class="
                    isOverdue(data.follow_up_date) && data.status === 'open'
                      ? 'text-sm font-semibold text-red-600'
                      : 'text-sm text-surface-700'
                  "
                >
                  {{ fmtDate(data.follow_up_date) }}
                </span>
                <span v-else class="text-surface-300">—</span>
              </template>
            </Column>

            <Column header="" style="width: 80px">
              <template #body="{ data }">
                <div class="flex items-center gap-1" @click.stop>
                  <Button
                    icon="pi pi-pencil"
                    text
                    rounded
                    size="small"
                    v-tooltip.top="'Edit'"
                    @click="openEdit(data)"
                  />
                </div>
              </template>
            </Column>
          </DataTable>

          <!-- Pagination -->
          <div v-if="total > perPage" class="flex items-center justify-between mt-4">
            <span class="text-sm text-surface-500">
              Showing {{ (page - 1) * perPage + 1 }}–{{ Math.min(page * perPage, total) }} of
              <span class="font-semibold text-surface-900">{{ total }}</span>
            </span>
            <Paginator
              :rows="perPage"
              :total-records="total"
              :first="(page - 1) * perPage"
              @page="onPageChange"
            />
          </div>
        </template>
      </Card>
    </template>

    <!-- ── Dialogs ───────────────────────────────────────────────────────── -->
    <ActivityDialog
      v-model:visible="showDialog"
      :activity="editingActivity"
      :prefilled-follow-up-date="newActivityDate"
      @saved="onActivitySaved"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted, onActivated, onDeactivated } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Card from "primevue/card";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import Paginator from "primevue/paginator";
import FullCalendar from "@fullcalendar/vue3";
import themePlugin from "@fullcalendar/vue3/themes/breezy";
import dayGridPlugin from "@fullcalendar/vue3/daygrid";
import listPlugin from "@fullcalendar/vue3/list";
import interactionPlugin from "@fullcalendar/vue3/interaction";
import type { CalendarOptions, EventClickInfo, DateClickInfo } from "@fullcalendar/vue3";
import "@fullcalendar/vue3/skeleton.css";
import "@fullcalendar/vue3/themes/breezy/theme.css";
import "@fullcalendar/vue3/themes/breezy/palettes/indigo.css";
import ICAL from "ical.js";
import { api } from "@/services/api";
import { activitiesApi, type ClientActivity } from "@/services/activitiesApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";
import { isGoogleReauthError } from "@/utils/googleReauth";
import { fmtDate, fmtDateTime } from "@/utils/datetime";
import ActivityDialog from "@/components/ActivityDialog.vue";
import WorkQueuePanel, { type WorkQueueFilter } from "@/components/work-queue/WorkQueuePanel.vue";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

// ─── View mode ────────────────────────────────────────────────────────────────

type ActivitiesViewMode = "queue" | "calendar" | "list";

const VALID_QUEUE_FILTERS: WorkQueueFilter[] = [
  "all",
  "overdue",
  "pending_financial",
  "activity",
  "renewal",
  "x_date",
];

function parseViewQuery(raw: unknown): ActivitiesViewMode {
  if (raw === "calendar" || raw === "list" || raw === "queue") return raw;
  return "queue";
}

function parseFilterQuery(raw: unknown): WorkQueueFilter {
  if (typeof raw === "string" && VALID_QUEUE_FILTERS.includes(raw as WorkQueueFilter)) {
    return raw as WorkQueueFilter;
  }
  return "all";
}

const viewMode = ref<ActivitiesViewMode>(parseViewQuery(route.query.view));
const queueFilter = ref<WorkQueueFilter>(parseFilterQuery(route.query.kind));
const workQueueRef = ref<InstanceType<typeof WorkQueuePanel> | null>(null);

function setViewMode(mode: ActivitiesViewMode) {
  viewMode.value = mode;
  const query: Record<string, string> = { view: mode };
  if (mode === "queue" && queueFilter.value !== "all") {
    query.kind = queueFilter.value;
  }
  void router.replace({ query });
}

function onQueueFilterChange(filter: WorkQueueFilter) {
  queueFilter.value = filter;
  if (viewMode.value === "queue") {
    const query: Record<string, string> = { view: "queue" };
    if (filter !== "all") query.kind = filter;
    void router.replace({ query });
  }
}

watch(
  () => [route.query.view, route.query.kind] as const,
  ([rawView, rawKind]) => {
    if (rawView !== undefined) viewMode.value = parseViewQuery(rawView);
    if (rawKind !== undefined) {
      queueFilter.value = parseFilterQuery(rawKind);
      if (rawView === undefined) viewMode.value = "queue";
    }
  },
);

// ─── State ────────────────────────────────────────────────────────────────────

const activities = ref<ClientActivity[]>([]);
const loading = ref(false);
const total = ref(0);
const page = ref(1);
const perPage = 25;
const selected = ref<ClientActivity[]>([]);
const unscheduledActivities = ref<ClientActivity[]>([]);
const calendarRef = ref<InstanceType<typeof FullCalendar> | null>(null);
const showDialog = ref(false);
const editingActivity = ref<ClientActivity | null>(null);
const newActivityDate = ref<string | null>(null);
const importFileRef = ref<HTMLInputElement | null>(null);
const hasImportedCalendar = ref(false);
const importedFileName = ref("");
const exporting = ref(false);

// ─── Google Calendar state ────────────────────────────────────────────────────

const gcalConnected = ref(false);
const gcalEmail = ref<string | null>(null);
const gcalLastSynced = ref<Date | null>(null);
const gcalTickCount = ref(0); // incremented each minute so the "X min ago" label re-renders
let gcalSyncTimer: ReturnType<typeof setInterval> | null = null;
let gcalTickTimer: ReturnType<typeof setInterval> | null = null;

const GCAL_SYNC_INTERVAL_MS = 5 * 60 * 1000; // 5 minutes

const gcalLastSyncedLabel = computed(() => {
  gcalTickCount.value; // reactive dependency
  if (!gcalLastSynced.value) return "";
  const diffMin = Math.floor((Date.now() - gcalLastSynced.value.getTime()) / 60000);
  if (diffMin < 1) return "just now";
  if (diffMin === 1) return "1 min ago";
  return `${diffMin} min ago`;
});

function startGcalSyncTimer() {
  stopGcalSyncTimer();
  gcalSyncTimer = setInterval(() => {
    if (gcalConnected.value && viewMode.value === "calendar") {
      calendarRef.value?.getApi().getEventSourceById("google-calendar")?.refetch();
    }
  }, GCAL_SYNC_INTERVAL_MS);
  // Tick every 60s so the "X min ago" label stays current
  gcalTickTimer = setInterval(() => {
    gcalTickCount.value++;
  }, 60000);
}

function stopGcalSyncTimer() {
  if (gcalSyncTimer !== null) {
    clearInterval(gcalSyncTimer);
    gcalSyncTimer = null;
  }
  if (gcalTickTimer !== null) {
    clearInterval(gcalTickTimer);
    gcalTickTimer = null;
  }
}

// ─── Filters ──────────────────────────────────────────────────────────────────

const filters = ref({
  status: "open",
  activity_type: "all",
  priority: "all",
  client_customer_code: "",
  search: "",
});

const statusOptions = [
  { label: "All Status", value: "all" },
  { label: "Open", value: "open" },
  { label: "Closed", value: "closed" },
];

const typeOptions = [
  { label: "All Types", value: "all" },
  { label: "Manual", value: "manual" },
  { label: "Follow Up", value: "follow_up" },
  { label: "Phone Call", value: "call" },
  { label: "Meeting", value: "meeting" },
  { label: "Note", value: "note" },
  { label: "Email Sent", value: "email_sent" },
  { label: "Policy Change", value: "policy_change" },
  { label: "Policy Renewal", value: "policy_renewal" },
  { label: "Policy Cancellation", value: "policy_cancellation" },
  { label: "Document Generated", value: "document_generated" },
  { label: "Document Uploaded", value: "document_uploaded" },
  { label: "Certificate Issued", value: "certificate_issued" },
];

const priorityOptions = [
  { label: "All Priorities", value: "all" },
  { label: "Low", value: "low" },
  { label: "Medium", value: "medium" },
  { label: "High", value: "high" },
  { label: "Urgent", value: "urgent" },
];

// ─── Calendar helpers ─────────────────────────────────────────────────────────

const PRIORITY_COLORS: Record<string, string> = {
  urgent: "#ef4444",
  high: "#f97316",
  medium: "#3b82f6",
  low: "#64748b",
};

function priorityColor(priority: string, closed = false): string {
  if (closed) return "#9ca3af";
  return PRIORITY_COLORS[priority] ?? "#3b82f6";
}

function mapToCalendarEvent(a: ClientActivity) {
  const color = priorityColor(a.priority, a.status === "closed");
  return {
    id: String(a.id),
    title: a.client_name ? `${a.client_name} — ${a.title}` : a.title,
    start: a.follow_up_date!,
    allDay: true,
    color,
    contrastColor: "#ffffff",
    className: a.status === "closed" ? ["icm-event-closed"] : [],
    extendedProps: { activity: a },
  };
}

function buildFilterParams(): Record<string, unknown> {
  const p: Record<string, unknown> = { include: "client" };
  if (filters.value.status !== "all") p["filter[status_eq]"] = filters.value.status;
  if (filters.value.activity_type !== "all")
    p["filter[activity_type_eq]"] = filters.value.activity_type;
  if (filters.value.priority !== "all") p["filter[priority_eq]"] = filters.value.priority;
  if (filters.value.client_customer_code)
    p["filter[client_customer_code_eq]"] = filters.value.client_customer_code;
  if (filters.value.search) p["filter[title_icontains]"] = filters.value.search;
  return p;
}

// ─── Google Calendar event source ────────────────────────────────────────────

async function fetchGcalEvents(
  fetchInfo: { startStr: string; endStr: string },
  successCallback: (events: object[]) => void,
  failureCallback: (error: Error) => void,
) {
  if (!gcalConnected.value) {
    successCallback([]);
    return;
  }
  try {
    const result = await googleCalendarApi.getEvents(fetchInfo.startStr, fetchInfo.endStr);
    gcalLastSynced.value = new Date();
    successCallback(result.data.data);
  } catch (e) {
    if (isGoogleReauthError(e)) {
      gcalConnected.value = false;
      gcalEmail.value = null;
      gcalLastSynced.value = null;
      stopGcalSyncTimer();
      clearGcalState();
    }
    failureCallback(e instanceof Error ? e : new Error("Failed to load Google Calendar events"));
  }
}

const GCAL_STORAGE_KEY = "gcal_state";

function loadCachedGcalState() {
  try {
    const raw = localStorage.getItem(GCAL_STORAGE_KEY);
    if (!raw) return;
    const { connected, email } = JSON.parse(raw);
    gcalConnected.value = !!connected;
    gcalEmail.value = email ?? null;
    if (gcalConnected.value) startGcalSyncTimer();
  } catch {
    /* ignore corrupt cache */
  }
}

function saveGcalState() {
  localStorage.setItem(
    GCAL_STORAGE_KEY,
    JSON.stringify({
      connected: gcalConnected.value,
      email: gcalEmail.value,
    }),
  );
}

function clearGcalState() {
  localStorage.removeItem(GCAL_STORAGE_KEY);
}

async function checkGcalStatus() {
  try {
    const result = await googleCalendarApi.getStatus();
    const wasConnected = gcalConnected.value;
    gcalConnected.value = result.data.data.connected;
    gcalEmail.value = result.data.data.email ?? null;
    if (gcalConnected.value) {
      saveGcalState();
      startGcalSyncTimer();
    } else {
      clearGcalState();
      if (wasConnected) stopGcalSyncTimer();
    }
  } catch {
    // API unreachable — keep cached state so UI stays usable
    console.warn("[GCal] Status check failed; using cached connection state");
  }
}

// ─── Calendar event source ────────────────────────────────────────────────────

async function fetchCalendarEvents(
  fetchInfo: { startStr: string; endStr: string },
  successCallback: (events: object[]) => void,
  failureCallback: (error: Error) => void,
) {
  try {
    const params = {
      ...buildFilterParams(),
      limit: 1000,
      "filter[follow_up_date_gte]": fetchInfo.startStr.slice(0, 10),
      "filter[follow_up_date_lte]": fetchInfo.endStr.slice(0, 10),
    };
    const result = await activitiesApi.list(params);
    successCallback(result.data.map(mapToCalendarEvent));
    loadUnscheduled();
  } catch (e) {
    failureCallback(e instanceof Error ? e : new Error("Failed to load activities"));
  }
}

async function loadUnscheduled() {
  try {
    const params = {
      ...buildFilterParams(),
      limit: 50,
      "filter[follow_up_date_isnull]": "true",
      "filter[status_eq]": "open",
    };
    const result = await activitiesApi.list(params);
    unscheduledActivities.value = result.data;
  } catch {
    /* non-critical */
  }
}

// ─── Calendar options ─────────────────────────────────────────────────────────

const calendarOptions = computed<CalendarOptions>(() => ({
  plugins: [themePlugin, dayGridPlugin, listPlugin, interactionPlugin],
  initialView: "dayGridMonth",
  headerToolbar: {
    left: "prev,next today",
    center: "title",
    right: "dayGridMonth,listMonth",
  },
  buttons: {
    today: { text: "Today" },
    dayGridMonth: { text: "Month" },
    listMonth: { text: "Agenda" },
  },
  eventSources: [
    { id: "activities", events: fetchCalendarEvents },
    { id: "google-calendar", events: fetchGcalEvents },
  ],
  dateClick: onDateClick,
  eventClick: onEventClick,
  height: "auto",
  firstDay: 0,
  dayMaxEvents: 4,
  eventDisplay: "block",
  displayEventTime: false,
  nowIndicator: true,
}));

function onDateClick(arg: DateClickInfo) {
  newActivityDate.value = arg.dateStr;
  editingActivity.value = null;
  showDialog.value = true;
}

function onEventClick(arg: EventClickInfo) {
  const activity = arg.event.extendedProps?.activity as ClientActivity | undefined;
  if (!activity) return; // imported event — not editable
  newActivityDate.value = null;
  openEdit(activity);
}

// ─── List mode loading ────────────────────────────────────────────────────────

async function loadActivities() {
  loading.value = true;
  try {
    const params = {
      ...buildFilterParams(),
      page: page.value,
      limit: perPage,
      sort: "created_at",
      order: "desc" as const,
    };
    const result = await activitiesApi.list(params);
    activities.value = result.data;
    total.value = result.total;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load activities",
      life: 3000,
    });
  } finally {
    loading.value = false;
  }
}

function applyFilters() {
  page.value = 1;
  if (viewMode.value === "list") {
    loadActivities();
  } else {
    calendarRef.value?.getApi().refetchEvents();
    loadUnscheduled();
  }
}

// ─── Import / Export ──────────────────────────────────────────────────────────

function onImportFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;
  clearImport();
  const reader = new FileReader();
  reader.onload = (e) => {
    try {
      const text = e.target?.result as string;
      const jcal = ICAL.parse(text);
      const comp = new ICAL.Component(jcal);
      const vevents = comp.getAllSubcomponents("vevent");
      const fcEvents = vevents.map((vevent: ICAL.Component) => {
        const ev = new ICAL.Event(vevent);
        const start = ev.startDate;
        const end = ev.endDate;
        const base = {
          id: `ics-${ev.uid ?? Math.random()}`,
          title: ev.summary ?? "(no title)",
          start: start.toJSDate(),
          allDay: start.isDate,
          color: "#8b5cf6",
          contrastColor: "#ffffff",
          extendedProps: { imported: true },
        };
        return end ? { ...base, end: end.toJSDate() } : base;
      });
      calendarRef.value?.getApi().addEventSource({
        id: "imported-ics",
        events: fcEvents,
      });
      hasImportedCalendar.value = true;
      importedFileName.value = file.name;
      toast.add({
        severity: "info",
        summary: "Imported",
        detail: `${fcEvents.length} events overlaid`,
        life: 2500,
      });
    } catch {
      toast.add({
        severity: "error",
        summary: "Import failed",
        detail: "Could not parse the .ics file",
        life: 3500,
      });
    }
  };
  reader.readAsText(file);
  if (importFileRef.value) importFileRef.value.value = "";
}

function clearImport() {
  calendarRef.value?.getApi().getEventSourceById("imported-ics")?.remove();
  hasImportedCalendar.value = false;
  importedFileName.value = "";
}

async function exportIcs() {
  exporting.value = true;
  try {
    const params = { ...buildFilterParams() };
    delete params.include;
    const response = await api.get("/activities/export.ics", { params, responseType: "blob" });
    const blob = new Blob([response.data], { type: "text/calendar" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "activities.ics";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast.add({
      severity: "success",
      summary: "Exported",
      detail: "Calendar file downloaded",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to export activities",
      life: 3000,
    });
  } finally {
    exporting.value = false;
  }
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function typeLabel(type: string): string {
  return typeOptions.find((o) => o.value === type)?.label ?? type;
}

function prioritySeverity(priority: string | undefined): string {
  switch (priority) {
    case "urgent":
      return "danger";
    case "high":
      return "warn";
    case "medium":
      return "info";
    case "low":
      return "success";
    default:
      return "secondary";
  }
}

function priorityDotClass(priority: string): string {
  switch (priority) {
    case "urgent":
      return "bg-red-500";
    case "high":
      return "bg-orange-500";
    case "medium":
      return "bg-blue-500";
    case "low":
      return "bg-slate-400";
    default:
      return "bg-surface-400";
  }
}

function isOverdue(dateStr: string): boolean {
  return new Date(dateStr) < new Date();
}

// ─── Computed ─────────────────────────────────────────────────────────────────

const canBulkClose = computed(() => selected.value.some((a) => a.status === "open"));
const canBulkOpen = computed(() => selected.value.some((a) => a.status === "closed"));

// ─── Actions ──────────────────────────────────────────────────────────────────

function openCreate() {
  editingActivity.value = null;
  newActivityDate.value = null;
  showDialog.value = true;
}

function openEdit(activity: ClientActivity) {
  editingActivity.value = activity;
  newActivityDate.value = null;
  showDialog.value = true;
}

async function openEditById(activityId: number) {
  try {
    const activity = await activitiesApi.get(activityId);
    openEdit(activity);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Unable to load activity details",
      life: 3000,
    });
  }
}

function onRowClick(event: { data: ClientActivity }) {
  openEdit(event.data);
}

function onActivitySaved() {
  showDialog.value = false;
  notifyWorkQueueUpdated();
  if (viewMode.value === "queue") {
    void workQueueRef.value?.refresh();
  } else if (viewMode.value === "list") {
    loadActivities();
  } else {
    calendarRef.value?.getApi().refetchEvents();
    loadUnscheduled();
  }
}

function onPageChange(event: { page: number }) {
  page.value = event.page + 1;
  loadActivities();
}

async function toggleStatus(activity: ClientActivity) {
  try {
    await activitiesApi.update(activity.id, {
      status: activity.status === "open" ? "closed" : "open",
    });
    loadActivities();
    notifyWorkQueueUpdated();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to update status",
      life: 3000,
    });
  }
}

async function bulkClose() {
  const ids = selected.value.filter((a) => a.status === "open").map((a) => a.id);
  if (!ids.length) return;
  try {
    await Promise.all(ids.map((id) => activitiesApi.update(id, { status: "closed" })));
    selected.value = [];
    loadActivities();
    notifyWorkQueueUpdated();
    toast.add({
      severity: "success",
      summary: "Done",
      detail: `${ids.length} activities closed`,
      life: 3000,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to close activities",
      life: 3000,
    });
  }
}

async function bulkOpen() {
  const ids = selected.value.filter((a) => a.status === "closed").map((a) => a.id);
  if (!ids.length) return;
  try {
    await Promise.all(ids.map((id) => activitiesApi.update(id, { status: "open" })));
    selected.value = [];
    loadActivities();
    notifyWorkQueueUpdated();
    toast.add({
      severity: "success",
      summary: "Done",
      detail: `${ids.length} activities reopened`,
      life: 3000,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to reopen activities",
      life: 3000,
    });
  }
}

// ─── Watch ────────────────────────────────────────────────────────────────────

watch(viewMode, (mode) => {
  if (mode === "list") loadActivities();
  else if (mode === "calendar") loadUnscheduled();
  else if (mode === "queue") void workQueueRef.value?.refresh();
});

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(async () => {
  // Load cached connection state immediately (before async status check).
  // Connecting/disconnecting Google Calendar is managed on the Account
  // Settings → Integrations page; this page only reflects that state.
  loadCachedGcalState();

  await checkGcalStatus();
  if (viewMode.value === "list") loadActivities();
  else if (viewMode.value === "calendar") loadUnscheduled();
});

onActivated(async () => {
  // Re-check Google status in case user connected / disconnected in another tab
  await checkGcalStatus();
  if (viewMode.value === "queue") void workQueueRef.value?.refresh();
  else if (viewMode.value === "list") loadActivities();
  else calendarRef.value?.getApi().refetchEvents();
});

onDeactivated(() => {
  // Pause background sync while the page is not visible (KeepAlive)
  stopGcalSyncTimer();
});

onUnmounted(() => {
  stopGcalSyncTimer();
});
</script>

<style>
/* ── FullCalendar v7 (Breezy theme, indigo palette) — brand-match override ── */
.icm-calendar {
  --fc-breezy-primary: #6366f1;
  --fc-breezy-primary-over: #4f46e5;
  font-family: Inter, system-ui, sans-serif;
}

.icm-calendar .icm-event-closed {
  opacity: 0.5;
  text-decoration: line-through;
}
</style>
