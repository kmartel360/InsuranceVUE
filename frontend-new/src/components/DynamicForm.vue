<template>
  <v-form ref="form">
    <v-row :density="schema.type === 'checkbox_group' ? 'compact' : 'default'">
      <template v-for="(field, index) in (schema.fields || [])" :key="index">
        <v-col
            v-if="isVisible(field)"
            :cols="field.cols || (schema.type === 'checkbox_group' ? 6 : 12)"
            :md="field.md || (schema.type === 'checkbox_group' ? 4 : (['checkbox', 'switch', 'radio'].includes(field.type) || field.fullWidth ? 12 : 6))"
        >
            <!-- Text Input (includes tel, password, currency etc) -->
            <v-text-field
            v-if="['text', 'number', 'email', 'date', 'tel', 'password', 'currency'].includes(field.type)"
          :model-value="getValue(field)"
          @update:model-value="setValue(field, $event)"
          :label="field.label"
          :type="field.type === 'date' ? 'date' : (['number', 'currency'].includes(field.type) ? 'number' : (field.type === 'email' ? 'email' : (field.type === 'tel' ? 'tel' : (field.type === 'password' ? 'password' : 'text'))))"
          :placeholder="field.placeholder"
          :prefix="field.prefix"
          :suffix="field.suffix"
          variant="outlined"
          density="comfortable"
          hide-details="auto"
          :hint="field.helper"
          persistent-hint
          :rules="getRules(field)"
        />

        <!-- Checkbox (Explicit 'checkbox' OR implicit in checkbox_group) -->
        <v-checkbox
          v-else-if="field.type === 'checkbox' || schema.type === 'checkbox_group'"
          :model-value="getValue(field)"
          @update:model-value="setValue(field, $event)"
          :label="field.label"
          density="compact"
          hide-details="auto"
          color="primary"
          :rules="getRules(field)"
        />

        <!-- Switch -->
        <v-switch
          v-else-if="field.type === 'switch'"
          :model-value="getValue(field)"
          @update:model-value="setValue(field, $event)"
          :label="field.label"
          density="compact"
          hide-details="auto"
          color="primary"
          inset
          :rules="getRules(field)"
        />

        <!-- Radio Group -->
        <v-radio-group
          v-else-if="field.type === 'radio'"
          :model-value="getValue(field)"
          @update:model-value="setValue(field, $event)"
          :label="field.label"
          inline
          density="comfortable"
          hide-details="auto"
          :rules="getRules(field)"
        >
            <v-radio 
                v-for="(opt, optIndex) in field.options" 
                :key="optIndex" 
                :label="typeof opt === 'string' ? opt : opt.title" 
                :value="typeof opt === 'string' ? opt : opt.value"
            />
        </v-radio-group>

        <!-- Textarea -->
        <v-textarea
          v-else-if="field.type === 'textarea'"
          :model-value="getValue(field)"
          @update:model-value="setValue(field, $event)"
          :label="field.label"
          variant="outlined"
          rows="3"
          density="comfortable"
          hide-details="auto"
          :rules="getRules(field)"
        />

        <!-- Select -->
        <v-select
          v-else-if="field.type === 'select'"
          :model-value="getValue(field)"
          @update:model-value="setValue(field, $event)"
          :items="field.options"
          :label="field.label"
          variant="outlined"
          density="comfortable"
          hide-details="auto"
          :rules="getRules(field)"
        />

        <!-- Label (Display Text Only) -->
        <div v-else-if="field.type === 'label'" class="text-body-large text-medium-emphasis py-2">
          {{ field.label }}
        </div>

        <!-- Unsupported Type Fallback -->
        <div v-else class="text-body-small text-error">
          Unsupported field type: {{ field.type }}
        </div>
        </v-col>
      </template>
    </v-row>
  </v-form>
</template>

<script setup lang="ts">
import { } from 'vue'

interface FieldValidation {
  min_length?: number
  max_length?: number
  pattern?: string
}

interface FieldConditional {
  field: string
  operator?: 'equals' | 'not_equals' | 'truthy' | 'falsy'
  value?: any
}

interface Field {
  name: string
  key?: string
  label?: string
  type: 'text' | 'number' | 'email' | 'date' | 'tel' | 'password' | 'currency' | 
        'checkbox' | 'switch' | 'radio' | 'textarea' | 'select' | 'label'
  placeholder?: string
  prefix?: string
  suffix?: string
  helper?: string
  required?: boolean
  validation?: FieldValidation
  conditional?: FieldConditional
  options?: string[] | { value: string; title: string }[]
  default?: any
  cols?: number
  md?: number
  fullWidth?: boolean
}

interface FormSchema {
  type?: 'checkbox_group' | 'form'
  fields: Field[]
}

interface Props {
  schema: FormSchema
  modelValue: Record<string, any>
}

interface Emits {
  (e: 'update:modelValue', value: Record<string, any>): void
}

const props = withDefaults(defineProps<Props>(), {
  schema: () => ({ fields: [] }),
})

const emit = defineEmits<Emits>()


const getRules = (field: Field): Array<(v: any) => boolean | string> => {
  const rules: Array<(v: any) => boolean | string> = []
  
  if (field.required) {
    rules.push((v: any) => !!v || (field.label ? `${field.label} is required` : 'Required'))
  }

  if (field.validation) {
    if (field.validation.min_length) {
      const minLen = field.validation.min_length
      rules.push((v: any) => !v || v.length >= minLen || `Min ${minLen} characters`)
    }
    if (field.validation.max_length) {
      const maxLen = field.validation.max_length
      rules.push((v: any) => !v || v.length <= maxLen || `Max ${maxLen} characters`)
    }
    if (field.validation.pattern) {
      try {
        const re = new RegExp(field.validation.pattern)
        rules.push((v: any) => !v || re.test(v) || 'Invalid format')
      } catch (e) {
        console.warn('Invalid regex pattern', field.validation.pattern)
      }
    }
  }

  return rules
}

/**
 * Check conditional visibility
 */
const isVisible = (field: Field): boolean => {
  if (!field.conditional) return true
  
  const dependencyName = field.conditional.field
  const currentValue = getValue({ name: dependencyName } as Field)
  const operator = field.conditional.operator || 'equals'
  const expectedValue = field.conditional.value
  
  // Handle different operators
  switch (operator) {
    case 'equals':
      return currentValue === expectedValue
    case 'not_equals':
      return currentValue !== expectedValue
    case 'truthy':
      // Check for truthy values: true, 'Yes', 'yes', 1, 'true', etc.
      return !!currentValue && 
             currentValue !== 'No' && 
             currentValue !== 'no' && 
             currentValue !== false && 
             currentValue !== 0
    case 'falsy':
      // Check for falsy values: false, 'No', 'no', 0, null, undefined, ''
      return !currentValue || 
             currentValue === 'No' || 
             currentValue === 'no' || 
             currentValue === false || 
             currentValue === 0
    default:
      // Fallback to simple equality for backwards compatibility
      return currentValue === expectedValue
  }
}

/**
 * Get value from nested object using dot notation path
 */
const getValue = (field: Field): any => {
  const path = field.key || field.name
  if (!path) return null
  
  const val = path.split('.').reduce((obj: any, key: string) => obj?.[key], props.modelValue)
  
  // Handle default value if value is undefined
  if (val === undefined && field.default !== undefined) {
    let defaultValue = field.default
    
    // Handle special placeholder for current date
    if (field.type === 'date' && defaultValue === '{{current_date}}') {
      defaultValue = new Date().toISOString().split('T')[0] // yyyy-MM-dd format
    }
    
    // Auto-set the default value in the model so it persists
    if (defaultValue !== field.default || field.type === 'date') {
      setValue(field, defaultValue)
    }
    
    return defaultValue
  }
  
  return val
}

/**
 * Set value in nested object using dot notation path
 * Creates structure if missing
 */
const setValue = (field: Field, value: any): void => {
  const path = field.key || field.name
  if (!path) return
  
  // Clone the object to avoid direct mutation prop warnings (though typically Vue3 reactive objects allow deep mutation)
  // dealing with deep reactivity can be tricky, so we'll mutate the prop directly if it's reactive, 
  // or emit a new object. For v-model on complex forms, usually we pass a reactive object.
  
  const keys = path.split('.')
  const lastKey = keys.pop()
  if (!lastKey) return
  
  const target = keys.reduce((obj: any, key: string) => {
    if (!obj[key]) obj[key] = {}
    return obj[key]
  }, props.modelValue)
  
  target[lastKey] = value
  emit('update:modelValue', props.modelValue)
}
</script>
