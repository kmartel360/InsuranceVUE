<script setup lang="ts">
import { ref, watch, computed, type Ref, type ComputedRef } from 'vue'
import documentApi from '@/services/documentApi'
import type { DocumentCategory, Policy } from '@/types'

interface Props {
  modelValue: boolean
  customerCode: string
  categories: DocumentCategory[]
  policies: Policy[]
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'imported'): void
}

interface ScannedFile {
  filename: string
  file_path: string
  file_size: number
  mime_type?: string
  policy_id?: number | null
}

interface UntrackedFile extends ScannedFile {
  selected: boolean
  document_category_id: number | null
  notes: string
}

interface CategoryOption {
  title: string
  value: number
}

interface PolicyOption {
  title: string
  value: number | null
}

const props = withDefaults(defineProps<Props>(), {
  categories: () => [],
  policies: () => [],
})

const emit = defineEmits<Emits>()

const localValue: Ref<boolean> = ref(props.modelValue)
const loading: Ref<boolean> = ref(false)
const scanning: Ref<boolean> = ref(false)
const untrackedFiles: Ref<UntrackedFile[]> = ref([])
const selectedFiles: Ref<UntrackedFile[]> = ref([])

// Snackbar
const snackbar: Ref<boolean> = ref(false)
const snackbarMessage: Ref<string> = ref('')
const snackbarColor: Ref<string> = ref('success')

watch(() => props.modelValue, async (newVal: boolean) => {
  localValue.value = newVal
  if (newVal) {
    await scanForFiles()
  }
})

watch(localValue, (newVal: boolean) => {
  emit('update:modelValue', newVal)
  if (!newVal) {
    // Reset state when closing
    untrackedFiles.value = []
    selectedFiles.value = []
  }
})

const categoryOptions: ComputedRef<CategoryOption[]> = computed(() => {
  return props.categories
    .filter(c => c.is_active)
    .map(c => ({ title: c.name, value: c.id }))
})

const policyOptions: ComputedRef<PolicyOption[]> = computed(() => {
  return [
    { title: 'General (No Policy)', value: null },
    ...props.policies.map(p => ({
      title: p.insurance_company 
        ? `${p.policy_number} - ${p.policy_type} (${p.insurance_company})`
        : `${p.policy_number} - ${p.policy_type}`,
      value: p.id,
    })),
  ]
})

const scanForFiles = async (): Promise<void> => {
  scanning.value = true
  try {
    const response = await documentApi.scanClientDocuments(props.customerCode)
    const files = response.files || []
    untrackedFiles.value = files.map((file: any) => ({
      filename: file.filename,
      file_path: file.file_path || '',
      file_size: file.file_size || 0,
      mime_type: file.mime_type,
      policy_id: file.policy_id, // Preserve policy_id from scan
      selected: true, // Select all by default
      document_category_id: categoryOptions.value[0]?.value || null,
      notes: '', // Leave notes blank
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

const handleImport = async (): Promise<void> => {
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
        document_category_id: f.document_category_id || undefined,
        policy_id: f.policy_id || undefined,
        notes: f.notes,
        mime_type: f.mime_type,
      })),
    })
    
    showSuccess(`Successfully imported ${response.imported} documents`)
    emit('imported')
    localValue.value = false
  } catch (error) {
    console.error('Import failed:', error)
    const err = error as { response?: { data?: { error?: string } } }
    showError(err.response?.data?.error || 'Failed to import documents')
  } finally {
    loading.value = false
  }
}

const handleCancel = (): void => {
  localValue.value = false
}

const toggleAll = (value: boolean): void => {
  untrackedFiles.value.forEach(f => f.selected = value)
}

const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

const showSuccess = (message: string): void => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message: string): void => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

const showInfo = (message: string): void => {
  snackbarMessage.value = message
  snackbarColor.value = 'info'
  snackbar.value = true
}

// File icon helper
const getFileIcon = (filename: string): string => {
  const ext = filename.split('.').pop()?.toLowerCase() || ''
  const iconMap: Record<string, string> = {
    pdf: 'lucide:file-type',
    doc: 'lucide:file-type-2',
    docx: 'lucide:file-type-2',
    xls: 'lucide:file-spreadsheet',
    xlsx: 'lucide:file-spreadsheet',
    jpg: 'lucide:image',
    jpeg: 'lucide:image',
    png: 'lucide:image',
    gif: 'lucide:image',
    bmp: 'lucide:image',
    webp: 'lucide:image',
    txt: 'lucide:file-text',
    csv: 'lucide:file-spreadsheet',
  }
  return iconMap[ext] || 'lucide:file'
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
          <VIcon icon="lucide:folder-open" class="me-2" />
          Import Documents from Filesystem
        </div>
        <VBtn
          icon="lucide:x"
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
          <div class="text-body-large">Scanning for untracked files...</div>
        </div>

        <div v-else-if="untrackedFiles.length === 0" class="text-center pa-8">
          <VIcon
            icon="lucide:file-check"
            size="64"
            color="success"
            class="mb-4"
          />
          <div class="text-headline-small mb-2">All files are tracked</div>
          <div class="text-body-medium text-disabled">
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
                  <span class="text-body-large">{{ file.filename }}</span>
                  <VChip
                    size="x-small"
                    variant="tonal"
                  >
                    {{ formatFileSize(file.file_size) }}
                  </VChip>
                </VListItemTitle>

                <VListItemSubtitle>
                  <VRow density="compact">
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
