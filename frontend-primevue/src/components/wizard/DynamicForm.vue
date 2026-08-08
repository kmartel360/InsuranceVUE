<template>
  <div class="grid grid-cols-12 gap-4">
    <template v-for="(field, idx) in visibleFields" :key="fieldKey(field) || `${field.type}-${idx}`">
      <div :class="[fieldColClass(field), field.type === 'label' ? 'flex items-end' : '']">
        <!-- Label: informational text only — flex+items-end aligns it with adjacent inputs -->
        <template v-if="field.type === 'label'">
          <p class="text-sm text-surface-500 pb-1.5 m-0" v-html="field.label" />
        </template>

        <!-- Switch (ToggleSwitch) -->
        <template v-else-if="(field as any).type === 'switch'">
          <div class="flex items-center gap-2 mt-1">
            <ToggleSwitch
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-sm text-surface-700 cursor-pointer"
            >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
          </div>
          <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
            {{ fieldHint(field) }}
          </p>
        </template>

        <!-- Checkbox -->
        <template v-else-if="field.type === 'checkbox'">
          <div class="flex items-center gap-2 mt-1">
            <Checkbox
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              binary
              @update:modelValue="setFieldValue(field, $event)"
            />
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-sm text-surface-700 cursor-pointer"
            >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
          </div>
          <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
            {{ fieldHint(field) }}
          </p>
        </template>

        <!-- Checkbox Group -->
        <template v-else-if="field.type === 'checkbox_group'">
          <div class="flex flex-col gap-2">
            <fieldset v-if="field.options?.length" class="border-0 p-0 m-0">
              <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
              </legend>
              <div class="flex flex-wrap gap-3">
                <div
                  v-for="opt in normalizeOptions(field.options ?? [])"
                  :key="opt.value"
                  class="flex items-center gap-2"
                >
                  <Checkbox
                    :inputId="`field-${fieldKey(field)}-${opt.value}`"
                    :modelValue="(getFieldValue(field) ?? []).includes(opt.value)"
                    binary
                    @update:modelValue="toggleCheckboxOption(fieldKey(field), opt.value, $event)"
                  />
                  <label
                    :for="`field-${fieldKey(field)}-${opt.value}`"
                    class="text-sm text-surface-700 cursor-pointer"
                  >
                    {{ opt.label }}
                  </label>
                </div>
              </div>
            </fieldset>
            <div v-else class="flex items-center gap-2 mt-1">
              <Checkbox
                :inputId="`field-${fieldKey(field)}`"
                :modelValue="getFieldValue(field)"
                binary
                @update:modelValue="setFieldValue(field, $event)"
              />
              <label
                :for="`field-${fieldKey(field)}`"
                class="text-sm text-surface-700 cursor-pointer"
              >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
              </label>
            </div>
          </div>
          <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
            {{ fieldHint(field) }}
          </p>
        </template>

        <!-- Radio -->
        <template v-else-if="field.type === 'radio'">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <div class="flex flex-wrap gap-4 mt-1">
              <div
                v-for="opt in normalizeOptions(field.options ?? [])"
                :key="opt.value"
                class="flex items-center gap-2"
              >
                <RadioButton
                  :inputId="`field-${fieldKey(field)}-${opt.value}`"
                  :modelValue="getFieldValue(field)"
                  :value="opt.value"
                  @update:modelValue="setFieldValue(field, $event)"
                />
                <label
                  :for="`field-${fieldKey(field)}-${opt.value}`"
                  class="text-sm text-surface-700 cursor-pointer"
                >
                  {{ opt.label }}
                </label>
              </div>
            </div>
          </div>
          <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
            {{ fieldHint(field) }}
          </p>
        </template>

        <!-- Select / Dropdown -->
        <template v-else-if="field.type === 'select'">
          <div class="flex flex-col gap-1">
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <Select
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              :options="normalizeOptions(field.options ?? [])"
              optionLabel="label"
              optionValue="value"
              :placeholder="field.placeholder ?? 'Select…'"
              class="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
              {{ fieldHint(field) }}
            </p>
          </div>
        </template>

        <!-- Textarea -->
        <template v-else-if="field.type === 'textarea'">
          <div class="flex flex-col gap-1">
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <Textarea
              :id="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              :placeholder="field.placeholder ?? ''"
              rows="4"
              class="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
              {{ fieldHint(field) }}
            </p>
          </div>
        </template>

        <!-- Date -->
        <template v-else-if="field.type === 'date'">
          <div class="flex flex-col gap-1">
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <DatePicker
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              dateFormat="yy-mm-dd"
              :placeholder="field.placeholder ?? 'YYYY-MM-DD'"
              showIcon
              class="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
              {{ fieldHint(field) }}
            </p>
          </div>
        </template>

        <!-- Number / Currency -->
        <template v-else-if="field.type === 'number' || field.type === 'currency'">
          <div class="flex flex-col gap-1">
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <InputNumber
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              :placeholder="field.placeholder ?? ''"
              :prefix="field.type === 'currency' ? (field.prefix ?? '$') : field.prefix"
              :suffix="field.suffix"
              :useGrouping="field.type === 'currency'"
              :minFractionDigits="field.type === 'currency' ? 2 : 0"
              :maxFractionDigits="field.type === 'currency' ? 2 : 0"
              class="w-full"
              inputClass="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
              {{ fieldHint(field) }}
            </p>
          </div>
        </template>

        <!-- Line break — pushes the next field to a new row with no visible content -->
        <template v-else-if="field.type === 'break'">
          <!-- intentionally empty -->
        </template>

        <!-- Divider — solid horizontal separator -->
        <template v-else-if="field.type === 'divider'">
          <div class="flex items-center gap-3 py-1">
            <hr class="flex-1 border-t border-surface-200" />
            <span v-if="field.label" class="text-xs text-surface-400 shrink-0 select-none">{{
              field.label
            }}</span>
            <hr v-if="field.label" class="flex-1 border-t border-surface-200" />
          </div>
        </template>

        <!-- Text / Email / Tel / Password — default catch-all -->
        <template v-else>
          <div class="flex flex-col gap-1">
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >
              <span v-html="field.label" /><span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <div v-if="field.prefix || field.suffix" class="p-inputgroup w-full">
              <span v-if="field.prefix" class="p-inputgroup-addon">{{ field.prefix }}</span>
              <InputText
                :id="`field-${fieldKey(field)}`"
                :modelValue="getFieldValue(field)"
                :type="fieldInputType(field)"
                :placeholder="field.placeholder ?? ''"
                class="w-full"
                @update:modelValue="setFieldValue(field, $event)"
              />
              <span v-if="field.suffix" class="p-inputgroup-addon">{{ field.suffix }}</span>
            </div>
            <InputText
              v-else
              :id="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              :type="fieldInputType(field)"
              :placeholder="field.placeholder ?? ''"
              class="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">
              {{ fieldHint(field) }}
            </p>
          </div>
        </template>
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
import ToggleSwitch from "primevue/toggleswitch";
import type { FormField, FormComponent } from "@/services/commercialWizardApi";

// ─── Props / emits ──────────────────────────────────────────────────────────

const props = defineProps<{
  schema: FormComponent["field_schema"];
  modelValue: Record<string, any>;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>];
}>();

// ─── Field key — DB stores 'name', TypeScript type has 'key' ────────────────

function fieldKey(field: FormField): string {
  return field.key ?? (field as any).name ?? "";
}

// ─── Options normalization — DB may store plain strings e.g. ["AB","BC"] ────

function normalizeOptions(opts: any[]): { label: string; value: string }[] {
  return opts.map((opt) => {
    if (typeof opt === "string") return { label: opt, value: opt };
    if (opt.label !== undefined) return opt;
    if (opt.title !== undefined) return { label: opt.title, value: opt.value ?? opt.title };
    return { label: String(opt), value: String(opt) };
  });
}

// ─── Hint / helper text ───────────────────────────────────────────────────────

function fieldHint(field: FormField): string | undefined {
  return (field as any).hint ?? (field as any).helper;
}

// ─── Grid column classes  ────────────────────────────────────────────────────
// Static map — Tailwind v4 can't detect dynamically interpolated class names.

const SPAN_CLASS: Record<number, string> = {
  1: "col-span-12 sm:col-span-1",
  2: "col-span-12 sm:col-span-2",
  3: "col-span-12 sm:col-span-3",
  4: "col-span-12 sm:col-span-4",
  5: "col-span-12 sm:col-span-5",
  6: "col-span-12 sm:col-span-6",
  7: "col-span-12 sm:col-span-7",
  8: "col-span-12 sm:col-span-8",
  9: "col-span-12 sm:col-span-9",
  10: "col-span-12 sm:col-span-10",
  11: "col-span-12 sm:col-span-11",
  12: "col-span-12",
};

function fieldColClass(field: FormField): string {
  if (field.type === "break" || field.type === "divider") return "col-span-12";
  // DB uses 'cols' on some records, 'md' on others; 'width' is a further alias
  const span = field.md ?? field.width ?? (field as any).cols ?? 12;
  return SPAN_CLASS[span] ?? "col-span-12";
}

// ─── Field visibility ────────────────────────────────────────────────────────

function isFieldVisible(field: FormField): boolean {
  const cond =
    field.conditional ??
    (field.visible_if
      ? { field: field.visible_if.field, value: String(field.visible_if.value), operator: "equals" }
      : undefined);
  if (!cond) return true;
  const controlValue = getValue(cond.field);
  const op = cond.operator ?? "equals";
  if (op === "equals") return String(controlValue) === String(cond.value);
  if (op === "not_equals") return String(controlValue) !== String(cond.value);
  if (op === "truthy") return !!controlValue && controlValue !== "No" && controlValue !== "no";
  if (op === "falsy") return !controlValue || controlValue === "No" || controlValue === "no";
  return true;
}

const visibleFields = computed(() => (props.schema.fields ?? []).filter(isFieldVisible));

// ─── Value I/O ───────────────────────────────────────────────────────────────

function getValue(path: string): any {
  if (!path) return undefined;
  const parts = path.split(".");
  let val: any = props.modelValue;
  for (const part of parts) {
    if (val == null) return undefined;
    val = val[part];
  }
  return val;
}

/**
 * Get a field's current value, falling back to field.default when unset.
 * Auto-persists defaults into the model so they appear in form submissions.
 */
function getFieldValue(field: FormField): any {
  const val = getValue(fieldKey(field));
  if (val !== undefined) return val;
  const def = (field as any).default;
  if (def === undefined) return undefined;
  let resolved = def;
  if (field.type === "date" && def === "{{current_date}}") {
    resolved = new Date().toISOString().split("T")[0];
  }
  setValue(fieldKey(field), resolved);
  return resolved;
}

function setValue(path: string, value: any): void {
  if (!path) return;
  const parts = path.split(".");
  const updated = { ...props.modelValue };
  let cursor: any = updated;
  for (let i = 0; i < parts.length - 1; i++) {
    if (cursor[parts[i]] == null || typeof cursor[parts[i]] !== "object") {
      cursor[parts[i]] = {};
    } else {
      cursor[parts[i]] = { ...cursor[parts[i]] };
    }
    cursor = cursor[parts[i]];
  }
  cursor[parts[parts.length - 1]] = value;
  emit("update:modelValue", updated);
}

function setFieldValue(field: FormField, value: any): void {
  setValue(fieldKey(field), value);
}

function toggleCheckboxOption(path: string, optValue: string, checked: boolean): void {
  const current: string[] = Array.isArray(getValue(path)) ? [...getValue(path)] : [];
  if (checked) {
    if (!current.includes(optValue)) current.push(optValue);
  } else {
    const idx = current.indexOf(optValue);
    if (idx !== -1) current.splice(idx, 1);
  }
  setValue(path, current);
}

function fieldInputType(field: FormField): string {
  if (field.type === "email") return "email";
  if (field.type === "tel") return "tel";
  if (field.type === "password") return "password";
  return "text";
}
</script>
