<template>
  <div class="grid grid-cols-12 gap-4">
    <template v-for="(field, idx) in visibleFields" :key="fieldKey(field) || `${field.type}-${idx}`">
      <div :class="[fieldColClass(field), field.type === 'label' ? 'flex items-end' : '']">
        <!-- Label: informational text only — flex+items-end aligns it with adjacent inputs -->
        <template v-if="field.type === 'label'">
          <div class="flex flex-col justify-end w-full">
            <p class="text-sm text-surface-500 pb-1.5 m-0" v-html="field.label" />
            <p v-if="fieldHint(field)" class="text-xs text-surface-400 mt-0.5 m-0">{{ fieldHint(field) }}</p>
          </div>
        </template>

        <!-- Heading -->
        <template v-else-if="field.type === 'heading'">
          <h3 class="text-base font-semibold text-surface-800 m-0" v-html="field.label" />
          <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">{{ fieldHint(field) }}</p>
        </template>

        <!-- Switch (ToggleSwitch) -->
        <template v-else-if="(field as any).type === 'switch'">
          <div class="flex items-center gap-2 mt-1">
            <ToggleSwitch
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              :disabled="(field as any).readonly"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-sm text-surface-700 cursor-pointer"
            >
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
            </label>
          </div>
          <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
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
              :disabled="(field as any).readonly"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <label
              :for="`field-${fieldKey(field)}`"
              class="text-sm text-surface-700 cursor-pointer"
            >
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
            </label>
          </div>
          <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
            {{ fieldHint(field) }}
          </p>
        </template>

        <!-- Checkbox Group -->
        <template v-else-if="field.type === 'checkbox_group'">
          <div class="flex flex-col gap-2">
            <fieldset v-if="field.options?.length" class="border-0 p-0 m-0">
              <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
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
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
              </label>
            </div>
          </div>
          <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
            {{ fieldHint(field) }}
          </p>
        </template>

        <!-- Radio -->
        <template v-else-if="field.type === 'radio'">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
            </label>
            <div class="flex flex-wrap gap-4 mt-1">
              <div
                v-for="opt in getFieldOptions(field)"
                :key="opt.value"
                class="flex items-center gap-2"
              >
                <RadioButton
                  :inputId="`field-${fieldKey(field)}-${opt.value}`"
                  :modelValue="getFieldValue(field)"
                  :value="opt.value"
                  :disabled="(field as any).readonly"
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
          <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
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
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
            </label>
            <Select
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              :options="getFieldOptions(field)"
              optionLabel="label"
              optionValue="value"
              :placeholder="field.placeholder ?? 'Select…'"
              :disabled="(field as any).readonly"
              class="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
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
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
            </label>
            <Textarea
              :id="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              :placeholder="field.placeholder ?? ''"
              :disabled="(field as any).readonly"
              rows="4"
              class="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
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
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
            </label>
            <DatePicker
              :inputId="`field-${fieldKey(field)}`"
              :modelValue="getFieldValue(field)"
              dateFormat="yy-mm-dd"
              :placeholder="field.placeholder ?? 'YYYY-MM-DD'"
              :disabled="(field as any).readonly"
              showIcon
              class="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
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
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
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
              :disabled="(field as any).readonly"
              class="w-full"
              inputClass="w-full"
              @update:modelValue="setFieldValue(field, $event)"
            />
            <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
              {{ fieldHint(field) }}
            </p>
          </div>
        </template>

        <!-- Calculated (read-only formula result) -->
        <template v-else-if="field.type === 'calculated'">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              <span v-html="field.label" />
            </label>
            <div class="flex items-center h-9 px-3 bg-surface-100 border border-surface-200 rounded-md text-sm font-semibold text-primary">
              {{ formatCalc(field) }}
            </div>
            <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">{{ fieldHint(field) }}</p>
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
              <span v-html="field.label" /><span v-if="isFieldRequired(field)" class="text-red-500 ml-0.5">*</span>
            </label>
            <!-- Masked input (phone / postal) -->
            <template v-if="(field as any).mask === 'phone' || (field as any).mask === 'postal'">
              <div v-if="field.prefix || field.suffix" class="p-inputgroup w-full">
                <span v-if="field.prefix" class="p-inputgroup-addon">{{ field.prefix }}</span>
                <InputMask
                  :id="`field-${fieldKey(field)}`"
                  :modelValue="getFieldValue(field)"
                  :mask="(field as any).mask === 'phone' ? '(999) 999-9999' : 'a9a 9a9'"
                  :placeholder="field.placeholder ?? ((field as any).mask === 'phone' ? '(999) 999-9999' : 'A9A 9A9')"
                  :disabled="(field as any).readonly"
                  class="w-full"
                  @update:modelValue="setFieldValue(field, $event)"
                />
                <span v-if="field.suffix" class="p-inputgroup-addon">{{ field.suffix }}</span>
              </div>
              <InputMask
                v-else
                :id="`field-${fieldKey(field)}`"
                :modelValue="getFieldValue(field)"
                :mask="(field as any).mask === 'phone' ? '(999) 999-9999' : 'a9a 9a9'"
                :placeholder="field.placeholder ?? ((field as any).mask === 'phone' ? '(999) 999-9999' : 'A9A 9A9')"
                :disabled="(field as any).readonly"
                class="w-full"
                @update:modelValue="setFieldValue(field, $event)"
              />
            </template>
            <!-- Standard input -->
            <template v-else>
              <div v-if="field.prefix || field.suffix" class="p-inputgroup w-full">
                <span v-if="field.prefix" class="p-inputgroup-addon">{{ field.prefix }}</span>
                <InputText
                  :id="`field-${fieldKey(field)}`"
                  :modelValue="getFieldValue(field)"
                  :type="fieldInputType(field)"
                  :placeholder="field.placeholder ?? ''"
                  :disabled="(field as any).readonly"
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
                :disabled="(field as any).readonly"
                class="w-full"
                @update:modelValue="setFieldValue(field, $event)"
              />
            </template>
            <p v-if="fieldHint(field)" class="text-xs text-surface-500 mt-0.5 m-0">
              {{ fieldHint(field) }}
            </p>
          </div>
        </template>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from "vue";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import DatePicker from "primevue/datepicker";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import InputMask from "primevue/inputmask";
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
  return field.key || (field as any).name || "";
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
  return field.helper ?? (field as any).hint;
}

// ─── Grid column + offset classes ───────────────────────────────────────────
// All class names must be static strings — Tailwind v4 cannot detect interpolated names.

const SM:   Record<number, string> = { 1:"sm:col-span-1",2:"sm:col-span-2",3:"sm:col-span-3",4:"sm:col-span-4",5:"sm:col-span-5",6:"sm:col-span-6",7:"sm:col-span-7",8:"sm:col-span-8",9:"sm:col-span-9",10:"sm:col-span-10",11:"sm:col-span-11",12:"sm:col-span-12" };
const MD:   Record<number, string> = { 1:"md:col-span-1",2:"md:col-span-2",3:"md:col-span-3",4:"md:col-span-4",5:"md:col-span-5",6:"md:col-span-6",7:"md:col-span-7",8:"md:col-span-8",9:"md:col-span-9",10:"md:col-span-10",11:"md:col-span-11",12:"md:col-span-12" };
const LG:   Record<number, string> = { 1:"lg:col-span-1",2:"lg:col-span-2",3:"lg:col-span-3",4:"lg:col-span-4",5:"lg:col-span-5",6:"lg:col-span-6",7:"lg:col-span-7",8:"lg:col-span-8",9:"lg:col-span-9",10:"lg:col-span-10",11:"lg:col-span-11",12:"lg:col-span-12" };
const OFFSET: Record<number, string> = { 1:"col-start-1",2:"col-start-2",3:"col-start-3",4:"col-start-4",5:"col-start-5",6:"col-start-6",7:"col-start-7",8:"col-start-8",9:"col-start-9",10:"col-start-10",11:"col-start-11",12:"col-start-12" };

function fieldColClass(field: FormField): string {
  if (field.type === "break") return "[grid-column:1/-1] h-0 min-h-0 overflow-hidden p-0";
  if (field.type === "divider") return "[grid-column:1/-1]";
  const f = field as any;
  const md = field.md ?? field.width ?? f.cols ?? 12;
  const sm = f.sm as number | undefined;
  const lg = f.lg as number | undefined;
  const offset = f.offset as number | undefined;
  const parts: string[] = ["col-span-12"];
  if (sm) parts.push(SM[sm] ?? "");
  if (md < 12 || sm || lg) parts.push(MD[md] ?? "");
  if (lg) parts.push(LG[lg] ?? "");
  if (offset) parts.push(OFFSET[offset] ?? "");
  return parts.filter(Boolean).join(" ");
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

// ─── Required-if ────────────────────────────────────────────────────────────

function isFieldRequired(field: FormField): boolean {
  if (field.required) return true;
  const ri = field.required_if;
  if (!ri) return false;
  const controlValue = getValue(ri.field);
  const op = ri.operator ?? "equals";
  if (op === "equals") return String(controlValue) === String(ri.value);
  if (op === "truthy") return !!controlValue && controlValue !== "No";
  if (op === "falsy") return !controlValue || controlValue === "No";
  return false;
}

// ─── Dependent options ───────────────────────────────────────────────────────

function getFieldOptions(field: FormField): Array<{ label: string; value: string }> {
  const dep = field.dependent_options;
  if (dep?.control_field && dep?.map) {
    const ctrlVal = String(getValue(dep.control_field) ?? "");
    if (ctrlVal && dep.map[ctrlVal]) return normalizeOptions(dep.map[ctrlVal]);
  }
  return normalizeOptions(field.options ?? []);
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

// ─── Calculated fields ───────────────────────────────────────────────────────

// Safe arithmetic parser — no eval/Function, supports + - * / and parentheses
function evalFormula(formula: string, values: Record<string, any>): number | null {
  const expr = formula.replace(/\{([^}]+)\}/g, (_, key) => {
    const v = parseFloat(String(values[key] ?? 0));
    return isNaN(v) ? "0" : String(v);
  });
  if (!/^[\d\s+\-*/().]+$/.test(expr)) return null;
  try {
    return parseExpr(expr.replace(/\s+/g, ""), { pos: 0 });
  } catch {
    return null;
  }
}

function parseExpr(s: string, ctx: { pos: number }): number {
  let result = parseTerm(s, ctx);
  while (ctx.pos < s.length && (s[ctx.pos] === "+" || s[ctx.pos] === "-")) {
    const op = s[ctx.pos++];
    const right = parseTerm(s, ctx);
    result = op === "+" ? result + right : result - right;
  }
  return result;
}

function parseTerm(s: string, ctx: { pos: number }): number {
  let result = parseFactor(s, ctx);
  while (ctx.pos < s.length && (s[ctx.pos] === "*" || s[ctx.pos] === "/")) {
    const op = s[ctx.pos++];
    const right = parseFactor(s, ctx);
    result = op === "*" ? result * right : right !== 0 ? result / right : 0;
  }
  return result;
}

function parseFactor(s: string, ctx: { pos: number }): number {
  if (s[ctx.pos] === "(") {
    ctx.pos++; // consume "("
    const result = parseExpr(s, ctx);
    ctx.pos++; // consume ")"
    return result;
  }
  if (s[ctx.pos] === "-") { ctx.pos++; return -parseFactor(s, ctx); }
  const start = ctx.pos;
  while (ctx.pos < s.length && /[\d.]/.test(s[ctx.pos])) ctx.pos++;
  return parseFloat(s.slice(start, ctx.pos));
}

// Write calculated field results into modelValue whenever source values change.
// Guard: only emit when the stored value actually differs to avoid infinite loops.
watch(
  () => props.modelValue,
  (newVal) => {
    const calcFields = (props.schema.fields ?? []).filter((f) => f.type === "calculated");
    if (!calcFields.length) return;
    let updated = { ...(newVal ?? {}) };
    let changed = false;
    for (const field of calcFields) {
      const formula = (field as any).formula as string | undefined;
      if (!formula?.trim()) continue;
      const result = evalFormula(formula, updated);
      const key = fieldKey(field);
      if (result !== null && !isNaN(result) && updated[key] !== result) {
        updated[key] = result;
        changed = true;
      }
    }
    if (changed) emit("update:modelValue", updated);
  },
  { deep: true },
);

function formatCalc(field: FormField): string {
  const formula = (field as any).formula as string | undefined;
  if (!formula?.trim()) return "—";
  const result = evalFormula(formula, props.modelValue ?? {});
  if (result === null || isNaN(result)) return "Invalid formula";
  const prefix = (field as any).prefix ?? "";
  const suffix = (field as any).suffix ?? "";
  return `${prefix}${result.toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}${suffix}`;
}

function fieldInputType(field: FormField): string {  if (field.type === "email") return "email";
  if (field.type === "tel") return "tel";
  if (field.type === "password") return "password";
  return "text";
}
</script>
