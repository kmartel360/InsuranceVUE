<template>
  <DashboardDeskView
    v-if="dashboardVariant === 'desk'"
    @switch-classic="setDashboardVariant('classic')"
  />
  <div v-else class="space-y-4">
    <!-- ── Header ───────────────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div class="space-y-0.5">
        <div class="flex items-center gap-2.5 flex-wrap">
          <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">Dashboard</h2>
          <div
            class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs"
            role="group"
            aria-label="Dashboard layout variant"
          >
            <button
              type="button"
              class="rounded-[2px] bg-transparent px-2.5 py-0.5 font-medium text-surface-500 hover:text-surface-900 border-0 cursor-pointer transition-colors"
              aria-pressed="false"
              @click="setDashboardVariant('desk')"
            >
              New Desk
            </button>
            <button
              type="button"
              class="rounded-[2px] bg-surface-0 px-2.5 py-0.5 font-semibold text-surface-900 border-0 cursor-default"
              aria-pressed="true"
            >
              Classic
            </button>
          </div>
        </div>
        <p class="text-xs text-surface-500 m-0">{{ monthLabel }} snapshot</p>
        <p v-if="editMode" class="text-sm text-surface-500 m-0">
          Drag cards to reorder them, resize column cards, and pin priority cards full width.
        </p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <template v-if="editMode">
          <Button
            label="Add Card"
            icon="pi pi-plus"
            size="small"
            severity="secondary"
            outlined
            @click="showCardPicker = true"
          />
          <Button
            label="2 columns"
            size="small"
            :severity="numCols === 2 ? 'primary' : 'secondary'"
            :outlined="numCols !== 2"
            @click="setNumCols(2)"
          />
          <Button
            label="3 columns"
            size="small"
            :severity="numCols === 3 ? 'primary' : 'secondary'"
            :outlined="numCols !== 3"
            @click="setNumCols(3)"
          />
        </template>
        <Button
          :label="editMode ? 'Done' : 'Customize'"
          :icon="editMode ? 'pi pi-check' : 'pi pi-sliders-h'"
          size="small"
          :severity="editMode ? 'success' : 'secondary'"
          :outlined="!editMode"
          @click="toggleEditMode"
        />
      </div>
    </div>

    <!-- ── Top section (full-width cards) ──────────────────────────────────── -->
    <VueDraggable
      v-model="topCards"
      :group="{ name: 'dashboard-top' }"
      :animation="180"
      :force-fallback="true"
      :disabled="!editMode"
      handle=".drag-handle"
      class="space-y-4"
      :class="
        editMode && topCards.length === 0
          ? 'min-h-20 rounded-[2px] border-2 border-dashed border-surface-200 p-3'
          : ''
      "
      @end="persistLayout"
    >
      <div
        v-if="editMode && topCards.length === 0"
        class="flex min-h-14 items-center justify-center rounded-lg bg-surface-50 px-4 text-sm text-surface-500"
      >
        Drop full-width cards here
      </div>
      <div v-for="id in topCards" :key="id" class="relative group">
        <div
          v-if="editMode"
          class="absolute inset-0 z-10 pointer-events-none rounded-lg ring-2 ring-primary/40"
        />
        <button
          v-if="editMode"
          type="button"
          class="drag-handle absolute top-2 left-2 z-20 flex h-10 w-10 items-center justify-center rounded-lg border border-surface-200 bg-surface-0 text-surface-700 shadow-sm transition-colors hover:bg-surface-50 hover:text-surface-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary cursor-grab active:cursor-grabbing"
          title="Drag to reorder"
          aria-label="Drag to reorder card"
          @click.stop
        >
          <i class="pi pi-bars text-sm" />
        </button>
        <button
          v-if="editMode"
          type="button"
          class="absolute top-2 right-2 z-20 flex h-10 w-10 items-center justify-center rounded-lg border border-surface-200 bg-surface-0 text-red-500 shadow-sm transition-colors hover:border-red-200 hover:bg-red-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-300"
          title="Remove card"
          aria-label="Remove card from dashboard"
          @click="removeCard(id)"
        >
          <i class="pi pi-times text-sm" />
        </button>
        <div
          v-if="editMode"
          class="absolute bottom-2 left-1/2 z-20 flex -translate-x-1/2 gap-1 rounded-lg border border-surface-200 bg-surface-0/95 px-2 py-1 shadow-sm backdrop-blur-sm"
          @click.stop
        >
          <button
            type="button"
            class="flex h-8 items-center gap-1 rounded-md border border-surface-200 bg-transparent px-2 text-xs font-semibold text-surface-700 transition-colors hover:bg-surface-100 hover:text-surface-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            title="Move to columns"
            @click="unpinFromTop(id)"
          >
            <i class="pi pi-arrow-down text-xs" /> Column
          </button>
        </div>
        <DashboardCardContent :card-id="id" />
      </div>
    </VueDraggable>

    <!-- ── Column layout ─────────────────────────────────────────────────────── -->
    <VueDraggable
      v-model="colCards"
      :group="{ name: 'dashboard-cols' }"
      :animation="180"
      :force-fallback="true"
      :disabled="!editMode"
      handle=".drag-handle"
      :class="[
        columnGridClass,
        editMode && colCards.length === 0
          ? 'min-h-20 rounded-[2px] border-2 border-dashed border-surface-200 p-3'
          : '',
      ]"
      @end="persistLayout"
    >
      <div
        v-if="editMode && colCards.length === 0"
        class="flex min-h-14 items-center justify-center rounded-lg bg-surface-50 px-4 text-sm text-surface-500"
      >
        Drop column cards here
      </div>
      <div v-for="card in colCards" :key="card.id" :class="colItemClass(card)">
        <div
          v-if="editMode"
          class="absolute inset-0 z-10 pointer-events-none rounded-lg ring-2 ring-primary/40"
        />
        <button
          v-if="editMode"
          type="button"
          class="drag-handle absolute top-2 left-2 z-20 flex h-10 w-10 items-center justify-center rounded-lg border border-surface-200 bg-surface-0 text-surface-700 shadow-sm transition-colors hover:bg-surface-50 hover:text-surface-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary cursor-grab active:cursor-grabbing"
          title="Drag to reorder"
          aria-label="Drag to reorder card"
          @click.stop
        >
          <i class="pi pi-bars text-sm" />
        </button>
        <button
          v-if="editMode"
          type="button"
          class="absolute top-2 right-2 z-20 flex h-10 w-10 items-center justify-center rounded-lg border border-surface-200 bg-surface-0 text-red-500 shadow-sm transition-colors hover:border-red-200 hover:bg-red-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-300"
          title="Remove card"
          aria-label="Remove card from dashboard"
          @click="removeCard(card.id)"
        >
          <i class="pi pi-times text-sm" />
        </button>
        <!-- Width + pin controls -->
        <div
          v-if="editMode"
          class="absolute bottom-2 left-1/2 z-20 flex -translate-x-1/2 items-center gap-1 rounded-lg border border-surface-200 bg-surface-0/95 px-2 py-1 shadow-sm backdrop-blur-sm"
          @click.stop
        >
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-md border border-surface-200 bg-transparent text-surface-700 transition-colors hover:bg-surface-100 hover:text-surface-900 disabled:cursor-not-allowed disabled:opacity-30 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            title="Narrower"
            :disabled="card.colSpan <= 1"
            @click="changeSpan(card.id, -1)"
          >
            <i class="pi pi-minus text-[10px]" />
          </button>
          <span class="text-xs font-semibold text-surface-700 px-0.5 select-none w-8 text-center">
            {{ Math.min(card.colSpan, numCols) }}/{{ numCols }}
          </span>
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-md border border-surface-200 bg-transparent text-surface-700 transition-colors hover:bg-surface-100 hover:text-surface-900 disabled:cursor-not-allowed disabled:opacity-30 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            title="Wider"
            :disabled="card.colSpan >= numCols"
            @click="changeSpan(card.id, 1)"
          >
            <i class="pi pi-plus text-[10px]" />
          </button>
          <span class="w-px bg-surface-200 self-stretch mx-0.5" />
          <button
            type="button"
            class="flex h-8 items-center gap-1 rounded-md border border-surface-200 bg-transparent px-2 text-xs font-semibold text-surface-700 transition-colors hover:bg-surface-100 hover:text-surface-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            title="Pin to top as full-width"
            @click="pinToTop(card.id)"
          >
            <i class="pi pi-arrow-up text-xs" /> Full width
          </button>
        </div>
        <DashboardCardContent :card-id="card.id" :fixed-height="true" />
      </div>
    </VueDraggable>

    <!-- ── Quick Action Dialogs ─────────────────────────────────────────────── -->
    <ClientFormDialog v-model="showAddClientDialog" :initial-data="null" />
    <ClientFormDialog
      v-model="showAddProspectDialog"
      :initial-data="null"
      :default-is-prospect="true"
    />
    <ContactFormDialog
      :visible="showAddContactDialog"
      @update:visible="showAddContactDialog = $event"
    />
    <ActivityDialog
      :visible="showAddActivityDialog"
      @update:visible="showAddActivityDialog = $event"
      @saved="onDashActivitySaved"
    />

    <CloseActivityDialog
      :visible="showCloseActivityDialog"
      :activity="activityToClose"
      @update:visible="showCloseActivityDialog = $event"
      @closed="onDashActivityClosed"
    />

    <!-- ── Card Picker Dialog ─────────────────────────────────────────────── -->
    <CardPickerDialog
      v-model:visible="showCardPicker"
      :all-card-defs="allCardDefs"
      :active-ids="allActiveCardIds"
      @add="addCard"
      @remove="removeCard"
    />
  </div>
</template>

<script setup lang="ts">
import type { ApexOptions } from "apexcharts";
import { ref, computed, onMounted, onActivated, provide, reactive, type Ref } from "vue";
import { VueDraggable } from "vue-draggable-plus";
import Button from "primevue/button";
import ClientFormDialog from "@/components/accounts/ClientFormDialog.vue";
import ContactFormDialog from "@/components/contacts/ContactFormDialog.vue";
import ActivityDialog from "@/components/ActivityDialog.vue";
import CloseActivityDialog from "@/components/CloseActivityDialog.vue";
import type { CloseActivityTarget } from "@/components/CloseActivityDialog.vue";
import DashboardCardContent from "./DashboardCardContent.vue";
import DashboardDeskView from "@/components/dashboard/desk/DashboardDeskView.vue";
import CardPickerDialog from "@/components/dashboard/CardPickerDialog.vue";
import { getRecentClients, type RecentClientRecord } from "@/utils/recentClients";
import { fmtDate } from "@/utils/datetime";
import {
  dashboardApi,
  type CardStats,
  type MonthStats,
  type DashClient,
  type DashPolicy,
  type DashActivity,
  type LobBreakdownItem,
  type TopCompanyItem,
  type YtdEarnings,
  type RenewalPipelineSummary,
  type CommissionTrendPoint,
} from "@/services/dashboardApi";
import { prospectsApi, type XDateAction, type XDateRecord } from "@/services/prospectsApi";
import {
  workQueueApi,
  notifyWorkQueueUpdated,
  type WorkQueueResponse,
} from "@/services/workQueueApi";

// ─── Card definitions ─────────────────────────────────────────────────────────
interface CardDef {
  id: string;
  title: string;
  description: string;
  colSpan: string;
}

const allCardDefs: CardDef[] = [
  {
    id: "kpi-stats",
    title: "KPI Stats",
    description: "Total clients, policies, activities, overdue counts",
    colSpan: "col-span-12",
  },
  {
    id: "action-queue",
    title: "Action Queue",
    description: "Pending financials, open activities, renewals within 20 days, and X-dates",
    colSpan: "col-span-12",
  },
  {
    id: "monthly-perf",
    title: "Monthly Performance",
    description: "This month's premium and commission breakdown",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "upcoming-renewals",
    title: "Upcoming Renewals",
    description: "Policies expiring in the next 60 days",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "upcoming-xdates",
    title: "Upcoming X-Dates",
    description: "Prospect quotes expiring in the next 45 days",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "recent-clients",
    title: "Recently Viewed",
    description: "Last 10 clients you visited",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "new-clients",
    title: "New Clients",
    description: "Most recently created clients",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "open-activities",
    title: "Open Activities",
    description: "Current open activity items",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "overdue-activities",
    title: "Overdue Activities",
    description: "Activities past their follow-up date",
    colSpan: "col-span-12 md:col-span-4",
  },
  {
    id: "lob-breakdown",
    title: "Line of Business",
    description: "Active policy count per LOB",
    colSpan: "col-span-12 md:col-span-4",
  },
  {
    id: "top-companies",
    title: "Top Insurers",
    description: "Most-used insurers by policy count",
    colSpan: "col-span-12 md:col-span-4",
  },
  {
    id: "ytd-earnings",
    title: "YTD Earnings",
    description: "Expected payment YTD comparison and next month's adjusted earnings",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "book-of-business",
    title: "My Book of Business",
    description: "My in-force policy premium and recorded net agent commission",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "renewal-pipeline",
    title: "Renewal Pipeline",
    description: "This month's renewal status breakdown",
    colSpan: "col-span-12 md:col-span-4",
  },
  {
    id: "quick-actions",
    title: "Quick Actions",
    description: "Common navigation shortcuts",
    colSpan: "col-span-12",
  },
];

const cardDefMap = Object.fromEntries(allCardDefs.map((c) => [c.id, c]));

const LAYOUT_KEY = "dashboardLayout";
const VARIANT_KEY = "dashboardVariant";

type DashboardVariant = "desk" | "classic";

function loadDashboardVariant(): DashboardVariant {
  try {
    const saved = localStorage.getItem(VARIANT_KEY);
    if (saved === "classic" || saved === "desk") return saved;
  } catch {
    // ignore storage errors
  }
  return "desk";
}

const dashboardVariant = ref<DashboardVariant>(loadDashboardVariant());

function setDashboardVariant(next: DashboardVariant) {
  dashboardVariant.value = next;
  try {
    localStorage.setItem(VARIANT_KEY, next);
  } catch {
    // ignore storage errors
  }
  if (next === "classic" && _dashLastLoaded.value === 0) {
    void loadDashboard();
  }
}

// ─── Layout state (v4: flat grid with column spans + unified Action Queue card) ─
interface ColCard {
  id: string;
  colSpan: number;
}
interface LayoutV4 {
  version: 4;
  top: string[];
  col: ColCard[];
  numCols: 2 | 3;
}

function loadLayoutV4(): LayoutV4 {
  const DEFAULT: LayoutV4 = {
    version: 4,
    top: ["kpi-stats", "quick-actions"],
    col: [
      { id: "action-queue", colSpan: 2 },
      { id: "ytd-earnings", colSpan: 1 },
      { id: "monthly-perf", colSpan: 1 },
      { id: "book-of-business", colSpan: 1 },
      { id: "lob-breakdown", colSpan: 1 },
      { id: "recent-clients", colSpan: 1 },
      { id: "renewal-pipeline", colSpan: 1 },
      { id: "top-companies", colSpan: 1 },
    ],
    numCols: 2,
  };
  try {
    const raw = localStorage.getItem(LAYOUT_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed.version === 4) return parsed as LayoutV4;
      if (parsed.version === 3) {
        const top: string[] = Array.isArray(parsed.top) ? parsed.top : [];
        const col: ColCard[] = Array.isArray(parsed.col) ? parsed.col : [];
        const hasActionQueue =
          top.includes("action-queue") || col.some((c) => c.id === "action-queue");
        const migrated: LayoutV4 = {
          version: 4,
          top,
          col: hasActionQueue ? col : [{ id: "action-queue", colSpan: 2 }, ...col],
          numCols: parsed.numCols === 3 ? 3 : 2,
        };
        localStorage.setItem(LAYOUT_KEY, JSON.stringify(migrated));
        return migrated;
      }
      // v2 migration: interleave col0/col1 so pairs stay side-by-side in flat grid
      if (parsed.version === 2) {
        const col0: string[] = parsed.cols?.[0] ?? [];
        const col1: string[] = parsed.cols?.[1] ?? [];
        const col2: string[] = parsed.cols?.[2] ?? [];
        const col: ColCard[] = [{ id: "action-queue", colSpan: 2 }];
        const maxLen = Math.max(col0.length, col1.length);
        for (let i = 0; i < maxLen; i++) {
          if (col0[i]) col.push({ id: col0[i], colSpan: 1 });
          if (col1[i]) col.push({ id: col1[i], colSpan: 1 });
        }
        col2.forEach((id) => col.push({ id, colSpan: 1 }));
        return { version: 4, top: parsed.top ?? [], col, numCols: parsed.numCols ?? 2 };
      }
    }
    // v1 migration: old flat list
    const oldLayout = localStorage.getItem("dashboardConfig");
    if (oldLayout) {
      const oldIds = (JSON.parse(oldLayout) as string[]).filter((id) => cardDefMap[id]);
      if (oldIds.length) {
        return {
          version: 4,
          top: [],
          col: [{ id: "action-queue", colSpan: 2 }, ...oldIds.map((id) => ({ id, colSpan: 1 }))],
          numCols: 2,
        };
      }
    }
  } catch {
    // ignore
  }
  return DEFAULT;
}

const _layout = loadLayoutV4();
const topCards = ref<string[]>(_layout.top.filter((id) => cardDefMap[id]));
const colCards = ref<ColCard[]>(_layout.col.filter((c) => cardDefMap[c.id]));
const numCols = ref<2 | 3>(_layout.numCols ?? 2);
const editMode = ref(false);
const showCardPicker = ref(false);
// ─── Quick action dialogs ─────────────────────────────────────────
const showAddClientDialog = ref(false);
const showAddProspectDialog = ref(false);
const showAddContactDialog = ref(false);
const showAddActivityDialog = ref(false);
// ─── Close Activity dialog (used by open/overdue/action-queue cards) ────────
const showCloseActivityDialog = ref(false);
const activityToClose = ref<CloseActivityTarget | null>(null);

function openCloseActivityDialog(a: CloseActivityTarget) {
  activityToClose.value = a;
  showCloseActivityDialog.value = true;
}

function onDashActivityClosed() {
  void loadOpenActivities();
  void loadOverdueActivities();
  void loadWorkQueue();
  notifyWorkQueueUpdated();
}

function onDashActivitySaved() {
  showAddActivityDialog.value = false;
  void loadOpenActivities();
  void loadOverdueActivities();
  void loadWorkQueue();
  notifyWorkQueueUpdated();
}

async function handleDashXDateAction(quoteId: number, version: number, action: XDateAction) {
  try {
    await prospectsApi.actOnXDate(quoteId, { version, action });
    await Promise.all([loadWorkQueue(), loadUpcomingXDates()]);
    notifyWorkQueueUpdated();
  } catch {
    await loadWorkQueue();
  }
}
const allActiveCardIds = computed(() => [...topCards.value, ...colCards.value.map((c) => c.id)]);

function persistLayout() {
  const layout: LayoutV4 = {
    version: 4,
    top: topCards.value,
    col: colCards.value,
    numCols: numCols.value,
  };
  localStorage.setItem(LAYOUT_KEY, JSON.stringify(layout));
}

function toggleEditMode() {
  editMode.value = !editMode.value;
  if (!editMode.value) {
    showCardPicker.value = false;
    persistLayout();
  }
}

function removeCard(id: string) {
  topCards.value = topCards.value.filter((x) => x !== id);
  colCards.value = colCards.value.filter((c) => c.id !== id);
  persistLayout();
}

function addCard(id: string) {
  if (allActiveCardIds.value.includes(id)) return;
  colCards.value = [...colCards.value, { id, colSpan: 1 }];
  persistLayout();
}

function pinToTop(id: string) {
  colCards.value = colCards.value.filter((c) => c.id !== id);
  topCards.value = [...topCards.value, id];
  persistLayout();
}

function unpinFromTop(id: string) {
  topCards.value = topCards.value.filter((x) => x !== id);
  colCards.value = [...colCards.value, { id, colSpan: 1 }];
  persistLayout();
}

function setNumCols(n: 2 | 3) {
  if (n === 2) {
    // Clamp any span-3 cards to span-2 when switching to 2-col mode
    colCards.value = colCards.value.map((c) => (c.colSpan > 2 ? { ...c, colSpan: 2 } : c));
  }
  numCols.value = n;
  persistLayout();
}

function changeSpan(id: string, delta: number) {
  colCards.value = colCards.value.map((c) =>
    c.id === id ? { ...c, colSpan: Math.max(1, Math.min(numCols.value, c.colSpan + delta)) } : c,
  );
  persistLayout();
}

// ─── Column card height + item classes ───────────────────────────────────────────────────────────────
// Grid uses grid-auto-rows:220px. Tall cards span 2 rows (= 220+16+220 = 456px); short cards span 1 row.
const TALL_CARDS = new Set([
  "action-queue",
  "ytd-earnings",
  "upcoming-renewals",
  "recent-clients",
  "open-activities",
  "overdue-activities",
]);
function colItemClass(card: ColCard): string[] {
  const effectiveSpan = Math.min(card.colSpan, numCols.value);
  const rowSpan = TALL_CARDS.has(card.id) ? "row-span-2" : "row-span-1";
  const spanClass =
    numCols.value === 3
      ? effectiveSpan === 3
        ? "col-span-1 md:col-span-2 xl:col-span-3"
        : effectiveSpan === 2
          ? "col-span-1 md:col-span-2 xl:col-span-2"
          : "col-span-1"
      : effectiveSpan === 2
        ? "col-span-1 lg:col-span-2"
        : "col-span-1";
  return ["relative group h-full", rowSpan, spanClass];
}

// ─── Formatters ───────────────────────────────────────────────────────────────
const currentYear = new Date().getFullYear();
const chartPrimaryColorFallback = "#6b7280";

const columnGridClass = computed(() =>
  numCols.value === 3
    ? "grid grid-cols-1 gap-4 [grid-auto-rows:220px] md:grid-cols-2 xl:grid-cols-3"
    : "grid grid-cols-1 gap-4 [grid-auto-rows:220px] lg:grid-cols-2",
);

const monthLabel = computed(() =>
  new Date().toLocaleDateString("en-US", { month: "long", year: "numeric" }),
);

function fmt(value: number | null | undefined): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value ?? 0);
}

function fmtDash(value: number | null | undefined): string {
  if (value == null) return "—";
  return fmt(value);
}

function ytdDelta(curr: number, prev: number): string {
  if (!prev) return curr > 0 ? "+∞" : "—";
  const diff = curr - prev;
  const sign = diff >= 0 ? "+" : "";
  const pct = ((diff / prev) * 100).toFixed(0);
  return `${sign}${pct}%`;
}

function ytdDeltaClass(curr: number, prev: number): string {
  if (!prev) return "text-surface-400";
  return curr >= prev ? "text-emerald-600 font-semibold" : "text-red-500 font-semibold";
}

function fmtShort(value: number | null | undefined): string {
  const v = value ?? 0;
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(1)}M`;
  if (v >= 1_000) return `$${(v / 1_000).toFixed(0)}K`;
  return fmt(v);
}

function formatDate(d: string | null | undefined): string {
  return fmtDate(d);
}

function isOverdue(date: string | null | undefined): boolean {
  if (!date) return false;
  const followUp = new Date(`${date}T00:00:00`);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return followUp < today;
}

// ─── Data ─────────────────────────────────────────────────────────────────────
const cardStats = ref<CardStats | null>(null);
const monthStats = ref<MonthStats | null>(null);
const recentClients = ref<RecentClientRecord[]>(getRecentClients());
const newClients = ref<DashClient[]>([]);
const upcomingRenewals = ref<DashPolicy[]>([]);
const upcomingXDates = ref<XDateRecord[]>([]);
const openActivities = ref<DashActivity[]>([]);
const overdueActivities = ref<DashActivity[]>([]);
const lobBreakdown = ref<LobBreakdownItem[]>([]);
const topCompanies = ref<TopCompanyItem[]>([]);
const ytdEarnings = ref<YtdEarnings | null>(null);
const bookOfBusiness = ref({
  totalActivePremium: 0,
  totalActiveCommission: 0,
  activePolicyCount: 0,
});
const renewalPipeline = ref<RenewalPipelineSummary | null>(null);
const commissionTrend = ref<CommissionTrendPoint[]>([]);
const workQueue = ref<WorkQueueResponse | null>(null);

const cardStatsError = ref<string | null>(null);
const monthStatsError = ref<string | null>(null);
const upcomingRenewalsError = ref<string | null>(null);
const upcomingXDatesError = ref<string | null>(null);
const newClientsError = ref<string | null>(null);
const openActivitiesError = ref<string | null>(null);
const overdueActivitiesError = ref<string | null>(null);
const policySummaryError = ref<string | null>(null);
const ytdError = ref<string | null>(null);
const renewalPipelineError = ref<string | null>(null);
const workQueueError = ref<string | null>(null);

const loadingUpcomingRenewals = ref(false);
const loadingUpcomingXDates = ref(false);
const loadingNewClients = ref(false);
const loadingOpenActivities = ref(false);
const loadingOverdueActivities = ref(false);
const loadingPolicySummary = ref(false);
const loadingYtd = ref(false);
const loadingRenewalPipeline = ref(false);
const loadingCommissionTrend = ref(false);
const loadingWorkQueue = ref(false);

// ─── KPI computed ─────────────────────────────────────────────────────────────
const kpiCards = computed(() => {
  const s = cardStats.value;
  const overdue = s?.overdueFollowups ?? 0;
  return [
    {
      label: "Total Clients",
      value: s?.totalClients ?? 0,
      sub: s ? `${s.activeClients} active` : (null as string | null),
      subClass: "text-surface-500",
      icon: "pi-users",
      bgClass: "bg-surface-100",
      textClass: "text-surface-700",
    },
    {
      label: "Active Policies",
      value: s?.activePolicies ?? 0,
      sub: s ? `${s.totalPolicies} total` : (null as string | null),
      subClass: "text-surface-500",
      icon: "pi-file",
      bgClass: "bg-emerald-50",
      textClass: "text-emerald-600",
    },
    {
      label: "Open Activities",
      value: s?.openActivities ?? 0,
      sub: null as string | null,
      subClass: "",
      icon: "pi-clock",
      bgClass: "bg-surface-100",
      textClass: "text-surface-500",
    },
    {
      label: "Overdue",
      value: overdue,
      sub: overdue ? "Requires attention" : "All caught up",
      subClass: overdue ? "text-red-500 font-medium" : "text-emerald-600",
      icon: "pi-exclamation-triangle",
      bgClass: overdue ? "bg-red-50" : "bg-emerald-50",
      textClass: overdue ? "text-red-500" : "text-emerald-600",
    },
  ];
});

function getCssVar(name: string, fallback: string): string {
  if (typeof window === "undefined") return fallback;
  const value = window.getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

const chartPrimaryColor = computed(() => getCssVar("--p-primary-color", chartPrimaryColorFallback));

async function loadWithState<T>({
  loading,
  error,
  request,
  onSuccess,
  message,
}: {
  loading: Ref<boolean>;
  error: Ref<string | null>;
  request: () => Promise<T>;
  onSuccess: (data: T) => void;
  message: string;
}) {
  error.value = null;
  loading.value = true;
  try {
    const data = await request();
    onSuccess(data);
  } catch {
    error.value = message;
  } finally {
    loading.value = false;
  }
}

async function loadCoreStats() {
  cardStatsError.value = null;
  monthStatsError.value = null;
  try {
    const [cards, month] = await Promise.all([
      dashboardApi.getCardStats(),
      dashboardApi.getMonthStats(),
    ]);
    cardStats.value = cards;
    monthStats.value = month;
  } catch {
    cardStatsError.value = "Unable to load key metrics.";
    monthStatsError.value = "Unable to load monthly performance.";
  }
}

const perfCards = computed(() => {
  const s = monthStats.value;
  return [
    {
      label: "New Business",
      premium: s?.newbusinesspremium ?? 0,
      commission: s?.newbusinesscommission ?? 0,
      dotClass: "bg-primary",
      commClass: "text-emerald-700",
    },
    {
      label: "Renewals",
      premium: s?.renewalpremium ?? 0,
      commission: s?.renewalcommission ?? 0,
      dotClass: "bg-navy-600",
      commClass: "text-surface-900",
    },
    {
      label: "Total",
      premium: s?.totalpremium ?? 0,
      commission: s?.totalcommission ?? 0,
      dotClass: "bg-surface-300",
      commClass: "text-primary",
    },
  ];
});

// ─── Load logic ───────────────────────────────────────────────────────────────
async function loadPolicySummary() {
  await loadWithState({
    loading: loadingPolicySummary,
    error: policySummaryError,
    message: "Unable to load book of business data.",
    request: () => dashboardApi.getActivePoliciesSummary(),
    onSuccess: (book) => {
      bookOfBusiness.value = {
        activePolicyCount: book.summary.total_policies,
        totalActivePremium: book.summary.total_premium,
        totalActiveCommission: book.summary.total_commission,
      };
      const lobMap = new Map<string, number>();
      for (const company of book.companies) {
        let classified = 0;
        for (const lob of company.lines_of_business) {
          lobMap.set(lob.name, (lobMap.get(lob.name) ?? 0) + lob.policy_count);
          classified += lob.policy_count;
        }
        const unassigned = company.policy_count - classified;
        if (unassigned > 0) {
          lobMap.set("Unassigned", (lobMap.get("Unassigned") ?? 0) + unassigned);
        }
      }
      lobBreakdown.value = [...lobMap.entries()]
        .map(([lob, count]) => ({ lob, count }))
        .sort((a, b) => b.count - a.count)
        .slice(0, 10);

      topCompanies.value = book.companies
        .map((company) => ({ name: company.name, count: company.policy_count }))
        .sort((a, b) => b.count - a.count)
        .slice(0, 8);
    },
  });
}

// ─── Renewal pipeline helpers ─────────────────────────────────────────────────
const renewalStatusLabel: Record<string, string> = {
  pending: "Pending",
  contacted: "Contacted",
  quoted: "Quoted",
  renewed: "Renewed",
  lost: "Lost",
  non_renewed: "Non-Renewed",
};

function renewalStatusSeverity(
  status: string,
): "secondary" | "info" | "warn" | "success" | "danger" {
  switch (status) {
    case "pending":
      return "secondary";
    case "contacted":
      return "info";
    case "quoted":
      return "warn";
    case "renewed":
      return "success";
    case "lost":
      return "danger";
    case "non_renewed":
      return "danger";
    default:
      return "secondary";
  }
}

// ─── Commission trend sparkline ───────────────────────────────────────────────
const sparklineOptions = computed<ApexOptions>(() => ({
  chart: {
    type: "line",
    sparkline: { enabled: true },
    animations: { enabled: false },
  },
  stroke: { curve: "smooth", width: 2 },
  colors: [chartPrimaryColor.value],
  tooltip: {
    fixed: { enabled: false },
    x: { show: false },
    y: {
      formatter: (val: number) =>
        val >= 1000 ? `$${(val / 1000).toFixed(1)}k` : `$${val.toFixed(0)}`,
    },
    marker: { show: false },
  },
}));

const sparklineSeries = computed(() => [
  { name: "Commission", data: commissionTrend.value.map((p) => Math.round(p.commission)) },
]);

// ─── Provide dashboard context to DashboardCardContent ───────────────────────
provide(
  "dashCtx",
  reactive({
    cardStats,
    monthStats,
    recentClients,
    newClients,
    upcomingRenewals,
    upcomingXDates,
    openActivities,
    overdueActivities,
    lobBreakdown,
    topCompanies,
    ytdEarnings,
    bookOfBusiness,
    renewalPipeline,
    commissionTrend,
    workQueue,
    cardStatsError,
    monthStatsError,
    upcomingRenewalsError,
    upcomingXDatesError,
    newClientsError,
    openActivitiesError,
    overdueActivitiesError,
    policySummaryError,
    ytdError,
    renewalPipelineError,
    workQueueError,
    kpiCards,
    perfCards,
    monthLabel,
    sparklineOptions,
    sparklineSeries,
    loadingUpcomingRenewals,
    loadingUpcomingXDates,
    loadingNewClients,
    loadingOpenActivities,
    loadingOverdueActivities,
    loadingPolicySummary,
    loadingYtd,
    loadingRenewalPipeline,
    loadingCommissionTrend,
    loadingWorkQueue,
    showAddClientDialog,
    showAddProspectDialog,
    showAddContactDialog,
    showAddActivityDialog,
    openCloseActivityDialog,
    handleDashXDateAction,
    loadCoreStats,
    loadNewClients,
    loadUpcomingRenewals,
    loadUpcomingXDates,
    loadOpenActivities,
    loadOverdueActivities,
    loadPolicySummary,
    loadYtdEarnings,
    loadRenewalPipeline,
    loadWorkQueue,
    fmt,
    fmtDash,
    fmtShort,
    formatDate,
    isOverdue,
    ytdDelta,
    ytdDeltaClass,
    renewalStatusSeverity,
    currentYear,
    renewalStatusLabel,
  }),
);

// ─── Dashboard load (called on mount and on re-activation) ───────────────────
const _dashLastLoaded = ref(0);

async function loadDashboard() {
  _dashLastLoaded.value = Date.now();

  // Core stats (fast, always load)
  await loadCoreStats();

  // Recently visited clients come from localStorage — refresh on each load
  recentClients.value = getRecentClients();

  void Promise.all([
    loadWorkQueue(),
    loadNewClients(),
    loadUpcomingRenewals(),
    loadUpcomingXDates(),
    loadOpenActivities(),
    loadOverdueActivities(),
    loadPolicySummary(),
    loadYtdEarnings(),
    loadRenewalPipeline(),
    loadCommissionTrend(),
  ]);
}

async function loadWorkQueue() {
  await loadWithState({
    loading: loadingWorkQueue,
    error: workQueueError,
    message: "Unable to load action queue.",
    request: () => workQueueApi.get({ limit: 8 }),
    onSuccess: (data) => {
      workQueue.value = data;
      notifyWorkQueueUpdated(data.counts);
    },
  });
}

async function loadNewClients() {
  await loadWithState({
    loading: loadingNewClients,
    error: newClientsError,
    message: "Unable to load new clients.",
    request: () => dashboardApi.getRecentClients(10),
    onSuccess: (data) => {
      newClients.value = data;
    },
  });
}

async function loadUpcomingRenewals() {
  await loadWithState({
    loading: loadingUpcomingRenewals,
    error: upcomingRenewalsError,
    message: "Unable to load upcoming renewals.",
    request: () => dashboardApi.getUpcomingRenewals(10),
    onSuccess: (data) => {
      upcomingRenewals.value = data;
    },
  });
}

async function loadUpcomingXDates() {
  await loadWithState({
    loading: loadingUpcomingXDates,
    error: upcomingXDatesError,
    message: "Unable to load upcoming x-dates.",
    request: () => prospectsApi.listXDates({ days: 45 }),
    onSuccess: (data) => {
      upcomingXDates.value = data.slice(0, 10);
    },
  });
}

async function loadOpenActivities() {
  await loadWithState({
    loading: loadingOpenActivities,
    error: openActivitiesError,
    message: "Unable to load open activities.",
    request: () => dashboardApi.getOpenActivities(8),
    onSuccess: (data) => {
      openActivities.value = data;
    },
  });
}

async function loadOverdueActivities() {
  await loadWithState({
    loading: loadingOverdueActivities,
    error: overdueActivitiesError,
    message: "Unable to load overdue activities.",
    request: () => dashboardApi.getOverdueActivities(8),
    onSuccess: (data) => {
      overdueActivities.value = data;
    },
  });
}

async function loadYtdEarnings() {
  await loadWithState({
    loading: loadingYtd,
    error: ytdError,
    message: "Unable to load YTD earnings.",
    request: () => dashboardApi.getYtdEarnings(),
    onSuccess: (data) => {
      ytdEarnings.value = data;
    },
  });
}

async function loadRenewalPipeline() {
  await loadWithState({
    loading: loadingRenewalPipeline,
    error: renewalPipelineError,
    message: "Unable to load renewal pipeline.",
    request: () => dashboardApi.getRenewalPipelineSummary(),
    onSuccess: (data) => {
      renewalPipeline.value = data;
    },
  });
}

async function loadCommissionTrend() {
  loadingCommissionTrend.value = true;
  try {
    commissionTrend.value = await dashboardApi.getCommissionTrend(6);
  } finally {
    loadingCommissionTrend.value = false;
  }
}

onMounted(() => {
  if (dashboardVariant.value === "classic") void loadDashboard();
});
onActivated(() => {
  if (dashboardVariant.value !== "classic") return;
  // Re-fetch if data is older than 60 seconds
  if (Date.now() - _dashLastLoaded.value > 60_000) void loadDashboard();
});
</script>
