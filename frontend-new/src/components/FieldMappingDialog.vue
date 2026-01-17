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

    // Parse field mappings
    const mappings = templateData.field_mappings || { database_fields: [], custom_fields: [] }
    databaseFields.value = mappings.database_fields || []
    customFields.value = templateData.custom_fields || mappings.custom_fields || []

    // Extract variables from template
    // For now, we'll just show mapped variables
    // TODO: Get actual template variables from backend
    const mappedVars = new Set(databaseFields.value.map(f => f.variable_name))
    unmappedVariables.value = []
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
const addDatabaseField = () => {
  databaseFields.value.push({
    variable_name: '',
    source_table: '',
    source_field: '',
  })
}

// Remove database field mapping
const removeDatabaseField = index => {
  databaseFields.value.splice(index, 1)
}

// Add custom field
const addCustomField = () => {
  customFields.value.push({
    name: '',
    default_value: '',
  })
}

// Remove custom field
const removeCustomField = index => {
  customFields.value.splice(index, 1)
}

// Get fields for selected table
const getFieldsForTable = async (index, tableName) => {
  if (!tableName) return []

  const fields = await loadTableFields(tableName)

  return fields.map(f => ({
    value: f.name,
    title: f.name,
  }))
}

// Save field mappings
const handleSave = async () => {
  // Validate
  const errors = []

  databaseFields.value.forEach((field, index) => {
    if (!field.variable_name) errors.push(`Database field #${index + 1}: Variable name is required`)
    if (!field.source_table) errors.push(`Database field #${index + 1}: Source table is required`)
    if (!field.source_field) errors.push(`Database field #${index + 1}: Source field is required`)
  })

  customFields.value.forEach((field, index) => {
    if (!field.name) errors.push(`Custom field #${index + 1}: Name is required`)
  })

  if (errors.length > 0) {
    error.value = errors.join('\n')

    return
  }

  saving.value = true
  error.value = ''

  try {
    const mappings = {
      database_fields: databaseFields.value,
      custom_fields: customFields.value,
    }

    await updateFieldMappings(props.templateId, mappings)
    
    emit('saved', mappings)
    closeDialog()
  }
  catch (err) {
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
          <VIcon>mdi-close</VIcon>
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
                  mdi-file-document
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
              icon="mdi-database"
            />
            Database Fields ({{ databaseFields.length }})
          </VTab>
          <VTab value="custom">
            <VIcon
              start
              icon="mdi-pencil"
            />
            Custom Fields ({{ customFields.length }})
          </VTab>
        </VTabs>

        <!-- Tab Content -->
        <VWindow v-model="currentTab">
          <!-- Database Fields Tab -->
          <VWindowItem value="database">
            <div class="mb-4">
              <div class="d-flex justify-space-between align-center mb-3">
                <div class="text-subtitle-2">
                  Map template variables to database fields
                </div>
                <VBtn
                  size="small"
                  prepend-icon="mdi-plus"
                  @click="addDatabaseField"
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
                  mdi-database-off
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
                          />
                        </VCol>
                        <VCol
                          cols="12"
                          md="4"
                        >
                          <VTextField
                            v-model="field.source_field"
                            label="Source Field"
                            placeholder="e.g., name or liability_data.general_aggregate"
                            density="compact"
                            hint="Use dot notation for nested JSON"
                            persistent-hint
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
                            @click="removeDatabaseField(index)"
                          >
                            <VIcon>mdi-delete</VIcon>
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
            <div class="mb-4">
              <div class="d-flex justify-space-between align-center mb-3">
                <div class="text-subtitle-2">
                  Define custom fields with default values
                </div>
                <VBtn
                  size="small"
                  prepend-icon="mdi-plus"
                  @click="addCustomField"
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
                  mdi-pencil-off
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
                          md="5"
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
                          md="6"
                        >
                          <VTextField
                            v-model="field.default_value"
                            label="Default Value"
                            placeholder="e.g., Martel Insurance or {{ today }}"
                            density="compact"
                            hint="Use {{ today }} for current date"
                            persistent-hint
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
                            <VIcon>mdi-delete</VIcon>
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
