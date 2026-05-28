<template>
  <div :class="colClass">
    <!-- Checkbox: label is next to the input, not above -->
    <template v-if="field.type === 'checkbox'">
      <div class="flex items-center gap-2 pt-5">
        <Checkbox :model-value="(modelValue as boolean | undefined) ?? false" :binary="true"
          :input-id="`field-${field.key}`" @update:model-value="emit('update:modelValue', $event)" />
        <label :for="`field-${field.key}`" class="text-sm text-surface-700 cursor-pointer">
          {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
        </label>
      </div>
    </template>

    <!-- All other types: label above input -->
    <template v-else>
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
        {{ field.label }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
      </label>

      <InputText
        v-if="field.type === 'text'"
        :model-value="(modelValue as string | undefined) ?? ''"
        :placeholder="field.placeholder"
        class="w-full"
        @update:model-value="emit('update:modelValue', $event)"
      />

      <InputNumber
        v-else-if="field.type === 'number'"
        :model-value="(modelValue as number | undefined) ?? undefined"
        :placeholder="field.placeholder"
        class="w-full"
        @update:model-value="emit('update:modelValue', $event)"
      />

      <InputNumber
        v-else-if="field.type === 'currency'"
        :model-value="(modelValue as number | undefined) ?? undefined"
        mode="currency"
        currency="USD"
        locale="en-US"
        :placeholder="field.placeholder ?? '0.00'"
        class="w-full"
        @update:model-value="emit('update:modelValue', $event)"
      />

      <DatePicker
        v-else-if="field.type === 'date'"
        :model-value="dateValue"
        date-format="yy-mm-dd"
        :placeholder="field.placeholder ?? 'YYYY-MM-DD'"
        class="w-full"
        @update:model-value="onDateChange"
      />

      <Select
        v-else-if="field.type === 'select'"
        :model-value="(modelValue as string | undefined) ?? undefined"
        :options="field.options ?? []"
        :placeholder="field.placeholder ?? 'Select…'"
        show-clear
        class="w-full"
        @update:model-value="emit('update:modelValue', $event)"
      />

      <Textarea
        v-else-if="field.type === 'textarea'"
        :model-value="(modelValue as string | undefined) ?? ''"
        :placeholder="field.placeholder"
        rows="3"
        class="w-full"
        @update:model-value="emit('update:modelValue', $event)"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { CoverageFieldDef } from '@/services/coverageSchemaApi'

const props = defineProps<{
  field: CoverageFieldDef
  modelValue?: unknown
}>()

const emit = defineEmits<{
  'update:modelValue': [value: unknown]
}>()

// Column width class
const colClass = computed(() => {
  switch (props.field.width) {
    case 'half':    return 'col-span-6'
    case 'third':   return 'col-span-4'
    case 'quarter': return 'col-span-3'
    default:        return 'col-span-12'
  }
})

// DatePicker works with Date objects; form_data stores ISO strings
const dateValue = computed<Date | undefined>(() => {
  const v = props.modelValue
  if (!v) return undefined
  if (v instanceof Date) return v
  if (typeof v === 'string' && v) return new Date(v)
  return undefined
})

function onDateChange(v: Date | Date[] | (Date | null)[] | null | undefined) {
  if (!v) {
    emit('update:modelValue', null)
    return
  }
  const date = Array.isArray(v) ? v[0] : v
  if (!date) {
    emit('update:modelValue', null)
    return
  }
  // Store as YYYY-MM-DD string
  const iso = date.toISOString().slice(0, 10)
  emit('update:modelValue', iso)
}
</script>
