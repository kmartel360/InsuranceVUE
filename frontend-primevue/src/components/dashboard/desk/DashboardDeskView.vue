<template>
  <div class="space-y-4">
    <!-- ── Top Header + Quick Actions ─────────────────────────────────────── -->
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="space-y-0.5">
        <div class="flex items-center gap-2.5 flex-wrap">
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">My Desk</h2>
        </div>
        <p class="m-0 text-xs text-surface-500">{{ todayHeading }}</p>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <template v-if="!editMode">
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
        </template>
        <template v-else>
          <Button
            label="Add / Hide Cards"
            icon="pi pi-th-large"
            size="small"
            severity="secondary"
            outlined
            class="h-8!"
            @click="showCardPicker = true"
          />
          <Button
            label="Reset Default"
            icon="pi pi-undo"
            size="small"
            severity="secondary"
            outlined
            class="h-8!"
            @click="resetLayout"
          />
        </template>
        <Button
          :label="editMode ? 'Done' : 'Customize'"
          :icon="editMode ? 'pi pi-check' : 'pi pi-sliders-h'"
          size="small"
          :severity="editMode ? 'success' : 'secondary'"
          :outlined="!editMode"
          class="h-8!"
          @click="toggleEditMode"
        />
      </div>
    </div>

    <!-- Customize Helper Strip -->
    <div
      v-if="editMode"
      data-testid="desk-customize-banner"
      class="im-panel border-l-[3px]! border-l-navy-900! dark:border-l-surface-0! flex flex-wrap items-center justify-between gap-2 px-3.5 py-2 text-xs text-surface-700"
    >
      <span>
        <strong class="font-semibold text-surface-900">Customize My Desk:</strong>
        Drag any card by its grip bar to reorder across zones, and switch non-scrollable cards
        between <strong>Compact</strong> and <strong>Standard</strong> height. Changes save
        automatically.
      </span>
      <span class="tabular-nums text-surface-500">
        {{ activeWidgetIds.length }} of {{ allWidgetDefs.length }} cards visible
      </span>
    </div>

    <!-- Error banner -->
    <Message v-if="summaryError" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ summaryError }}</span>
        <Button
          label="Retry"
          icon="pi pi-refresh"
          size="small"
          severity="secondary"
          @click="loadSummary"
        />
      </div>
    </Message>

    <!-- ── Zone 1: KPI Strip ──────────────────────────────────────────────── -->
    <DeskKpiStrip
      :kpis="summary?.kpis ?? null"
      :current-month="summary?.earnings.current_month ?? null"
      :loading="loadingSummary"
    />

    <!-- ── Zone 1B: Optional Full-Width Top Draggable Zone ────────────────── -->
    <div v-if="editMode || topWidgets.length > 0" class="space-y-1.5">
      <div
        v-if="editMode"
        class="text-[11px] font-semibold uppercase tracking-wider text-surface-400"
      >
        Full-Width Top
      </div>
      <VueDraggable
        v-model="topWidgets"
        :group="{ name: 'desk-widgets' }"
        :animation="180"
        :disabled="!editMode"
        draggable=".desk-widget-item"
        handle=".desk-drag-handle"
        filter="button, .desk-drag-ignore"
        :prevent-on-filter="false"
        :force-fallback="true"
        :fallback-on-body="true"
        :fallback-tolerance="4"
        :force-auto-scroll-fallback="true"
        :empty-insert-threshold="24"
        ghost-class="desk-drag-ghost"
        fallback-class="desk-drag-fallback"
        class="space-y-4"
        :class="
          editMode
            ? 'min-h-14 rounded-[2px] border border-dashed border-surface-300 bg-surface-50/50 p-2.5'
            : ''
        "
      >
        <div
          v-if="editMode && topWidgets.length === 0"
          class="pointer-events-none flex min-h-9 items-center justify-center text-xs text-surface-400"
        >
          Drop a card here to span full width
        </div>
        <DeskWidgetSlot
          v-for="id in topWidgets"
          :key="id"
          :widget-id="id"
          :title="widgetTitleMap[id]"
          :size="effectiveWidgetSize(id)"
          :edit-mode="editMode"
          :summary="summary"
          :loading-summary="loadingSummary"
          :loading-schedule="loadingSchedule"
          :gcal-connected="gcalConnected"
          :gcal-events="gcalEvents"
          :recent-clients="recentClients"
          :busy-ids="busyIds"
          :month-label="monthLabel"
          @remove="removeWidget"
          @set-size="setWidgetSize"
          @close-activity="openCloseActivity"
          @edit-activity="openEditActivity"
          @renewal-status="onUpdateRenewalStatus"
          @xdate-action="onXDateAction"
          @create-event="openCreateGcalEvent"
          @edit-google-event="openEditGcalEvent"
        />
      </VueDraggable>
    </div>

    <!-- ── Zone 2: Asymmetric 2-Column Operational Workspace ──────────────── -->
    <div
      v-if="editMode || mainWidgets.length > 0 || railWidgets.length > 0"
      class="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start"
    >
      <!-- Left (Primary Action & Pipeline): 8/12 cols -->
      <div
        v-if="editMode || mainWidgets.length > 0"
        class="space-y-1.5"
        :class="editMode || railWidgets.length > 0 ? 'xl:col-span-8' : 'xl:col-span-12'"
      >
        <div
          v-if="editMode"
          class="text-[11px] font-semibold uppercase tracking-wider text-surface-400"
        >
          Primary Column (Wide)
        </div>
        <VueDraggable
          v-model="mainWidgets"
          :group="{ name: 'desk-widgets' }"
          :animation="180"
          :disabled="!editMode"
          draggable=".desk-widget-item"
          handle=".desk-drag-handle"
          filter="button, .desk-drag-ignore"
          :prevent-on-filter="false"
          :force-fallback="true"
          :fallback-on-body="true"
          :fallback-tolerance="4"
          :force-auto-scroll-fallback="true"
          :empty-insert-threshold="24"
          ghost-class="desk-drag-ghost"
          fallback-class="desk-drag-fallback"
          class="space-y-4"
          :class="
            editMode
              ? 'min-h-24 rounded-[2px] border border-dashed border-surface-300 bg-surface-50/50 p-2.5'
              : ''
          "
        >
          <div
            v-if="editMode && mainWidgets.length === 0"
            class="pointer-events-none flex min-h-16 items-center justify-center text-xs text-surface-400"
          >
            Drop cards here for the primary column
          </div>
          <DeskWidgetSlot
            v-for="id in mainWidgets"
            :key="id"
            :widget-id="id"
            :title="widgetTitleMap[id]"
            :size="effectiveWidgetSize(id)"
            :edit-mode="editMode"
            :summary="summary"
            :loading-summary="loadingSummary"
            :loading-schedule="loadingSchedule"
            :gcal-connected="gcalConnected"
            :gcal-events="gcalEvents"
            :recent-clients="recentClients"
            :busy-ids="busyIds"
            :month-label="monthLabel"
            @remove="removeWidget"
            @set-size="setWidgetSize"
            @close-activity="openCloseActivity"
            @edit-activity="openEditActivity"
            @renewal-status="onUpdateRenewalStatus"
            @xdate-action="onXDateAction"
            @create-event="openCreateGcalEvent"
            @edit-google-event="openEditGcalEvent"
          />
        </VueDraggable>
      </div>

      <!-- Right (My Day & Numbers): 4/12 cols -->
      <div
        v-if="editMode || railWidgets.length > 0"
        class="space-y-1.5"
        :class="editMode || mainWidgets.length > 0 ? 'xl:col-span-4' : 'xl:col-span-12'"
      >
        <div
          v-if="editMode"
          class="text-[11px] font-semibold uppercase tracking-wider text-surface-400"
        >
          Side Rail
        </div>
        <VueDraggable
          v-model="railWidgets"
          :group="{ name: 'desk-widgets' }"
          :animation="180"
          :disabled="!editMode"
          draggable=".desk-widget-item"
          handle=".desk-drag-handle"
          filter="button, .desk-drag-ignore"
          :prevent-on-filter="false"
          :force-fallback="true"
          :fallback-on-body="true"
          :fallback-tolerance="4"
          :force-auto-scroll-fallback="true"
          :empty-insert-threshold="24"
          ghost-class="desk-drag-ghost"
          fallback-class="desk-drag-fallback"
          class="space-y-4"
          :class="
            editMode
              ? 'min-h-24 rounded-[2px] border border-dashed border-surface-300 bg-surface-50/50 p-2.5'
              : ''
          "
        >
          <div
            v-if="editMode && railWidgets.length === 0"
            class="pointer-events-none flex min-h-16 items-center justify-center text-xs text-surface-400"
          >
            Drop cards here for the side rail
          </div>
          <DeskWidgetSlot
            v-for="id in railWidgets"
            :key="id"
            :widget-id="id"
            :title="widgetTitleMap[id]"
            :size="effectiveWidgetSize(id)"
            :edit-mode="editMode"
            :summary="summary"
            :loading-summary="loadingSummary"
            :loading-schedule="loadingSchedule"
            :gcal-connected="gcalConnected"
            :gcal-events="gcalEvents"
            :recent-clients="recentClients"
            :busy-ids="busyIds"
            :month-label="monthLabel"
            @remove="removeWidget"
            @set-size="setWidgetSize"
            @close-activity="openCloseActivity"
            @edit-activity="openEditActivity"
            @renewal-status="onUpdateRenewalStatus"
            @xdate-action="onXDateAction"
            @create-event="openCreateGcalEvent"
            @edit-google-event="openEditGcalEvent"
          />
        </VueDraggable>
      </div>
    </div>

    <!-- ── Zone 3: Operational Review Grid (2 Columns) ────────────────────── -->
    <div v-if="editMode || bottomWidgets.length > 0" class="space-y-1.5">
      <div
        v-if="editMode"
        class="text-[11px] font-semibold uppercase tracking-wider text-surface-400"
      >
        Bottom 2-Column Grid
      </div>
      <VueDraggable
        v-model="bottomWidgets"
        :group="{ name: 'desk-widgets' }"
        :animation="180"
        :disabled="!editMode"
        draggable=".desk-widget-item"
        handle=".desk-drag-handle"
        filter="button, .desk-drag-ignore"
        :prevent-on-filter="false"
        :force-fallback="true"
        :fallback-on-body="true"
        :fallback-tolerance="4"
        :force-auto-scroll-fallback="true"
        :empty-insert-threshold="24"
        ghost-class="desk-drag-ghost"
        fallback-class="desk-drag-fallback"
        class="desk-grid-bottom grid grid-cols-1 lg:grid-cols-2 gap-4 items-stretch"
        :class="
          editMode
            ? 'min-h-20 rounded-[2px] border border-dashed border-surface-300 bg-surface-50/50 p-2.5'
            : ''
        "
      >
        <div
          v-if="editMode && bottomWidgets.length === 0"
          class="pointer-events-none col-span-full flex min-h-14 items-center justify-center text-xs text-surface-400"
        >
          Drop cards here for the 2-column bottom grid
        </div>
        <DeskWidgetSlot
          v-for="id in bottomWidgets"
          :key="id"
          :widget-id="id"
          :title="widgetTitleMap[id]"
          :size="effectiveWidgetSize(id)"
          :edit-mode="editMode"
          :summary="summary"
          :loading-summary="loadingSummary"
          :loading-schedule="loadingSchedule"
          :gcal-connected="gcalConnected"
          :gcal-events="gcalEvents"
          :recent-clients="recentClients"
          :busy-ids="busyIds"
          :month-label="monthLabel"
          @remove="removeWidget"
          @set-size="setWidgetSize"
          @close-activity="openCloseActivity"
          @edit-activity="openEditActivity"
          @renewal-status="onUpdateRenewalStatus"
          @xdate-action="onXDateAction"
          @create-event="openCreateGcalEvent"
          @edit-google-event="openEditGcalEvent"
        />
      </VueDraggable>
    </div>

    <!-- ── Dialogs ────────────────────────────────────────────────────────── -->
    <ClientFormDialog
      v-model="showAddClientDialog"
      :initial-data="null"
      @saved="onAccountCreated"
    />
    <ClientFormDialog
      v-model="showAddProspectDialog"
      :initial-data="null"
      :default-is-prospect="true"
      @saved="onAccountCreated"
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
    <CardPickerDialog
      v-model:visible="showCardPicker"
      :all-card-defs="pickerCardDefs"
      :active-ids="activeWidgetIds"
      @add="addWidget"
      @remove="removeWidgetByString"
      @set-size="setWidgetSizeByString"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { VueDraggable } from "vue-draggable-plus";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Message from "primevue/message";
import ClientFormDialog from "@/components/accounts/ClientFormDialog.vue";
import type { Client } from "@/services/accountsApi";
import ActivityDialog from "@/components/ActivityDialog.vue";
import CloseActivityDialog, {
  type CloseActivityTarget,
} from "@/components/CloseActivityDialog.vue";
import GoogleEventDialog, {
  type EditableGoogleEvent,
} from "@/components/calendar/GoogleEventDialog.vue";
import CardPickerDialog, { type CardDef } from "@/components/dashboard/CardPickerDialog.vue";
import DeskKpiStrip from "./DeskKpiStrip.vue";
import DeskWidgetSlot, {
  DESK_CARD_SIZE_LABELS,
  type DeskCardSize,
  type DeskWidgetId,
} from "./DeskWidgetSlot.vue";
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

const router = useRouter();
const toast = useToast();

function onAccountCreated(newClient: Client) {
  void loadSummary();
  router.push(`/accounts/${newClient.customer_code}`);
}

// ─── Desk Widget Registry & Persistent Drag-and-Drop Layout ──────────────────

const DESK_LAYOUT_STORAGE_KEY = "dashboardDeskLayout";

interface DeskWidgetDef extends CardDef {
  id: DeskWidgetId;
  defaultZone: "top" | "main" | "rail" | "bottom";
  size: DeskCardSize;
}

const rawWidgetDefs: Array<Omit<DeskWidgetDef, "sizeLabel">> = [
  {
    id: "action-queue",
    title: "Action Queue",
    description: "Pending financials, open tasks, renewals within 20d, and X-dates",
    defaultZone: "main",
    size: "grow",
  },
  {
    id: "renewal-pulse",
    title: "Renewal Pulse",
    description: "Current month expiring book progress, 90d retention, and next-month look-ahead",
    defaultZone: "main",
    size: "compact",
  },
  {
    id: "today-schedule",
    title: "Today & Tomorrow",
    description: "Merged Google Calendar meetings, tasks, renewals, and X-dates",
    defaultZone: "rail",
    size: "grow",
  },
  {
    id: "monthly-earnings",
    title: "Monthly Earnings",
    description: "Current statement month NBS/RWL breakdown, next payment estimate, and unreconciled alert",
    defaultZone: "rail",
    size: "compact",
  },
  {
    id: "yearly-earnings",
    title: "Yearly Earnings",
    description: "YTD commission vs prior year, 6-month trend sparkline, and YTD NBS/RWL split",
    defaultZone: "rail",
    size: "standard",
  },
  {
    id: "recent-clients",
    title: "Recently Viewed",
    description: "1-click return to recently opened client accounts",
    defaultZone: "rail",
    size: "grow",
  },
  {
    id: "work-in-progress",
    title: "Work in Progress",
    description: "Open draft quotes and unbound policy changes",
    defaultZone: "bottom",
    size: "grow",
  },
  {
    id: "commission-watch",
    title: "Commission & Statement Watch",
    description: "Reconciliation status for the last 3 prior statement months",
    defaultZone: "bottom",
    size: "standard",
  },
  {
    id: "recent-activity",
    title: "Recent Book Activity",
    description: "Issued policies, endorsements, and cancellations from the last 30 days",
    defaultZone: "bottom",
    size: "grow",
  },
  {
    id: "cross-sell",
    title: "Personal Lines Cross-Sell Opportunities",
    description: "Personal mono-line Auto/Home clients prioritized by upcoming renewal",
    defaultZone: "bottom",
    size: "grow",
  },
  {
    id: "book-breakdown",
    title: "Book Breakdown",
    description: "Active policies grouped by line of business and top insurers",
    defaultZone: "bottom",
    size: "grow",
  },
  {
    id: "book-snapshot",
    title: "Book of Business Snapshot",
    description: "In-force premium, active policies, clients, policies/client, and Personal vs Commercial split",
    defaultZone: "main",
    size: "compact",
  },
  {
    id: "renewal-wave",
    title: "4-Month Renewal Wave",
    description: "Upcoming 4-month renewal workload, expiring premium, and peak-month highlight",
    defaultZone: "main",
    size: "standard",
  },
  {
    id: "book-hygiene",
    title: "Book Hygiene & Servicing",
    description: "Audit checklist for pending financials >14d, unreconciled statements, and uncontacted renewals",
    defaultZone: "rail",
    size: "standard",
  },
  {
    id: "book-growth",
    title: "Book Growth & Policy Flow",
    description: "New business, renewals, endorsements, and cancellations across 30d, 90d, and YTD",
    defaultZone: "bottom",
    size: "standard",
  },
  {
    id: "top-accounts",
    title: "Top Keystone Accounts",
    description: "Highest-value Personal and Commercial accounts ranked by in-force premium",
    defaultZone: "bottom",
    size: "grow",
  },
  {
    id: "bundling-health",
    title: "Personal Bundling Health",
    description: "Auto + Home household bundling rate, mono-line split, and estimated cross-sell opportunity",
    defaultZone: "bottom",
    size: "compact",
  },
  {
    id: "prospect-pipeline",
    title: "Prospects & X-Date Pipeline",
    description: "Active prospect stages, estimated premium, and upcoming/overdue X-dates",
    defaultZone: "bottom",
    size: "grow",
  },
];

const allWidgetDefs: DeskWidgetDef[] = rawWidgetDefs.map((w) => ({
  ...w,
  sizeLabel: DESK_CARD_SIZE_LABELS[w.size],
}));

const validWidgetIds = new Set<DeskWidgetId>(allWidgetDefs.map((w) => w.id));
const widgetTitleMap = Object.fromEntries(
  allWidgetDefs.map((w) => [w.id, w.title]),
) as Record<DeskWidgetId, string>;
const widgetSizeMap = Object.fromEntries(
  allWidgetDefs.map((w) => [w.id, w.size]),
) as Record<DeskWidgetId, DeskCardSize>;
const widgetDefaultZoneMap = Object.fromEntries(
  allWidgetDefs.map((w) => [w.id, w.defaultZone]),
) as Record<DeskWidgetId, DeskWidgetDef["defaultZone"]>;

const V2_NEW_WIDGETS: Array<{ id: DeskWidgetId; zone: "main" | "rail" | "bottom" }> = [
  { id: "book-snapshot", zone: "main" },
  { id: "renewal-wave", zone: "main" },
  { id: "book-hygiene", zone: "rail" },
  { id: "book-growth", zone: "bottom" },
  { id: "top-accounts", zone: "bottom" },
  { id: "bundling-health", zone: "bottom" },
  { id: "prospect-pipeline", zone: "bottom" },
];

type FixedDeskCardSize = "compact" | "standard";

interface DeskLayoutState {
  version: 2;
  top: DeskWidgetId[];
  main: DeskWidgetId[];
  rail: DeskWidgetId[];
  bottom: DeskWidgetId[];
  sizes?: Partial<Record<DeskWidgetId, FixedDeskCardSize>>;
}

function createDefaultLayout(): DeskLayoutState {
  return {
    version: 2,
    top: [],
    main: ["action-queue", "book-snapshot", "renewal-pulse", "renewal-wave"],
    rail: [
      "today-schedule",
      "monthly-earnings",
      "yearly-earnings",
      "book-hygiene",
      "recent-clients",
    ],
    bottom: [
      "work-in-progress",
      "commission-watch",
      "book-growth",
      "top-accounts",
      "bundling-health",
      "prospect-pipeline",
      "recent-activity",
      "cross-sell",
    ],
    sizes: {},
  };
}

function isDeskWidgetId(value: unknown): value is DeskWidgetId {
  return typeof value === "string" && validWidgetIds.has(value as DeskWidgetId);
}

function isFixedDeskCardSize(value: unknown): value is FixedDeskCardSize {
  return value === "compact" || value === "standard";
}

function loadDeskLayout(): DeskLayoutState {
  try {
    const raw = localStorage.getItem(DESK_LAYOUT_STORAGE_KEY);
    if (!raw) return createDefaultLayout();
    const parsed = JSON.parse(raw) as {
      version?: number;
      top?: unknown;
      main?: unknown;
      rail?: unknown;
      bottom?: unknown;
      sizes?: unknown;
    };
    if (parsed.version !== 1 && parsed.version !== 2) return createDefaultLayout();

    const seen = new Set<DeskWidgetId>();
    const sanitize = (list: unknown): DeskWidgetId[] => {
      if (!Array.isArray(list)) return [];
      const out: DeskWidgetId[] = [];
      for (const item of list) {
        if (isDeskWidgetId(item) && !seen.has(item)) {
          seen.add(item);
          out.push(item);
        }
      }
      return out;
    };

    const sizes: Partial<Record<DeskWidgetId, FixedDeskCardSize>> = {};
    if (parsed.sizes && typeof parsed.sizes === "object" && !Array.isArray(parsed.sizes)) {
      for (const [key, val] of Object.entries(parsed.sizes as Record<string, unknown>)) {
        if (isDeskWidgetId(key) && widgetSizeMap[key] !== "grow" && isFixedDeskCardSize(val)) {
          sizes[key] = val;
        }
      }
    }

    const layout: DeskLayoutState = {
      version: 2,
      top: sanitize(parsed.top),
      main: sanitize(parsed.main),
      rail: sanitize(parsed.rail),
      bottom: sanitize(parsed.bottom),
      sizes,
    };

    // Upgrade v1 custom layouts cleanly: preserve custom arrangement and append the 7 new shortlisted cards
    if (parsed.version === 1) {
      for (const entry of V2_NEW_WIDGETS) {
        if (!seen.has(entry.id)) {
          layout[entry.zone].push(entry.id);
          seen.add(entry.id);
        }
      }
    }

    const total =
      layout.top.length + layout.main.length + layout.rail.length + layout.bottom.length;
    return total > 0 ? layout : createDefaultLayout();
  } catch {
    return createDefaultLayout();
  }
}

const initialLayout = loadDeskLayout();
const topWidgets = ref<DeskWidgetId[]>(initialLayout.top);
const mainWidgets = ref<DeskWidgetId[]>(initialLayout.main);
const railWidgets = ref<DeskWidgetId[]>(initialLayout.rail);
const bottomWidgets = ref<DeskWidgetId[]>(initialLayout.bottom);
const widgetSizeOverrides = ref<Partial<Record<DeskWidgetId, FixedDeskCardSize>>>(
  initialLayout.sizes ?? {},
);

const editMode = ref(false);
const showCardPicker = ref(false);

function effectiveWidgetSize(id: DeskWidgetId): DeskCardSize {
  const base = widgetSizeMap[id];
  if (base === "grow") return "grow";
  return widgetSizeOverrides.value[id] ?? base;
}

const pickerCardDefs = computed<CardDef[]>(() =>
  allWidgetDefs.map((w) => {
    const size = effectiveWidgetSize(w.id);
    return {
      ...w,
      size,
      sizeLabel: DESK_CARD_SIZE_LABELS[size],
      canToggleSize: w.size !== "grow",
    };
  }),
);

const activeWidgetIds = computed<DeskWidgetId[]>(() => [
  ...topWidgets.value,
  ...mainWidgets.value,
  ...railWidgets.value,
  ...bottomWidgets.value,
]);

function persistDeskLayout() {
  const payload: DeskLayoutState = {
    version: 2,
    top: topWidgets.value,
    main: mainWidgets.value,
    rail: railWidgets.value,
    bottom: bottomWidgets.value,
    sizes: widgetSizeOverrides.value,
  };
  try {
    localStorage.setItem(DESK_LAYOUT_STORAGE_KEY, JSON.stringify(payload));
  } catch {
    // Storage unavailable
  }
}

watch(
  [topWidgets, mainWidgets, railWidgets, bottomWidgets, widgetSizeOverrides],
  persistDeskLayout,
  { deep: true },
);

function setWidgetSize(id: DeskWidgetId, size: FixedDeskCardSize) {
  if (widgetSizeMap[id] === "grow") return;
  const next = { ...widgetSizeOverrides.value };
  if (size === widgetSizeMap[id]) {
    delete next[id];
  } else {
    next[id] = size;
  }
  widgetSizeOverrides.value = next;
}

function setWidgetSizeByString(id: string, size: FixedDeskCardSize) {
  if (isDeskWidgetId(id)) setWidgetSize(id, size);
}

function toggleEditMode() {
  editMode.value = !editMode.value;
  if (!editMode.value) {
    showCardPicker.value = false;
  }
}

function removeWidget(id: DeskWidgetId) {
  topWidgets.value = topWidgets.value.filter((w) => w !== id);
  mainWidgets.value = mainWidgets.value.filter((w) => w !== id);
  railWidgets.value = railWidgets.value.filter((w) => w !== id);
  bottomWidgets.value = bottomWidgets.value.filter((w) => w !== id);
}

function removeWidgetByString(id: string) {
  if (isDeskWidgetId(id)) removeWidget(id);
}

function addWidget(id: string) {
  if (!isDeskWidgetId(id) || activeWidgetIds.value.includes(id)) return;
  const zone = widgetDefaultZoneMap[id];
  if (zone === "top") topWidgets.value = [...topWidgets.value, id];
  else if (zone === "main") mainWidgets.value = [...mainWidgets.value, id];
  else if (zone === "rail") railWidgets.value = [...railWidgets.value, id];
  else bottomWidgets.value = [...bottomWidgets.value, id];
}

function resetLayout() {
  const def = createDefaultLayout();
  topWidgets.value = def.top;
  mainWidgets.value = def.main;
  railWidgets.value = def.rail;
  bottomWidgets.value = def.bottom;
  widgetSizeOverrides.value = {};
  toast.add({ severity: "success", summary: "Dashboard layout reset", life: 2200 });
}

// ─── Desk Data & Dialogs ─────────────────────────────────────────────────────

const summary = ref<DeskDashboardSummary | null>(null);
const loadingSummary = ref(false);
const summaryError = ref<string | null>(null);

const gcalConnected = ref(false);
const gcalEvents = ref<GoogleCalendarEvent[]>([]);
const loadingSchedule = ref(false);
const recentClients = ref<RecentClientRecord[]>(getRecentClients());
const busyIds = ref(new Set<string>());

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

<style scoped>
:deep(.desk-drag-ghost) {
  opacity: 0.45;
}
</style>

<style>
.desk-drag-fallback {
  opacity: 0.92 !important;
  box-shadow: 0 12px 28px rgba(15, 23, 42, 0.18);
  cursor: grabbing !important;
  pointer-events: none;
}
</style>
