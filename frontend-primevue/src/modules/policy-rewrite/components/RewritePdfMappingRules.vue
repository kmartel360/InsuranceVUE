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
  inline?: boolean;
  hideBlankIfMissing?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: Rules] }>();
const rules = computed(() => props.modelValue ?? {});

const ALL_FORMATS = [
  { value: "raw", label: "Automatic (as saved)" },
  { value: "yes_no", label: "Yes / No text" },
  { value: "date", label: "Date: YYYY-MM-DD" },
  { value: "day", label: "Date part: Day (DD)" },
  { value: "month", label: "Date part: Month (MM)" },
  { value: "year", label: "Date part: Year (YYYY)" },
  { value: "currency", label: "Currency (1,234.50)" },
  { value: "number", label: "Number with separators" },
  { value: "join", label: "Join list with commas" },
] as const;

const formats = computed(() => {
  const current = rules.value.format;
  const isChoicePdf = props.pdfField?.type === "Button" || props.pdfField?.type === "Choice";
  return ALL_FORMATS.filter((option) => {
    if (option.value === "raw" || option.value === current) return true;
    if (props.sourceType === "array") return option.value === "join";
    if (isChoicePdf) return option.value === "yes_no";
    if (props.sourceType === "date") {
      return ["date", "day", "month", "year"].includes(option.value);
    }
    if (props.sourceType === "boolean") return option.value === "yes_no";
    if (props.sourceType === "currency" || props.sourceType === "number") {
      return ["currency", "number"].includes(option.value);
    }
    return option.value !== "join";
  });
});

const conditions = computed(() =>
  props.catalogue.filter((field) => field.type !== "array" && !field.path.includes("[]")),
);
const options = computed(() =>
  (props.pdfField?.options ?? []).filter((option) => option !== "Off"),
);
const hasYesNoOptions = computed(() => {
  const lowered = new Map(options.value.map((opt) => [opt.toLowerCase(), opt]));
  return lowered.has("yes") && lowered.has("no");
});
const sourceAnswer = ref("");
const pdfOption = ref<string | null>(null);
const expanded = ref(false);

const activeRuleCount = computed(() => {
  let count = 0;
  if (rules.value.format && rules.value.format !== "raw") count += 1;
  if (rules.value.contains) count += 1;
  if (rules.value.blank_if_missing && !props.hideBlankIfMissing) count += 1;
  if (rules.value.when) count += 1;
  if (rules.value.option_map && Object.keys(rules.value.option_map).length > 0) count += 1;
  return count;
});

function toggle(event: Event) {
  expanded.value = event.target instanceof HTMLDetailsElement && event.target.open;
}
function update(value: Partial<Rules>) {
  if (props.disabled) return;
  const next = { ...rules.value, ...value };
  if (next.format === "raw") delete next.format;
  if (next.blank_if_missing === false) delete next.blank_if_missing;
  emit("update:modelValue", next);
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
function applyYesNoPreset() {
  if (props.disabled) return;
  const lowered = new Map(options.value.map((opt) => [opt.toLowerCase(), opt]));
  const yes = lowered.get("yes");
  const no = lowered.get("no");
  if (!yes || !no) return;
  update({
    option_map: { ...rules.value.option_map, true: yes, false: no },
  });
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
  <div v-if="inline" class="space-y-3 rounded-[2px] border border-surface-200 bg-surface-50 p-3 text-xs text-surface-700">
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="block space-y-1">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Output format
        </span>
        <Select
          :model-value="rules.format ?? 'raw'"
          :options="formats"
          option-label="label"
          option-value="value"
          size="small"
          class="w-full"
          :disabled="disabled"
          @update:model-value="update({ format: $event })"
        />
      </label>

      <label v-if="sourceType === 'array'" class="block space-y-1">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Check box when list contains
        </span>
        <InputText
          :model-value="rules.contains ?? ''"
          placeholder="e.g. occurrence"
          size="small"
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('contains', $event)"
        />
      </label>

      <label class="block space-y-1" :class="sourceType === 'array' ? 'sm:col-span-2' : ''">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Only print when field matches
        </span>
        <Select
          :model-value="rules.when ?? null"
          :options="conditions"
          option-label="label"
          option-value="path"
          placeholder="Always print"
          size="small"
          filter
          show-clear
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('when', $event)"
        />
      </label>

      <label v-if="rules.when" class="block space-y-1 sm:col-span-2">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Required value (leave empty for a checked Yes/True box)
        </span>
        <InputText
          :model-value="rules.when_value ?? ''"
          placeholder="e.g. actual_loss_sustained"
          size="small"
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('when_value', $event)"
        />
      </label>
    </div>

    <label v-if="repeated && !hideBlankIfMissing" class="flex items-center gap-2 text-xs text-surface-700">
      <Checkbox
        :model-value="rules.blank_if_missing ?? false"
        binary
        :disabled="disabled"
        @update:model-value="update({ blank_if_missing: $event })"
      />
      Leave blank when this optional row does not exist
    </label>

    <div v-if="options.length" class="space-y-2 border-t border-surface-200 pt-2.5">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Map saved answers to PDF options
        </span>
        <Button
          v-if="hasYesNoOptions && (!rules.option_map || !rules.option_map.true)"
          label="Quick-fill Yes / No"
          icon="pi pi-bolt"
          size="small"
          text
          :disabled="disabled"
          @click="applyYesNoPreset"
        />
      </div>
      <p class="m-0 text-xs text-surface-500">
        Match saved values (use <strong>true</strong> / <strong>false</strong> for checkboxes) to
        this PDF field's stored choices: {{ options.join(", ") }}.
      </p>
      <div v-if="rules.option_map && Object.keys(rules.option_map).length" class="space-y-1">
        <div
          v-for="(option, answer) in rules.option_map"
          :key="answer"
          class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-0 px-2.5 py-1"
        >
          <span class="min-w-0 flex-1 break-words text-xs text-surface-900">
            <strong>{{ answer }}</strong> → {{ option }}
          </span>
          <Button
            icon="pi pi-times"
            :aria-label="`Remove option ${answer}`"
            text
            size="small"
            severity="secondary"
            :disabled="disabled"
            @click="removeOption(String(answer))"
          />
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <InputText
          v-model="sourceAnswer"
          aria-label="Saved answer"
          placeholder="Saved answer (e.g. true)"
          size="small"
          class="min-w-32 flex-1"
          :disabled="disabled"
        />
        <Select
          v-model="pdfOption"
          aria-label="PDF stored option"
          :options="options"
          placeholder="Select PDF option"
          size="small"
          class="min-w-32 flex-1"
          :disabled="disabled"
        />
        <Button
          label="Add"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          :disabled="disabled || !sourceAnswer.trim() || !pdfOption"
          @click="addOption"
        />
      </div>
    </div>
  </div>

  <details
    v-else
    class="rounded-[2px] border border-surface-200 bg-surface-50 p-2 text-sm text-surface-700"
    @toggle="toggle"
  >
    <summary class="cursor-pointer text-xs font-medium text-surface-700">
      Output rules<span v-if="activeRuleCount > 0"> ({{ activeRuleCount }} configured)</span>
    </summary>
    <div v-if="expanded" class="mt-3 space-y-3">
      <label class="block space-y-1">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Output format
        </span>
        <Select
          :model-value="rules.format ?? 'raw'"
          :options="formats"
          option-label="label"
          option-value="value"
          size="small"
          class="w-full"
          :disabled="disabled"
          @update:model-value="update({ format: $event })"
        />
      </label>
      <label v-if="sourceType === 'array'" class="block space-y-1">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Check this PDF box when the saved list contains
        </span>
        <InputText
          :model-value="rules.contains ?? ''"
          placeholder="e.g. occurrence"
          size="small"
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('contains', $event)"
        />
      </label>
      <label v-if="repeated && !hideBlankIfMissing" class="flex items-center gap-2 text-xs">
        <Checkbox
          :model-value="rules.blank_if_missing ?? false"
          binary
          :disabled="disabled"
          @update:model-value="update({ blank_if_missing: $event })"
        />
        Leave blank when this optional row does not exist
      </label>
      <label class="block space-y-1">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Print only when this saved field matches
        </span>
        <Select
          :model-value="rules.when ?? null"
          :options="conditions"
          option-label="label"
          option-value="path"
          size="small"
          filter
          show-clear
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('when', $event)"
        />
      </label>
      <label v-if="rules.when" class="block space-y-1">
        <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Required saved value (leave empty for a checked checkbox)
        </span>
        <InputText
          :model-value="rules.when_value ?? ''"
          placeholder="e.g. actual_loss_sustained"
          size="small"
          class="w-full"
          :disabled="disabled"
          @update:model-value="setOptional('when_value', $event)"
        />
      </label>
      <div v-if="options.length" class="space-y-2">
        <p class="m-0 text-xs text-surface-500">
          Translate saved answers to exact PDF options. Use <strong>true</strong> /
          <strong>false</strong> for booleans. Unconfigured answers are rejected, not guessed.
        </p>
        <div
          v-for="(option, answer) in rules.option_map"
          :key="answer"
          class="flex items-center gap-2"
        >
          <span class="min-w-0 flex-1 break-words text-xs">{{ answer }} → {{ option }}</span>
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
            size="small"
            class="min-w-32 flex-1"
            :disabled="disabled"
          />
          <Select
            v-model="pdfOption"
            aria-label="PDF stored option"
            :options="options"
            placeholder="PDF option"
            size="small"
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
