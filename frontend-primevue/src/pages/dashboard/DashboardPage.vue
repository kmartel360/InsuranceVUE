<template>
  <div class="p-4 space-y-4">
    <!-- ── Header ───────────────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Dashboard</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">{{ monthLabel }}</p>
      </div>
      <div class="flex gap-2 flex-wrap">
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
            label="2 Col"
            size="small"
            :severity="numCols === 2 ? 'primary' : 'secondary'"
            :outlined="numCols !== 2"
            @click="setNumCols(2)"
          />
          <Button
            label="3 Col"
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
          ? 'min-h-14 rounded-lg border-2 border-dashed border-surface-200 p-2'
          : ''
      "
      @end="persistLayout"
    >
      <div v-for="id in topCards" :key="id" class="relative group">
        <div
          v-if="editMode"
          class="absolute inset-0 z-10 pointer-events-none rounded-lg ring-2 ring-primary/40"
        />
        <button
          v-if="editMode"
          class="drag-handle absolute top-2 left-2 z-20 w-7 h-7 rounded bg-surface-100 hover:bg-surface-200 flex items-center justify-center cursor-grab active:cursor-grabbing shadow-sm"
          title="Drag to reorder"
          @click.stop
        >
          <i class="pi pi-bars text-surface-500 text-xs" />
        </button>
        <button
          v-if="editMode"
          class="absolute top-2 right-2 z-20 w-7 h-7 rounded bg-red-50 hover:bg-red-100 flex items-center justify-center shadow-sm"
          title="Remove card"
          @click="removeCard(id)"
        >
          <i class="pi pi-times text-red-500 text-xs" />
        </button>
        <div
          v-if="editMode"
          class="absolute bottom-2 left-1/2 -translate-x-1/2 z-20 flex gap-1 bg-surface-0/90 backdrop-blur-sm border border-surface-200 rounded-lg px-2 py-1 shadow-sm"
          @click.stop
        >
          <button
            class="flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold border bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100"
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
        'grid gap-4 [grid-auto-rows:220px]',
        numCols === 3 ? 'grid-cols-3' : 'grid-cols-2',
        editMode && colCards.length === 0
          ? 'min-h-14 rounded-lg border-2 border-dashed border-surface-200 p-2'
          : '',
      ]"
      @end="persistLayout"
    >
      <div v-for="card in colCards" :key="card.id" :class="colItemClass(card)">
        <div
          v-if="editMode"
          class="absolute inset-0 z-10 pointer-events-none rounded-lg ring-2 ring-primary/40"
        />
        <button
          v-if="editMode"
          class="drag-handle absolute top-2 left-2 z-20 w-7 h-7 rounded bg-surface-100 hover:bg-surface-200 flex items-center justify-center cursor-grab active:cursor-grabbing shadow-sm"
          title="Drag to reorder"
          @click.stop
        >
          <i class="pi pi-bars text-surface-500 text-xs" />
        </button>
        <button
          v-if="editMode"
          class="absolute top-2 right-2 z-20 w-7 h-7 rounded bg-red-50 hover:bg-red-100 flex items-center justify-center shadow-sm"
          title="Remove card"
          @click="removeCard(card.id)"
        >
          <i class="pi pi-times text-red-500 text-xs" />
        </button>
        <!-- Width + pin controls -->
        <div
          v-if="editMode"
          class="absolute bottom-2 left-1/2 -translate-x-1/2 z-20 flex items-center gap-1 bg-surface-0/90 backdrop-blur-sm border border-surface-200 rounded-lg px-2 py-1 shadow-sm"
          @click.stop
        >
          <button
            class="w-6 h-6 rounded flex items-center justify-center border bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100 disabled:opacity-30 disabled:cursor-not-allowed"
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
            class="w-6 h-6 rounded flex items-center justify-center border bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100 disabled:opacity-30 disabled:cursor-not-allowed"
            title="Wider"
            :disabled="card.colSpan >= numCols"
            @click="changeSpan(card.id, 1)"
          >
            <i class="pi pi-plus text-[10px]" />
          </button>
          <span class="w-px bg-surface-200 self-stretch mx-0.5" />
          <button
            class="flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold border bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100"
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
    <ContactFormDialog
      :visible="showAddContactDialog"
      @update:visible="showAddContactDialog = $event"
    />
    <ActivityDialog
      :visible="showAddActivityDialog"
      @update:visible="showAddActivityDialog = $event"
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
import { ref, computed, onMounted, onActivated, provide, reactive } from "vue";
import { VueDraggable } from "vue-draggable-plus";
import Button from "primevue/button";
import ClientFormDialog from "@/components/clients/ClientFormDialog.vue";
import ContactFormDialog from "@/components/contacts/ContactFormDialog.vue";
import ActivityDialog from "@/components/ActivityDialog.vue";
import CloseActivityDialog from "@/components/CloseActivityDialog.vue";
import type { CloseActivityTarget } from "@/components/CloseActivityDialog.vue";
import DashboardCardContent from "./DashboardCardContent.vue";
import CardPickerDialog from "@/components/dashboard/CardPickerDialog.vue";
import { getRecentClients, type RecentClientRecord } from "@/utils/recentClients";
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
  type CommercialApp,
  type RenewalPipelineSummary,
  type CommissionTrendPoint,
} from "@/services/dashboardApi";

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
    description: "Year-to-date commission and premium totals",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "book-of-business",
    title: "Book of Business",
    description: "Total active premium and commission",
    colSpan: "col-span-12 md:col-span-6",
  },
  {
    id: "renewal-pipeline",
    title: "Renewal Pipeline",
    description: "This month's renewal status breakdown",
    colSpan: "col-span-12 md:col-span-4",
  },
  {
    id: "commercial-apps",
    title: "Commercial Applications",
    description: "Recent commercial insurance applications",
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

// ─── Layout state (v3: flat grid with column spans) ────────────────────────────
interface ColCard {
  id: string;
  colSpan: number;
}
interface LayoutV3 {
  version: 3;
  top: string[];
  col: ColCard[];
  numCols: 2 | 3;
}

function loadLayoutV3(): LayoutV3 {
  const DEFAULT: LayoutV3 = {
    version: 3,
    top: ["kpi-stats", "quick-actions"],
    col: [
      { id: "ytd-earnings", colSpan: 1 },
      { id: "monthly-perf", colSpan: 1 },
      { id: "upcoming-renewals", colSpan: 1 },
      { id: "book-of-business", colSpan: 1 },
      { id: "lob-breakdown", colSpan: 1 },
      { id: "overdue-activities", colSpan: 1 },
      { id: "open-activities", colSpan: 1 },
      { id: "recent-clients", colSpan: 1 },
      { id: "commercial-apps", colSpan: 1 },
      { id: "renewal-pipeline", colSpan: 1 },
      { id: "top-companies", colSpan: 1 },
    ],
    numCols: 2,
  };
  try {
    const raw = localStorage.getItem(LAYOUT_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed.version === 3) return parsed as LayoutV3;
      // v2 migration: interleave col0/col1 so pairs stay side-by-side in flat grid
      if (parsed.version === 2) {
        const col0: string[] = parsed.cols?.[0] ?? [];
        const col1: string[] = parsed.cols?.[1] ?? [];
        const col2: string[] = parsed.cols?.[2] ?? [];
        const col: ColCard[] = [];
        const maxLen = Math.max(col0.length, col1.length);
        for (let i = 0; i < maxLen; i++) {
          if (col0[i]) col.push({ id: col0[i], colSpan: 1 });
          if (col1[i]) col.push({ id: col1[i], colSpan: 1 });
        }
        col2.forEach((id) => col.push({ id, colSpan: 1 }));
        return { version: 3, top: parsed.top ?? [], col, numCols: parsed.numCols ?? 2 };
      }
    }
    // v1 migration: old flat list
    const oldLayout = localStorage.getItem("dashboardConfig");
    if (oldLayout) {
      const oldIds = (JSON.parse(oldLayout) as string[]).filter((id) => cardDefMap[id]);
      if (oldIds.length) {
        return { version: 3, top: [], col: oldIds.map((id) => ({ id, colSpan: 1 })), numCols: 2 };
      }
    }
  } catch {
    // ignore
  }
  return DEFAULT;
}

const _layout = loadLayoutV3();
const topCards = ref<string[]>(_layout.top);
const colCards = ref<ColCard[]>(_layout.col);
const numCols = ref<2 | 3>(_layout.numCols ?? 2);
const editMode = ref(false);
const showCardPicker = ref(false);
// ─── Quick action dialogs ─────────────────────────────────────────
const showAddClientDialog = ref(false);
const showAddContactDialog = ref(false);
const showAddActivityDialog = ref(false);
// ─── Close Activity dialog (used by open/overdue cards) ─────────────────────
const showCloseActivityDialog = ref(false);
const activityToClose = ref<CloseActivityTarget | null>(null);

function openCloseActivityDialog(a: CloseActivityTarget) {
  activityToClose.value = a;
  showCloseActivityDialog.value = true;
}

function onDashActivityClosed() {
  loadingOpenActivities.value = true;
  dashboardApi
    .getOpenActivities(8)
    .then((d) => {
      openActivities.value = d;
    })
    .catch((e) => console.error("Open activities failed:", e))
    .finally(() => {
      loadingOpenActivities.value = false;
    });
  loadingOverdueActivities.value = true;
  dashboardApi
    .getOverdueActivities(8)
    .then((d) => {
      overdueActivities.value = d;
    })
    .catch((e) => console.error("Overdue activities failed:", e))
    .finally(() => {
      loadingOverdueActivities.value = false;
    });
}
const allActiveCardIds = computed(() => [...topCards.value, ...colCards.value.map((c) => c.id)]);

function persistLayout() {
  const layout: LayoutV3 = {
    version: 3,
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
  "ytd-earnings",
  "upcoming-renewals",
  "recent-clients",
  "open-activities",
  "overdue-activities",
  "commercial-apps",
]);
function colItemClass(card: ColCard): string[] {
  const colSpan = `col-span-${Math.min(card.colSpan, numCols.value)}`;
  const rowSpan = TALL_CARDS.has(card.id) ? "row-span-2" : "row-span-1";
  return ["relative group h-full", rowSpan, colSpan];
}

// ─── Formatters ───────────────────────────────────────────────────────────────
const currentYear = new Date().getFullYear();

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
  if (!d) return "—";
  return new Date(d + "T00:00:00").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function isOverdue(date: string | null | undefined): boolean {
  if (!date) return false;
  return new Date(date) < new Date();
}

function appStatusSeverity(status: string): "success" | "warn" | "danger" | "info" | "secondary" {
  switch (status) {
    case "bound":
      return "success";
    case "submitted":
      return "info";
    case "completed":
      return "warn";
    case "draft":
      return "secondary";
    default:
      return "secondary";
  }
}

// ─── Data ─────────────────────────────────────────────────────────────────────
const cardStats = ref<CardStats | null>(null);
const monthStats = ref<MonthStats | null>(null);
const recentClients = ref<RecentClientRecord[]>(getRecentClients());
const newClients = ref<DashClient[]>([]);
const upcomingRenewals = ref<DashPolicy[]>([]);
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
const commercialApps = ref<CommercialApp[]>([]);
const renewalPipeline = ref<RenewalPipelineSummary | null>(null);
const commissionTrend = ref<CommissionTrendPoint[]>([]);

const loadingUpcomingRenewals = ref(false);
const loadingNewClients = ref(false);
const loadingOpenActivities = ref(false);
const loadingOverdueActivities = ref(false);
const loadingPolicySummary = ref(false);
const loadingYtd = ref(false);
const loadingCommercialApps = ref(false);
const loadingRenewalPipeline = ref(false);
const loadingCommissionTrend = ref(false);

// ─── KPI computed ─────────────────────────────────────────────────────────────
const kpiCards = computed(() => {
  const s = cardStats.value;
  const overdue = s?.overdueFollowups ?? 0;
  return [
    {
      label: "Total Clients",
      value: s?.totalClients ?? 0,
      sub: s ? `${s.activeClients} active` : (null as string | null),
      subClass: "text-surface-400",
      icon: "pi-users",
      bgClass: "bg-sky-50",
      textClass: "text-sky-600",
    },
    {
      label: "Active Policies",
      value: s?.activePolicies ?? 0,
      sub: s ? `${s.totalPolicies} total` : (null as string | null),
      subClass: "text-surface-400",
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
      dotClass: "bg-sky-500",
      commClass: "text-sky-700",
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
  loadingPolicySummary.value = true;
  try {
    const policies = await dashboardApi.getActivePoliciesSummary();
    bookOfBusiness.value = {
      activePolicyCount: policies.length,
      totalActivePremium: policies.reduce((sum, p) => {
        const v = parseFloat(p.latest_premium ?? p.premium ?? "0");
        return sum + (isNaN(v) ? 0 : v);
      }, 0),
      totalActiveCommission: 0,
    };
    const lobMap = new Map<string, number>();
    for (const p of policies) {
      const key = p.line_of_business || "Unknown";
      lobMap.set(key, (lobMap.get(key) ?? 0) + 1);
    }
    lobBreakdown.value = [...lobMap.entries()]
      .map(([lob, count]) => ({ lob, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 10);

    const coMap = new Map<string, number>();
    for (const p of policies) {
      const key = p.insurance_company || "Unknown";
      coMap.set(key, (coMap.get(key) ?? 0) + 1);
    }
    topCompanies.value = [...coMap.entries()]
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 8);
  } catch (e) {
    console.error("Policy summary failed:", e);
  } finally {
    loadingPolicySummary.value = false;
  }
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
  colors: ["#6366f1"],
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
    openActivities,
    overdueActivities,
    lobBreakdown,
    topCompanies,
    ytdEarnings,
    bookOfBusiness,
    commercialApps,
    renewalPipeline,
    commissionTrend,
    kpiCards,
    perfCards,
    monthLabel,
    sparklineOptions,
    sparklineSeries,
    loadingUpcomingRenewals,
    loadingNewClients,
    loadingOpenActivities,
    loadingOverdueActivities,
    loadingPolicySummary,
    loadingYtd,
    loadingCommercialApps,
    loadingRenewalPipeline,
    loadingCommissionTrend,
    showAddClientDialog,
    showAddContactDialog,
    showAddActivityDialog,
    openCloseActivityDialog,
    fmt,
    fmtDash,
    fmtShort,
    formatDate,
    isOverdue,
    ytdDelta,
    ytdDeltaClass,
    appStatusSeverity,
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
  try {
    const [cards, month] = await Promise.all([
      dashboardApi.getCardStats(),
      dashboardApi.getMonthStats(),
    ]);
    cardStats.value = cards;
    monthStats.value = month;
  } catch (e) {
    console.error("Dashboard stats failed:", e);
  }

  // Recently visited clients come from localStorage — refresh on each load
  recentClients.value = getRecentClients();

  // New clients from API
  loadingNewClients.value = true;
  dashboardApi
    .getRecentClients(10)
    .then((d) => {
      newClients.value = d;
    })
    .catch((e) => console.error("New clients failed:", e))
    .finally(() => {
      loadingNewClients.value = false;
    });

  loadingUpcomingRenewals.value = true;
  dashboardApi
    .getUpcomingRenewals(60, 10)
    .then((d) => {
      upcomingRenewals.value = d;
    })
    .catch((e) => console.error("Upcoming renewals failed:", e))
    .finally(() => {
      loadingUpcomingRenewals.value = false;
    });

  loadingOpenActivities.value = true;
  dashboardApi
    .getOpenActivities(8)
    .then((d) => {
      openActivities.value = d;
    })
    .catch((e) => console.error("Open activities failed:", e))
    .finally(() => {
      loadingOpenActivities.value = false;
    });

  loadingOverdueActivities.value = true;
  dashboardApi
    .getOverdueActivities(8)
    .then((d) => {
      overdueActivities.value = d;
    })
    .catch((e) => console.error("Overdue activities failed:", e))
    .finally(() => {
      loadingOverdueActivities.value = false;
    });

  loadPolicySummary();

  loadingYtd.value = true;
  dashboardApi
    .getYtdEarnings()
    .then((d) => {
      ytdEarnings.value = d;
    })
    .catch((e) => console.error("YTD earnings failed:", e))
    .finally(() => {
      loadingYtd.value = false;
    });

  loadingCommercialApps.value = true;
  dashboardApi
    .getCommercialApps(10)
    .then((d) => {
      commercialApps.value = d;
    })
    .catch((e) => console.error("Commercial apps failed:", e))
    .finally(() => {
      loadingCommercialApps.value = false;
    });

  loadingRenewalPipeline.value = true;
  dashboardApi
    .getRenewalPipelineSummary()
    .then((d) => {
      renewalPipeline.value = d;
    })
    .catch((e) => console.error("Renewal pipeline failed:", e))
    .finally(() => {
      loadingRenewalPipeline.value = false;
    });

  loadingCommissionTrend.value = true;
  dashboardApi
    .getCommissionTrend(6)
    .then((d) => {
      commissionTrend.value = d;
    })
    .catch((e) => console.error("Commission trend failed:", e))
    .finally(() => {
      loadingCommissionTrend.value = false;
    });
}

onMounted(loadDashboard);
onActivated(() => {
  // Re-fetch if data is older than 60 seconds
  if (Date.now() - _dashLastLoaded.value > 60_000) loadDashboard();
});
</script>
