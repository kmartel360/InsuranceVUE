<script setup lang="ts">
import { ref, computed, onMounted, type Ref, type ComputedRef } from 'vue'
import { uploadTemplate } from '@/services/templateApi'
import { getCategories } from '@/services/documentApi'
import type { DocumentCategory } from '@/types'

interface Props {
  modelValue: boolean
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'upload-complete', template: UploadedTemplate): void
}

interface CategoryOption {
  value: string
  title: string
  subtitle?: string
  type?: string
  requiresPolicy?: boolean
}

interface UploadMetadata {
  name: string
  description: string
  category: string
  requires_policy: boolean
  show_coverages: boolean
  show_certificate_holder: boolean
  show_named_insured: boolean
}

interface UploadedTemplate {
  id: number
  name: string
  description?: string
  category?: string
  file_path: string
  requires_policy: boolean
  show_coverages?: boolean
  show_certificate_holder?: boolean
  show_named_insured?: boolean
  is_active: boolean
  created_at: string
  updated_at: string
}

interface UploadResponse {
  template: UploadedTemplate
  extracted_variables?: string[]
}

const props = defineProps<Props>()

const emit = defineEmits<Emits>()

const show: ComputedRef<boolean> = computed({
  get: (): boolean => props.modelValue,
  set: (value: boolean): void => emit('update:modelValue', value),
})

// Form state
const selectedFile: Ref<File | null> = ref(null)
const templateName: Ref<string> = ref('')
const description: Ref<string> = ref('')
const category: Ref<string> = ref('')
const requiresPolicy: Ref<boolean> = ref(true)
const showCoverages: Ref<boolean> = ref(false)
const showCertificateHolder: Ref<boolean> = ref(false)
const showNamedInsured: Ref<boolean> = ref(false)
const dragging: Ref<boolean> = ref(false)
const uploading: Ref<boolean> = ref(false)
const loadingCategories: Ref<boolean> = ref(false)
const error: Ref<string> = ref('')
const extractedVariables: Ref<string[]> = ref([])

// Categories - loaded from database
const categories: Ref<CategoryOption[]> = ref([])
const fileInput: Ref<HTMLInputElement | null> = ref(null)

// Load categories from database
onMounted(async () => {
  await loadCategories()
})

const loadCategories = async (): Promise<void> => {
  try {
    loadingCategories.value = true
    const response = await getCategories() // Get all active categories
    
    // Handle both direct array and wrapped response
    const responseData = (response as any).data || response
    const categoriesArray = Array.isArray(responseData) ? responseData : []
    
    categories.value = categoriesArray.map((cat: DocumentCategory) => ({
      value: cat.name,
      title: cat.name,
      subtitle: cat.description,
      type: cat.category_type,
      requiresPolicy: cat.requires_policy,
    }))
  } catch (err) {
    console.error('Failed to load categories:', err)
    error.value = 'Failed to load document categories'
  } finally {
    loadingCategories.value = false
  }
}

// File validation
const ALLOWED_EXTENSIONS = ['docx']
const MAX_FILE_SIZE = 10 * 1024 * 1024 // 10MB

const isValidFile = (file: File): string | null => {
  const extension = file.name.split('.').pop()?.toLowerCase() || ''
  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    return `Only .docx files are allowed`
  }
  if (file.size > MAX_FILE_SIZE) {
    return `File size (${(file.size / 1024 / 1024).toFixed(2)}MB) exceeds 10MB limit`
  }

  return null
}

const handleFileSelect = (event: Event): void => {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) {
    const validationError = isValidFile(file)
    if (validationError) {
      error.value = validationError
      selectedFile.value = null
    } else {
      selectedFile.value = file
      error.value = ''
      // Auto-fill template name from filename
      if (!templateName.value) {
        templateName.value = file.name.replace(/\.docx$/i, '')
      }
    }
  }
}

const handleDrop = (event: DragEvent): void => {
  dragging.value = false
  const file = event.dataTransfer?.files[0]
  if (file) {
    const validationError = isValidFile(file)
    if (validationError) {
      error.value = validationError
      selectedFile.value = null
    } else {
      selectedFile.value = file
      error.value = ''
      if (!templateName.value) {
        templateName.value = file.name.replace(/\.docx$/i, '')
      }
    }
  }
}

const handleDragOver = (event: DragEvent): void => {
  event.preventDefault()
  dragging.value = true
}

const handleDragLeave = (): void => {
  dragging.value = false
}

const removeFile = (): void => {
  selectedFile.value = null
  error.value = ''
}

const openFileDialog = (): void => {
  fileInput.value?.click()
}

const handleUpload = async (): Promise<void> => {
  if (!selectedFile.value) {
    error.value = 'Please select a file'

    return
  }
  if (!templateName.value) {
    error.value = 'Please enter a template name'

    return
  }
  if (!category.value) {
    error.value = 'Please select a category'

    return
  }

  uploading.value = true
  error.value = ''

  try {
    const metadata: UploadMetadata = {
      name: templateName.value,
      description: description.value,
      category: category.value,
      requires_policy: requiresPolicy.value,
      show_coverages: showCoverages.value,
      show_certificate_holder: showCertificateHolder.value,
      show_named_insured: showNamedInsured.value,
    }

    const response = await uploadTemplate(selectedFile.value, metadata) as unknown as UploadResponse
    
    extractedVariables.value = response.extracted_variables || []
    
    // Close dialog and emit event to open field mapping
    closeDialog()
    emit('upload-complete', response.template)
  }
  catch (err) {
    const error_obj = err as { response?: { data?: { message?: string } }; message?: string }
    error.value = error_obj.response?.data?.message || error_obj.message || 'Upload failed'
  }
  finally {
    uploading.value = false
  }
}

const closeDialog = (): void => {
  selectedFile.value = null
  templateName.value = ''
  description.value = ''
  category.value = ''
  requiresPolicy.value = true
  showCoverages.value = false
  showCertificateHolder.value = false
  showNamedInsured.value = false
  error.value = ''
  extractedVariables.value = []
  emit('update:modelValue', false)
}

const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))

  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`
}
</script>

<template>
  <VDialog
    v-model="show"
    max-width="800"
  >
    <VCard>
      <VCardTitle class="d-flex justify-space-between align-center">
        <span>Upload Document Template</span>
        <VBtn
          icon
          variant="text"
          @click="closeDialog"
        >
          <VIcon>lucide:x</VIcon>
        </VBtn>
      </VCardTitle>

      <VCardText>
        <!-- Success Message -->
        <VAlert
          v-if="extractedVariables.length > 0"
          type="success"
          variant="tonal"
          class="mb-4"
        >
          <div class="d-flex align-center">
            <VIcon
              class="me-2"
              icon="lucide:check-circle"
            />
            <div>
              <div class="font-weight-medium">
                Template uploaded successfully!
              </div>
              <div class="text-body-small">
                Extracted {{ extractedVariables.length }} variables. Redirecting to field mapping...
              </div>
            </div>
          </div>
        </VAlert>

        <!-- Error Message -->
        <VAlert
          v-if="error"
          type="error"
          variant="tonal"
          class="mb-4"
          closable
          @click:close="error = ''"
        >
          {{ error }}
        </VAlert>

        <!-- File Upload Area -->
        <div
          v-if="!selectedFile && !extractedVariables.length"
          class="file-drop-zone mb-4"
          :class="{ 'dragging': dragging }"
          @drop.prevent="handleDrop"
          @dragover.prevent="handleDragOver"
          @dragleave="handleDragLeave"
        >
          <VIcon
            size="48"
            color="primary"
            class="mb-2"
          >
            lucide:cloud
          </VIcon>
          <div class="text-headline-small mb-2">
            Drop .docx file here or click to browse
          </div>
          <div class="text-body-small text-medium-emphasis mb-4">
            Maximum file size: 10MB
          </div>
          <VBtn
            color="primary"
            @click="openFileDialog"
          >
            Select File
          </VBtn>
          <input
            ref="fileInput"
            type="file"
            accept=".docx"
            hidden
            @change="handleFileSelect"
          >
        </div>

        <!-- Selected File Display -->
        <VCard
          v-if="selectedFile && !extractedVariables.length"
          variant="tonal"
          class="mb-4"
        >
          <VCardText class="d-flex align-center">
            <VIcon
              size="40"
              color="primary"
              class="me-3"
            >
              lucide:file-type-2
            </VIcon>
            <div class="flex-grow-1">
              <div class="font-weight-medium">
                {{ selectedFile.name }}
              </div>
              <div class="text-body-small text-medium-emphasis">
                {{ formatFileSize(selectedFile.size) }}
              </div>
            </div>
            <VBtn
              icon
              variant="text"
              size="small"
              @click="removeFile"
            >
              <VIcon>lucide:x</VIcon>
            </VBtn>
          </VCardText>
        </VCard>

        <!-- Metadata Form -->
        <div v-if="selectedFile && !extractedVariables.length">
          <VTextField
            v-model="templateName"
            label="Template Name"
            placeholder="e.g., Commercial Certificate of Liability"
            :rules="[v => !!v || 'Template name is required']"
            required
            class="mb-4"
          />

          <VTextarea
            v-model="description"
            label="Description"
            placeholder="Describe what this template is used for..."
            rows="2"
            class="mb-4"
          />

          <VSelect
            v-model="category"
            label="Category"
            :items="categories"
            item-title="title"
            item-value="value"
            placeholder="Select a category"
            :rules="[v => !!v || 'Category is required']"
            :loading="loadingCategories"
            :disabled="loadingCategories"
            required
            class="mb-4"
          >
            <template #item="{ props: itemProps, item }">
              <VListItem
                v-bind="itemProps"
                :subtitle="item.subtitle"
              />
            </template>
          </VSelect>

          <VCheckbox
            v-model="requiresPolicy"
            label="Requires Policy"
            hint="Enable if this template needs a policy to generate documents"
            persistent-hint
            class="mb-2"
          />

          <VDivider class="my-4" />

          <div class="text-label-large mb-3">
            <VIcon icon="lucide:file-lock" class="me-2" size="20" />
            Certificate Options
            <VChip size="x-small" class="ms-2" variant="outlined">Optional</VChip>
          </div>

          <VCheckbox
            v-model="showCertificateHolder"
            label="Show Certificate Holder"
            hint="Display certificate holder search field during generation"
            persistent-hint
            density="compact"
            class="mb-2"
          />

          <VCheckbox
            v-model="showNamedInsured"
            label="Show Named Insured"
            hint="Display named insured search field during generation"
            persistent-hint
            density="compact"
            class="mb-2"
          />

          <VCheckbox
            v-model="showCoverages"
            label="Show Commercial Coverages"
            hint="Display commercial coverage details during generation (requires policy)"
            persistent-hint
            density="compact"
          />
        </div>
      </VCardText>

      <VCardActions v-if="!extractedVariables.length">
        <VSpacer />
        <VBtn
          variant="text"
          @click="closeDialog"
        >
          Cancel
        </VBtn>
        <VBtn
          color="primary"
          :loading="uploading"
          :disabled="!selectedFile || !templateName || !category"
          @click="handleUpload"
        >
          Upload Template
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
.file-drop-zone {
  border: 2px dashed rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 8px;
  padding: 48px 24px;
  text-align: center;
  transition: all 0.2s;
  cursor: pointer;
}

.file-drop-zone:hover {
  border-color: rgb(var(--v-theme-primary));
  background-color: rgba(var(--v-theme-primary), 0.04);
}

.file-drop-zone.dragging {
  border-color: rgb(var(--v-theme-primary));
  background-color: rgba(var(--v-theme-primary), 0.08);
  transform: scale(1.02);
}
</style>
