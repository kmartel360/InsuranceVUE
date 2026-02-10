<script setup>
import { ref, watch, computed } from 'vue'
import documentApi from '@/services/documentApi'

const props = defineProps({
  modelValue: {
    type: Boolean,
    required: true,
  },
  customerCode: {
    type: String,
    required: true,
  },
  categories: {
    type: Array,
    default: () => [],
  },
  policies: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits(['update:modelValue', 'imported'])

const localValue = ref(props.modelValue)
const loading = ref(false)
const scanning = ref(false)
const untrackedFiles = ref([])
const selectedFiles = ref([])

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

watch(() => props.modelValue, async (newVal) => {
  localValue.value = newVal
  if (newVal) {
    await scanForFiles()
  }
})

watch(localValue, (newVal) => {
  emit('update:modelValue', newVal)
  if (!newVal) {
    // Reset state when closing
    untrackedFiles.value = []
    selectedFiles.value = []
  }
})

const categoryOptions = computed(() => {
  return props.categories
    .filter(c => c.is_active)
    .map(c => ({ title: c.name, value: c.id }))
})

const policyOptions = computed(() => {
  return [
    { title: 'General (No Policy)', value: null },
    ...props.policies.map(p => ({
      title: `${p.policy_number} - ${p.line_of_business}`,
      value: p.id,
    })),
  ]
})

const scanForFiles = async () => {
  scanning.value = true
  try {
    const response = await documentApi.scanClientDocuments(props.customerCode)
    untrackedFiles.value = response.files.map(file => ({
      ...file,
      selected: true, // Select all by default
      document_category_id: categoryOptions.value[0]?.value || null,
      policy_id: file.policy_id,
      notes: `Imported from filesystem on ${new Date().toLocaleDateString()}`,
    }))
    
    if (untrackedFiles.value.length === 0) {
      showInfo('No untracked files found')
    }
  } catch (error) {
    console.error('Scan failed:', error)
    showError('Failed to scan for documents')
  } finally {
    scanning.value = false
  }
}

const handleImport = async () => {
  const filesToImport = untrackedFiles.value.filter(f => f.selected)
  
  if (filesToImport.length === 0) {
    showError('Please select at least one file to import')
    return
  }
  
  // Validate all files have categories
  const missingCategory = filesToImport.some(f => !f.document_category_id)
  if (missingCategory) {
    showError('Please assign a category to all files')
    return
  }
  
  loading.value = true
  try {
    const response = await documentApi.importClientDocuments(props.customerCode, {
      files: filesToImport.map(f => ({
        file_path: f.file_path,
        filename: f.filename,
        document_category_id: f.document_category_id,
        policy_id: f.policy_id,
        notes: f.notes,
        mime_type: f.mime_type,
      })),
    })
    
    showSuccess(`Successfully imported ${response.imported} documents`)
    emit('imported')
    localValue.value = false
  } catch (error) {
    console.error('Import failed:', error)
    showError(error.response?.data?.error || 'Failed to import documents')
  } finally {
    loading.value = false
  }
}

const handleCancel = () => {
  localValue.value = false
}

const toggleAll = (value) => {
  untrackedFiles.value.forEach(f => f.selected = value)
}

const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

const showSuccess = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

const showInfo = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'info'
  snackbar.value = true
}
</script>

<template>
  <VDialog
    v-model="localValue"
    max-width="1000"
    persistent
    scrollable
  >
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div class="d-flex align-center">
          <VIcon icon="ri-folder-open-line" class="me-2" />
          Import Documents from Filesystem
        </div>
        <VBtn
          icon="ri-close-line"
          variant="text"
          size="small"
          @click="handleCancel"
        />
      </VCardTitle>

      <VDivider />

      <VCardText class="pa-0">
        <div v-if="scanning" class="text-center pa-8">
          <VProgressCircular
            indeterminate
            color="primary"
            size="48"
            class="mb-4"
          />
          <div class="text-body-1">Scanning for untracked files...</div>
        </div>

        <div v-else-if="untrackedFiles.length === 0" class="text-center pa-8">
          <VIcon
            icon="ri-file-check-line"
            size="64"
            color="success"
            class="mb-4"
          />
          <div class="text-h6 mb-2">All files are tracked</div>
          <div class="text-body-2 text-disabled">
            No manually saved documents found
          </div>
        </div>

        <div v-else>
          <!-- Toolbar -->
          <div class="pa-4 d-flex align-center justify-space-between">
            <div class="d-flex align-center gap-2">
              <VBtn
                size="small"
                variant="text"
                @click="toggleAll(true)"
              >
                Select All
              </VBtn>
              <VBtn
                size="small"
                variant="text"
                @click="toggleAll(false)"
              >
                Deselect All
              </VBtn>
            </div>
            <VChip
              :color="untrackedFiles.filter(f => f.selected).length > 0 ? 'primary' : 'default'"
              variant="tonal"
            >
              {{ untrackedFiles.filter(f => f.selected).length }} / {{ untrackedFiles.length }} selected
            </VChip>
          </div>

          <VDivider />

          <!-- File List -->
          <div style="max-height: 500px; overflow-y: auto;">
            <VList>
              <VListItem
                v-for="(file, index) in untrackedFiles"
                :key="index"
                class="px-4"
              >
                <template #prepend>
                  <VCheckbox
                    v-model="file.selected"
                    hide-details
                    density="compact"
                  />
                </template>

                <VListItemTitle class="d-flex align-center gap-2 mb-2">
                  <VIcon
                    :icon="getFileIcon(file.filename)"
                    size="20"
                  />
                  <span class="text-body-1">{{ file.filename }}</span>
                  <VChip
                    size="x-small"
                    variant="tonal"
                  >
                    {{ formatFileSize(file.file_size) }}
                  </VChip>
                </VListItemTitle>

                <VListItemSubtitle>
                  <VRow dense>
                    <VCol cols="12" md="4">
                      <VSelect
                        v-model="file.document_category_id"
                        label="Category *"
                        :items="categoryOptions"
                        item-title="title"
                        item-value="value"
                        density="compact"
                        hide-details
                        :disabled="!file.selected"
                      />
                    </VCol>
                    <VCol cols="12" md="4">
                      <VSelect
                        v-model="file.policy_id"
                        label="Policy"
                        :items="policyOptions"
                        item-title="title"
                        item-value="value"
                        density="compact"
                        hide-details
                        :disabled="!file.selected"
                      />
                    </VCol>
                    <VCol cols="12" md="4">
                      <VTextField
                        v-model="file.notes"
                        label="Notes"
                        density="compact"
                        hide-details
                        :disabled="!file.selected"
                      />
                    </VCol>
                  </VRow>
                </VListItemSubtitle>
              </VListItem>
            </VList>
          </div>
        </div>
      </VCardText>

      <VDivider />

      <VCardActions>
        <VSpacer />
        <VBtn
          variant="text"
          @click="handleCancel"
        >
          Cancel
        </VBtn>
        <VBtn
          color="primary"
          :disabled="untrackedFiles.filter(f => f.selected).length === 0 || loading"
          :loading="loading"
          @click="handleImport"
        >
          Import {{ untrackedFiles.filter(f => f.selected).length }} Files
        </VBtn>
      </VCardActions>
    </VCard>

    <!-- Snackbar -->
    <VSnackbar
      v-model="snackbar"
      :color="snackbarColor"
      :timeout="3000"
    >
      {{ snackbarMessage }}
    </VSnackbar>
  </VDialog>
</template>

<script>
// File icon helper
const getFileIcon = (filename) => {
  const ext = filename.split('.').pop().toLowerCase()
  const iconMap = {
    pdf: 'ri-file-pdf-line',
    doc: 'ri-file-word-line',
    docx: 'ri-file-word-line',
    xls: 'ri-file-excel-line',
    xlsx: 'ri-file-excel-line',
    jpg: 'ri-image-line',
    jpeg: 'ri-image-line',
    png: 'ri-image-line',
    gif: 'ri-image-line',
    bmp: 'ri-image-line',
    webp: 'ri-image-line',
    txt: 'ri-file-text-line',
    csv: 'ri-file-excel-line',
  }
  return iconMap[ext] || 'ri-file-line'
}

export { getFileIcon }
</script>
