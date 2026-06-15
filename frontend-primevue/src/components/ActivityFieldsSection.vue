<template>
  <Card class="border-0 shadow-none bg-surface-50">
    <template #title>
      <span
        class="text-sm font-semibold text-surface-500 uppercase tracking-wider flex items-center gap-2"
      >
        <i class="pi pi-list-check" />
        Activity Tracking
      </span>
    </template>
    <template #content>
      <div class="space-y-3">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <!-- Status -->
          <div v-if="!hideStatus">
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Status</label
            >
            <Select
              v-model="localValue.status"
              :options="statusOptions"
              option-label="label"
              option-value="value"
              class="w-full"
            />
          </div>

          <!-- Priority -->
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Priority</label
            >
            <Select
              v-model="localValue.priority"
              :options="priorityOptions"
              option-label="label"
              option-value="value"
              class="w-full"
            >
              <template #value="{ value }">
                <Tag
                  v-if="value"
                  :value="value.charAt(0).toUpperCase() + value.slice(1)"
                  :severity="prioritySeverity(value)"
                />
                <span v-else class="text-surface-400">Select priority</span>
              </template>
              <template #option="{ option }">
                <Tag :value="option.label" :severity="prioritySeverity(option.value)" />
              </template>
            </Select>
          </div>

          <!-- Follow-up date — only when open -->
          <div v-if="localValue.status === 'open'">
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Follow-up Date</label
            >
            <DatePicker
              v-model="followUpDateObj"
              date-format="yy-mm-dd"
              placeholder="Optional"
              show-clear
              class="w-full"
            />
          </div>
        </div>

        <!-- Description -->
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Notes / Description</label
          >
          <Textarea
            v-model="localValue.description"
            rows="3"
            maxlength="1000"
            class="w-full"
            :auto-resize="false"
          />
        </div>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import { reactive, computed, watch } from "vue";
import Card from "primevue/card";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import Textarea from "primevue/textarea";
import Tag from "primevue/tag";

// ─── Props / emits ───────────────────────────────────────────────────────────

export interface ActivityFields {
  status: "open" | "closed";
  priority: "low" | "medium" | "high" | "urgent";
  description: string;
  follow_up_date: string | null;
}

const props = withDefaults(
  defineProps<{
    modelValue: ActivityFields;
    hideStatus?: boolean;
  }>(),
  {
    hideStatus: false,
  },
);

const emit = defineEmits<{
  "update:modelValue": [value: ActivityFields];
}>();

// ─── Internal model ──────────────────────────────────────────────────────────

const localValue = reactive<ActivityFields>({ ...props.modelValue });

watch(localValue, (v) => emit("update:modelValue", { ...v }), { deep: true });
watch(
  () => props.modelValue,
  (v) => Object.assign(localValue, v),
  { deep: true },
);

// ─── Date adapter ────────────────────────────────────────────────────────────

const followUpDateObj = computed({
  get: () => (localValue.follow_up_date ? new Date(localValue.follow_up_date) : null),
  set: (d: Date | null) => {
    localValue.follow_up_date = d ? d.toISOString().slice(0, 10) : null;
  },
});

// ─── Options ─────────────────────────────────────────────────────────────────

const statusOptions = [
  { label: "Open", value: "open" },
  { label: "Closed", value: "closed" },
];

const priorityOptions = [
  { label: "Low", value: "low" },
  { label: "Medium", value: "medium" },
  { label: "High", value: "high" },
  { label: "Urgent", value: "urgent" },
];

function prioritySeverity(p: string): string {
  switch (p) {
    case "urgent":
      return "danger";
    case "high":
      return "warn";
    case "medium":
      return "info";
    case "low":
      return "success";
    default:
      return "secondary";
  }
}
</script>
