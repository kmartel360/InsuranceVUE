<template>
  <div
    class="desk-widget-item"
    :class="editMode ? 'rounded-[2px] ring-1 ring-primary/40' : ''"
    :data-widget-id="widgetId"
  >
    <!-- Crisp v2.0 Drag Handle Bar (only visible in Customize mode) -->
    <div
      v-if="editMode"
      class="desk-drag-handle flex items-center justify-between gap-2 border border-b-0 border-surface-200 bg-surface-100 px-3 py-1.5 text-xs select-none cursor-grab active:cursor-grabbing"
    >
      <div class="flex items-center gap-2 min-w-0">
        <i class="pi pi-bars text-[11px] text-surface-500 shrink-0" aria-hidden="true" />
        <span class="font-semibold text-surface-800 truncate">{{ title }}</span>
        <span class="text-[11px] text-surface-400 hidden sm:inline">Drag to move</span>
      </div>
      <button
        type="button"
        class="inline-flex h-6 w-6 cursor-pointer items-center justify-center rounded border border-transparent bg-transparent text-surface-500 transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-600"
        :aria-label="`Hide ${title}`"
        title="Hide card"
        @click.stop="emit('remove', widgetId)"
      >
        <i class="pi pi-times text-[11px]" />
      </button>
    </div>

    <!-- Widget Content -->
    <DeskActionQueue
      v-if="widgetId === 'action-queue'"
      :work-queue="summary?.work_queue ?? null"
      :loading="loadingSummary"
      :busy-ids="busyIds"
      @close-activity="emit('close-activity', $event)"
      @edit-activity="emit('edit-activity', $event)"
      @renewal-status="(qId, ver, status) => emit('renewal-status', qId, ver, status)"
      @xdate-action="(qId, ver, action) => emit('xdate-action', qId, ver, action)"
    />

    <DeskRenewalPulse
      v-else-if="widgetId === 'renewal-pulse'"
      :pulse="summary?.renewal_pulse ?? null"
      :month-label="monthLabel"
      :loading="loadingSummary"
    />

    <DeskTodaySchedule
      v-else-if="widgetId === 'today-schedule'"
      :gcal-connected="gcalConnected"
      :gcal-events="gcalEvents"
      :queue-items="summary?.work_queue.items ?? []"
      :loading="loadingSchedule"
      @create-event="emit('create-event')"
      @edit-google-event="emit('edit-google-event', $event)"
      @edit-activity="emit('edit-activity', $event)"
    />

    <DeskMonthlyEarningsPanel
      v-else-if="widgetId === 'monthly-earnings'"
      :current-month="summary?.earnings.current_month ?? null"
      :ytd="summary?.earnings.ytd ?? null"
      :commission-watch="summary?.commission_watch ?? null"
      :month-label="monthLabel"
      :loading="loadingSummary"
    />

    <DeskYearlyEarningsPanel
      v-else-if="widgetId === 'yearly-earnings'"
      :ytd="summary?.earnings.ytd ?? null"
      :trend="summary?.earnings.trend ?? []"
      :loading="loadingSummary"
    />

    <DeskRecentClients v-else-if="widgetId === 'recent-clients'" :clients="recentClients" />

    <DeskWorkInProgress
      v-else-if="widgetId === 'work-in-progress'"
      :wip="summary?.work_in_progress ?? null"
      :loading="loadingSummary"
    />

    <DeskCommissionWatch
      v-else-if="widgetId === 'commission-watch'"
      :watch-data="summary?.commission_watch ?? null"
      :loading="loadingSummary"
    />

    <DeskRecentActivity
      v-else-if="widgetId === 'recent-activity'"
      :items="summary?.recent_activity ?? null"
      :loading="loadingSummary"
    />

    <DeskCrossSellPanel
      v-else-if="widgetId === 'cross-sell'"
      :cross-sell="summary?.cross_sell ?? null"
      :loading="loadingSummary"
    />

    <DeskBookBreakdown
      v-else-if="widgetId === 'book-breakdown'"
      :breakdown="summary?.book_breakdown ?? null"
      :loading="loadingSummary"
    />
  </div>
</template>

<script setup lang="ts">
import type { CloseActivityTarget } from "@/components/CloseActivityDialog.vue";
import type { EditableGoogleEvent } from "@/components/calendar/GoogleEventDialog.vue";
import type { DeskDashboardSummary } from "@/services/dashboardDeskApi";
import type { GoogleCalendarEvent } from "@/services/googleCalendarApi";
import type { RewriteRenewalStatus } from "@/services/policyRewriteRenewalsApi";
import type { XDateAction } from "@/services/prospectsApi";
import type { RecentClientRecord } from "@/utils/recentClients";
import DeskActionQueue from "./DeskActionQueue.vue";
import DeskBookBreakdown from "./DeskBookBreakdown.vue";
import DeskCommissionWatch from "./DeskCommissionWatch.vue";
import DeskCrossSellPanel from "./DeskCrossSellPanel.vue";
import DeskMonthlyEarningsPanel from "./DeskMonthlyEarningsPanel.vue";
import DeskRecentActivity from "./DeskRecentActivity.vue";
import DeskRecentClients from "./DeskRecentClients.vue";
import DeskRenewalPulse from "./DeskRenewalPulse.vue";
import DeskTodaySchedule from "./DeskTodaySchedule.vue";
import DeskWorkInProgress from "./DeskWorkInProgress.vue";
import DeskYearlyEarningsPanel from "./DeskYearlyEarningsPanel.vue";

export type DeskWidgetId =
  | "action-queue"
  | "renewal-pulse"
  | "today-schedule"
  | "monthly-earnings"
  | "yearly-earnings"
  | "recent-clients"
  | "work-in-progress"
  | "commission-watch"
  | "recent-activity"
  | "cross-sell"
  | "book-breakdown";

defineProps<{
  widgetId: DeskWidgetId;
  title: string;
  editMode: boolean;
  summary: DeskDashboardSummary | null;
  loadingSummary: boolean;
  loadingSchedule: boolean;
  gcalConnected: boolean;
  gcalEvents: GoogleCalendarEvent[];
  recentClients: RecentClientRecord[];
  busyIds: Set<string>;
  monthLabel: string;
}>();

const emit = defineEmits<{
  remove: [widgetId: DeskWidgetId];
  "close-activity": [target: CloseActivityTarget];
  "edit-activity": [activityId: number];
  "renewal-status": [quoteId: number, version: number, status: RewriteRenewalStatus];
  "xdate-action": [quoteId: number, version: number, action: XDateAction];
  "create-event": [];
  "edit-google-event": [event: EditableGoogleEvent];
}>();
</script>
