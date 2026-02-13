<template>
  <div>
    <v-table density="comfortable" class="border rounded mb-4">
      <thead>
        <tr>
          <th v-for="field in schema.fields" :key="field.name" :class="field.width ? undefined : 'text-left'">
            {{ field.label }}
            <span v-if="field.required" class="text-error">*</span>
          </th>
          <th class="text-center" style="width: 50px">
            <v-icon icon="ri-delete-bin-line" color="grey" />
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, idx) in localData" :key="idx">
          <td v-for="field in schema.fields" :key="field.name" class="py-2">
            <!-- Reuse DynamicForm logic components in simplified form for table cells -->
            <!-- Text/Number/Currency -->
            <v-text-field
                v-if="['text', 'number', 'currency'].includes(field.type)"
                v-model="row[field.name]"
                :type="['number', 'currency'].includes(field.type) ? 'number' : 'text'"
                :prefix="field.prefix"
                density="compact"
                hide-details
                variant="outlined"
                :placeholder="field.placeholder"
                @update:model-value="update"
            />
            <!-- Date -->
            <v-text-field
                v-else-if="field.type === 'date'"
                v-model="row[field.name]"
                type="date"
                density="compact"
                hide-details
                variant="outlined"
                @update:model-value="update"
            />
            <!-- Textarea -->
            <v-textarea
                v-else-if="field.type === 'textarea'"
                v-model="row[field.name]"
                :rows="field.rows || 2"
                density="compact"
                hide-details
                variant="outlined"
                :placeholder="field.placeholder"
                @update:model-value="update"
            />
             <!-- Select -->
            <v-select
                v-else-if="field.type === 'select'"
                v-model="row[field.name]"
                :items="field.options"
                density="compact"
                hide-details
                variant="outlined"
                @update:model-value="update"
            />
            <!-- Fallback -->
            <span v-else class="text-caption text-grey">Unsupported type {{field.type}}</span>
          </td>
          <td class="text-center">
            <v-btn icon="ri-subtract-line" variant="text" color="error" density="compact" @click="removeRow(idx)" :disabled="localData.length <= (schema.min_rows || 1)" />
          </td>
        </tr>
        
        <tr v-if="localData.length === 0">
            <td :colspan="(schema.fields.length || 1) + 1" class="text-center text-grey py-4">
                No items added.
            </td>
        </tr>

      </tbody>
    </v-table>

    <div class="d-flex justify-start">
      <v-btn
        prepend-icon="ri-add-line"
        variant="tonal"
        color="primary"
        size="small"
        @click="addRow"
        :disabled="localData.length >= (schema.max_rows || 99)"
      >
        {{ schema.add_button_text || 'Add Row' }}
      </v-btn>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, type Ref } from 'vue'

interface FieldSchema {
  name: string
  label: string
  type: 'text' | 'number' | 'currency' | 'date' | 'textarea' | 'select'
  required?: boolean
  width?: string
  prefix?: string
  placeholder?: string
  rows?: number
  options?: string[] | { value: string; title: string }[]
}

interface RepeaterSchema {
  fields: FieldSchema[]
  min_rows?: number
  max_rows?: number
  default_rows?: number
  add_button_text?: string
}

interface Props {
  schema: RepeaterSchema
  modelValue?: Record<string, any>[]
}

interface Emits {
  (e: 'update:modelValue', value: Record<string, any>[]): void
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: () => [],
})

const emit = defineEmits<Emits>()

const localData: Ref<Record<string, any>[]> = ref([])

onMounted(() => {
    init()
})

watch(() => props.modelValue, (newVal: Record<string, any>[]) => {
    if (newVal && JSON.stringify(newVal) !== JSON.stringify(localData.value)) {
        localData.value = [...newVal]
    }
}, { deep: true })

const init = (): void => {
    if (props.modelValue && props.modelValue.length > 0) {
        localData.value = [...props.modelValue]
    } else {
        // Init default rows
        const defRows = props.schema.default_rows || 1
        const initial: Record<string, any>[] = []
        for(let i=0; i<defRows; i++) {
            initial.push({})
        }
        localData.value = initial
        emit('update:modelValue', localData.value)
    }
}

const addRow = (): void => {
    localData.value.push({})
    update()
}

const removeRow = (idx: number): void => {
    localData.value.splice(idx, 1)
    update()
}

const update = (): void => {
    emit('update:modelValue', localData.value)
}
</script>