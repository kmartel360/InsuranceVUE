<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Today &amp; Tomorrow
        </h3>
        <span
          v-if="gcalConnected"
          class="inline-flex items-center gap-1 rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
        >
          <span class="h-1.5 w-1.5 rounded-none bg-emerald-600" />
          Google
        </span>
      </div>
      <div class="flex items-center gap-2">
        <Button
          v-if="gcalConnected"
          icon="pi pi-plus"
          label="Event"
          size="small"
          severity="secondary"
          text
          class="h-6! px-1.5! text-xs!"
          @click="emit('create-event')"
        />
        <RouterLink
          to="/activities?view=calendar"
          class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline"
        >
          Calendar &rarr;
        </RouterLink>
      </div>
    </div>

    <div class="flex-1 min-h-0 overflow-y-auto p-4 flex flex-col gap-3">
      <div v-if="loading" class="space-y-2">
        <Skeleton v-for="n in 3" :key="n" height="2.4rem" />
      </div>

      <template v-else>
        <div
          v-if="!gcalConnected"
          class="shrink-0 flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2 text-xs text-surface-600"
        >
          <span>Connect Google Calendar to see meetings here.</span>
          <RouterLink
            to="/account-settings?tab=integrations"
            class="font-semibold text-surface-900 hover:underline shrink-0 no-underline"
          >
            Connect
          </RouterLink>
        </div>

        <div
          v-if="todayEntries.length === 0 && tomorrowEntries.length === 0"
          class="flex-1 flex items-center justify-center py-4 text-center"
        >
          <p class="m-0 text-sm text-surface-500">Clear schedule for today and tomorrow.</p>
        </div>

        <div v-else class="space-y-3">
          <!-- Today -->
          <div v-if="todayEntries.length > 0" class="space-y-1.5">
            <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-400">
              Today &middot; {{ todayLabel }}
            </p>
            <div class="divide-y divide-surface-100">
              <button
                v-for="entry in todayEntries"
                :key="entry.key"
                type="button"
                class="flex w-full items-start justify-between gap-2 py-2 text-left bg-transparent border-0 cursor-pointer hover:bg-surface-50 rounded-[2px] px-1.5 -mx-1.5 transition-colors"
                @click="onSelect(entry)"
              >
                <div class="flex items-start gap-2 min-w-0">
                  <span
                    class="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-none"
                    :class="entryDotClass(entry.source)"
                  />
                  <div class="min-w-0">
                    <p class="m-0 text-sm font-medium text-surface-900 truncate">{{ entry.title }}</p>
                    <p v-if="entry.subtitle" class="m-0 text-xs text-surface-500 truncate">
                      {{ entry.subtitle }}
                    </p>
                  </div>
                </div>
                <span class="shrink-0 text-xs font-medium text-surface-500 tabular-nums">
                  {{ entry.timeLabel }}
                </span>
              </button>
            </div>
          </div>

          <!-- Tomorrow -->
          <div v-if="tomorrowEntries.length > 0" class="space-y-1.5">
            <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-400">
              Tomorrow &middot; {{ tomorrowLabel }}
            </p>
            <div class="divide-y divide-surface-100">
              <button
                v-for="entry in tomorrowEntries"
                :key="entry.key"
                type="button"
                class="flex w-full items-start justify-between gap-2 py-2 text-left bg-transparent border-0 cursor-pointer hover:bg-surface-50 rounded-[2px] px-1.5 -mx-1.5 transition-colors"
                @click="onSelect(entry)"
              >
                <div class="flex items-start gap-2 min-w-0">
                  <span
                    class="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-none"
                    :class="entryDotClass(entry.source)"
                  />
                  <div class="min-w-0">
                    <p class="m-0 text-sm font-medium text-surface-900 truncate">{{ entry.title }}</p>
                    <p v-if="entry.subtitle" class="m-0 text-xs text-surface-500 truncate">
                      {{ entry.subtitle }}
                    </p>
                  </div>
                </div>
                <span class="shrink-0 text-xs font-medium text-surface-500 tabular-nums">
                  {{ entry.timeLabel }}
                </span>
              </button>
            </div>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onActivated, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Skeleton from "primevue/skeleton";
import type { EditableGoogleEvent } from "@/components/calendar/GoogleEventDialog.vue";
import type { GoogleCalendarEvent } from "@/services/googleCalendarApi";
import { resolveWorkQueueTargetRoute, type WorkQueueItem } from "@/services/workQueueApi";

const router = useRouter();

const props = defineProps<{
  gcalConnected: boolean;
  gcalEvents: GoogleCalendarEvent[];
  queueItems: WorkQueueItem[];
  loading: boolean;
}>();

const emit = defineEmits<{
  "create-event": [];
  "edit-google-event": [event: EditableGoogleEvent];
  "edit-activity": [activityId: number];
}>();

interface ScheduleEntry {
  key: string;
  day: "today" | "tomorrow";
  sortOrder: string;
  source: "google" | "task" | "renewal" | "x_date";
  title: string;
  subtitle: string;
  timeLabel: string;
  gcalEvent?: EditableGoogleEvent;
  activityId?: number;
  queueItem?: WorkQueueItem;
}

function entryDotClass(source: ScheduleEntry["source"]): string {
  switch (source) {
    case "google":
      return "bg-emerald-600";
    case "renewal":
      return "bg-amber-500";
    case "x_date":
      return "bg-navy-400";
    default:
      return "bg-navy-700";
  }
}

function localDateKey(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

const clockNow = ref(new Date());
watch(
  () => [props.queueItems, props.gcalEvents, props.loading],
  () => {
    clockNow.value = new Date();
  },
);
onActivated(() => {
  clockNow.value = new Date();
});

const todayDate = computed(() => clockNow.value);
const tomorrowDate = computed(
  () => new Date(todayDate.value.getFullYear(), todayDate.value.getMonth(), todayDate.value.getDate() + 1),
);
const todayIso = computed(() => localDateKey(todayDate.value));
const tomorrowIso = computed(() => localDateKey(tomorrowDate.value));

const todayLabel = computed(() =>
  todayDate.value.toLocaleDateString("en-CA", { weekday: "short", month: "short", day: "numeric" }),
);
const tomorrowLabel = computed(() =>
  tomorrowDate.value.toLocaleDateString("en-CA", { weekday: "short", month: "short", day: "numeric" }),
);

function formatTime(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  return dt.toLocaleTimeString("en-CA", { hour: "numeric", minute: "2-digit" });
}

const allEntries = computed<ScheduleEntry[]>(() => {
  const out: ScheduleEntry[] = [];
  const linkedGcalIds = new Set<string>();

  // Tasks, expiring renewals, and X-dates due today or tomorrow
  for (const item of props.queueItems) {
    if (!item.due_date) continue;
    if (item.kind === "activity" && item.meta.google_event_id) {
      linkedGcalIds.add(item.meta.google_event_id);
    }
    if (item.due_date !== todayIso.value && item.due_date !== tomorrowIso.value) continue;
    const day = item.due_date === todayIso.value ? "today" : "tomorrow";
    if (item.kind === "activity") {
      out.push({
        key: `task-${item.meta.activity_id}`,
        day,
        sortOrder: "00:00-task",
        source: "task",
        title: item.title,
        subtitle: item.client_name ? `${item.client_name} · Task` : "General task",
        timeLabel: "Task",
        activityId: item.meta.activity_id,
      });
    } else if (item.kind === "renewal") {
      out.push({
        key: item.id,
        day,
        sortOrder: "00:01-renewal",
        source: "renewal",
        title: `${item.client_name || item.customer_code} — Renewal expires`,
        subtitle: item.subtitle,
        timeLabel: "Expiry",
        queueItem: item,
      });
    } else if (item.kind === "x_date") {
      out.push({
        key: item.id,
        day,
        sortOrder: "00:02-xdate",
        source: "x_date",
        title: `${item.client_name || item.customer_code} — X-Date`,
        subtitle: item.subtitle,
        timeLabel: "X-Date",
        queueItem: item,
      });
    }
  }

  // Google Calendar events for today or tomorrow (skip duplicates already shown as synced tasks)
  for (const ev of props.gcalEvents) {
    const gcalId = ev.extendedProps?.gcal_id;
    if (gcalId && linkedGcalIds.has(gcalId)) continue;
    const startKey = ev.allDay ? ev.start.slice(0, 10) : localDateKey(new Date(ev.start));
    if (startKey !== todayIso.value && startKey !== tomorrowIso.value) continue;
    out.push({
      key: ev.id,
      day: startKey === todayIso.value ? "today" : "tomorrow",
      sortOrder: ev.allDay ? "00:00-allday" : new Date(ev.start).toISOString(),
      source: "google",
      title: ev.title,
      subtitle: ev.extendedProps?.location || "",
      timeLabel: ev.allDay ? "All day" : formatTime(ev.start),
      gcalEvent: {
        gcalId: gcalId || ev.id.replace(/^gcal-/, ""),
        title: ev.title,
        start: ev.start,
        end: ev.end ?? null,
        allDay: ev.allDay,
        description: ev.extendedProps?.description ?? "",
        location: ev.extendedProps?.location ?? "",
        htmlLink: ev.extendedProps?.html_link ?? "",
      },
    });
  }

  out.sort((a, b) => a.sortOrder.localeCompare(b.sortOrder));
  return out;
});

const todayEntries = computed(() => allEntries.value.filter((e) => e.day === "today"));
const tomorrowEntries = computed(() => allEntries.value.filter((e) => e.day === "tomorrow"));

function onSelect(entry: ScheduleEntry) {
  if (entry.source === "google" && entry.gcalEvent) {
    emit("edit-google-event", entry.gcalEvent);
  } else if (entry.activityId != null) {
    emit("edit-activity", entry.activityId);
  } else if (entry.queueItem) {
    void router.push(resolveWorkQueueTargetRoute(entry.queueItem));
  }
}
</script>
