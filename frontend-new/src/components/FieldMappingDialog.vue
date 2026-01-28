<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import {
  getTemplate,
  getAvailableTables,
  getTableFields,
  updateFieldMappings,
} from '@/services/templateApi'

const props = defineProps({
  modelValue: {
    type: Boolean,
    required: true,
  },
  templateId: {
    type: Number,
    required: false,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const show = computed({
  get: () => props.modelValue,
  set: value => emit('update:modelValue', value),
})

// State
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const template = ref(null)
const availableTables = ref([])
const tableFieldsCache = ref({})
const databaseFieldsTableFields = ref({}) // Store fields for each database field row

// Tabs
const currentTab = ref('database')

// Field mappings
const databaseFields = ref([])
const customFields = ref([])
const unmappedVariables = ref([])

// Load template data
const loadTemplateData = async () => {
  if (!props.templateId) return

  loading.value = true
  error.value = ''

  try {
    // Load template
    const templateData = await getTemplate(props.templateId)
    template.value = templateData

    // Load available tables
    const tables = await getAvailableTables()
    availableTables.value = tables

    // Parse field mappings (handle both string and object)
    let mappings = { database_fields: [], custom_fields: [], extracted_variables: [] }
    if (templateData.field_mappings) {
      try {
        mappings = typeof templateData.field_mappings === 'string' 
          ? JSON.parse(templateData.field_mappings) 
          : templateData.field_mappings
      } catch (e) {
        console.error('Failed to parse field mappings:', e)
      }
    }
    
    databaseFields.value = Array.isArray(mappings.database_fields) ? mappings.database_fields : []
    
    // Load fields for existing database field mappings
    for (let i = 0; i < databaseFields.value.length; i++) {
      const field = databaseFields.value[i]
      if (field.source_table) {
        await onTableSelected(i, field.source_table)
      }
    }
    
    // Ensure customFields is always an array
    let customFieldsData = templateData.custom_fields || mappings.custom_fields || []
    if (typeof customFieldsData === 'string') {
      try {
        customFieldsData = JSON.parse(customFieldsData)
      } catch (e) {
        customFieldsData = []
      }
    }
    // Backend returns {fields: [...]} structure
    if (customFieldsData && customFieldsData.fields && Array.isArray(customFieldsData.fields)) {
      customFields.value = customFieldsData.fields
    } else {
      customFields.value = Array.isArray(customFieldsData) ? customFieldsData : []
    }

    // Show extracted variables as unmapped variables
    // System fields that are automatically available
    const systemFields = ['current_date', 'today', 'current_datetime', 'current_year']
    
    const extractedVars = mappings.extracted_variables || []
    const mappedVars = new Set([
      ...databaseFields.value.map(f => f.variable_name),
      ...customFields.value.map(f => f.name)
    ])
    
    // Filter out system fields and already mapped variables
    unmappedVariables.value = extractedVars.filter(v => 
      !systemFields.includes(v) && !mappedVars.has(v)
    )
    
    console.log('Loaded template data:', {
      databaseFields: databaseFields.value.length,
      customFields: customFields.value.length,
      unmappedVariables: unmappedVariables.value.length,
      extractedVars: extractedVars.length
    })
  }
  catch (err) {
    error.value = err.response?.data?.message || 'Failed to load template'
  }
  finally {
    loading.value = false
  }
}

// Load table fields
const loadTableFields = async tableName => {
  if (tableFieldsCache.value[tableName]) {
    return tableFieldsCache.value[tableName]
  }

  try {
    const fields = await getTableFields(tableName)
    tableFieldsCache.value[tableName] = fields

    return fields
  }
  catch (err) {
    console.error(`Failed to load fields for table ${tableName}:`, err)

    return []
  }
}

// Add database field mapping
const addDatabaseField = (variableName = '') => {
  databaseFields.value.push({
    variable_name: variableName,
    source_table: '',
    source_field: '',
  })
  
  // If we used an unmapped variable, remove it from the list
  if (variableName) {
    unmappedVariables.value = unmappedVariables.value.filter(v => v !== variableName)
  }
}

// Remove database field mapping
const removeDatabaseField = index => {
  databaseFields.value.splice(index, 1)
}

// Add custom field
const addCustomField = (variableName = '') => {
  // Auto-detect field type from name
  let fieldType = 'text'
  if (variableName.toLowerCase().startsWith('chk_') || variableName.toLowerCase().includes('checkbox')) {
    fieldType = 'checkbox'
  } else if (variableName.toLowerCase().includes('date')) {
    fieldType = 'date'
  }
  
  customFields.value.push({
    name: variableName,
    field_type: fieldType,
    default_value: null,
  })
  
  // If we used an unmapped variable, remove it from the list
  if (variableName) {
    unmappedVariables.value = unmappedVariables.value.filter(v => v !== variableName)
  }
  
  // Switch to custom fields tab if adding from unmapped
  if (variableName) {
    currentTab.value = 'custom'
  }
}

// Remove custom field
const removeCustomField = index => {
  customFields.value.splice(index, 1)
}

// Load fields for a specific database field row when table is selected
const onTableSelected = async (index, tableName) => {
  if (!tableName) {
    databaseFieldsTableFields.value[index] = []
    return
  }

  // Load fields for this table
  const fields = await loadTableFields(tableName)
  databaseFieldsTableFields.value[index] = fields.map(f => ({
    value: f.name,
    title: f.name,
  }))
}

// Get fields for selected table (for rendering)
const getFieldsForTable = index => {
  return databaseFieldsTableFields.value[index] || []
}

// Save field mappings
const handleSave = async () => {
  // Validate
  const errors = []

  // Ensure arrays exist before forEach
  if (Array.isArray(databaseFields.value)) {
    databaseFields.value.forEach((field, index) => {
      if (!field.variable_name) errors.push(`Database field #${index + 1}: Variable name is required`)
      if (!field.source_table) errors.push(`Database field #${index + 1}: Source table is required`)
      if (!field.source_field) errors.push(`Database field #${index + 1}: Source field is required`)
    })
  }

  if (Array.isArray(customFields.value)) {
    customFields.value.forEach((field, index) => {
      if (!field.name) errors.push(`Custom field #${index + 1}: Name is required`)
    })
  }

  if (errors.length > 0) {
    error.value = errors.join('\n')

    return
  }

  saving.value = true
  error.value = ''

  try {
    // Normalize database fields to ensure source_field is a string
    const normalizedDatabaseFields = databaseFields.value.map(field => ({
      variable_name: field.variable_name,
      source_table: field.source_table,
      // Extract value if source_field is an object, otherwise use as-is
      source_field: typeof field.source_field === 'object' && field.source_field?.value 
        ? field.source_field.value 
        : field.source_field
    }))
    
    const mappings = {
      database_fields: normalizedDatabaseFields,
      custom_fields: customFields.value,
    }

    console.log('Saving field mappings:', {
      templateId: props.templateId,
      databaseFieldsCount: mappings.database_fields.length,
      customFieldsCount: mappings.custom_fields.length,
      mappings: JSON.stringify(mappings, null, 2)
    })

    await updateFieldMappings(props.templateId, mappings)
    
    console.log('Field mappings saved successfully')
    emit('saved', mappings)
    closeDialog()
  }
  catch (err) {
    console.error('Failed to save field mappings:', err)
    error.value = err.response?.data?.message || 'Failed to save field mappings'
  }
  finally {
    saving.value = false
  }
}

const closeDialog = () => {
  show.value = false
}

// Watch for dialog open/template change
watch(() => [show.value, props.templateId], ([isOpen, templateId]) => {
  if (isOpen && templateId) {
    loadTemplateData()
  }
})

// Load on mount if dialog is already open
onMounted(() => {
  if (show.value && props.templateId) {
    loadTemplateData()
  }
})
</script>

<template>
  <VDialog
    v-model="show"
    max-width="1200"
    persistent
  >
    <VCard>
      <VCardTitle class="d-flex justify-space-between align-center">
        <span>Configure Field Mappings</span>
        <VBtn
          icon
          variant="text"
          @click="closeDialog"
        >
          <VIcon>ri-close-line</VIcon>
        </VBtn>
      </VCardTitle>

      <VCardText>
        <!-- Loading State -->
        <div
          v-if="loading"
          class="text-center pa-8"
        >
          <VProgressCircular
            indeterminate
            color="primary"
            size="64"
          />
          <div class="mt-4 text-h6">
            Loading template...
          </div>
        </div>

        <!-- Error Message -->
        <VAlert
          v-if="error"
          type="error"
          variant="tonal"
          class="mb-4"
          closable
          @click:close="error = ''"
        >
          <pre style="white-space: pre-wrap;">{{ error }}</pre>
        </VAlert>

        <!-- Template Info -->
        <div
          v-if="!loading && template"
          class="mb-4"
        >
          <VCard variant="tonal">
            <VCardText>
              <div class="d-flex align-center">
                <VIcon
                  size="32"
                  color="primary"
                  class="me-3"
                >
                  ri-file-text-line
                </VIcon>
                <div>
                  <div class="font-weight-medium text-h6">
                    {{ template.name }}
                  </div>
                  <div class="text-caption text-medium-emphasis">
                    {{ template.category }} • {{ template.template_filename }}
                  </div>
                </div>
              </div>
            </VCardText>
          </VCard>
        </div>

        <!-- Tabs -->
        <VTabs
          v-if="!loading"
          v-model="currentTab"
          class="mb-4"
        >
          <VTab value="database">
            <VIcon
              start
              icon="ri-database-2-line"
            />
            Database Fields ({{ databaseFields.length }})
          </VTab>
          <VTab value="custom">
            <VIcon
              start
              icon="ri-pencil-line"
            />
            Custom Fields ({{ customFields.length }})
          </VTab>
        </VTabs>

        <!-- Tab Content -->
        <VWindow v-model="currentTab">
          <!-- Database Fields Tab -->
          <VWindowItem value="database">
            <!-- Unmapped Variables Alert -->
            <VAlert
              v-if="unmappedVariables.length > 0"
              type="info"
              variant="tonal"
              class="mb-4"
              prominent
            >
              <div class="d-flex align-center">
                <div class="flex-grow-1">
                  <div class="font-weight-medium mb-1">
                    {{ unmappedVariables.length }} Unmapped Variable{{ unmappedVariables.length > 1 ? 's' : '' }} Found
                  </div>
                  <div class="text-caption">
                    These variables were found in your template but haven't been mapped yet
                  </div>
                  <div class="mt-2 d-flex flex-wrap gap-2">
                    <VChip
                      v-for="variable in unmappedVariables"
                      :key="variable"
                      size="small"
                      label
                    >
                      {{ variable }}
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        class="ms-1"
                        @click="addDatabaseField(variable)"
                      >
                        <VIcon size="14">ri-database-2-line</VIcon>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="addCustomField(variable)"
                      >
                        <VIcon size="14">ri-pencil-line</VIcon>
                      </VBtn>
                    </VChip>
                  </div>
                </div>
              </div>
            </VAlert>

            <div class="mb-4">
              <div class="d-flex justify-space-between align-center mb-3">
                <div class="text-subtitle-2">
                  Map template variables to database fields
                </div>
                <VBtn
                  size="small"
                  prepend-icon="ri-add-line"
                  @click.stop="addDatabaseField('')"
                >
                  Add Field
                </VBtn>
              </div>

              <!-- Database Fields List -->
              <VCard
                v-if="databaseFields.length === 0"
                variant="tonal"
                class="text-center pa-8"
              >
                <VIcon
                  size="48"
                  color="grey"
                  class="mb-2"
                >
                  ri-database-2-line
                </VIcon>
                <div class="text-body-1 text-medium-emphasis">
                  No database field mappings configured
                </div>
                <div class="text-caption text-medium-emphasis">
                  Click "Add Field" to map template variables to database fields
                </div>
              </VCard>

              <VList v-else>
                <VListItem
                  v-for="(field, index) in databaseFields"
                  :key="index"
                  class="mb-2 pa-0"
                >
                  <VCard variant="outlined">
                    <VCardText>
                      <VRow>
                        <VCol
                          cols="12"
                          md="4"
                        >
                          <VTextField
                            v-model="field.variable_name"
                            label="Variable Name"
                            placeholder="e.g., client_name"
                            density="compact"
                            hint="Name in template"
                            persistent-hint
                          />
                        </VCol>
                        <VCol
                          cols="12"
                          md="3"
                        >
                          <VSelect
                            v-model="field.source_table"
                            label="Source Table"
                            :items="availableTables.map(t => ({ value: t.name, title: t.label }))"
                            density="compact"
                            attach
                            @update:model-value="onTableSelected(index, $event)"
                          />
                        </VCol>
                        <VCol
                          cols="12"
                          md="4"
                        >
                          <VCombobox
                            v-model="field.source_field"
                            label="Source Field"
                            :items="getFieldsForTable(index)"
                            density="compact"
                            hint="Select field or type JSON path (e.g., liability_data.general_aggregate)"
                            persistent-hint
                            :disabled="!field.source_table"
                            clearable
                          >
                            <template #no-data>
                              <div class="pa-2 text-caption text-medium-emphasis">
                                {{ field.source_table ? 'Type a custom path or select from list' : 'Select a table first' }}
                              </div>
                            </template>
                          </VCombobox>
                        </VCol>
                        <VCol
                          cols="12"
                          md="1"
                          class="d-flex align-center justify-center"
                        >
                          <VBtn
                            icon
                            variant="text"
                            color="error"
                            size="small"
                            @click="removeDatabaseField(index)"
                          >
                            <VIcon>ri-delete-bin-line</VIcon>
                          </VBtn>
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VListItem>
              </VList>
            </div>
          </VWindowItem>

          <!-- Custom Fields Tab -->
          <VWindowItem value="custom">
            <!-- Unmapped Variables Alert -->
            <VAlert
              v-if="unmappedVariables.length > 0"
              type="info"
              variant="tonal"
              class="mb-4"
              prominent
            >
              <div class="d-flex align-center">
                <div class="flex-grow-1">
                  <div class="font-weight-medium mb-1">
                    {{ unmappedVariables.length }} Unmapped Variable{{ unmappedVariables.length > 1 ? 's' : '' }} Found
                  </div>
                  <div class="text-caption">
                    These variables were found in your template but haven't been mapped yet
                  </div>
                  <div class="mt-2 d-flex flex-wrap gap-2">
                    <VChip
                      v-for="variable in unmappedVariables"
                      :key="variable"
                      size="small"
                      label
                    >
                      {{ variable }}
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        class="ms-1"
                        @click="addDatabaseField(variable)"
                      >
                        <VIcon size="14">ri-database-2-line</VIcon>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="addCustomField(variable)"
                      >
                        <VIcon size="14">ri-pencil-line</VIcon>
                      </VBtn>
                    </VChip>
                  </div>
                </div>
              </div>
            </VAlert>

            <div class="mb-4">
              <div class="d-flex justify-space-between align-center mb-3">
                <div class="text-subtitle-2">
                  Define custom fields with default values
                </div>
                <VBtn
                  size="small"
                  prepend-icon="ri-add-line"
                  @click.stop="addCustomField('')"
                >
                  Add Field
                </VBtn>
              </div>

              <!-- Custom Fields List -->
              <VCard
                v-if="customFields.length === 0"
                variant="tonal"
                class="text-center pa-8"
              >
                <VIcon
                  size="48"
                  color="grey"
                  class="mb-2"
                >
                  ri-pencil-line
                </VIcon>
                <div class="text-body-1 text-medium-emphasis">
                  No custom fields configured
                </div>
                <div class="text-caption text-medium-emphasis">
                  Click "Add Field" to add custom fields with default values
                </div>
              </VCard>

              <VList v-else>
                <VListItem
                  v-for="(field, index) in customFields"
                  :key="index"
                  class="mb-2 pa-0"
                >
                  <VCard variant="outlined">
                    <VCardText>
                      <VRow>
                        <VCol
                          cols="12"
                          md="4"
                        >
                          <VTextField
                            v-model="field.name"
                            label="Field Name"
                            placeholder="e.g., broker_name"
                            density="compact"
                          />
                        </VCol>
                        <VCol
                          cols="12"
                          md="3"
                        >
                          <VSelect
                            v-model="field.field_type"
                            label="Field Type"
                            :items="[
                              { value: 'text', title: 'Text' },
                              { value: 'checkbox', title: 'Checkbox' },
                              { value: 'date', title: 'Date' },
                            ]"
                            density="compact"
                          />
                        </VCol>
                        <VCol
                          cols="12"
                          md="4"
                        >
                          <VTextField
                            v-if="field.field_type !== 'checkbox'"
                            v-model="field.default_value"
                            label="Default Value (Optional)"
                            placeholder="Leave blank for user input"
                            density="compact"
                            clearable
                          />
                          <VCheckbox
                            v-else
                            v-model="field.default_value"
                            label="Default Checked"
                            density="compact"
                            :true-value="true"
                            :false-value="false"
                          />
                        </VCol>
                        <VCol
                          cols="12"
                          md="1"
                          class="d-flex align-center justify-center"
                        >
                          <VBtn
                            icon
                            variant="text"
                            color="error"
                            size="small"
                            @click="removeCustomField(index)"
                          >
                            <VIcon>ri-delete-bin-line</VIcon>
                          </VBtn>
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VListItem>
              </VList>
            </div>
          </VWindowItem>
        </VWindow>
      </VCardText>

      <VCardActions>
        <VSpacer />
        <VBtn
          variant="text"
          @click="closeDialog"
        >
          Cancel
        </VBtn>
        <VBtn
          color="primary"
          :loading="saving"
          @click="handleSave"
        >
          Save Mappings
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
pre {
  font-family: monospace;
  font-size: 0.875rem;
}
</style>
