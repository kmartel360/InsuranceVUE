<template>
  <div
    class="desk-widget-item"
    :class="editMode ? 'rounded-[2px] ring-1 ring-primary/40' : ''"
    :data-widget-id="widgetId"
    :data-card-size="size"
  >
    <!-- Crisp v2.0 Drag Handle Bar (only visible in Customize mode) -->
    <div
      v-if="editMode"
      class="desk-drag-handle shrink-0 flex items-center justify-between gap-2 border border-b-0 border-surface-200 bg-surface-100 px-3 py-1.5 text-xs select-none touch-none cursor-grab active:cursor-grabbing"
    >
      <div class="flex items-center gap-2 min-w-0">
        <i class="pi pi-bars text-[11px] text-surface-500 shrink-0" aria-hidden="true" />
        <span class="font-semibold text-surface-800 truncate">{{ title }}</span>
        <div
          v-if="size !== 'grow'"
          class="desk-drag-ignore inline-flex rounded border border-surface-200 bg-surface-200/70 dark:bg-surface-800 p-0.5 text-[10px] shrink-0"
          role="group"
          :aria-label="`${title} height`"
          @mousedown.stop
          @touchstart.stop
          @click.stop
        >
          <button
            type="button"
            class="rounded-[2px] border-0 px-1.5 py-0.5 cursor-pointer transition-colors"
            :class="
              size === 'compact'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent font-medium text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="size === 'compact'"
            :aria-label="`Set ${title} to Compact`"
            @click.stop="emit('set-size', widgetId, 'compact')"
          >
            Compact
          </button>
          <button
            type="button"
            class="rounded-[2px] border-0 px-1.5 py-0.5 cursor-pointer transition-colors"
            :class="
              size === 'standard'
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent font-medium text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="size === 'standard'"
            :aria-label="`Set ${title} to Standard`"
            @click.stop="emit('set-size', widgetId, 'standard')"
          >
            Standard
          </button>
        </div>
        <span
          v-else
          class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[10px] font-semibold text-surface-500 shrink-0"
        >
          {{ DESK_CARD_SIZE_LABELS[size] }}
        </span>
        <span class="text-[11px] text-surface-400 hidden sm:inline">Drag to move</span>
      </div>
      <button
        type="button"
        class="desk-drag-ignore inline-flex h-6 w-6 cursor-pointer items-center justify-center rounded border border-transparent bg-transparent text-surface-500 transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-600"
        :aria-label="`Hide ${title}`"
        title="Hide card"
        @mousedown.stop
        @touchstart.stop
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
      :compact="size === 'compact'"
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
      :compact="size === 'compact'"
    />

    <DeskYearlyEarningsPanel
      v-else-if="widgetId === 'yearly-earnings'"
      :ytd="summary?.earnings.ytd ?? null"
      :trend="summary?.earnings.trend ?? []"
      :loading="loadingSummary"
      :compact="size === 'compact'"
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
      :compact="size === 'compact'"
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

    <DeskBookSnapshotPanel
      v-else-if="widgetId === 'book-snapshot'"
      :snapshot="summary?.book_snapshot ?? null"
      :loading="loadingSummary"
      :compact="size === 'compact'"
    />

    <DeskTopAccountsPanel
      v-else-if="widgetId === 'top-accounts'"
      :accounts="summary?.top_accounts ?? null"
      :loading="loadingSummary"
    />

    <DeskBundlingHealthPanel
      v-else-if="widgetId === 'bundling-health'"
      :health="summary?.bundling_health ?? null"
      :loading="loadingSummary"
      :compact="size === 'compact'"
    />

    <DeskRenewalWavePanel
      v-else-if="widgetId === 'renewal-wave'"
      :wave="summary?.renewal_wave ?? null"
      :loading="loadingSummary"
      :compact="size === 'compact'"
    />

    <DeskBookGrowthPanel
      v-else-if="widgetId === 'book-growth'"
      :growth="summary?.book_growth ?? null"
      :loading="loadingSummary"
      :compact="size === 'compact'"
    />

    <DeskProspectPipelinePanel
      v-else-if="widgetId === 'prospect-pipeline'"
      :pipeline="summary?.prospect_pipeline ?? null"
      :loading="loadingSummary"
    />

    <DeskBookHygienePanel
      v-else-if="widgetId === 'book-hygiene'"
      :hygiene="summary?.book_hygiene ?? null"
      :loading="loadingSummary"
      :compact="size === 'compact'"
    />
  </div>
</template>

<script lang="ts">
export type DeskCardSize = "compact" | "standard" | "grow";

export const DESK_CARD_SIZE_LABELS: Record<DeskCardSize, string> = {
  compact: "Compact",
  standard: "Standard",
  grow: "Scrollable",
};
</script>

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
import DeskBookGrowthPanel from "./DeskBookGrowthPanel.vue";
import DeskBookHygienePanel from "./DeskBookHygienePanel.vue";
import DeskBookSnapshotPanel from "./DeskBookSnapshotPanel.vue";
import DeskBundlingHealthPanel from "./DeskBundlingHealthPanel.vue";
import DeskCommissionWatch from "./DeskCommissionWatch.vue";
import DeskCrossSellPanel from "./DeskCrossSellPanel.vue";
import DeskMonthlyEarningsPanel from "./DeskMonthlyEarningsPanel.vue";
import DeskProspectPipelinePanel from "./DeskProspectPipelinePanel.vue";
import DeskRecentActivity from "./DeskRecentActivity.vue";
import DeskRecentClients from "./DeskRecentClients.vue";
import DeskRenewalPulse from "./DeskRenewalPulse.vue";
import DeskRenewalWavePanel from "./DeskRenewalWavePanel.vue";
import DeskTodaySchedule from "./DeskTodaySchedule.vue";
import DeskTopAccountsPanel from "./DeskTopAccountsPanel.vue";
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
  | "book-breakdown"
  | "book-snapshot"
  | "top-accounts"
  | "bundling-health"
  | "renewal-wave"
  | "book-growth"
  | "prospect-pipeline"
  | "book-hygiene";

defineProps<{
  widgetId: DeskWidgetId;
  title: string;
  size: DeskCardSize;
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
  "set-size": [widgetId: DeskWidgetId, size: "compact" | "standard"];
  "close-activity": [target: CloseActivityTarget];
  "edit-activity": [activityId: number];
  "renewal-status": [quoteId: number, version: number, status: RewriteRenewalStatus];
  "xdate-action": [quoteId: number, version: number, action: XDateAction];
  "create-event": [];
  "edit-google-event": [event: EditableGoogleEvent];
}>();
</script>
