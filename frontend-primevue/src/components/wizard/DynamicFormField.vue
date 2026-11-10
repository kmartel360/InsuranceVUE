<template>
  <div
    class="dynamic-field"
    :class="[
      compact ? ['compact-field', `compact-field--${field.type}`] : undefined,
      ['checkbox', 'checkbox_group'].includes(field.type) && field.checkboxLabelPosition
        ? `checkbox-label--${field.checkboxLabelPosition}`
        : undefined,
    ]"
  >
    <!-- Label: informational text only — flex+items-end aligns it with adjacent inputs -->
    <template v-if="field.type === 'label'">
      <div class="flex flex-col justify-end w-full">
        <p class="text-sm text-surface-500 pb-1.5 m-0" v-html="field.label" />
        <p v-if="hint" class="text-xs text-surface-400 mt-0.5 m-0">{{ hint }}</p>
      </div>
    </template>

    <!-- Heading -->
    <template v-else-if="field.type === 'heading'">
      <h3 class="text-base font-semibold text-surface-800 m-0" v-html="field.label" />
      <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
    </template>

    <!-- Switch (ToggleSwitch) -->
    <template v-else-if="(field as any).type === 'switch'">
      <div class="flex items-center gap-2 mt-1">
        <ToggleSwitch
          :inputId="`field-${fieldKey}`"
          :modelValue="value"
          :disabled="(field as any).readonly"
          @update:modelValue="emit('update:value', $event)"
        />
        <label :for="`field-${fieldKey}`" class="text-sm text-surface-700 cursor-pointer">
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
      </div>
      <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
    </template>

    <!-- Checkbox -->
    <template v-else-if="field.type === 'checkbox'">
      <div class="flex items-center gap-2 mt-1 checkbox-option">
        <Checkbox
          :inputId="`field-${fieldKey}`"
          :modelValue="value"
          binary
          :disabled="(field as any).readonly"
          @update:modelValue="emit('update:value', $event)"
        />
        <label :for="`field-${fieldKey}`" class="text-sm text-surface-700 cursor-pointer">
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
      </div>
      <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
    </template>

    <!-- Checkbox Group -->
    <template v-else-if="field.type === 'checkbox_group'">
      <div class="flex flex-col gap-2">
        <fieldset v-if="field.options?.length" class="border-0 p-0 m-0">
          <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
          </legend>
          <div class="flex flex-wrap gap-3">
            <div
              v-for="opt in options"
              :key="opt.value"
              class="flex items-center gap-2 checkbox-option"
            >
              <Checkbox
                :inputId="`field-${fieldKey}-${opt.value}`"
                :modelValue="(value ?? []).includes(opt.value)"
                binary
                @update:modelValue="toggleOption(opt.value, $event)"
              />
              <label
                :for="`field-${fieldKey}-${opt.value}`"
                class="text-sm text-surface-700 cursor-pointer"
              >
                {{ opt.label }}
              </label>
            </div>
          </div>
        </fieldset>
        <div v-else class="flex items-center gap-2 mt-1 checkbox-option">
          <Checkbox
            :inputId="`field-${fieldKey}`"
            :modelValue="value"
            binary
            @update:modelValue="emit('update:value', $event)"
          />
          <label :for="`field-${fieldKey}`" class="text-sm text-surface-700 cursor-pointer">
            <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
          </label>
        </div>
      </div>
      <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
    </template>

    <!-- Radio -->
    <template v-else-if="field.type === 'radio'">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
        <div class="flex flex-wrap gap-4 mt-1">
          <div v-for="opt in options" :key="opt.value" class="flex items-center gap-2">
            <RadioButton
              :inputId="`field-${fieldKey}-${opt.value}`"
              :modelValue="value"
              :value="opt.value"
              :disabled="(field as any).readonly"
              @update:modelValue="emit('update:value', $event)"
            />
            <label
              :for="`field-${fieldKey}-${opt.value}`"
              class="text-sm text-surface-700 cursor-pointer"
            >
              {{ opt.label }}
            </label>
          </div>
        </div>
      </div>
      <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
    </template>

    <!-- Select / Dropdown -->
    <template v-else-if="field.type === 'select'">
      <div class="flex flex-col gap-1">
        <label
          :for="`field-${fieldKey}`"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
        >
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
        <Select
          :inputId="`field-${fieldKey}`"
          :modelValue="value"
          :options="options"
          optionLabel="label"
          optionValue="value"
          :placeholder="field.placeholder ?? 'Select…'"
          :disabled="(field as any).readonly"
          class="w-full"
          @update:modelValue="emit('update:value', $event)"
        />
        <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
      </div>
    </template>

    <!-- Textarea -->
    <template v-else-if="field.type === 'textarea'">
      <div class="flex flex-col gap-1">
        <label
          :for="`field-${fieldKey}`"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
        >
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
        <Textarea
          :id="`field-${fieldKey}`"
          :modelValue="value"
          :placeholder="field.placeholder ?? ''"
          :disabled="(field as any).readonly"
          rows="4"
          class="w-full"
          @update:modelValue="emit('update:value', $event)"
        />
        <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
      </div>
    </template>

    <!-- Date -->
    <template v-else-if="field.type === 'date'">
      <div class="flex flex-col gap-1">
        <label
          :for="`field-${fieldKey}`"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
        >
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
        <DatePicker
          :inputId="`field-${fieldKey}`"
          :modelValue="value"
          dateFormat="yy-mm-dd"
          :placeholder="field.placeholder ?? 'YYYY-MM-DD'"
          :disabled="(field as any).readonly"
          showIcon
          class="w-full"
          @update:modelValue="emit('update:value', $event)"
        />
        <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
      </div>
    </template>

    <!-- Number / Currency -->
    <template v-else-if="field.type === 'number' || field.type === 'currency'">
      <div class="flex flex-col gap-1">
        <label
          :for="`field-${fieldKey}`"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
        >
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
        <InputNumber
          :inputId="`field-${fieldKey}`"
          :modelValue="value"
          :placeholder="field.placeholder ?? ''"
          :prefix="field.type === 'currency' ? (field.prefix ?? '$') : field.prefix"
          :suffix="field.suffix"
          :useGrouping="field.type === 'currency'"
          :minFractionDigits="field.type === 'currency' ? 2 : 0"
          :maxFractionDigits="field.type === 'currency' ? 2 : 0"
          :disabled="(field as any).readonly"
          class="w-full"
          inputClass="w-full"
          @update:modelValue="emit('update:value', $event)"
        />
        <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
      </div>
    </template>

    <!-- Calculated (read-only formula result) -->
    <template v-else-if="field.type === 'calculated'">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          <span v-html="field.label" />
        </label>
        <div
          class="flex items-center h-9 px-3 bg-surface-100 border border-surface-200 rounded-md text-sm font-semibold text-primary"
        >
          {{ calcDisplay }}
        </div>
        <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
      </div>
    </template>

    <!-- Line break — pushes the next field to a new row with no visible content -->
    <template v-else-if="field.type === 'break'">
      <!-- intentionally empty -->
    </template>

    <!-- Divider — solid horizontal separator -->
    <template v-else-if="field.type === 'divider'">
      <div class="flex items-center gap-3 py-1">
        <hr class="flex-1 m-0" :class="dividerDefaultClass" :style="dividerStyle" />
        <span v-if="field.label" class="text-xs text-surface-400 shrink-0 select-none">{{
          field.label
        }}</span>
        <hr
          v-if="field.label"
          class="flex-1 m-0"
          :class="dividerDefaultClass"
          :style="dividerStyle"
        />
      </div>
    </template>

    <!-- Vertical divider — thin colored rule, stretches to the row's height -->
    <template v-else-if="field.type === 'vdivider'">
      <div class="h-full min-h-8 flex justify-center">
        <div class="h-full" :class="vdividerDefaultClass" :style="vdividerStyle" />
      </div>
    </template>

    <!-- Text / Email / Tel / Password — default catch-all -->
    <template v-else>
      <div class="flex flex-col gap-1">
        <label
          :for="`field-${fieldKey}`"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
        >
          <span v-html="field.label" /><span v-if="required" class="text-red-500 ml-0.5">*</span>
        </label>
        <!-- Masked input (phone / postal) -->
        <template v-if="(field as any).mask === 'phone' || (field as any).mask === 'postal'">
          <div v-if="field.prefix || field.suffix" class="p-inputgroup w-full">
            <span v-if="field.prefix" class="p-inputgroup-addon">{{ field.prefix }}</span>
            <InputMask
              :id="`field-${fieldKey}`"
              :modelValue="value"
              :mask="(field as any).mask === 'phone' ? '(999) 999-9999' : 'a9a 9a9'"
              :placeholder="
                field.placeholder ??
                ((field as any).mask === 'phone' ? '(999) 999-9999' : 'A9A 9A9')
              "
              :disabled="(field as any).readonly"
              class="w-full"
              @update:modelValue="emit('update:value', $event)"
            />
            <span v-if="field.suffix" class="p-inputgroup-addon">{{ field.suffix }}</span>
          </div>
          <InputMask
            v-else
            :id="`field-${fieldKey}`"
            :modelValue="value"
            :mask="(field as any).mask === 'phone' ? '(999) 999-9999' : 'a9a 9a9'"
            :placeholder="
              field.placeholder ?? ((field as any).mask === 'phone' ? '(999) 999-9999' : 'A9A 9A9')
            "
            :disabled="(field as any).readonly"
            class="w-full"
            @update:modelValue="emit('update:value', $event)"
          />
        </template>
        <!-- Standard input -->
        <template v-else>
          <div v-if="field.prefix || field.suffix" class="p-inputgroup w-full">
            <span v-if="field.prefix" class="p-inputgroup-addon">{{ field.prefix }}</span>
            <InputText
              :id="`field-${fieldKey}`"
              :modelValue="value"
              :type="fieldInputType"
              :placeholder="field.placeholder ?? ''"
              :disabled="(field as any).readonly"
              class="w-full"
              @update:modelValue="emit('update:value', $event)"
            />
            <span v-if="field.suffix" class="p-inputgroup-addon">{{ field.suffix }}</span>
          </div>
          <InputText
            v-else
            :id="`field-${fieldKey}`"
            :modelValue="value"
            :type="fieldInputType"
            :placeholder="field.placeholder ?? ''"
            :disabled="(field as any).readonly"
            class="w-full"
            @update:modelValue="emit('update:value', $event)"
          />
        </template>
        <p v-if="hint" class="text-xs text-surface-500 mt-0.5 m-0">{{ hint }}</p>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import DatePicker from "primevue/datepicker";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import InputMask from "primevue/inputmask";
import ToggleSwitch from "primevue/toggleswitch";
import type { FormField } from "@/services/commercialWizardApi";

// Renders exactly one field. All cross-field logic (visibility, dependent
// options, required-if, formula evaluation) stays in the parent DynamicForm —
// this component only presents already-resolved values.

const props = defineProps<{
  field: FormField;
  value: any;
  options: Array<{ label: string; value: string }>;
  required: boolean;
  hint?: string | undefined;
  calcDisplay?: string | undefined;
  compact?: boolean;
}>();

const emit = defineEmits<{
  "update:value": [value: any];
}>();

const fieldKey = computed(() => props.field.key || (props.field as any).name || "");

const fieldInputType = computed(() => {
  if (props.field.type === "email") return "email";
  if (props.field.type === "tel") return "tel";
  if (props.field.type === "password") return "password";
  return "text";
});

function toggleOption(optValue: string, checked: boolean): void {
  const current: string[] = Array.isArray(props.value) ? [...props.value] : [];
  if (checked) {
    if (!current.includes(optValue)) current.push(optValue);
  } else {
    const idx = current.indexOf(optValue);
    if (idx !== -1) current.splice(idx, 1);
  }
  emit("update:value", current);
}

// ─── Divider / vertical divider styling ─────────────────────────────────────
// No color/thickness/lineStyle set -> keep the original plain surface-200 look
// via Tailwind classes (regression-safe default); any override switches to inline styles.

const dividerDefaultClass = computed(() => {
  const f = props.field as any;
  return f.color || f.thickness || f.lineStyle ? "" : "border-t border-surface-200";
});

const dividerStyle = computed(() => {
  const f = props.field as any;
  if (!f.color && !f.thickness && !f.lineStyle) return {};
  return {
    borderTopWidth: `${f.thickness || 1}px`,
    borderTopStyle: f.lineStyle || "solid",
    borderTopColor: f.color || undefined,
  };
});

const vdividerDefaultClass = computed(() => {
  const f = props.field as any;
  return f.color || f.thickness || f.lineStyle ? "" : "border-l border-surface-200";
});

const vdividerStyle = computed(() => {
  const f = props.field as any;
  if (!f.color && !f.thickness && !f.lineStyle) return {};
  return {
    borderLeftWidth: `${f.thickness || 1}px`,
    borderLeftStyle: f.lineStyle || "solid",
    borderLeftColor: f.color || undefined,
  };
});
</script>

<style scoped>
.dynamic-field {
  display: contents;
}
.checkbox-label--left .checkbox-option > label {
  order: -1;
}
.compact-field {
  display: block;
  min-width: 0;
  color: var(--compact-field-color, var(--p-text-color));
}
.compact-field:not(
    .compact-field--label,
    .compact-field--heading,
    .compact-field--divider,
    .compact-field--vdivider,
    .compact-field--checkbox_group
  )
  > div {
  display: grid;
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
  align-items: center;
  gap: 0.3rem 0.75rem;
  margin: 0;
  min-height: 25px;
}
.compact-field > div > label,
.compact-field legend {
  margin: 0;
  font-size: 0.8rem;
  font-weight: 400;
  text-transform: none;
  letter-spacing: normal;
  color: var(--compact-field-color, var(--p-text-color));
  overflow-wrap: anywhere;
}
.compact-field > div > :not(label) {
  min-width: 0;
}
.compact-field > div > p {
  grid-column: 2;
}
.compact-field--checkbox > div > label,
.compact-field--switch > div > label {
  grid-column: 1;
  grid-row: 1;
}
.compact-field--checkbox > div > :first-child,
.compact-field--switch > div > :first-child {
  grid-column: 2;
  grid-row: 1;
  justify-self: start;
}
.compact-field--checkbox > p,
.compact-field--switch > p,
.compact-field--radio > p {
  margin-left: calc(42% + 0.4rem);
}
.compact-field--checkbox.checkbox-label--right > div {
  grid-template-columns: auto minmax(0, 1fr);
}
.compact-field--checkbox.checkbox-label--right > div > :first-child {
  grid-column: 1;
}
.compact-field--checkbox.checkbox-label--right > div > label {
  grid-column: 2;
}
.compact-field--checkbox.checkbox-label--right > p {
  margin-left: 0;
}
.compact-field :deep(.p-inputtext),
.compact-field :deep(.p-select-label),
.compact-field :deep(.p-textarea) {
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
  min-width: 0;
}
.compact-field :deep(.p-select-dropdown) {
  width: 1.8rem;
}
.compact-field :deep(.p-inputgroup) {
  display: flex;
}
.compact-field :deep(.p-inputgroup-addon) {
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
}
.compact-field--checkbox_group label,
.compact-field--radio label {
  font-size: 0.8rem;
}
.compact-field p,
.compact-field label,
.compact-field legend,
.compact-field--heading h3,
.compact-field--calculated > div > div {
  color: var(--compact-field-color, var(--p-text-color));
}
</style>
