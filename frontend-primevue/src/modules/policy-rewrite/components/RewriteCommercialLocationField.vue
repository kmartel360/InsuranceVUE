<script lang="ts">
export type CommercialLocationFieldKind =
  | "text"
  | "textarea"
  | "date"
  | "select"
  | "multi-select-text"
  | "checkbox"
  | "yes-no"
  | "areas"
  | "performer"
  | "label"
  | "spacer";
</script>

<script setup lang="ts">
import { computed, ref, useId, watch } from "vue";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import MultiSelect from "primevue/multiselect";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Button from "primevue/button";
import type { RewriteCommercialLocationInformation } from "@/services/policyRewriteApi";
import RewriteCommercialYesNo from "./RewriteCommercialYesNo.vue";

type Value = RewriteCommercialLocationInformation[keyof RewriteCommercialLocationInformation];
const props = withDefaults(
  defineProps<{
    label: string;
    inputLabel?: string;
    kind?: CommercialLocationFieldKind;
    modelValue: Value;
    options?: ReadonlyArray<{ label: string; value: string }>;
    readonly?: boolean;
  }>(),
  { kind: "text" },
);
const emit = defineEmits<{ "update:modelValue": [value: Value] }>();
const id = useId();
const text = computed(() => (typeof props.modelValue === "string" ? props.modelValue : null));
const checked = computed(() => props.modelValue === true);
const areas = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const areaChoices = [
  { label: "Inside", value: "inside" },
  { label: "Outside", value: "outside" },
] as const;
const performers = [
  { label: "Insured", value: "insured" },
  { label: "Contractor", value: "contractor" },
];
const choices = computed(() => {
  const configured = [...(props.options ?? [])];
  if (text.value && !configured.some((option) => option.value === text.value))
    configured.push({ label: text.value, value: text.value });
  return configured;
});
const multiOptionSet = computed(() => new Set((props.options ?? []).map((option) => option.value)));
const parsedMultiText = computed(() => {
  const raw = text.value?.trim() ?? "";
  if (!raw) return { selected: [] as string[], custom: "" };
  const parts = raw
    .split(/\s*(?:;|\r?\n)\s*/)
    .map((part) => part.trim())
    .filter(Boolean);
  const selected: string[] = [];
  const customParts: string[] = [];
  for (const part of parts) {
    if (multiOptionSet.value.has(part)) {
      if (!selected.includes(part)) selected.push(part);
    } else {
      customParts.push(part);
    }
  }
  return { selected, custom: customParts.join("; ") };
});

const localCustomText = ref(parsedMultiText.value.custom);
watch(
  () => parsedMultiText.value.custom,
  (next) => {
    if (next !== localCustomText.value.trim()) {
      localCustomText.value = next;
    }
  },
);

function update(value: Value) {
  if (props.readonly || (props.kind === "select" && !props.options?.length)) return;
  emit("update:modelValue", value);
}
function updateArea(area: "inside" | "outside", isChecked: boolean) {
  const selected = areas.value.filter((value) => value !== area);
  update(isChecked ? [...selected, area] : selected);
}
function updateMultiText(selected: string[], custom: string, preserveCustom = false) {
  if (!preserveCustom) localCustomText.value = custom;
  const tokens = [...selected];
  const extra = custom.trim();
  if (extra) tokens.push(extra);
  update(tokens.length ? tokens.join("; ") : null);
}
</script>

<template>
  <div v-if="kind === 'spacer'" class="location-field field-spacer" aria-hidden="true"></div>
  <div
    v-else-if="kind === 'label'"
    class="location-field field-label text-sm font-semibold text-surface-700"
  >
    {{ label }}
  </div>
  <div v-else class="location-field">
    <label
      v-if="!['yes-no', 'areas', 'performer', 'checkbox'].includes(kind)"
      :for="id"
      class="text-sm text-surface-700"
      >{{ label }}</label
    >
    <span v-else :id="`${id}-label`" class="text-sm text-surface-700">{{ label }}</span>
    <div v-if="kind === 'checkbox'" class="flex items-center gap-2">
      <Checkbox
        :input-id="id"
        :aria-labelledby="`${id}-label`"
        :model-value="checked"
        binary
        :disabled="readonly"
        @update:model-value="update(Boolean($event))"
      />
    </div>
    <RewriteCommercialYesNo
      v-else-if="kind === 'yes-no'"
      :model-value="typeof modelValue === 'boolean' ? modelValue : null"
      :label="label"
      :readonly="readonly"
      @update:model-value="update"
    />
    <div
      v-else-if="kind === 'areas'"
      role="group"
      :aria-labelledby="`${id}-label`"
      class="flex flex-wrap gap-3"
    >
      <label
        v-for="area in areaChoices"
        :key="area.value"
        class="flex items-center gap-2 text-sm text-surface-700"
      >
        <Checkbox
          :model-value="areas.includes(area.value)"
          binary
          :disabled="readonly"
          @update:model-value="updateArea(area.value, $event)"
        />
        {{ area.label }}
      </label>
    </div>
    <div
      v-else-if="kind === 'performer'"
      role="radiogroup"
      :aria-labelledby="`${id}-label`"
      class="flex flex-wrap items-center gap-3"
    >
      <label
        v-for="option in performers"
        :key="option.value"
        class="flex items-center gap-2 text-sm text-surface-700"
      >
        <RadioButton
          :model-value="text"
          :value="option.value"
          :name="id"
          :disabled="readonly"
          @update:model-value="update($event)"
        />
        {{ option.label }}
      </label>
      <Button
        v-if="text && !readonly"
        label="Clear"
        :aria-label="`Clear ${label}`"
        text
        size="small"
        severity="secondary"
        @click="update(null)"
      />
    </div>
    <Select
      v-else-if="kind === 'select'"
      :input-id="id"
      :aria-label="label"
      :model-value="text"
      :options="choices"
      option-label="label"
      option-value="value"
      :filter="choices.length > 8"
      filter-placeholder="Filter options..."
      :disabled="readonly || !options?.length"
      :placeholder="!options?.length ? 'Options to be configured' : 'Not specified'"
      show-clear
      size="small"
      class="w-full"
      @update:model-value="update($event)"
    />
    <div v-else-if="kind === 'multi-select-text'" class="space-y-2">
      <MultiSelect
        :input-id="id"
        :aria-label="label"
        :model-value="parsedMultiText.selected"
        :options="[...(options ?? [])]"
        option-label="label"
        option-value="value"
        display="chip"
        filter
        filter-placeholder="Search protection types..."
        placeholder="Select all that apply"
        :disabled="readonly"
        size="small"
        class="w-full"
        @update:model-value="updateMultiText($event ?? [], parsedMultiText.custom)"
      />
      <InputText
        :aria-label="`${label} additional notes`"
        :model-value="localCustomText"
        :readonly="readonly"
        placeholder="Other protection notes (optional)"
        size="small"
        class="w-full"
        @update:model-value="
          localCustomText = $event ?? '';
          updateMultiText(parsedMultiText.selected, localCustomText, true);
        "
        @blur="localCustomText = localCustomText.trim()"
      />
    </div>
    <Textarea
      v-else-if="kind === 'textarea'"
      :id="id"
      :aria-label="inputLabel"
      :model-value="text"
      :readonly="readonly"
      rows="3"
      size="small"
      class="w-full"
      @update:model-value="update($event || null)"
    />
    <InputText
      v-else
      :id="id"
      :aria-label="inputLabel"
      :model-value="text"
      :readonly="readonly"
      :type="kind === 'date' ? 'date' : 'text'"
      size="small"
      class="w-full"
      @update:model-value="update($event || null)"
    />
  </div>
</template>

<style scoped>
.location-field {
  display: grid;
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
  align-items: center;
  gap: 0.5rem;
  padding: var(--row-pad-y) var(--row-pad-x);
  min-height: calc(var(--control-height) + 2 * var(--row-pad-y));
}
.location-field > * {
  min-width: 0;
}
.field-spacer,
.field-label {
  display: flex;
}
.field-label {
  line-height: 1.25rem;
}
@media (max-width: 480px) {
  .location-field:not(.field-label):not(.field-spacer) {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
