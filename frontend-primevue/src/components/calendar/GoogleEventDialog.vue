<template>
  <Dialog
    v-model:visible="isVisible"
    :header="isEditMode ? 'Edit Google Calendar Event' : 'New Google Calendar Event'"
    :style="{ width: '540px', maxWidth: '96vw' }"
    modal
    :closable="!saving && !deleting"
    @hide="resetForm"
  >
    <div class="space-y-4 pt-1">
      <!-- Title -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Title <span class="text-red-500">*</span>
        </label>
        <InputText
          v-model="form.title"
          placeholder="e.g. Lunch with underwriter, Doctor appointment…"
          maxlength="200"
          class="w-full"
          autofocus
        />
      </div>

      <!-- All day toggle -->
      <div class="flex items-center justify-between rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2">
        <div>
          <label for="gcal-all-day" class="text-sm font-semibold text-surface-900 block">
            All-day event
          </label>
          <p class="text-xs text-surface-500 m-0">
            Turn off to pick a specific start and end time.
          </p>
        </div>
        <ToggleSwitch v-model="form.allDay" input-id="gcal-all-day" />
      </div>

      <!-- Date & Time -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Date <span class="text-red-500">*</span>
          </label>
          <InputText v-model="form.date" type="date" class="w-full" />
        </div>
        <div v-if="form.allDay">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            End Date
            <span class="text-surface-400 font-normal normal-case">(optional)</span>
          </label>
          <InputText v-model="form.endDate" type="date" :min="form.date" class="w-full" />
        </div>
        <template v-else>
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                Start
              </label>
              <InputText v-model="form.startTime" type="time" class="w-full" />
            </div>
            <div>
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
                End
              </label>
              <InputText v-model="form.endTime" type="time" class="w-full" />
            </div>
          </div>
        </template>
      </div>

      <!-- Location -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Location
        </label>
        <InputText
          v-model="form.location"
          placeholder="Office, phone, Zoom link, or address…"
          class="w-full"
        />
      </div>

      <!-- Description -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Description / Notes
        </label>
        <Textarea v-model="form.description" rows="3" class="w-full" :auto-resize="false" />
      </div>

      <div v-if="isEditMode && event?.htmlLink" class="text-xs">
        <a
          :href="event.htmlLink"
          target="_blank"
          rel="noopener noreferrer"
          class="text-primary hover:underline inline-flex items-center gap-1"
        >
          <i class="pi pi-external-link text-[11px]" />
          Open in Google Calendar
        </a>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-between w-full gap-2">
        <div>
          <Button
            v-if="isEditMode"
            label="Delete"
            icon="pi pi-trash"
            severity="danger"
            text
            size="small"
            :loading="deleting"
            :disabled="saving"
            @click="handleDelete"
          />
        </div>
        <div class="flex gap-2">
          <Button
            label="Cancel"
            severity="secondary"
            :disabled="saving || deleting"
            @click="isVisible = false"
          />
          <Button
            :label="isEditMode ? 'Update Event' : 'Add to Google Calendar'"
            icon="pi pi-check"
            :loading="saving"
            :disabled="!canSave || deleting"
            @click="handleSave"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import ToggleSwitch from "primevue/toggleswitch";
import { googleCalendarApi } from "@/services/googleCalendarApi";

export interface EditableGoogleEvent {
  gcalId: string;
  title: string;
  start: string;
  end?: string | null;
  allDay: boolean;
  description?: string;
  location?: string;
  htmlLink?: string;
}

const props = withDefaults(
  defineProps<{
    visible: boolean;
    event?: EditableGoogleEvent | null;
    initialDate?: string | null;
    initialTime?: string | null;
  }>(),
  {
    event: null,
    initialDate: null,
    initialTime: null,
  },
);

const emit = defineEmits<{
  "update:visible": [value: boolean];
  saved: [];
  deleted: [];
}>();

const toast = useToast();

const isVisible = computed({
  get: () => props.visible,
  set: (v) => emit("update:visible", v),
});

const isEditMode = computed(() => !!props.event?.gcalId);

const form = ref({
  title: "",
  allDay: false,
  date: "",
  endDate: "",
  startTime: "09:00",
  endTime: "10:00",
  location: "",
  description: "",
});

const saving = ref(false);
const deleting = ref(false);

const canSave = computed(() => !!form.value.title.trim() && !!form.value.date && !saving.value);

function pad2(n: number) {
  return String(n).padStart(2, "0");
}

function addOneHour(hhmm: string): string {
  const [hStr, mStr] = hhmm.split(":");
  const h = Number(hStr ?? 9);
  const m = Number(mStr ?? 0);
  const nextH = Math.min(23, h + 1);
  return `${pad2(nextH)}:${pad2(m)}`;
}

function addDaysIso(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  if (!y || !m || !d) return isoDate;
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  return dt.toISOString().slice(0, 10);
}

function toLocalDateStr(d: Date): string {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function toLocalTimeStr(d: Date): string {
  return `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
}

function resetForm() {
  const today = toLocalDateStr(new Date());
  form.value = {
    title: "",
    allDay: false,
    date: today,
    endDate: "",
    startTime: "09:00",
    endTime: "10:00",
    location: "",
    description: "",
  };
  saving.value = false;
  deleting.value = false;
}

watch(
  () => props.visible,
  (opened) => {
    if (!opened) return;
    resetForm();
    if (props.event) {
      const ev = props.event;
      form.value.title = ev.title || "";
      form.value.allDay = ev.allDay;
      form.value.location = ev.location || "";
      form.value.description = ev.description || "";
      if (ev.allDay) {
        const startDay = ev.start.slice(0, 10);
        form.value.date = startDay;
        if (ev.end) {
          // Google all-day end is exclusive; convert to inclusive UI end date
          const inclusiveEnd = addDaysIso(ev.end.slice(0, 10), -1);
          form.value.endDate = inclusiveEnd > startDay ? inclusiveEnd : "";
        }
      } else {
        const startObj = new Date(ev.start);
        form.value.date = toLocalDateStr(startObj);
        form.value.startTime = toLocalTimeStr(startObj);
        if (ev.end) {
          const endObj = new Date(ev.end);
          form.value.endTime = toLocalTimeStr(endObj);
        } else {
          form.value.endTime = addOneHour(form.value.startTime);
        }
      }
    } else {
      if (props.initialDate) form.value.date = props.initialDate.slice(0, 10);
      if (props.initialTime) {
        form.value.allDay = false;
        form.value.startTime = props.initialTime.slice(0, 5);
        form.value.endTime = addOneHour(form.value.startTime);
      } else {
        form.value.allDay = true;
      }
    }
  },
);

function buildPayload() {
  const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone || "America/Toronto";
  if (form.value.allDay) {
    // Google all-day end.date is exclusive
    const inclusiveEnd =
      form.value.endDate && form.value.endDate >= form.value.date
        ? form.value.endDate
        : form.value.date;
    return {
      title: form.value.title.trim(),
      allDay: true,
      start: form.value.date,
      end: addDaysIso(inclusiveEnd, 1),
      location: form.value.location.trim(),
      description: form.value.description.trim(),
      timeZone,
    };
  }
  const startDt = `${form.value.date}T${form.value.startTime || "09:00"}:00`;
  const endTime =
    form.value.endTime && form.value.endTime > form.value.startTime
      ? form.value.endTime
      : addOneHour(form.value.startTime || "09:00");
  const endDt = `${form.value.date}T${endTime}:00`;
  return {
    title: form.value.title.trim(),
    allDay: false,
    start: startDt,
    end: endDt,
    location: form.value.location.trim(),
    description: form.value.description.trim(),
    timeZone,
  };
}

async function handleSave() {
  if (!canSave.value) return;
  saving.value = true;
  try {
    const payload = buildPayload();
    if (isEditMode.value && props.event) {
      await googleCalendarApi.updateEvent(props.event.gcalId, payload);
      toast.add({ severity: "success", summary: "Google Calendar event updated", life: 2500 });
    } else {
      await googleCalendarApi.createEvent(payload);
      toast.add({ severity: "success", summary: "Added to Google Calendar", life: 2500 });
    }
    emit("saved");
    isVisible.value = false;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not save Google Calendar event",
      life: 3500,
    });
  } finally {
    saving.value = false;
  }
}

async function handleDelete() {
  if (!props.event?.gcalId) return;
  deleting.value = true;
  try {
    await googleCalendarApi.deleteEvent(props.event.gcalId);
    toast.add({ severity: "success", summary: "Event removed from Google Calendar", life: 2500 });
    emit("deleted");
    isVisible.value = false;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not delete Google Calendar event",
      life: 3500,
    });
  } finally {
    deleting.value = false;
  }
}
</script>
