<script setup lang="ts">
import { ref, computed, onMounted, watch, type Ref, type ComputedRef } from 'vue'
import {
  getTemplate,
  getAvailableTables,
  getTableFields,
  updateFieldMappings,
  type DatabaseFieldMapping,
  type CustomFieldMapping,
  type FieldMappingsPayload,
} from '@/services/templateApi'

interface Props {
  modelValue: boolean
  templateId?: number | null
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'saved', mappings: FieldMappingsPayload): void
}

// Use exported types from API
type DatabaseField = DatabaseFieldMapping
type CustomField = CustomFieldMapping

// Internal type for parsing field mappings (includes extracted_variables)
interface FieldMappings extends FieldMappingsPayload {
  extracted_variables?: string[]
}

interface TableInfo {
  name: string
  label: string
  description?: string
}

interface FieldInfo {
  name: string
  type: string
  description?: string
}

interface FieldSelectOption {
  value: string
  title: string
}

interface TemplateData {
  id: number
  name: string
  category?: string
  template_filename?: string
  field_mappings?: string | FieldMappingsPayload
  custom_fields?: string | { fields: CustomField[] } | CustomField[]
}

const props = withDefaults(defineProps<Props>(), {
  templateId: null,
})

const emit = defineEmits<Emits>()

const show: ComputedRef<boolean> = computed({
  get: (): boolean => props.modelValue,
  set: (value: boolean): void => emit('update:modelValue', value),
})

// State
const loading: Ref<boolean> = ref(false)
const saving: Ref<boolean> = ref(false)
const error: Ref<string> = ref('')
const template: Ref<TemplateData | null> = ref(null)
const availableTables: Ref<TableInfo[]> = ref([])
const tableFieldsCache: Ref<Record<string, FieldInfo[]>> = ref({})
const databaseFieldsTableFields: Ref<Record<number, FieldSelectOption[]>> = ref({}) // Store fields for each database field row

// Tabs
const currentTab: Ref<string> = ref('database')

// Field mappings
const databaseFields: Ref<DatabaseField[]> = ref([])
const customFields: Ref<CustomField[]> = ref([])
const unmappedVariables: Ref<string[]> = ref([])

// Load template data
const loadTemplateData = async (): Promise<void> => {
  if (!props.templateId) return

  loading.value = true
  error.value = ''

  try {
    // Load template
    const templateData = await getTemplate(props.templateId) as TemplateData
    template.value = templateData

    // Load available tables
    const tables = await getAvailableTables()
    availableTables.value = tables

    // Parse field mappings (handle both string and object)
    let mappings: FieldMappings = { database_fields: [], custom_fields: [], extracted_variables: [] }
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
      if (field && field.source_table) {
        await onTableSelected(i, field.source_table)
      }
    }
    
    // Ensure customFields is always an array
    let customFieldsData: any = templateData.custom_fields || mappings.custom_fields || []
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
    unmappedVariables.value = extractedVars.filter((v: string) => 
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
    const error_obj = err as { response?: { data?: { message?: string } } }
    error.value = error_obj.response?.data?.message || 'Failed to load template'
  }
  finally {
    loading.value = false
  }
}

// Load table fields
const loadTableFields = async (tableName: string): Promise<FieldInfo[]> => {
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
const addDatabaseField = (variableName: string = ''): void => {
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
const removeDatabaseField = (index: number): void => {
  databaseFields.value.splice(index, 1)
}

// Add custom field
const addCustomField = (variableName: string = ''): void => {
  // Auto-detect field type from name
  let fieldType: 'text' | 'checkbox' | 'date' = 'text'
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
const removeCustomField = (index: number): void => {
  customFields.value.splice(index, 1)
}

// Load fields for a specific database field row when table is selected
const onTableSelected = async (index: number, tableName: string): Promise<void> => {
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
const getFieldsForTable = (index: number): FieldSelectOption[] => {
  return databaseFieldsTableFields.value[index] || []
}

// Save field mappings
const handleSave = async (): Promise<void> => {
  // Validate
  const errors: string[] = []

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
    const mappings = {
      database_fields: databaseFields.value.map(field => ({
        variable_name: field.variable_name,
        source_table: field.source_table,
        source_field: field.source_field
      })),
      custom_fields: customFields.value,
    }

    console.log('Saving field mappings:', {
      templateId: props.templateId,
      databaseFieldsCount: mappings.database_fields.length,
      customFieldsCount: mappings.custom_fields.length,
      mappings: JSON.stringify(mappings, null, 2)
    })

    await updateFieldMappings(props.templateId!, mappings)
    
    console.log('Field mappings saved successfully')
    emit('saved', mappings)
    closeDialog()
  }
  catch (err) {
    console.error('Failed to save field mappings:', err)
    const error_obj = err as { response?: { data?: { message?: string } } }
    error.value = error_obj.response?.data?.message || 'Failed to save field mappings'
  }
  finally {
    saving.value = false
  }
}

const closeDialog = (): void => {
  emit('update:modelValue', false)
}

// Watch for dialog open/template change
watch(
  () => [show.value, props.templateId] as const,
  ([isOpen, templateId]: readonly [boolean, number | null | undefined]) => {
    if (isOpen && templateId) {
      loadTemplateData()
    }
  }
)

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
          <VIcon>lucide:x</VIcon>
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
          <div class="mt-4 text-headline-small">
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
                  lucide:file-text
                </VIcon>
                <div>
                  <div class="font-weight-medium text-headline-small">
                    {{ template.name }}
                  </div>
                  <div class="text-body-small text-medium-emphasis">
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
              icon="lucide:database"
            />
            Database Fields ({{ databaseFields.length }})
          </VTab>
          <VTab value="custom">
            <VIcon
              start
              icon="lucide:pencil"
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
                  <div class="text-body-small">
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
                        <VIcon size="14">lucide:database</VIcon>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="addCustomField(variable)"
                      >
                        <VIcon size="14">lucide:pencil</VIcon>
                      </VBtn>
                    </VChip>
                  </div>
                </div>
              </div>
            </VAlert>

            <div class="mb-4">
              <div class="d-flex justify-space-between align-center mb-3">
                <div class="text-label-large">
                  Map template variables to database fields
                </div>
                <VBtn
                  size="small"
                  prepend-icon="lucide:plus"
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
                  lucide:database
                </VIcon>
                <div class="text-body-large text-medium-emphasis">
                  No database field mappings configured
                </div>
                <div class="text-body-small text-medium-emphasis">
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
                            @update:model-value="(val: any) => field.source_field = typeof val === 'object' && val?.value ? val.value : (val || '')"
                          >
                            <template #no-data>
                              <div class="pa-2 text-body-small text-medium-emphasis">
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
                            <VIcon>lucide:trash-2</VIcon>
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
                  <div class="text-body-small">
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
                        <VIcon size="14">lucide:database</VIcon>
                      </VBtn>
                      <VBtn
                        icon
                        size="x-small"
                        variant="text"
                        @click="addCustomField(variable)"
                      >
                        <VIcon size="14">lucide:pencil</VIcon>
                      </VBtn>
                    </VChip>
                  </div>
                </div>
              </div>
            </VAlert>

            <div class="mb-4">
              <div class="d-flex justify-space-between align-center mb-3">
                <div class="text-label-large">
                  Define custom fields with default values
                </div>
                <VBtn
                  size="small"
                  prepend-icon="lucide:plus"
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
                  lucide:pencil
                </VIcon>
                <div class="text-body-large text-medium-emphasis">
                  No custom fields configured
                </div>
                <div class="text-body-small text-medium-emphasis">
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
                            <VIcon>lucide:trash-2</VIcon>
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
