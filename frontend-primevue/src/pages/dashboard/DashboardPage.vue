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
      :group="{ name: 'dashboard', pull: true, put: true }"
      :animation="180"
      :force-fallback="true"
      :disabled="!editMode"
      handle=".drag-handle"
      class="space-y-4"
      :class="editMode && topCards.length === 0 ? 'min-h-14 rounded-lg border-2 border-dashed border-surface-200 p-2' : ''"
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
          class="absolute bottom-2 left-1/2 -translate-x-1/2 z-20 flex gap-1 bg-white/90 backdrop-blur-sm border border-surface-200 rounded-lg px-2 py-1 shadow-sm"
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
    <div :class="['grid gap-4 items-start', numCols === 3 ? 'grid-cols-1 lg:grid-cols-3' : 'grid-cols-1 lg:grid-cols-2']">
      <!-- Column 0 -->
      <VueDraggable
        v-model="col0"
        :group="{ name: 'dashboard', pull: true, put: true }"
        :animation="180"
        :force-fallback="true"
        :disabled="!editMode"
        handle=".drag-handle"
        class="space-y-4"
        :class="editMode && col0.length === 0 ? 'min-h-14 rounded-lg border-2 border-dashed border-surface-200 p-2' : ''"
        @end="persistLayout"
      >
        <div v-for="id in col0" :key="id" :class="colCardClass(id)">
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
            class="absolute bottom-2 left-1/2 -translate-x-1/2 z-20 flex gap-1 bg-white/90 backdrop-blur-sm border border-surface-200 rounded-lg px-2 py-1 shadow-sm"
            @click.stop
          >
            <button
              class="flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold border bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100"
              title="Pin to top as full-width"
              @click="pinToTop(id)"
            >
              <i class="pi pi-arrow-up text-xs" /> Full width
            </button>
          </div>
          <DashboardCardContent :card-id="id" :fixed-height="true" />
        </div>
      </VueDraggable>

      <!-- Column 1 -->
      <VueDraggable
        v-model="col1"
        :group="{ name: 'dashboard', pull: true, put: true }"
        :animation="180"
        :force-fallback="true"
        :disabled="!editMode"
        handle=".drag-handle"
        class="space-y-4"
        :class="editMode && col1.length === 0 ? 'min-h-14 rounded-lg border-2 border-dashed border-surface-200 p-2' : ''"
        @end="persistLayout"
      >
        <div v-for="id in col1" :key="id" :class="colCardClass(id)">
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
            class="absolute bottom-2 left-1/2 -translate-x-1/2 z-20 flex gap-1 bg-white/90 backdrop-blur-sm border border-surface-200 rounded-lg px-2 py-1 shadow-sm"
            @click.stop
          >
            <button
              class="flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold border bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100"
              title="Pin to top as full-width"
              @click="pinToTop(id)"
            >
              <i class="pi pi-arrow-up text-xs" /> Full width
            </button>
          </div>
          <DashboardCardContent :card-id="id" :fixed-height="true" />
        </div>
      </VueDraggable>

      <!-- Column 2 (3-col mode only) -->
      <VueDraggable
        v-if="numCols === 3"
        v-model="col2"
        :group="{ name: 'dashboard', pull: true, put: true }"
        :animation="180"
        :force-fallback="true"
        :disabled="!editMode"
        handle=".drag-handle"
        class="space-y-4"
        :class="editMode && col2.length === 0 ? 'min-h-14 rounded-lg border-2 border-dashed border-surface-200 p-2' : ''"
        @end="persistLayout"
      >
        <div v-for="id in col2" :key="id" :class="colCardClass(id)">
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
            class="absolute bottom-2 left-1/2 -translate-x-1/2 z-20 flex gap-1 bg-white/90 backdrop-blur-sm border border-surface-200 rounded-lg px-2 py-1 shadow-sm"
            @click.stop
          >
            <button
              class="flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold border bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100"
              title="Pin to top as full-width"
              @click="pinToTop(id)"
            >
              <i class="pi pi-arrow-up text-xs" /> Full width
            </button>
          </div>
          <DashboardCardContent :card-id="id" :fixed-height="true" />
        </div>
      </VueDraggable>
    </div>


    <!-- ── Quick Action Dialogs ─────────────────────────────────────────────── -->
    <ClientFormDialog
      v-model="showAddClientDialog"
      :initial-data="null"
    />
    <ContactFormDialog
      :visible="showAddContactDialog"
      @update:visible="showAddContactDialog = $event"
    />

    <!-- ── Card Picker Dialog ─────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="showCardPicker"
      header="Add Dashboard Cards"
      modal
      :style="{ width: '28rem' }"
    >
      <div class="space-y-2">
        <div
          v-for="card in allCardDefs"
          :key="card.id"
          class="flex items-center justify-between gap-3 py-2 border-b border-surface-100 last:border-0"
        >
          <div>
            <p class="text-sm font-semibold text-surface-900 m-0">{{ card.title }}</p>
            <p class="text-xs text-surface-500 m-0">{{ card.description }}</p>
          </div>
          <button
            v-if="allActiveCardIds.includes(card.id)"
            class="w-7 h-7 rounded bg-red-50 hover:bg-red-100 flex items-center justify-center shrink-0"
            title="Remove"
            @click="removeCard(card.id)"
          >
            <i class="pi pi-minus text-red-500 text-xs" />
          </button>
          <button
            v-else
            class="w-7 h-7 rounded bg-emerald-50 hover:bg-emerald-100 flex items-center justify-center shrink-0"
            title="Add"
            @click="addCard(card.id)"
          >
            <i class="pi pi-plus text-emerald-600 text-xs" />
          </button>
        </div>
      </div>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import type { ApexOptions } from 'apexcharts'
import { ref, computed, onMounted, provide, reactive } from 'vue'
import { VueDraggable } from 'vue-draggable-plus'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import ClientFormDialog from '@/components/clients/ClientFormDialog.vue'
import ContactFormDialog from '@/components/contacts/ContactFormDialog.vue'
import DashboardCardContent from './DashboardCardContent.vue'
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
  type StatementsPending,
  type CommissionTrendPoint,
} from '@/services/dashboardApi'

// ─── Card definitions ─────────────────────────────────────────────────────────
interface CardDef {
  id: string
  title: string
  description: string
  colSpan: string
}

const allCardDefs: CardDef[] = [
  { id: 'kpi-stats',          title: 'KPI Stats',               description: 'Total clients, policies, activities, overdue counts', colSpan: 'col-span-12' },
  { id: 'monthly-perf',       title: 'Monthly Performance',     description: "This month's premium and commission breakdown",       colSpan: 'col-span-12 md:col-span-6' },
  { id: 'upcoming-renewals',  title: 'Upcoming Renewals',       description: 'Policies expiring in the next 60 days',              colSpan: 'col-span-12 md:col-span-6' },
  { id: 'recent-clients',     title: 'Recent Clients',          description: 'Most recently added clients',                        colSpan: 'col-span-12 md:col-span-6' },
  { id: 'open-activities',    title: 'Open Activities',         description: 'Current open activity items',                        colSpan: 'col-span-12 md:col-span-6' },
  { id: 'overdue-activities', title: 'Overdue Activities',      description: 'Activities past their follow-up date',               colSpan: 'col-span-12 md:col-span-4' },
  { id: 'lob-breakdown',      title: 'Line of Business',        description: 'Active policy count per LOB',                        colSpan: 'col-span-12 md:col-span-4' },
  { id: 'top-companies',      title: 'Top Insurers',            description: 'Most-used insurers by policy count',                 colSpan: 'col-span-12 md:col-span-4' },
  { id: 'ytd-earnings',       title: 'YTD Earnings',            description: 'Year-to-date commission and premium totals',         colSpan: 'col-span-12 md:col-span-6' },
  { id: 'book-of-business',   title: 'Book of Business',        description: 'Total active premium and commission',               colSpan: 'col-span-12 md:col-span-6' },
  { id: 'renewal-pipeline',   title: 'Renewal Pipeline',        description: 'This month\'s renewal status breakdown',             colSpan: 'col-span-12 md:col-span-4' },
  { id: 'statements-pending', title: 'Statements Pending',      description: 'Unreconciled statement items awaiting matching',     colSpan: 'col-span-12 md:col-span-4' },
  { id: 'commercial-apps',    title: 'Commercial Applications', description: 'Recent commercial insurance applications',           colSpan: 'col-span-12 md:col-span-4' },
  { id: 'quick-actions',      title: 'Quick Actions',           description: 'Common navigation shortcuts',                        colSpan: 'col-span-12' },
]

const cardDefMap = Object.fromEntries(allCardDefs.map(c => [c.id, c]))

const LAYOUT_KEY = 'dashboardLayout'

// ─── Layout state (v2: zones) ─────────────────────────────────────────────────
interface LayoutV2 { version: 2; top: string[]; cols: string[][]; numCols: 2 | 3 }

function loadLayoutV2(): LayoutV2 {
  const DEFAULT: LayoutV2 = {
    version: 2,
    top: ['kpi-stats', 'quick-actions'],
    cols: [
      ['ytd-earnings', 'upcoming-renewals', 'lob-breakdown'],
      ['monthly-perf', 'book-of-business', 'overdue-activities', 'open-activities', 'recent-clients', 'commercial-apps', 'renewal-pipeline', 'statements-pending', 'top-companies'],
    ],
    numCols: 2,
  }
  try {
    const raw = localStorage.getItem(LAYOUT_KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as LayoutV2
      if (parsed.version === 2) return parsed
    }
    // v1 migration: old flat list → split into cols
    const oldLayout = localStorage.getItem('dashboardConfig')
    if (oldLayout) {
      const oldIds = (JSON.parse(oldLayout) as string[]).filter(id => cardDefMap[id])
      if (oldIds.length) {
        const mid = Math.ceil(oldIds.length / 2)
        return { version: 2, top: [], cols: [oldIds.slice(0, mid), oldIds.slice(mid)], numCols: 2 }
      }
    }
  } catch {
    // ignore
  }
  return DEFAULT
}

const _layout = loadLayoutV2()
const topCards = ref<string[]>(_layout.top)
const col0 = ref<string[]>(_layout.cols[0] ?? [])
const col1 = ref<string[]>(_layout.cols[1] ?? [])
const col2 = ref<string[]>(_layout.cols[2] ?? [])
const numCols = ref<2 | 3>(_layout.numCols ?? 2)
const editMode = ref(false)
const showCardPicker = ref(false)
// ─── Quick action dialogs ─────────────────────────────────────────
const showAddClientDialog = ref(false)
const showAddContactDialog = ref(false)

const allActiveCardIds = computed(() => [
  ...topCards.value,
  ...col0.value,
  ...col1.value,
  ...col2.value,
])

function persistLayout() {
  const layout: LayoutV2 = {
    version: 2,
    top: topCards.value,
    cols: [col0.value, col1.value, col2.value],
    numCols: numCols.value,
  }
  localStorage.setItem(LAYOUT_KEY, JSON.stringify(layout))
}

function toggleEditMode() {
  editMode.value = !editMode.value
  if (!editMode.value) {
    showCardPicker.value = false
    persistLayout()
  }
}

function removeCard(id: string) {
  topCards.value = topCards.value.filter(x => x !== id)
  col0.value = col0.value.filter(x => x !== id)
  col1.value = col1.value.filter(x => x !== id)
  col2.value = col2.value.filter(x => x !== id)
  persistLayout()
}

function addCard(id: string) {
  if (allActiveCardIds.value.includes(id)) return
  const colLengths = [col0.value.length, col1.value.length]
  if (numCols.value === 3) colLengths.push(col2.value.length)
  const minIdx = colLengths.indexOf(Math.min(...colLengths))
  if (minIdx === 0) col0.value = [...col0.value, id]
  else if (minIdx === 1) col1.value = [...col1.value, id]
  else col2.value = [...col2.value, id]
  persistLayout()
}

function pinToTop(id: string) {
  removeCard(id)
  topCards.value = [...topCards.value, id]
  persistLayout()
}

function unpinFromTop(id: string) {
  topCards.value = topCards.value.filter(x => x !== id)
  const colLengths = [col0.value.length, col1.value.length]
  if (numCols.value === 3) colLengths.push(col2.value.length)
  const minIdx = colLengths.indexOf(Math.min(...colLengths))
  if (minIdx === 0) col0.value = [...col0.value, id]
  else if (minIdx === 1) col1.value = [...col1.value, id]
  else col2.value = [...col2.value, id]
  persistLayout()
}

function setNumCols(n: 2 | 3) {
  if (n === 2 && numCols.value === 3) {
    col2.value.forEach(id => {
      if (col0.value.length <= col1.value.length) col0.value.push(id)
      else col1.value.push(id)
    })
    col2.value = []
  }
  numCols.value = n
  persistLayout()
}

// ─── Column card height classes ───────────────────────────────────────────────
// sm (220px): compact cards  |  lg (456px): tall cards  — lg = 2×sm + gap-4
// Two sm cards + one gap-4 (16px) stack perfectly beside one lg card.
const CARD_HEIGHTS: Record<string, string> = {
  'monthly-perf':       'h-[220px]',
  'book-of-business':   'h-[220px]',
  'quick-actions':      'h-[220px]',
  'lob-breakdown':      'h-[220px]',
  'top-companies':      'h-[220px]',
  'statements-pending': 'h-[220px]',
  'commercial-apps':    'h-[220px]',
  'renewal-pipeline':   'h-[220px]',
  'kpi-stats':          'h-[220px]',
  'ytd-earnings':       'h-[456px]',
  'upcoming-renewals':  'h-[456px]',
  'recent-clients':     'h-[456px]',
  'open-activities':    'h-[456px]',
  'overdue-activities': 'h-[456px]',
}
function colCardClass(id: string): string[] {
  return ['relative group', CARD_HEIGHTS[id] ?? 'h-[220px]']
}

// ─── Formatters ───────────────────────────────────────────────────────────────
const currentYear = new Date().getFullYear()

const monthLabel = computed(() =>
  new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' }),
)

function fmt(value: number | null | undefined): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value ?? 0)
}

function fmtDash(value: number | null | undefined): string {
  if (value == null) return '—'
  return fmt(value)
}

function ytdDelta(curr: number, prev: number): string {
  if (!prev) return curr > 0 ? '+∞' : '—'
  const diff = curr - prev
  const sign = diff >= 0 ? '+' : ''
  const pct = ((diff / prev) * 100).toFixed(0)
  return `${sign}${pct}%`
}

function ytdDeltaClass(curr: number, prev: number): string {
  if (!prev) return 'text-surface-400'
  return curr >= prev ? 'text-emerald-600 font-semibold' : 'text-red-500 font-semibold'
}

function fmtShort(value: number | null | undefined): string {
  const v = value ?? 0
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(1)}M`
  if (v >= 1_000) return `$${(v / 1_000).toFixed(0)}K`
  return fmt(v)
}

function formatDate(d: string | null | undefined): string {
  if (!d) return '—'
  return new Date(d + 'T00:00:00').toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

function isOverdue(date: string | null | undefined): boolean {
  if (!date) return false
  return new Date(date) < new Date()
}

function appStatusSeverity(status: string): 'success' | 'warn' | 'danger' | 'info' | 'secondary' {
  switch (status) {
    case 'bound': return 'success'
    case 'submitted': return 'info'
    case 'completed': return 'warn'
    case 'draft': return 'secondary'
    default: return 'secondary'
  }
}

// ─── Data ─────────────────────────────────────────────────────────────────────
const cardStats = ref<CardStats | null>(null)
const monthStats = ref<MonthStats | null>(null)
const recentClients = ref<DashClient[]>([])
const upcomingRenewals = ref<DashPolicy[]>([])
const openActivities = ref<DashActivity[]>([])
const overdueActivities = ref<DashActivity[]>([])
const lobBreakdown = ref<LobBreakdownItem[]>([])
const topCompanies = ref<TopCompanyItem[]>([])
const ytdEarnings = ref<YtdEarnings | null>(null)
const bookOfBusiness = ref({ totalActivePremium: 0, totalActiveCommission: 0, activePolicyCount: 0 })
const commercialApps = ref<CommercialApp[]>([])
const renewalPipeline = ref<RenewalPipelineSummary | null>(null)
const statementsPending = ref<StatementsPending | null>(null)
const commissionTrend = ref<CommissionTrendPoint[]>([])

const loadingUpcomingRenewals = ref(false)
const loadingRecentClients = ref(false)
const loadingOpenActivities = ref(false)
const loadingOverdueActivities = ref(false)
const loadingPolicySummary = ref(false)
const loadingYtd = ref(false)
const loadingCommercialApps = ref(false)
const loadingRenewalPipeline = ref(false)
const loadingStatementsPending = ref(false)
const loadingCommissionTrend = ref(false)

// ─── KPI computed ─────────────────────────────────────────────────────────────
const kpiCards = computed(() => {
  const s = cardStats.value
  const overdue = s?.overdueFollowups ?? 0
  return [
    {
      label: 'Total Clients',
      value: s?.totalClients ?? 0,
      sub: s ? `${s.activeClients} active` : null as string | null,
      subClass: 'text-surface-400',
      icon: 'pi-users',
      bgClass: 'bg-sky-50',
      textClass: 'text-sky-600',
    },
    {
      label: 'Active Policies',
      value: s?.activePolicies ?? 0,
      sub: s ? `${s.totalPolicies} total` : null as string | null,
      subClass: 'text-surface-400',
      icon: 'pi-file',
      bgClass: 'bg-emerald-50',
      textClass: 'text-emerald-600',
    },
    {
      label: 'Open Activities',
      value: s?.openActivities ?? 0,
      sub: null as string | null,
      subClass: '',
      icon: 'pi-clock',
      bgClass: 'bg-surface-100',
      textClass: 'text-surface-500',
    },
    {
      label: 'Overdue',
      value: overdue,
      sub: overdue ? 'Requires attention' : 'All caught up',
      subClass: overdue ? 'text-red-500 font-medium' : 'text-emerald-600',
      icon: 'pi-exclamation-triangle',
      bgClass: overdue ? 'bg-red-50' : 'bg-emerald-50',
      textClass: overdue ? 'text-red-500' : 'text-emerald-600',
    },
  ]
})

const perfCards = computed(() => {
  const s = monthStats.value
  return [
    {
      label: 'New Business',
      premium: s?.newbusinesspremium ?? 0,
      commission: s?.newbusinesscommission ?? 0,
      dotClass: 'bg-primary',
      commClass: 'text-emerald-700',
    },
    {
      label: 'Renewals',
      premium: s?.renewalpremium ?? 0,
      commission: s?.renewalcommission ?? 0,
      dotClass: 'bg-sky-500',
      commClass: 'text-sky-700',
    },
    {
      label: 'Total',
      premium: s?.totalpremium ?? 0,
      commission: s?.totalcommission ?? 0,
      dotClass: 'bg-surface-300',
      commClass: 'text-primary',
    },
  ]
})

// ─── Load logic ───────────────────────────────────────────────────────────────
async function loadPolicySummary() {
  loadingPolicySummary.value = true
  try {
    const policies = await dashboardApi.getActivePoliciesSummary()
    bookOfBusiness.value = {
      activePolicyCount: policies.length,
      totalActivePremium: policies.reduce((sum, p) => {
        const v = parseFloat(p.latest_premium ?? p.premium ?? '0')
        return sum + (isNaN(v) ? 0 : v)
      }, 0),
      totalActiveCommission: 0,
    }
    const lobMap = new Map<string, number>()
    for (const p of policies) {
      const key = p.line_of_business || 'Unknown'
      lobMap.set(key, (lobMap.get(key) ?? 0) + 1)
    }
    lobBreakdown.value = [...lobMap.entries()]
      .map(([lob, count]) => ({ lob, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 10)

    const coMap = new Map<string, number>()
    for (const p of policies) {
      const key = p.insurance_company || 'Unknown'
      coMap.set(key, (coMap.get(key) ?? 0) + 1)
    }
    topCompanies.value = [...coMap.entries()]
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 8)
  } catch (e) {
    console.error('Policy summary failed:', e)
  } finally {
    loadingPolicySummary.value = false
  }
}

// ─── Renewal pipeline helpers ─────────────────────────────────────────────────
const renewalStatusLabel: Record<string, string> = {
  pending: 'Pending',
  contacted: 'Contacted',
  quoted: 'Quoted',
  renewed: 'Renewed',
  lost: 'Lost',
  non_renewed: 'Non-Renewed',
}

function renewalStatusSeverity(status: string): 'secondary' | 'info' | 'warn' | 'success' | 'danger' {
  switch (status) {
    case 'pending':     return 'secondary'
    case 'contacted':   return 'info'
    case 'quoted':      return 'warn'
    case 'renewed':     return 'success'
    case 'lost':        return 'danger'
    case 'non_renewed': return 'danger'
    default:            return 'secondary'
  }
}

// ─── Commission trend sparkline ───────────────────────────────────────────────
const sparklineOptions = computed<ApexOptions>(() => ({
  chart: {
    type: 'line',
    sparkline: { enabled: true },
    animations: { enabled: false },
  },
  stroke: { curve: 'smooth', width: 2 },
  colors: ['#6366f1'],
  tooltip: {
    fixed: { enabled: false },
    x: { show: false },
    y: {
      formatter: (val: number) =>
        val >= 1000 ? `$${(val / 1000).toFixed(1)}k` : `$${val.toFixed(0)}`,
    },
    marker: { show: false },
  },
}))

const sparklineSeries = computed(() => [
  { name: 'Commission', data: commissionTrend.value.map(p => Math.round(p.commission)) },
])

// ─── Provide dashboard context to DashboardCardContent ───────────────────────
provide('dashCtx', reactive({
  cardStats, monthStats, recentClients, upcomingRenewals, openActivities,
  overdueActivities, lobBreakdown, topCompanies, ytdEarnings, bookOfBusiness,
  commercialApps, renewalPipeline, statementsPending, commissionTrend,
  kpiCards, perfCards, monthLabel, sparklineOptions, sparklineSeries,
  loadingUpcomingRenewals, loadingRecentClients, loadingOpenActivities,
  loadingOverdueActivities, loadingPolicySummary, loadingYtd,
  loadingCommercialApps, loadingRenewalPipeline, loadingStatementsPending,
  loadingCommissionTrend,
  showAddClientDialog, showAddContactDialog,
  fmt, fmtDash, fmtShort, formatDate, isOverdue,
  ytdDelta, ytdDeltaClass, appStatusSeverity, renewalStatusSeverity,
  currentYear, renewalStatusLabel,
}))

onMounted(async () => {
  // Core stats (fast, always load)
  try {
    const [cards, month] = await Promise.all([
      dashboardApi.getCardStats(),
      dashboardApi.getMonthStats(),
    ])
    cardStats.value = cards
    monthStats.value = month
  } catch (e) {
    console.error('Dashboard stats failed:', e)
  }

  // Lazy-load remaining cards in parallel (fire-and-forget)
  loadingRecentClients.value = true
  dashboardApi.getRecentClients(6)
    .then(d => { recentClients.value = d })
    .catch(e => console.error('Recent clients failed:', e))
    .finally(() => { loadingRecentClients.value = false })

  loadingUpcomingRenewals.value = true
  dashboardApi.getUpcomingRenewals(60, 10)
    .then(d => { upcomingRenewals.value = d })
    .catch(e => console.error('Upcoming renewals failed:', e))
    .finally(() => { loadingUpcomingRenewals.value = false })

  loadingOpenActivities.value = true
  dashboardApi.getOpenActivities(8)
    .then(d => { openActivities.value = d })
    .catch(e => console.error('Open activities failed:', e))
    .finally(() => { loadingOpenActivities.value = false })

  loadingOverdueActivities.value = true
  dashboardApi.getOverdueActivities(8)
    .then(d => { overdueActivities.value = d })
    .catch(e => console.error('Overdue activities failed:', e))
    .finally(() => { loadingOverdueActivities.value = false })

  loadPolicySummary()

  loadingYtd.value = true
  dashboardApi.getYtdEarnings()
    .then(d => { ytdEarnings.value = d })
    .catch(e => console.error('YTD earnings failed:', e))
    .finally(() => { loadingYtd.value = false })

  loadingCommercialApps.value = true
  dashboardApi.getCommercialApps(5)
    .then(d => { commercialApps.value = d })
    .catch(e => console.error('Commercial apps failed:', e))
    .finally(() => { loadingCommercialApps.value = false })

  loadingRenewalPipeline.value = true
  dashboardApi.getRenewalPipelineSummary()
    .then(d => { renewalPipeline.value = d })
    .catch(e => console.error('Renewal pipeline failed:', e))
    .finally(() => { loadingRenewalPipeline.value = false })

  loadingStatementsPending.value = true
  dashboardApi.getStatementsPending()
    .then(d => { statementsPending.value = d })
    .catch(e => console.error('Statements pending failed:', e))
    .finally(() => { loadingStatementsPending.value = false })

  loadingCommissionTrend.value = true
  dashboardApi.getCommissionTrend(6)
    .then(d => { commissionTrend.value = d })
    .catch(e => console.error('Commission trend failed:', e))
    .finally(() => { loadingCommissionTrend.value = false })
})
</script>
