<template>
  <div class="grid grid-cols-12 gap-4">
    <template v-for="field in visibleFields" :key="field.key">
      <div :class="fieldColClass(field)">
        <!-- Label type: informational text only -->
        <template v-if="field.type === 'label'">
          <p class="text-sm text-surface-500 mt-1">{{ field.label }}</p>
        </template>

        <!-- Checkbox -->
        <template v-else-if="field.type === 'checkbox'">
          <div class="flex items-center gap-2 mt-1">
            <Checkbox
              :inputId="`field-${field.key}`"
              :modelValue="getValue(field.key)"
              binary
              @update:modelValue="setValue(field.key, $event)"
            />
            <label :for="`field-${field.key}`" class="text-sm text-surface-700 cursor-pointer">
              {{ field.label }}
              <span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
          </div>
        </template>

        <!-- Checkbox Group (all fields rendered as checkboxes) -->
        <template v-else-if="field.type === 'checkbox_group'">
          <div class="flex flex-col gap-2">
            <fieldset v-if="field.options?.length" class="border-0 p-0 m-0">
              <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
                {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
              </legend>
              <div class="flex flex-wrap gap-3">
                <div
                  v-for="opt in field.options"
                  :key="opt.value"
                  class="flex items-center gap-2"
                >
                  <Checkbox
                    :inputId="`field-${field.key}-${opt.value}`"
                    :modelValue="(getValue(field.key) ?? []).includes(opt.value)"
                    binary
                    @update:modelValue="toggleCheckboxOption(field.key, opt.value, $event)"
                  />
                  <label :for="`field-${field.key}-${opt.value}`" class="text-sm text-surface-700 cursor-pointer">
                    {{ opt.label }}
                  </label>
                </div>
              </div>
            </fieldset>
            <!-- No options: single standalone checkbox -->
            <div v-else class="flex items-center gap-2 mt-1">
              <Checkbox
                :inputId="`field-${field.key}`"
                :modelValue="getValue(field.key)"
                binary
                @update:modelValue="setValue(field.key, $event)"
              />
              <label :for="`field-${field.key}`" class="text-sm text-surface-700 cursor-pointer">
                {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
              </label>
            </div>
          </div>
        </template>

        <!-- Radio -->
        <template v-else-if="field.type === 'radio'">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <div class="flex flex-wrap gap-4 mt-1">
              <div
                v-for="opt in field.options ?? []"
                :key="opt.value"
                class="flex items-center gap-2"
              >
                <RadioButton
                  :inputId="`field-${field.key}-${opt.value}`"
                  :modelValue="getValue(field.key)"
                  :value="opt.value"
                  @update:modelValue="setValue(field.key, $event)"
                />
                <label :for="`field-${field.key}-${opt.value}`" class="text-sm text-surface-700 cursor-pointer">
                  {{ opt.label }}
                </label>
              </div>
            </div>
          </div>
        </template>

        <!-- Select / Dropdown -->
        <template v-else-if="field.type === 'select'">
          <div class="flex flex-col gap-1">
            <label :for="`field-${field.key}`" class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <Select
              :inputId="`field-${field.key}`"
              :modelValue="getValue(field.key)"
              :options="field.options ?? []"
              optionLabel="label"
              optionValue="value"
              :placeholder="field.placeholder ?? 'Select…'"
              class="w-full"
              @update:modelValue="setValue(field.key, $event)"
            />
          </div>
        </template>

        <!-- Textarea -->
        <template v-else-if="field.type === 'textarea'">
          <div class="flex flex-col gap-1">
            <label :for="`field-${field.key}`" class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <Textarea
              :id="`field-${field.key}`"
              :modelValue="getValue(field.key)"
              :placeholder="field.placeholder ?? ''"
              rows="4"
              class="w-full"
              @update:modelValue="setValue(field.key, $event)"
            />
          </div>
        </template>

        <!-- Date -->
        <template v-else-if="field.type === 'date'">
          <div class="flex flex-col gap-1">
            <label :for="`field-${field.key}`" class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <DatePicker
              :inputId="`field-${field.key}`"
              :modelValue="getValue(field.key)"
              dateFormat="yy-mm-dd"
              :placeholder="field.placeholder ?? 'YYYY-MM-DD'"
              showIcon
              class="w-full"
              @update:modelValue="setValue(field.key, $event)"
            />
          </div>
        </template>

        <!-- Number / Currency -->
        <template v-else-if="field.type === 'number' || field.type === 'currency'">
          <div class="flex flex-col gap-1">
            <label :for="`field-${field.key}`" class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <InputNumber
              :inputId="`field-${field.key}`"
              :modelValue="getValue(field.key)"
              :placeholder="field.placeholder ?? ''"
              :prefix="field.type === 'currency' ? (field.prefix ?? '$') : field.prefix"
              :suffix="field.suffix"
              :useGrouping="field.type === 'currency'"
              :minFractionDigits="field.type === 'currency' ? 2 : 0"
              :maxFractionDigits="field.type === 'currency' ? 2 : 0"
              class="w-full"
              inputClass="w-full"
              @update:modelValue="setValue(field.key, $event)"
            />
          </div>
        </template>

        <!-- Text / Email / Tel / Password — default -->
        <template v-else>
          <div class="flex flex-col gap-1">
            <label :for="`field-${field.key}`" class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>
            <div v-if="field.prefix || field.suffix" class="p-inputgroup w-full">
              <span v-if="field.prefix" class="p-inputgroup-addon">{{ field.prefix }}</span>
              <InputText
                :id="`field-${field.key}`"
                :modelValue="getValue(field.key)"
                :type="field.type === 'password' ? 'password' : 'text'"
                :placeholder="field.placeholder ?? ''"
                class="w-full"
                @update:modelValue="setValue(field.key, $event)"
              />
              <span v-if="field.suffix" class="p-inputgroup-addon">{{ field.suffix }}</span>
            </div>
            <InputText
              v-else
              :id="`field-${field.key}`"
              :modelValue="getValue(field.key)"
              :type="fieldInputType(field)"
              :placeholder="field.placeholder ?? ''"
              class="w-full"
              @update:modelValue="setValue(field.key, $event)"
            />
          </div>
        </template>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Checkbox from 'primevue/checkbox'
import RadioButton from 'primevue/radiobutton'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import DatePicker from 'primevue/datepicker'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import type { FormField, FormComponent } from '@/services/templateManagementApi'

// ─── Props / emits ──────────────────────────────────────────────────────────

const props = defineProps<{
  schema: FormComponent['field_schema']
  modelValue: Record<string, any>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: Record<string, any>]
}>()

// ─── Field visibility (conditional / visible_if) ───────────────────────────

function isFieldVisible(field: FormField): boolean {
  // Support both `conditional` (primary, backend) and `visible_if` (alias)
  const cond = field.conditional ?? (field.visible_if ? { field: field.visible_if.field, value: String(field.visible_if.value), operator: 'equals' } : undefined)
  if (!cond) return true
  const controlValue = getValue(cond.field)
  const op = cond.operator ?? 'equals'
  if (op === 'equals') return String(controlValue) === String(cond.value)
  if (op === 'not_equals') return String(controlValue) !== String(cond.value)
  if (op === 'truthy') return !!controlValue
  if (op === 'falsy') return !controlValue
  return true
}

const visibleFields = computed(() =>
  (props.schema.fields ?? []).filter(isFieldVisible)
)

// ─── Grid column span ───────────────────────────────────────────────────────

function fieldColClass(field: FormField): string {
  const span = field.md ?? field.width ?? 12
  return `col-span-12 sm:col-span-${span}`
}

// ─── Value helpers (dot-notation path) ──────────────────────────────────────

function getValue(path: string): any {
  const parts = path.split('.')
  let val: any = props.modelValue
  for (const part of parts) {
    if (val == null) return undefined
    val = val[part]
  }
  return val
}

function setValue(path: string, value: any): void {
  const parts = path.split('.')
  const updated = { ...props.modelValue }
  let cursor: any = updated
  for (let i = 0; i < parts.length - 1; i++) {
    if (cursor[parts[i]] == null || typeof cursor[parts[i]] !== 'object') {
      cursor[parts[i]] = {}
    } else {
      cursor[parts[i]] = { ...cursor[parts[i]] }
    }
    cursor = cursor[parts[i]]
  }
  cursor[parts[parts.length - 1]] = value
  emit('update:modelValue', updated)
}

function toggleCheckboxOption(path: string, optValue: string, checked: boolean): void {
  const current: string[] = Array.isArray(getValue(path)) ? [...getValue(path)] : []
  if (checked) {
    if (!current.includes(optValue)) current.push(optValue)
  } else {
    const idx = current.indexOf(optValue)
    if (idx !== -1) current.splice(idx, 1)
  }
  setValue(path, current)
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fieldInputType(field: FormField): string {
  if (field.type === 'email') return 'email'
  if (field.type === 'tel') return 'tel'
  if (field.type === 'password') return 'password'
  return 'text'
}
</script>
