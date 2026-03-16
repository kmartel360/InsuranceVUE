<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import systemSettingsApi from '@/services/systemSettingsApi'

const loading = ref(false)
const settings = ref<Record<string, any>>({})
const allSettings = ref<any[]>([])
const showDialog = ref(false)
const editingSetting = ref<any>(null)
const selectedCategory = ref('all')
const searchQuery = ref('')

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

// Categories for tabs
const categories = ref([
  { key: 'all', title: 'All Settings', count: 0 },
  { key: 'documents', title: 'Documents', count: 0 },
  { key: 'certificates', title: 'Certificates', count: 0 },
  { key: 'system', title: 'System', count: 0 },
  { key: 'pagination', title: 'Pagination', count: 0 },
  { key: 'categories', title: 'Categories', count: 0 },
])

// Table headers
const headers: any[] = [
  { title: 'Key', key: 'key', sortable: true, width: '250px' },
  { title: 'Value', key: 'value', sortable: false, width: '200px' },
  { title: 'Type', key: 'value_type', sortable: true, width: '100px' },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Category', key: 'category', sortable: true, width: '130px' },
  { title: 'Editable', key: 'is_editable', sortable: true, width: '110px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '100px', align: 'end' },
]

// Form for editing
const settingForm = ref({
  value: '',
})

const formValid = ref(false)

// Computed
const filteredSettings = computed(() => {
  let filtered = allSettings.value

  // Filter by category
  if (selectedCategory.value !== 'all') {
    filtered = filtered.filter(s => s.category === selectedCategory.value)
  }

  // Filter by search query
  if (searchQuery.value.trim()) {
    const query = searchQuery.value.toLowerCase()
    filtered = filtered.filter(s =>
      s.key.toLowerCase().includes(query) ||
      s.description?.toLowerCase().includes(query) ||
      s.value?.toLowerCase().includes(query)
    )
  }

  return filtered
})

const loadSettings = async () => {
  loading.value = true
  try {
    const response = await systemSettingsApi.getAll({
      include_non_editable: true
    })
    
    settings.value = (response.data as any).data || response.data || {}
    
    // Flatten grouped settings for table view
    allSettings.value = []
    Object.entries(settings.value).forEach(([_category, categorySettings]) => {
      allSettings.value.push(...(categorySettings as any[]))
    })

    // Update category counts
    categories.value.forEach(cat => {
      if (cat.key === 'all') {
        cat.count = allSettings.value.length
      } else {
        cat.count = allSettings.value.filter(s => s.category === cat.key).length
      }
    })

  } catch (error) {
    console.error('Failed to load settings:', error)
    const err = error as any
    showError(err.response?.data?.error || 'Failed to load settings')
  } finally {
    loading.value = false
  }
}

const openEditDialog = (setting: any) => {
  if (!setting.is_editable) {
    showError('This setting is read-only and cannot be edited')
    return
  }

  editingSetting.value = setting
  settingForm.value = {
    value: formatValueForEdit(setting.value, setting.value_type),
  }
  showDialog.value = true
}

const formatValueForEdit = (value: any, type: any) => {
  if (type === 'json') {
    try {
      return JSON.stringify(JSON.parse(value), null, 2)
    } catch {
      return value
    }
  }
  return value
}

const formatValueForDisplay = (value: any, type: any) => {
  if (value === null || value === undefined) return ''
  
  if (type === 'bool') {
    return value === 'true' || value === true ? 'Yes' : 'No'
  }
  
  if (type === 'json') {
    try {
      const parsed = JSON.parse(value)
      return JSON.stringify(parsed, null, 2)
    } catch {
      return value
    }
  }
  
  // Truncate long strings for display
  const str = String(value)
  if (str.length > 50) {
    return str.substring(0, 47) + '...'
  }
  
  return str
}

const getInputType = (valueType: any) => {
  switch (valueType) {
    case 'int':
    case 'float':
      return 'number'
    case 'bool':
      return 'checkbox'
    default:
      return 'text'
  }
}

const saveSetting = async () => {
  if (!formValid.value || !editingSetting.value) return

  loading.value = true
  try {
    let valueToSend = settingForm.value.value

    // Parse JSON if needed
    if (editingSetting.value.value_type === 'json') {
      try {
        JSON.parse(valueToSend) // Validate JSON
      } catch (e) {
        showError('Invalid JSON format')
        loading.value = false
        return
      }
    }

    await systemSettingsApi.update(editingSetting.value.id, {
      value: valueToSend
    })
    
    showSuccess(`Setting "${editingSetting.value.key}" updated successfully`)
    await loadSettings()
    closeDialog()
  } catch (error) {
    console.error('Save failed:', error)
    const err = error as any
    showError(err.response?.data?.error || 'Failed to update setting')
  } finally {
    loading.value = false
  }
}

const clearCache = async () => {
  try {
    await systemSettingsApi.clearCache()
    showSuccess('Settings cache cleared successfully')
  } catch (error) {
    console.error('Clear cache failed:', error)
    showError('Failed to clear cache')
  }
}

const closeDialog = () => {
  showDialog.value = false
  editingSetting.value = null
  settingForm.value = { value: '' }
}

const showSuccess = (message: string) => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message: string) => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

const getValueTypeColor = (type: any) => {
  const colors: Record<string, string> = {
    string: 'primary',
    int: 'info',
    float: 'info',
    bool: 'success',
    json: 'warning'
  }
  return colors[type] || 'default'
}

const getCategoryColor = (category: any) => {
  const colors: Record<string, string> = {
    documents: 'primary',
    certificates: 'success',
    system: 'info',
    pagination: 'warning',
    categories: 'secondary'
  }
  return colors[category] || 'default'
}

onMounted(() => {
  loadSettings()
})
</script>

<template>
  <VRow>
    <VCol cols="12">
      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between">
          <div class="d-flex align-center gap-2">
            <VIcon icon="lucide:settings" />
            <span>System Settings</span>
          </div>
          
          <div class="d-flex gap-2">
            <VBtn
              color="warning"
              variant="tonal"
              prepend-icon="lucide:refresh-ccw"
              @click="clearCache"
              :loading="loading"
            >
              Clear Cache
            </VBtn>
            
            <VBtn
              color="primary"
              variant="tonal"
              prepend-icon="lucide:refresh-cw"
              @click="loadSettings"
              :loading="loading"
            >
              Refresh
            </VBtn>
          </div>
        </VCardTitle>

        <VCardText>
          <!-- Tabs -->
          <VTabs
            v-model="selectedCategory"
            bg-color="transparent"
            class="mb-4"
          >
            <VTab
              v-for="cat in categories"
              :key="cat.key"
              :value="cat.key"
            >
              {{ cat.title }}
              <VChip
                size="x-small"
                class="ml-2"
                :color="getCategoryColor(cat.key)"
              >
                {{ cat.count }}
              </VChip>
            </VTab>
          </VTabs>

          <!-- Search -->
          <VRow class="mb-4">
            <VCol cols="12" md="6">
              <VTextField
                v-model="searchQuery"
                prepend-inner-icon="lucide:search"
                label="Search settings..."
                placeholder="Search by key, value, or description"
                clearable
                hide-details
                density="compact"
              />
            </VCol>
          </VRow>

          <!-- Settings Table -->
          <VDataTable
            :headers="headers"
            :items="filteredSettings"
            :loading="loading"
            :items-per-page="50"
            item-value="id"
            class="elevation-1"
          >
            <!-- Key column -->
            <template #item.key="{ item }">
              <code class="text-primary">{{ item.key }}</code>
            </template>

            <!-- Value column -->
            <template #item.value="{ item }">
              <div class="text-truncate" style="max-width: 200px;">
                <VTooltip location="top">
                  <template #activator="{ props }">
                    <span v-bind="props">
                      {{ formatValueForDisplay(item.value, item.value_type) }}
                    </span>
                  </template>
                  <span>{{ item.value }}</span>
                </VTooltip>
              </div>
            </template>

            <!-- Type column -->
            <template #item.value_type="{ item }">
              <VChip
                size="small"
                :color="getValueTypeColor(item.value_type)"
              >
                {{ item.value_type }}
              </VChip>
            </template>

            <!-- Category column -->
            <template #item.category="{ item }">
              <VChip
                size="small"
                :color="getCategoryColor(item.category)"
              >
                {{ item.category }}
              </VChip>
            </template>

            <!-- Editable column -->
            <template #item.is_editable="{ item }">
              <VIcon
                :icon="item.is_editable ? 'lucide:pencil' : 'lucide:lock'"
                :color="item.is_editable ? 'success' : 'error'"
                size="small"
              />
            </template>

            <!-- Actions column -->
            <template #item.actions="{ item }">
              <VBtn
                icon="lucide:pencil"
                size="small"
                variant="text"
                :disabled="!item.is_editable"
                @click="openEditDialog(item)"
              />
            </template>
          </VDataTable>
        </VCardText>
      </VCard>
    </VCol>
  </VRow>

  <!-- Edit Dialog -->
  <VDialog
    v-model="showDialog"
    max-width="600"
  >
    <VCard>
      <VCardTitle>
        <span class="text-headline-medium">Edit Setting</span>
      </VCardTitle>

      <VCardText v-if="editingSetting">
        <VForm v-model="formValid">
          <VRow>
            <VCol cols="12">
              <VTextField
                :model-value="editingSetting.key"
                label="Key"
                readonly
                density="compact"
              />
            </VCol>

            <VCol cols="12">
              <VTextField
                :model-value="editingSetting.category"
                label="Category"
                readonly
                density="compact"
              />
            </VCol>

            <VCol cols="12">
              <VChip
                size="small"
                :color="getValueTypeColor(editingSetting.value_type)"
                class="mb-2"
              >
                Type: {{ editingSetting.value_type }}
              </VChip>
            </VCol>

            <VCol cols="12">
              <VTextarea
                v-if="editingSetting.value_type === 'json'"
                v-model="settingForm.value"
                label="Value (JSON)"
                :rules="[v => !!v || 'Value is required']"
                rows="8"
                auto-grow
              />
              
              <VCheckbox
                v-else-if="editingSetting.value_type === 'bool'"
                v-model="settingForm.value"
                label="Enabled"
                true-value="true"
                false-value="false"
              />
              
              <VTextField
                v-else
                v-model="settingForm.value"
                label="Value"
                :type="getInputType(editingSetting.value_type)"
                :rules="[v => v !== null && v !== undefined && v !== '' || 'Value is required']"
              />
            </VCol>

            <VCol cols="12">
              <VTextarea
                :model-value="editingSetting.description"
                label="Description"
                readonly
                rows="2"
                density="compact"
              />
            </VCol>
          </VRow>
        </VForm>
      </VCardText>

      <VCardActions>
        <VSpacer />
        <VBtn
          color="grey"
          variant="text"
          @click="closeDialog"
        >
          Cancel
        </VBtn>
        <VBtn
          color="primary"
          variant="elevated"
          :disabled="!formValid"
          :loading="loading"
          @click="saveSetting"
        >
          Save
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>

  <!-- Snackbar -->
  <VSnackbar
    v-model="snackbar"
    :color="snackbarColor"
    timeout="3000"
    location="top"
  >
    {{ snackbarMessage }}
  </VSnackbar>
</template>

<style scoped>
code {
  font-family: 'Courier New', monospace;
  font-size: 0.9em;
}

.text-truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>


