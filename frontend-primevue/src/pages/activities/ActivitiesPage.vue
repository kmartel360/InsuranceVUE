<template>
  <div class="space-y-4">
    <!-- ── Page header ───────────────────────────────────────────────────── -->
    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div>
        <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">
          To-Do &amp; Activities
        </h2>
        <p class="text-xs text-surface-500 m-0 mt-0.5">
          Pending financials, open activities, renewals within 20 days, and prospect X-dates
        </p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <!-- View toggle -->
        <div
          class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs"
          role="group"
          aria-label="Activities view mode"
        >
          <button
            type="button"
            :class="[
              'rounded-[2px] border-0 px-2.5 py-1 flex items-center gap-1.5 transition-colors cursor-pointer',
              viewMode === 'queue'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent font-medium text-surface-500 hover:text-surface-900',
            ]"
            :aria-pressed="viewMode === 'queue'"
            @click="setViewMode('queue')"
          >
            <i class="pi pi-inbox text-xs" /> To-Do Queue
          </button>
          <button
            type="button"
            :class="[
              'rounded-[2px] border-0 px-2.5 py-1 flex items-center gap-1.5 transition-colors cursor-pointer',
              viewMode === 'calendar'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent font-medium text-surface-500 hover:text-surface-900',
            ]"
            :aria-pressed="viewMode === 'calendar'"
            @click="setViewMode('calendar')"
          >
            <i class="pi pi-calendar text-xs" /> Calendar
          </button>
          <button
            type="button"
            :class="[
              'rounded-[2px] border-0 px-2.5 py-1 flex items-center gap-1.5 transition-colors cursor-pointer',
              viewMode === 'list'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent font-medium text-surface-500 hover:text-surface-900',
            ]"
            :aria-pressed="viewMode === 'list'"
            @click="setViewMode('list')"
          >
            <i class="pi pi-list text-xs" /> All Activities
          </button>
        </div>

        <Button
          v-if="gcalConnected"
          label="New Calendar Event"
          icon="pi pi-calendar-plus"
          severity="secondary"
          outlined
          size="small"
          class="h-8!"
          @click="openCreateGcalEvent()"
        />
        <Button
          v-if="canWriteActivities"
          label="New Activity"
          icon="pi pi-plus"
          size="small"
          class="h-8!"
          @click="openCreate()"
        />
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
    <section v-if="viewMode !== 'queue'" class="im-panel p-4">
      <div class="grid grid-cols-2 gap-3 md:grid-cols-5">
        <div>
          <label
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Status</label
          >
          <Select
            v-model="filters.status"
            :options="statusOptions"
            option-label="label"
            option-value="value"
            size="small"
            class="w-full"
            @change="applyFilters"
          />
        </div>
        <div>
          <label
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Type</label
          >
          <Select
            v-model="filters.activity_type"
            :options="typeOptions"
            option-label="label"
            option-value="value"
            size="small"
            class="w-full"
            @change="applyFilters"
          />
        </div>
        <div>
          <label
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Priority</label
          >
          <Select
            v-model="filters.priority"
            :options="priorityOptions"
            option-label="label"
            option-value="value"
            size="small"
            class="w-full"
            @change="applyFilters"
          />
        </div>
        <div>
          <label
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Client Code</label
          >
          <InputText
            v-model="filters.client_customer_code"
            placeholder="e.g. ABC001"
            size="small"
            class="w-full tabular-nums"
            @keyup.enter="applyFilters"
          />
        </div>
        <div>
          <label
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Search Title</label
          >
          <IconField>
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="filters.search"
              placeholder="Search…"
              size="small"
              class="w-full"
              @keyup.enter="applyFilters"
            />
          </IconField>
        </div>
      </div>

      <!-- Google Calendar indicator -->
      <div
        v-if="gcalConnected"
        class="mt-3 flex flex-wrap items-center gap-3 rounded-[2px] border border-emerald-200 border-l-[3px] border-l-emerald-600 bg-emerald-50 px-3 py-2 dark:border-emerald-800/60 dark:bg-emerald-950/40"
      >
        <i class="pi pi-google text-xs text-emerald-700 dark:text-emerald-400" />
        <span class="flex-1 text-xs text-emerald-800 dark:text-emerald-200">
          Google Calendar connected
          <span v-if="gcalEmail" class="ml-1 font-semibold">{{ gcalEmail }}</span>
          <span class="ml-1 text-xs text-emerald-700/80 dark:text-emerald-300/80"
            >(green events)</span
          >
        </span>
        <span v-if="gcalLastSynced" class="shrink-0 text-xs text-emerald-700 dark:text-emerald-300">
          Synced {{ gcalLastSyncedLabel }}
        </span>
        <span class="shrink-0 text-xs text-emerald-700/80 dark:text-emerald-300/80"
          >&middot; auto-syncs every 5 min</span
        >
        <RouterLink
          to="/account-settings?tab=integrations"
          class="shrink-0 text-xs font-semibold text-emerald-800 underline dark:text-emerald-300"
        >
          Manage connection
        </RouterLink>
      </div>

      <!-- List mode bulk actions -->
      <div
        v-if="viewMode === 'list' && selected.length"
        class="mt-3 flex items-center gap-3 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2"
      >
        <span class="text-xs tabular-nums text-surface-700">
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
    </section>

    <!-- ── Calendar View ─────────────────────────────────────────────────── -->
    <template v-if="viewMode === 'calendar'">
      <section class="im-panel p-4">
        <FullCalendar ref="calendarRef" :options="calendarOptions" class="icm-calendar" />
      </section>

      <!-- Unscheduled activities -->
      <section v-if="unscheduledActivities.length > 0" class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <div class="flex items-center gap-2">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Unscheduled
            </span>
            <span class="text-xs text-surface-400">(open, no follow-up date set)</span>
          </div>
        </div>
        <div class="flex flex-wrap gap-2 p-4">
          <button
            v-for="a in unscheduledActivities"
            :key="a.id"
            type="button"
            class="flex cursor-pointer items-center gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-2.5 py-1.5 text-left transition-colors hover:bg-surface-100"
            @click="openEdit(a)"
          >
            <span :class="['h-1.5 w-1.5 shrink-0 rounded-none', priorityDotClass(a.priority)]" />
            <span class="text-xs font-semibold text-surface-900">{{ a.title }}</span>
            <span v-if="a.client_name" class="text-xs text-surface-500">{{ a.client_name }}</span>
          </button>
        </div>
      </section>
    </template>

    <!-- ── List View ─────────────────────────────────────────────────────── -->
    <template v-else-if="viewMode === 'list'">
      <section class="im-panel overflow-hidden">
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
            <div class="py-8 text-center text-sm text-surface-400">No activities found</div>
          </template>

          <Column selection-mode="multiple" style="width: 44px" />

          <Column
            field="created_at"
            header="Created"
            header-class="hidden lg:table-cell"
            body-class="hidden lg:table-cell"
            style="width: 140px"
          >
            <template #body="{ data }">
              <span class="text-sm tabular-nums text-surface-700">{{
                fmtDateTime(data.created_at)
              }}</span>
            </template>
          </Column>

          <Column
            field="activity_type"
            header="Type"
            header-class="hidden md:table-cell"
            body-class="hidden md:table-cell"
            style="width: 160px"
          >
            <template #body="{ data }">
              <span class="text-sm text-surface-700">
                {{ data.related_document_category || typeLabel(data.activity_type) }}
              </span>
            </template>
          </Column>

          <Column
            header="Client"
            header-class="hidden md:table-cell"
            body-class="hidden md:table-cell"
            style="min-width: 140px"
          >
            <template #body="{ data }">
              <RouterLink
                v-if="data.client_customer_code"
                :to="`/accounts/${data.client_customer_code}`"
                class="text-sm font-semibold text-surface-900 no-underline hover:text-primary hover:underline"
                @click.stop
              >
                {{ data.client_name || data.client_customer_code }}
              </RouterLink>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column field="title" header="Title">
            <template #body="{ data }">
              <div class="min-w-0">
                <span class="block text-sm font-semibold text-surface-900">{{ data.title }}</span>
                <div class="md:hidden mt-0.5 flex flex-wrap items-center gap-x-2 text-[11px] text-surface-500 tabular-nums">
                  <span v-if="data.client_name || data.client_customer_code" class="font-medium text-surface-700">
                    {{ data.client_name || data.client_customer_code }}
                  </span>
                  <span>{{ data.related_document_category || typeLabel(data.activity_type) }}</span>
                  <span
                    v-if="data.follow_up_date"
                    :class="
                      isOverdue(data.follow_up_date) && data.status === 'open'
                        ? 'font-semibold text-red-600'
                        : ''
                    "
                  >
                    &middot; Due {{ fmtDate(data.follow_up_date) }}
                  </span>
                </div>
              </div>
            </template>
          </Column>

          <Column
            header="Policy"
            header-class="hidden lg:table-cell"
            body-class="hidden lg:table-cell"
            style="width: 140px"
          >
            <template #body="{ data }">
              <span v-if="data.related_policy_number" class="text-sm tabular-nums text-surface-700">
                {{ data.related_policy_number }}
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column
            field="priority"
            header="Priority"
            header-class="hidden sm:table-cell"
            body-class="hidden sm:table-cell"
            style="width: 100px"
          >
            <template #body="{ data }">
              <Tag
                :value="data.priority?.toUpperCase()"
                :severity="prioritySeverity(data.priority)"
              />
            </template>
          </Column>

          <Column field="status" header="Status" style="width: 90px">
            <template #body="{ data }">
              <Tag
                :value="data.status === 'open' ? 'Open' : 'Closed'"
                :severity="data.status === 'open' ? 'success' : 'secondary'"
                class="cursor-pointer"
                @click.stop="toggleStatus(data)"
              />
            </template>
          </Column>

          <Column
            field="follow_up_date"
            header="Follow Up"
            header-class="hidden md:table-cell"
            body-class="hidden md:table-cell"
            style="width: 120px"
          >
            <template #body="{ data }">
              <span
                v-if="data.follow_up_date"
                :class="
                  isOverdue(data.follow_up_date) && data.status === 'open'
                    ? 'text-sm font-semibold tabular-nums text-red-600'
                    : 'text-sm tabular-nums text-surface-700'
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
                  size="small"
                  severity="secondary"
                  class="h-7! w-7!"
                  aria-label="Edit activity"
                  v-tooltip.top="'Edit'"
                  @click="openEdit(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>

        <!-- Pagination -->
        <div
          v-if="total > perPage"
          class="flex flex-wrap items-center justify-between gap-2 border-t border-surface-200 bg-surface-50 px-4 py-2.5"
        >
          <span class="text-xs tabular-nums text-surface-500">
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
      </section>
    </template>

    <!-- ── Dialogs ───────────────────────────────────────────────────────── -->
    <ActivityDialog
      v-model:visible="showDialog"
      :activity="editingActivity"
      :prefilled-follow-up-date="newActivityDate"
      :gcal-connected="gcalConnected"
      @saved="onActivitySaved"
    />
    <GoogleEventDialog
      v-model:visible="showGcalDialog"
      :event="editingGcalEvent"
      :initial-date="newGcalDate"
      :initial-time="newGcalTime"
      @saved="onGcalEventChanged"
      @deleted="onGcalEventChanged"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted, onActivated, onDeactivated } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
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
import timeGridPlugin from "@fullcalendar/vue3/timegrid";
import listPlugin from "@fullcalendar/vue3/list";
import interactionPlugin from "@fullcalendar/vue3/interaction";
import type {
  CalendarOptions,
  EventClickInfo,
  DateClickInfo,
  EventDropInfo,
} from "@fullcalendar/vue3";
import "@fullcalendar/vue3/skeleton.css";
import "@fullcalendar/vue3/themes/breezy/theme.css";
import "@fullcalendar/vue3/themes/breezy/palettes/indigo.css";
import { activitiesApi, type ClientActivity } from "@/services/activitiesApi";
import { googleCalendarApi } from "@/services/googleCalendarApi";
import { isGoogleReauthError } from "@/utils/googleReauth";
import { fmtDate, fmtDateTime, todayAppDateIso } from "@/utils/datetime";
import { useAuthStore } from "@/stores/auth";
import ActivityDialog from "@/components/ActivityDialog.vue";
import GoogleEventDialog, {
  type EditableGoogleEvent,
} from "@/components/calendar/GoogleEventDialog.vue";
import WorkQueuePanel, { type WorkQueueFilter } from "@/components/work-queue/WorkQueuePanel.vue";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();
const canWriteActivities = computed(() =>
  authStore.isAdmin ||
  (typeof authStore.hasPermission === "function" ? authStore.hasPermission("clients.write") : true),
);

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
const showGcalDialog = ref(false);
const editingGcalEvent = ref<EditableGoogleEvent | null>(null);
const newGcalDate = ref<string | null>(null);
const newGcalTime = ref<string | null>(null);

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
  urgent: "#dc2626",
  high: "#d97706",
  medium: "#273f57",
  low: "#6b7280",
};

function priorityColor(priority: string, closed = false): string {
  if (closed) return "#9ca3af";
  return PRIORITY_COLORS[priority] ?? "#273f57";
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
  plugins: [themePlugin, dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin],
  initialView: "dayGridMonth",
  headerToolbar: {
    left: "prev,next today",
    center: "title",
    right: "dayGridMonth,timeGridWeek,timeGridDay,listMonth",
  },
  buttons: {
    today: { text: "Today" },
    dayGridMonth: { text: "Month" },
    timeGridWeek: { text: "Week" },
    timeGridDay: { text: "Day" },
    listMonth: { text: "Agenda" },
  },
  eventSources: [
    { id: "activities", events: fetchCalendarEvents },
    { id: "google-calendar", events: fetchGcalEvents },
  ],
  editable: true,
  eventDurationEditable: false,
  dateClick: onDateClick,
  eventClick: onEventClick,
  eventDrop: onEventDrop,
  height: "auto",
  firstDay: 0,
  dayMaxEvents: 4,
  eventDisplay: "block",
  displayEventTime: true,
  nowIndicator: true,
}));

function openCreateGcalEvent(initialDate: string | null = null, initialTime: string | null = null) {
  editingGcalEvent.value = null;
  newGcalDate.value = initialDate;
  newGcalTime.value = initialTime;
  showGcalDialog.value = true;
}

function onGcalEventChanged() {
  calendarRef.value?.getApi().getEventSourceById("google-calendar")?.refetch();
}

function onDateClick(arg: DateClickInfo) {
  // Clicking a time slot in Week/Day view opens a Google Calendar event when connected.
  if (arg.dateStr.includes("T") && gcalConnected.value) {
    const [datePart, timePart] = arg.dateStr.split("T");
    openCreateGcalEvent(datePart ?? null, timePart?.slice(0, 5) ?? null);
    return;
  }
  newActivityDate.value = arg.dateStr.slice(0, 10);
  editingActivity.value = null;
  showDialog.value = true;
}

function onEventClick(arg: EventClickInfo) {
  const ext = arg.event.extendedProps ?? {};
  if (ext.source === "google" && ext.gcal_id) {
    editingGcalEvent.value = {
      gcalId: String(ext.gcal_id),
      title: arg.event.title,
      start: arg.event.startStr,
      end: arg.event.endStr || null,
      allDay: arg.event.allDay,
      description: String(ext.description ?? ""),
      location: String(ext.location ?? ""),
      htmlLink: String(ext.html_link ?? ""),
    };
    newGcalDate.value = null;
    newGcalTime.value = null;
    showGcalDialog.value = true;
    return;
  }
  const activity = ext.activity as ClientActivity | undefined;
  if (!activity) return;
  newActivityDate.value = null;
  openEdit(activity);
}

async function onEventDrop(arg: EventDropInfo) {
  const ext = arg.event.extendedProps ?? {};
  if (ext.source === "google" && ext.gcal_id) {
    try {
      const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone || "America/Toronto";
      await googleCalendarApi.updateEvent(String(ext.gcal_id), {
        start: arg.event.startStr,
        ...(arg.event.endStr ? { end: arg.event.endStr } : {}),
        allDay: arg.event.allDay,
        timeZone,
      });
      toast.add({ severity: "success", summary: "Google Calendar event rescheduled", life: 2200 });
    } catch {
      arg.revert();
      toast.add({
        severity: "error",
        summary: "Reschedule failed",
        detail: "Could not move Google Calendar event",
        life: 3000,
      });
    }
    return;
  }

  const activity = ext.activity as ClientActivity | undefined;
  if (!activity) {
    arg.revert();
    return;
  }
  try {
    await activitiesApi.update(activity.id, {
      follow_up_date: arg.event.startStr.slice(0, 10),
    });
    notifyWorkQueueUpdated();
    toast.add({ severity: "success", summary: "Follow-up date updated", life: 2200 });
  } catch {
    arg.revert();
    toast.add({
      severity: "error",
      summary: "Reschedule failed",
      detail: "Could not update activity date",
      life: 3000,
    });
  }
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
      return "bg-red-600";
    case "high":
      return "bg-amber-500";
    case "medium":
      return "bg-navy-700";
    case "low":
      return "bg-surface-400";
    default:
      return "bg-surface-400";
  }
}

function isOverdue(dateStr: string): boolean {
  return dateStr.slice(0, 10) < todayAppDateIso();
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

let firstActivation = true;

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
  if (firstActivation) {
    firstActivation = false;
    return;
  }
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
/* ── FullCalendar v7 (Breezy theme) — InsureManager v2.0 Brokerage Navy override ── */
.icm-calendar {
  --fc-breezy-primary: #273f57;
  --fc-breezy-primary-over: #152638;
  font-family: Inter, system-ui, sans-serif;
}

.icm-calendar .icm-event-closed {
  opacity: 0.5;
  text-decoration: line-through;
}
</style>
