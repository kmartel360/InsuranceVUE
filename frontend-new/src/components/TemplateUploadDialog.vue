<script setup>
import { ref, computed, onMounted } from 'vue'
import { uploadTemplate } from '@/services/templateApi'
import { getCategories } from '@/services/documentApi'

const props = defineProps({
  modelValue: {
    type: Boolean,
    required: true,
  },
})

const emit = defineEmits(['update:modelValue', 'uploaded'])

const show = computed({
  get: () => props.modelValue,
  set: value => emit('update:modelValue', value),
})

// Form state
const selectedFile = ref(null)
const templateName = ref('')
const description = ref('')
const category = ref('')
const requiresPolicy = ref(true)
const showCoverages = ref(false)
const showCertificateHolder = ref(false)
const showNamedInsured = ref(false)
const dragging = ref(false)
const uploading = ref(false)
const loadingCategories = ref(false)
const error = ref('')
const extractedVariables = ref([])

// Categories - loaded from database
const categories = ref([])

// Load categories from database
onMounted(async () => {
  await loadCategories()
})

const loadCategories = async () => {
  try {
    loadingCategories.value = true
    const response = await getCategories() // Get all active categories
    
    categories.value = response.data.map(cat => ({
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

const isValidFile = file => {
  const extension = file.name.split('.').pop().toLowerCase()
  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    return `Only .docx files are allowed`
  }
  if (file.size > MAX_FILE_SIZE) {
    return `File size (${(file.size / 1024 / 1024).toFixed(2)}MB) exceeds 10MB limit`
  }

  return null
}

const handleFileSelect = event => {
  const file = event.target.files[0]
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

const handleDrop = event => {
  dragging.value = false
  const file = event.dataTransfer.files[0]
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

const handleDragOver = event => {
  event.preventDefault()
  dragging.value = true
}

const handleDragLeave = () => {
  dragging.value = false
}

const removeFile = () => {
  selectedFile.value = null
  error.value = ''
}

const handleUpload = async () => {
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
    const metadata = {
      name: templateName.value,
      description: description.value,
      category: category.value,
      requires_policy: requiresPolicy.value,
      show_coverages: showCoverages.value,
      show_certificate_holder: showCertificateHolder.value,
      show_named_insured: showNamedInsured.value,
    }

    const response = await uploadTemplate(selectedFile.value, metadata)
    
    extractedVariables.value = response.extracted_variables || []
    
    emit('uploaded', response.template)
    
    // Show success and redirect to field mapping
    setTimeout(() => {
      closeDialog()
    }, 2000)
  }
  catch (err) {
    error.value = err.response?.data?.message || err.message || 'Upload failed'
  }
  finally {
    uploading.value = false
  }
}

const closeDialog = () => {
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
  show.value = false
}

const formatFileSize = bytes => {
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
          <VIcon>mdi-close</VIcon>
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
              icon="mdi-check-circle"
            />
            <div>
              <div class="font-weight-medium">
                Template uploaded successfully!
              </div>
              <div class="text-caption">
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
            mdi-cloud-upload
          </VIcon>
          <div class="text-h6 mb-2">
            Drop .docx file here or click to browse
          </div>
          <div class="text-caption text-medium-emphasis mb-4">
            Maximum file size: 10MB
          </div>
          <VBtn
            color="primary"
            @click="$refs.fileInput.click()"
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
              mdi-file-word
            </VIcon>
            <div class="flex-grow-1">
              <div class="font-weight-medium">
                {{ selectedFile.name }}
              </div>
              <div class="text-caption text-medium-emphasis">
                {{ formatFileSize(selectedFile.size) }}
              </div>
            </div>
            <VBtn
              icon
              variant="text"
              size="small"
              @click="removeFile"
            >
              <VIcon>mdi-close</VIcon>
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
                :subtitle="item.raw.subtitle"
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

          <div class="text-subtitle-2 mb-3">
            <VIcon icon="ri-file-shield-line" class="me-2" size="20" />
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
