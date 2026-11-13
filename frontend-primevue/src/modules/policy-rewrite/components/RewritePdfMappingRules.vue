<script setup lang="ts">
import { computed, ref } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import type {
  RewriteDocumentCatalogueField,
  RewritePdfField,
  RewritePdfMappingRule,
} from "@/services/policyRewriteDocumentsApi";

type Rules = Omit<RewritePdfMappingRule, "source">;
const props = defineProps<{
  modelValue?: Rules;
  pdfField?: RewritePdfField | undefined;
  sourceType?: string | undefined;
  repeated: boolean;
  catalogue: RewriteDocumentCatalogueField[];
  disabled?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: Rules] }>();
const rules = computed(() => props.modelValue ?? {});
const formats = [
  { value: "raw", label: "Automatic / original value" },
  { value: "yes_no", label: "Yes / No text" },
  { value: "day", label: "Date: day" },
  { value: "month", label: "Date: month" },
  { value: "year", label: "Date: year" },
  { value: "date", label: "Date: YYYY-MM-DD" },
  { value: "currency", label: "Amount: 1,234.50" },
  { value: "number", label: "Number with separators" },
  { value: "join", label: "Join list with commas" },
];
const conditions = computed(() =>
  props.catalogue.filter((field) => field.type !== "array" && !field.path.includes("[]")),
);
const options = computed(() => props.pdfField?.options ?? []);
const sourceAnswer = ref("");
const pdfOption = ref<string | null>(null);
const expanded = ref(false);
function toggle(event: Event) {
  expanded.value = event.target instanceof HTMLDetailsElement && event.target.open;
}
function update(value: Partial<Rules>) {
  if (!props.disabled) emit("update:modelValue", { ...rules.value, ...value });
}
function setOptional(key: "contains" | "when" | "when_value", value: string | null | undefined) {
  const next = { ...rules.value };
  if (value) next[key] = value;
  else delete next[key];
  if (key === "when") delete next.when_value;
  if (!props.disabled) emit("update:modelValue", next);
}
function addOption() {
  if (props.disabled || !sourceAnswer.value.trim() || !pdfOption.value) return;
  update({
    option_map: { ...rules.value.option_map, [sourceAnswer.value.trim()]: pdfOption.value },
  });
  sourceAnswer.value = "";
  pdfOption.value = null;
}
function removeOption(key: string) {
  const entries = Object.entries(rules.value.option_map ?? {}).filter(([answer]) => answer !== key);
  const next = { ...rules.value };
  if (entries.length) next.option_map = Object.fromEntries(entries);
  else delete next.option_map;
  if (!props.disabled) emit("update:modelValue", next);
}
</script>

<template>
  <details class="rounded border border-surface-200 p-2 text-sm text-surface-700" @toggle="toggle">
    <summary class="cursor-pointer">Output rules</summary>
    <div v-if="expanded" class="mt-3 space-y-3">
      <label class="block space-y-1">
        <span>Output format</span>
        <Select
          :model-value="rules.format ?? 'raw'"
          :options="formats"
          option-label="label"
          option-value="value"
          class="w-full"
          :disabled="disabled"
          @update:model-value="update({ format: $event })"
        />
      </label>
      <label v-if="sourceType === 'array'" class="block space-y-1">
        <span>Check this PDF box when the saved list contains</span>
        <InputText
          :model-value="rules.contains ?? ''"
          placeholder="e.g. occurrence"
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('contains', $event)"
        />
      </label>
      <label v-if="repeated" class="flex items-center gap-2">
        <Checkbox
          :model-value="rules.blank_if_missing ?? false"
          binary
          :disabled="disabled"
          @update:model-value="update({ blank_if_missing: $event })"
        />
        Leave blank when this optional row does not exist
      </label>
      <label class="block space-y-1">
        <span>Print only when this saved field matches</span>
        <Select
          :model-value="rules.when ?? null"
          :options="conditions"
          option-label="label"
          option-value="path"
          filter
          show-clear
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('when', $event)"
        />
      </label>
      <label v-if="rules.when" class="block space-y-1">
        <span>Required saved value (leave empty for a checked checkbox)</span>
        <InputText
          :model-value="rules.when_value ?? ''"
          placeholder="e.g. actual_loss_sustained"
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('when_value', $event)"
        />
      </label>
      <div v-if="options.length" class="space-y-2">
        <p class="m-0">
          Translate saved answers to exact PDF options. Use <strong>true</strong> /
          <strong>false</strong> for booleans. Unconfigured answers are rejected, not guessed.
        </p>
        <div
          v-for="(option, answer) in rules.option_map"
          :key="answer"
          class="flex items-center gap-2"
        >
          <span class="min-w-0 flex-1 break-words">{{ answer }} → {{ option }}</span>
          <Button
            icon="pi pi-times"
            :aria-label="`Remove option ${answer}`"
            text
            size="small"
            :disabled="disabled"
            @click="removeOption(String(answer))"
          />
        </div>
        <div class="flex flex-wrap gap-2">
          <InputText
            v-model="sourceAnswer"
            aria-label="Saved answer"
            placeholder="Saved answer"
            class="min-w-32 flex-1"
            :disabled="disabled"
          />
          <Select
            v-model="pdfOption"
            aria-label="PDF stored option"
            :options="options"
            placeholder="PDF option"
            class="min-w-32 flex-1"
            :disabled="disabled"
          />
          <Button
            label="Add"
            icon="pi pi-plus"
            size="small"
            :disabled="disabled || !sourceAnswer.trim() || !pdfOption"
            @click="addOption"
          />
        </div>
      </div>
    </div>
  </details>
</template>
