<template>
  <div class="space-y-4">
    <!-- ── Top Header + Quick Actions + Variant Switcher ──────────────────── -->
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="space-y-0.5">
        <div class="flex items-center gap-2.5 flex-wrap">
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">My Desk</h2>
          <div
            class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs"
            role="group"
            aria-label="Dashboard layout variant"
          >
            <button
              type="button"
              class="rounded-[2px] bg-surface-0 px-2.5 py-0.5 font-semibold text-surface-900 border-0 cursor-default"
              aria-pressed="true"
            >
              New Desk
            </button>
            <button
              type="button"
              class="rounded-[2px] bg-transparent px-2.5 py-0.5 font-medium text-surface-500 hover:text-surface-900 border-0 cursor-pointer transition-colors"
              aria-pressed="false"
              @click="emit('switch-classic')"
            >
              Classic
            </button>
          </div>
        </div>
        <p class="m-0 text-xs text-surface-500">{{ todayHeading }}</p>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <Button
          label="Client"
          icon="pi pi-plus"
          size="small"
          class="h-8!"
          @click="showAddClientDialog = true"
        />
        <Button
          label="Prospect"
          icon="pi pi-user-plus"
          size="small"
          severity="secondary"
          outlined
          class="h-8!"
          @click="showAddProspectDialog = true"
        />
        <Button
          label="Task"
          icon="pi pi-check-square"
          size="small"
          severity="secondary"
          outlined
          class="h-8!"
          @click="openNewActivity"
        />
        <Button
          v-if="gcalConnected"
          label="Event"
          icon="pi pi-calendar-plus"
          size="small"
          severity="secondary"
          outlined
          class="h-8!"
          @click="openCreateGcalEvent"
        />
        <Button
          icon="pi pi-refresh"
          size="small"
          severity="secondary"
          outlined
          class="h-8! w-8!"
          :loading="loadingSummary"
          aria-label="Refresh desk"
          @click="refreshAll"
        />
      </div>
    </div>

    <!-- Error banner -->
    <Message v-if="summaryError" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ summaryError }}</span>
        <Button label="Retry" icon="pi pi-refresh" size="small" severity="secondary" @click="loadSummary" />
      </div>
    </Message>

    <!-- ── Zone 1: KPI Strip ──────────────────────────────────────────────── -->
    <DeskKpiStrip
      :kpis="summary?.kpis ?? null"
      :current-month="summary?.earnings.current_month ?? null"
      :loading="loadingSummary"
    />

    <!-- ── Zone 2: Asymmetric 2-Column Operational Workspace ──────────────── -->
    <div class="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
      <!-- Left (Primary Action & Pipeline): 8/12 cols -->
      <div class="xl:col-span-8 space-y-4">
        <DeskActionQueue
          :work-queue="summary?.work_queue ?? null"
          :loading="loadingSummary"
          :busy-ids="busyIds"
          @close-activity="openCloseActivity"
          @edit-activity="openEditActivity"
          @renewal-status="onUpdateRenewalStatus"
          @xdate-action="onXDateAction"
        />
        <DeskRenewalPulse
          :pulse="summary?.renewal_pulse ?? null"
          :month-label="monthLabel"
          :loading="loadingSummary"
        />
      </div>

      <!-- Right (My Day & Numbers): 4/12 cols -->
      <div class="xl:col-span-4 space-y-4">
        <DeskTodaySchedule
          :gcal-connected="gcalConnected"
          :gcal-events="gcalEvents"
          :queue-items="summary?.work_queue.items ?? []"
          :loading="loadingSchedule"
          @create-event="openCreateGcalEvent"
          @edit-google-event="openEditGcalEvent"
          @edit-activity="openEditActivity"
        />
        <DeskEarningsPanel
          :earnings="summary?.earnings ?? null"
          :commission-watch="summary?.commission_watch ?? null"
          :month-label="monthLabel"
          :loading="loadingSummary"
        />
        <DeskRecentClients :clients="recentClients" />
      </div>
    </div>

    <!-- ── Zone 3: Operational Review Cards (2x2 Grid) ───────────────────── -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 items-start">
      <DeskWorkInProgress
        :wip="summary?.work_in_progress ?? null"
        :loading="loadingSummary"
      />
      <DeskCommissionWatch
        :watch-data="summary?.commission_watch ?? null"
        :loading="loadingSummary"
      />
      <DeskRecentActivity
        :items="summary?.recent_activity ?? null"
        :loading="loadingSummary"
      />
      <DeskCrossSellPanel
        :cross-sell="summary?.cross_sell ?? null"
        :loading="loadingSummary"
      />
    </div>

    <!-- ── Dialogs ────────────────────────────────────────────────────────── -->
    <ClientFormDialog v-model="showAddClientDialog" :initial-data="null" />
    <ClientFormDialog
      v-model="showAddProspectDialog"
      :initial-data="null"
      :default-is-prospect="true"
    />
    <ActivityDialog
      v-model:visible="showActivityDialog"
      :activity="editingActivity"
      :gcal-connected="gcalConnected"
      @saved="onTaskMutated"
    />
    <CloseActivityDialog
      :visible="showCloseDialog"
      :activity="activityToClose"
      @update:visible="showCloseDialog = $event"
      @closed="onTaskMutated"
    />
    <GoogleEventDialog
      v-model:visible="showGcalDialog"
      :event="editingGcalEvent"
      @saved="loadSchedule"
      @deleted="loadSchedule"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Message from "primevue/message";
import ClientFormDialog from "@/components/accounts/ClientFormDialog.vue";
import ActivityDialog from "@/components/ActivityDialog.vue";
import CloseActivityDialog, { type CloseActivityTarget } from "@/components/CloseActivityDialog.vue";
import GoogleEventDialog, {
  type EditableGoogleEvent,
} from "@/components/calendar/GoogleEventDialog.vue";
import DeskKpiStrip from "./DeskKpiStrip.vue";
import DeskActionQueue from "./DeskActionQueue.vue";
import DeskRenewalPulse from "./DeskRenewalPulse.vue";
import DeskTodaySchedule from "./DeskTodaySchedule.vue";
import DeskEarningsPanel from "./DeskEarningsPanel.vue";
import DeskRecentClients from "./DeskRecentClients.vue";
import DeskWorkInProgress from "./DeskWorkInProgress.vue";
import DeskCommissionWatch from "./DeskCommissionWatch.vue";
import DeskRecentActivity from "./DeskRecentActivity.vue";
import DeskCrossSellPanel from "./DeskCrossSellPanel.vue";
import { activitiesApi, type ClientActivity } from "@/services/activitiesApi";
import { dashboardDeskApi, type DeskDashboardSummary } from "@/services/dashboardDeskApi";
import { googleCalendarApi, type GoogleCalendarEvent } from "@/services/googleCalendarApi";
import {
  policyRewriteRenewalsApi,
  type RewriteRenewalStatus,
} from "@/services/policyRewriteRenewalsApi";
import { prospectsApi, type XDateAction } from "@/services/prospectsApi";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";
import { getRecentClients, type RecentClientRecord } from "@/utils/recentClients";

const emit = defineEmits<{ "switch-classic": [] }>();
const toast = useToast();

const summary = ref<DeskDashboardSummary | null>(null);
const loadingSummary = ref(false);
const summaryError = ref<string | null>(null);

const gcalConnected = ref(false);
const gcalEvents = ref<GoogleCalendarEvent[]>([]);
const loadingSchedule = ref(false);
const recentClients = ref<RecentClientRecord[]>(getRecentClients());
const busyIds = ref(new Set<string>());

// Dialog state
const showAddClientDialog = ref(false);
const showAddProspectDialog = ref(false);
const showActivityDialog = ref(false);
const editingActivity = ref<ClientActivity | null>(null);
const showCloseDialog = ref(false);
const activityToClose = ref<CloseActivityTarget | null>(null);
const showGcalDialog = ref(false);
const editingGcalEvent = ref<EditableGoogleEvent | null>(null);

const todayHeading = computed(() =>
  new Date().toLocaleDateString("en-CA", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }),
);
const monthLabel = computed(() =>
  new Date().toLocaleDateString("en-CA", { month: "long", year: "numeric" }),
);

let lastLoaded = 0;

async function loadSummary() {
  loadingSummary.value = true;
  summaryError.value = null;
  try {
    const data = await dashboardDeskApi.getSummary();
    summary.value = data;
    lastLoaded = Date.now();
    notifyWorkQueueUpdated(data.work_queue.counts);
  } catch {
    summaryError.value = "Unable to load dashboard summary.";
  } finally {
    loadingSummary.value = false;
  }
}

async function loadSchedule() {
  loadingSchedule.value = true;
  try {
    const statusResp = await googleCalendarApi.getStatus();
    gcalConnected.value = statusResp.data.data.connected;
    if (!gcalConnected.value) {
      gcalEvents.value = [];
      return;
    }
    const now = new Date();
    const start = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0);
    const end = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 2, 0, 0, 0);
    const eventsResp = await googleCalendarApi.getEvents(start.toISOString(), end.toISOString());
    gcalEvents.value = eventsResp.data.data;
  } catch {
    gcalEvents.value = [];
  } finally {
    loadingSchedule.value = false;
  }
}

async function refreshAll() {
  recentClients.value = getRecentClients();
  await Promise.all([loadSummary(), loadSchedule()]);
}

function openNewActivity() {
  editingActivity.value = null;
  showActivityDialog.value = true;
}

async function openEditActivity(activityId: number) {
  try {
    editingActivity.value = await activitiesApi.get(activityId);
    showActivityDialog.value = true;
  } catch {
    toast.add({ severity: "error", summary: "Unable to load task", life: 3000 });
  }
}

function openCloseActivity(target: CloseActivityTarget) {
  activityToClose.value = target;
  showCloseDialog.value = true;
}

function openCreateGcalEvent() {
  editingGcalEvent.value = null;
  showGcalDialog.value = true;
}

function openEditGcalEvent(ev: EditableGoogleEvent) {
  editingGcalEvent.value = ev;
  showGcalDialog.value = true;
}

async function onTaskMutated() {
  await Promise.all([loadSummary(), loadSchedule()]);
}

async function onUpdateRenewalStatus(
  quoteId: number,
  version: number,
  status: RewriteRenewalStatus,
) {
  const key = `renewal:${quoteId}`;
  busyIds.value = new Set([...busyIds.value, key]);
  try {
    await policyRewriteRenewalsApi.updateStatus(quoteId, { version, renewal_status: status });
    toast.add({ severity: "success", summary: "Renewal status updated", life: 2200 });
    await loadSummary();
  } catch {
    toast.add({ severity: "error", summary: "Could not update renewal status", life: 3000 });
    await loadSummary();
  } finally {
    const next = new Set(busyIds.value);
    next.delete(key);
    busyIds.value = next;
  }
}

async function onXDateAction(quoteId: number, version: number, action: XDateAction) {
  const key = `x_date:${quoteId}`;
  busyIds.value = new Set([...busyIds.value, key]);
  try {
    await prospectsApi.actOnXDate(quoteId, { version, action });
    toast.add({
      severity: "success",
      summary: action === "next_year" ? "X-Date moved to next year" : "X-Date ignored",
      life: 2500,
    });
    await loadSummary();
  } catch {
    toast.add({ severity: "error", summary: "Could not update X-Date", life: 3000 });
    await loadSummary();
  } finally {
    const next = new Set(busyIds.value);
    next.delete(key);
    busyIds.value = next;
  }
}

onMounted(() => {
  void refreshAll();
});

onActivated(() => {
  recentClients.value = getRecentClients();
  if (Date.now() - lastLoaded > 60_000) void refreshAll();
});
</script>
