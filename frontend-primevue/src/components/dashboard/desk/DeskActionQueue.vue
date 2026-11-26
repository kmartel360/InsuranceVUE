<template>
  <section class="rounded-xl border border-surface-200 bg-surface-0">
    <!-- Panel header + inline category filter tabs -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 px-4 py-3">
      <div class="flex items-center gap-2">
        <h3 class="m-0 text-sm font-semibold uppercase tracking-wider text-surface-700">
          Action Queue
        </h3>
        <span
          v-if="(workQueue?.counts.overdue ?? 0) > 0"
          class="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-600"
        >
          {{ workQueue?.counts.overdue }} urgent
        </span>
      </div>
      <RouterLink
        :to="fullQueueLink"
        class="text-xs font-medium text-primary hover:underline"
      >
        Open full queue →
      </RouterLink>
    </div>

    <!-- Filter strip -->
    <div
      v-if="workQueue"
      class="flex flex-wrap items-center gap-1.5 border-b border-surface-100 bg-surface-50/50 px-4 py-2.5"
      role="group"
      aria-label="Filter dashboard action queue"
    >
      <button
        v-for="pill in filterPills"
        :key="pill.value"
        type="button"
        :class="[
          'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer',
          activeFilter === pill.value
            ? 'border-surface-700 bg-surface-700 text-white'
            : pill.value === 'overdue' && pill.count > 0
              ? 'border-red-200 bg-red-50 text-red-700 hover:border-red-300'
              : 'border-surface-200 bg-surface-0 text-surface-700 hover:border-surface-300',
        ]"
        @click="activeFilter = pill.value"
      >
        <span>{{ pill.label }}</span>
        <span
          :class="[
            'rounded-full px-1.5 py-0.5 text-[10px] font-bold leading-none',
            activeFilter === pill.value
              ? 'bg-white/20 text-white'
              : pill.value === 'overdue' && pill.count > 0
                ? 'bg-red-600 text-white'
                : 'bg-surface-100 text-surface-600',
          ]"
        >
          {{ pill.count }}
        </span>
      </button>
    </div>

    <!-- Body -->
    <div class="p-4">
      <div v-if="loading && !workQueue" class="space-y-2.5">
        <Skeleton v-for="n in 4" :key="n" height="3rem" />
      </div>

      <div
        v-else-if="filteredItems.length === 0"
        class="py-8 text-center space-y-1.5"
      >
        <i class="pi pi-check-circle text-2xl text-emerald-500 block" />
        <p class="m-0 text-sm font-semibold text-surface-800">
          {{ activeFilter === "all" ? "You're all caught up" : "Nothing in this category" }}
        </p>
        <p class="m-0 text-xs text-surface-500">
          Pending financials, open tasks, renewals within 20 days, and X-dates appear here automatically.
        </p>
      </div>

      <div v-else class="divide-y divide-surface-100">
        <div
          v-for="item in displayedItems"
          :key="item.id"
          class="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 py-2.5 first:pt-0 last:pb-0"
        >
          <!-- Left: kind badge + title + client -->
          <div class="flex items-start gap-2.5 min-w-0 flex-1">
            <Tag
              :value="kindMeta[item.kind].shortLabel"
              :severity="kindMeta[item.kind].severity"
              class="shrink-0 mt-0.5 text-[11px]"
            />
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-x-1.5 gap-y-0.5">
                <button
                  v-if="item.kind === 'activity' && !item.customer_code"
                  type="button"
                  class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate bg-transparent border-0 p-0 cursor-pointer text-left"
                  @click="emit('edit-activity', item.meta.activity_id)"
                >
                  {{ item.title }}
                </button>
                <RouterLink
                  v-else
                  :to="resolveWorkQueueTargetRoute(item)"
                  class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate"
                >
                  {{ item.title }}
                </RouterLink>
                <span class="text-xs text-surface-300">·</span>
                <RouterLink
                  v-if="item.customer_code"
                  :to="`/accounts/${item.customer_code}`"
                  class="text-xs font-medium text-primary hover:underline truncate"
                >
                  {{ item.client_name || item.customer_code }}
                </RouterLink>
                <span v-else class="text-xs text-surface-500">General task</span>
              </div>
              <p v-if="item.subtitle" class="m-0 mt-0.5 text-xs text-surface-500 truncate">
                {{ item.subtitle }}
              </p>
            </div>
          </div>

          <!-- Right: timing + inline action -->
          <div class="flex items-center gap-1.5 shrink-0 self-end sm:self-center">
            <span
              class="text-xs font-medium mr-1"
              :class="
                item.urgency === 'overdue'
                  ? 'text-red-600 font-semibold'
                  : item.urgency === 'due_soon'
                    ? 'text-amber-700'
                    : 'text-surface-500'
              "
            >
              {{ formatWorkQueueTiming(item) }}
            </span>

            <template v-if="item.kind === 'activity'">
              <Button
                icon="pi pi-check"
                text
                rounded
                size="small"
                severity="success"
                v-tooltip.left="'Close task'"
                @click="
                  emit('close-activity', {
                    id: item.meta.activity_id,
                    title: item.title,
                    client_name: item.client_name,
                  })
                "
              />
              <Button
                icon="pi pi-pencil"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip.left="'Edit task'"
                @click="emit('edit-activity', item.meta.activity_id)"
              />
            </template>

            <template v-else-if="item.kind === 'renewal'">
              <Select
                :model-value="item.meta.renewal_status"
                :options="renewalStatusOptions"
                option-label="label"
                option-value="value"
                size="small"
                class="w-32"
                :disabled="busyIds.has(item.id)"
                @change="
                  (event: { value: RewriteRenewalStatus }) =>
                    emit('renewal-status', item.meta.quote_id, item.meta.version, event.value)
                "
              />
            </template>

            <template v-else-if="item.kind === 'x_date'">
              <Button
                icon="pi pi-calendar-plus"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip.left="'Set for next year (+1 yr)'"
                :disabled="busyIds.has(item.id)"
                @click="emit('xdate-action', item.meta.quote_id, item.meta.version, 'next_year')"
              />
              <Button
                icon="pi pi-eye-slash"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip.left="'Ignore X-Date (keep quote)'"
                :disabled="busyIds.has(item.id)"
                @click="emit('xdate-action', item.meta.quote_id, item.meta.version, 'ignore')"
              />
            </template>

            <template v-else-if="item.kind === 'pending_financial'">
              <RouterLink
                :to="resolveWorkQueueTargetRoute(item)"
                class="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 hover:bg-amber-100 transition-colors"
              >
                Confirm
                <i class="pi pi-arrow-right text-[10px]" />
              </RouterLink>
            </template>
          </div>
        </div>
      </div>

      <!-- Footer expand / link -->
      <div
        v-if="filteredItems.length > limit"
        class="mt-3 flex items-center justify-between border-t border-surface-100 pt-2.5 text-xs"
      >
        <span class="text-surface-500">
          Showing {{ displayedItems.length }} of {{ filteredItems.length }} loaded items
        </span>
        <RouterLink :to="fullQueueLink" class="font-medium text-primary hover:underline">
          View all in To-Do Queue →
        </RouterLink>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import Button from "primevue/button";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import type { CloseActivityTarget } from "@/components/CloseActivityDialog.vue";
import type { RewriteRenewalStatus } from "@/services/policyRewriteRenewalsApi";
import type { XDateAction } from "@/services/prospectsApi";
import {
  WORK_QUEUE_KIND_META,
  formatWorkQueueTiming,
  resolveWorkQueueTargetRoute,
  type WorkQueueKind,
  type WorkQueueResponse,
} from "@/services/workQueueApi";

type QueueFilter = "all" | "overdue" | WorkQueueKind;

const props = withDefaults(
  defineProps<{
    workQueue: WorkQueueResponse | null;
    loading: boolean;
    busyIds?: Set<string>;
    limit?: number;
  }>(),
  {
    busyIds: () => new Set<string>(),
    limit: 10,
  },
);

const emit = defineEmits<{
  "close-activity": [target: CloseActivityTarget];
  "edit-activity": [activityId: number];
  "renewal-status": [quoteId: number, version: number, status: RewriteRenewalStatus];
  "xdate-action": [quoteId: number, version: number, action: XDateAction];
}>();

const kindMeta = WORK_QUEUE_KIND_META;
const activeFilter = ref<QueueFilter>("all");

const renewalStatusOptions: Array<{ label: string; value: RewriteRenewalStatus }> = [
  { label: "Pending", value: "pending" },
  { label: "Contacted", value: "contacted" },
  { label: "Quoted", value: "quoted" },
  { label: "Renewed", value: "renewed" },
  { label: "Lost", value: "lost" },
  { label: "Non-Renewed", value: "non_renewed" },
];

const filterPills = computed<Array<{ value: QueueFilter; label: string; count: number }>>(() => {
  const c = props.workQueue?.counts;
  if (!c) return [];
  return [
    { value: "all", label: "All", count: c.total },
    { value: "overdue", label: "Needs Attention", count: c.overdue },
    { value: "pending_financial", label: "Financials", count: c.by_kind.pending_financial },
    { value: "activity", label: "Activities", count: c.by_kind.activity },
    { value: "renewal", label: "Renewals", count: c.by_kind.renewal },
    { value: "x_date", label: "X-Dates", count: c.by_kind.x_date },
  ];
});

const filteredItems = computed(() => {
  const items = props.workQueue?.items ?? [];
  if (activeFilter.value === "all") return items;
  if (activeFilter.value === "overdue") return items.filter((i) => i.urgency === "overdue");
  return items.filter((i) => i.kind === activeFilter.value);
});

const displayedItems = computed(() => filteredItems.value.slice(0, props.limit));

const fullQueueLink = computed(() =>
  activeFilter.value === "all"
    ? "/activities?view=queue"
    : `/activities?view=queue&kind=${activeFilter.value}`,
);
</script>
