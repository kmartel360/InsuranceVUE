<script setup lang="ts">
import { ref, computed } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import ActivityFieldsSection from '@/components/ActivityFieldsSection.vue'
import type { Policy, DocumentCategory } from '@/types'

interface Props {
  modelValue: boolean
  categories?: DocumentCategory[]
  policies?: Policy[]
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'upload', formData: FormData): void
}

interface FileEntry {
  file: File
  category: number | null
  policy: number | null
  notes: string
}

interface ActivityData {
  status: 'open' | 'closed'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  description: string
  follow_up_date: string | null
}

interface SelectOption {
  title: string
  value: number | null
}

const props = withDefaults(defineProps<Props>(), {
  categories: () => [],
  policies: () => [],
})

const emit = defineEmits<Emits>()

const show: ComputedRef<boolean> = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit('update:modelValue', value),
})

const fileEntries: Ref<FileEntry[]> = ref([])
const dragging: Ref<boolean> = ref(false)
const uploading: Ref<boolean> = ref(false)
const uploadProgress: Ref<number> = ref(0)
const uploadTotal: Ref<number> = ref(0)
const error: Ref<string> = ref('')

const activityData: Ref<ActivityData> = ref({
  status: 'closed',
  priority: 'low',
  description: '',
  follow_up_date: null,
})

const fileInput: Ref<HTMLInputElement | null> = ref(null)

// File validation
const ALLOWED_EXTENSIONS: string[] = ['pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv', 'odt', 'ods']
const MAX_FILE_SIZE: number = 10 * 1024 * 1024 // 10MB

const isValidFile = (file: File): string | null => {
  const extension = file.name.split('.').pop()?.toLowerCase()
  if (!extension || !ALLOWED_EXTENSIONS.includes(extension)) {
    return `File type .${extension || 'unknown'} is not allowed. Allowed types: ${ALLOWED_EXTENSIONS.join(', ')}`
  }
  if (file.size > MAX_FILE_SIZE) {
    return `File size (${(file.size / 1024 / 1024).toFixed(2)}MB) exceeds 10MB limit`
  }
  return null
}

const handleFileSelect = (event: Event): void => {
  const target = event.target as HTMLInputElement
  const files = target.files ? Array.from(target.files) : []
  if (files.length > 0) {
    const validFiles: FileEntry[] = []
    const errors: string[] = []
    
    files.forEach((file: File) => {
      const validationError = isValidFile(file)
      if (validationError) {
        errors.push(`${file.name}: ${validationError}`)
      } else {
        validFiles.push({
          file: file,
          category: null,
          policy: null,
          notes: '',
        })
      }
    })
    
    fileEntries.value = [...fileEntries.value, ...validFiles]
    error.value = errors.length > 0 ? errors.join('\n') : ''
  }
}

const handleDrop = (event: DragEvent): void => {
  dragging.value = false
  const files = event.dataTransfer?.files ? Array.from(event.dataTransfer.files) : []
  if (files.length > 0) {
    const validFiles: FileEntry[] = []
    const errors: string[] = []
    
    files.forEach((file: File) => {
      const validationError = isValidFile(file)
      if (validationError) {
        errors.push(`${file.name}: ${validationError}`)
      } else {
        validFiles.push({
          file: file,
          category: null,
          policy: null,
          notes: '',
        })
      }
    })
    
    fileEntries.value = [...fileEntries.value, ...validFiles]
    error.value = errors.length > 0 ? errors.join('\n') : ''
  }
}

const handleDragOver = (event: DragEvent): void => {
  event.preventDefault()
  dragging.value = true
}

const handleDragLeave = (): void => {
  dragging.value = false
}

const removeFile = (index: number): void => {
  fileEntries.value.splice(index, 1)
}

const handleUpload = async (): Promise<void> => {
  if (fileEntries.value.length === 0) {
    error.value = 'Please select at least one file'
    return
  }
  
  // Validate that all files have a category
  const missingCategories = fileEntries.value.filter((entry: FileEntry) => !entry.category)
  if (missingCategories.length > 0) {
    error.value = `Please select a category for all files (${missingCategories.length} missing)`
    return
  }

  uploading.value = true
  uploadProgress.value = 0
  uploadTotal.value = fileEntries.value.length
  error.value = ''

  try {
    // Upload files sequentially
    for (let i = 0; i < fileEntries.value.length; i++) {
      const entry = fileEntries.value[i]
      if (!entry) continue
      
      const formData = new FormData()
      formData.append('file', entry.file)
      formData.append('document_category_id', String(entry.category))
      if (entry.policy) {
        formData.append('policy_id', String(entry.policy))
      }
      if (entry.notes) {
        formData.append('notes', entry.notes)
      }

      // Add activity fields
      formData.append('activity_status', activityData.value.status)
      formData.append('activity_priority', activityData.value.priority)
      if (activityData.value.description) {
        formData.append('activity_description', activityData.value.description)
      }
      if (activityData.value.follow_up_date) {
        formData.append('activity_follow_up_date', activityData.value.follow_up_date)
      }

      await emit('upload', formData)
      uploadProgress.value = i + 1
    }
    
    closeDialog()
  } catch (err: any) {
    error.value = err.response?.data?.error || 'Upload failed'
  } finally {
    uploading.value = false
    uploadProgress.value = 0
    uploadTotal.value = 0
  }
}

const closeDialog = (): void => {
  fileEntries.value = []
  error.value = ''
  uploading.value = false
  uploadProgress.value = 0
  uploadTotal.value = 0
  emit('update:modelValue', false)
}

const policyOptions: ComputedRef<SelectOption[]> = computed(() => {
  return [
    { title: 'General (No Policy)', value: null },
    ...props.policies.map((p: Policy) => ({
      title: p.insurance_company 
        ? `${p.policy_number} - ${p.policy_type} (${p.insurance_company})`
        : `${p.policy_number} - ${p.policy_type}`,
      value: p.id,
    })),
  ]
})

const categoryOptions: ComputedRef<SelectOption[]> = computed(() => {
  return props.categories
    .filter((c: DocumentCategory) => c.is_active)
    .map((c: DocumentCategory) => ({
      title: c.name,
      value: c.id,
    }))
})

const allHaveCategories: ComputedRef<boolean> = computed(() => {
  return fileEntries.value.length > 0 && fileEntries.value.every((entry: FileEntry) => entry.category)
})
</script>

<template>
  <VDialog
    v-model="show"
    max-width="600"
    persistent
  >
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:upload-cloud" class="me-2" />
        Upload Document
      </VCardTitle>

      <VCardText>
        <VRow>
          <!-- File Drop Zone -->
          <VCol cols="12">
            <div
              class="file-drop-zone"
              :class="{ 'dragging': dragging }"
              @drop.prevent="handleDrop"
              @dragover.prevent="handleDragOver"
              @dragleave="handleDragLeave"
              @click="fileInput?.click()"
            >
              <VIcon
                icon="lucide:upload-cloud"
                size="48"
                class="mb-2"
                :color="dragging ? 'primary' : 'grey'"
              />
              <div class="text-headline-small mb-1">
                {{ fileEntries.length > 0 ? `${fileEntries.length} file${fileEntries.length > 1 ? 's' : ''} selected` : 'Drop files here or click to browse' }}
              </div>
              <div class="text-body-small text-disabled">
                Max 10MB per file - PDF, Images, Office docs, Text
              </div>
              <input
                ref="fileInput"
                type="file"
                multiple
                hidden
                @change="handleFileSelect"
              />
            </div>
          </VCol>

          <!-- Selected Files List with Individual Settings -->
          <VCol v-if="fileEntries.length > 0" cols="12">
            <div class="text-label-large font-weight-medium mb-3">
              Files to Upload ({{ fileEntries.length }})
            </div>
            
            <VExpansionPanels variant="accordion" multiple>
              <VExpansionPanel
                v-for="(entry, index) in fileEntries"
                :key="index"
              >
                <VExpansionPanelTitle>
                  <div class="d-flex align-center" style="width: 100%;">
                    <VIcon 
                      icon="lucide:file" 
                      size="20" 
                      class="me-2"
                      :color="entry.category ? 'success' : 'grey'"
                    />
                    <div class="flex-grow-1">
                      <div class="font-weight-medium">{{ entry.file.name }}</div>
                      <div class="text-body-small text-disabled">
                        {{ (entry.file.size / 1024).toFixed(1) }} KB
                        <template v-if="entry.category">
                          • {{ categoryOptions.find(c => c.value === entry.category)?.title }}
                        </template>
                        <template v-else>
                          <span class="text-error"> • Category required</span>
                        </template>
                      </div>
                    </div>
                    <VBtn
                      icon
                      size="x-small"
                      variant="text"
                      color="error"
                      @click.stop="removeFile(index)"
                    >
                      <VIcon icon="lucide:x" size="16" />
                    </VBtn>
                  </div>
                </VExpansionPanelTitle>
                
                <VExpansionPanelText>
                  <VRow density="compact">
                    <VCol cols="12">
                      <VSelect
                        v-model="entry.category"
                        label="Category *"
                        :items="categoryOptions"
                        item-title="title"
                        item-value="value"
                        density="compact"
                        :error="!entry.category"
                        required
                      />
                    </VCol>
                    <VCol cols="12">
                      <VSelect
                        v-model="entry.policy"
                        label="Associated Policy"
                        :items="policyOptions"
                        item-title="title"
                        item-value="value"
                        density="compact"
                        hint="Leave as 'General' if not policy-specific"
                        persistent-hint
                      />
                    </VCol>
                    <VCol cols="12">
                      <VTextarea
                        v-model="entry.notes"
                        label="Notes (Optional)"
                        placeholder="Add notes for this file..."
                        rows="2"
                        density="compact"
                      />
                    </VCol>
                  </VRow>
                </VExpansionPanelText>
              </VExpansionPanel>
            </VExpansionPanels>
          </VCol>

          <!-- Upload Progress -->
          <VCol v-if="uploading" cols="12">
            <VProgressLinear
              :model-value="(uploadProgress / uploadTotal) * 100"
              color="primary"
              height="8"
              rounded
            />
            <div class="text-center text-body-small mt-2">
              Uploading {{ uploadProgress }} of {{ uploadTotal }} files...
            </div>
          </VCol>

          <!-- Error Message -->
          <VCol v-if="error" cols="12">
            <VAlert
              type="error"
              variant="tonal"
              closable
              @click:close="error = ''"
            >
              {{ error }}
            </VAlert>
          </VCol>
        </VRow>

        <!-- Activity Fields -->
        <div class="mt-4">
          <ActivityFieldsSection v-model="activityData" />
        </div>
      </VCardText>

      <VCardActions>
        <VSpacer />
        <VBtn
          variant="text"
          @click="closeDialog"
          :disabled="uploading"
        >
          Cancel
        </VBtn>
        <VBtn
          color="primary"
          @click="handleUpload"
          :loading="uploading"
          :disabled="fileEntries.length === 0 || !allHaveCategories"
        >
          Upload {{ fileEntries.length > 1 ? `${fileEntries.length} Files` : '' }}
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
.file-drop-zone {
  border: 2px dashed rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 8px;
  padding: 40px 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s ease;
  background-color: rgba(var(--v-theme-surface), 0.5);
}

.file-drop-zone:hover {
  border-color: rgb(var(--v-theme-primary));
  background-color: rgba(var(--v-theme-primary), 0.05);
}

.file-drop-zone.dragging {
  border-color: rgb(var(--v-theme-primary));
  background-color: rgba(var(--v-theme-primary), 0.1);
  border-width: 3px;
}
</style>
