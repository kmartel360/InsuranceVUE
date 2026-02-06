<template>
  <v-form ref="form">
    <v-row :dense="schema.type === 'checkbox_group'">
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
                v-for="opt in field.options" 
                :key="opt" 
                :label="opt" 
                :value="opt"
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
        <div v-else-if="field.type === 'label'" class="text-body-1 text-medium-emphasis py-2">
          {{ field.label }}
        </div>

        <!-- Unsupported Type Fallback -->
        <div v-else class="text-caption text-error">
          Unsupported field type: {{ field.type }}
        </div>
        </v-col>
      </template>
    </v-row>
  </v-form>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  schema: {
    type: Object,
    required: true,
    default: () => ({ fields: [] })
  },
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])


const getRules = (field) => {
  const rules = []
  
  if (field.required) {
    rules.push(v => !!v || (field.label ? `${field.label} is required` : 'Required'))
  }

  if (field.validation) {
    if (field.validation.min_length) {
      rules.push(v => !v || v.length >= field.validation.min_length || `Min ${field.validation.min_length} characters`)
    }
    if (field.validation.max_length) {
      rules.push(v => !v || v.length <= field.validation.max_length || `Max ${field.validation.max_length} characters`)
    }
    if (field.validation.pattern) {
      try {
        const re = new RegExp(field.validation.pattern)
        rules.push(v => !v || re.test(v) || 'Invalid format')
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
const isVisible = (field) => {
  if (!field.conditional) return true
  
  const dependencyName = field.conditional.field
  const currentValue = getValue({ name: dependencyName })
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
const getValue = (field) => {
  const path = field.key || field.name
  if (!path) return null
  
  const val = path.split('.').reduce((obj, key) => obj?.[key], props.modelValue)
  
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
const setValue = (field, value) => {
  const path = field.key || field.name
  if (!path) return
  
  // Clone the object to avoid direct mutation prop warnings (though typically Vue3 reactive objects allow deep mutation)
  // dealing with deep reactivity can be tricky, so we'll mutate the prop directly if it's reactive, 
  // or emit a new object. For v-model on complex forms, usually we pass a reactive object.
  
  const keys = path.split('.')
  const lastKey = keys.pop()
  const target = keys.reduce((obj, key) => {
    if (!obj[key]) obj[key] = {}
    return obj[key]
  }, props.modelValue)
  
  target[lastKey] = value
  emit('update:modelValue', props.modelValue)
}
</script>
