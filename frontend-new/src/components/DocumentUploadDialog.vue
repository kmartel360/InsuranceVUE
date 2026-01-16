<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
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

const emit = defineEmits(['update:modelValue', 'upload'])

const show = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const selectedFile = ref(null)
const selectedCategory = ref(null)
const selectedPolicy = ref(null)
const notes = ref('')
const dragging = ref(false)
const uploading = ref(false)
const error = ref('')

// File validation
const ALLOWED_EXTENSIONS = ['pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv', 'odt', 'ods']
const MAX_FILE_SIZE = 10 * 1024 * 1024 // 10MB

const isValidFile = (file) => {
  const extension = file.name.split('.').pop().toLowerCase()
  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    return `File type .${extension} is not allowed. Allowed types: ${ALLOWED_EXTENSIONS.join(', ')}`
  }
  if (file.size > MAX_FILE_SIZE) {
    return `File size (${(file.size / 1024 / 1024).toFixed(2)}MB) exceeds 10MB limit`
  }
  return null
}

const handleFileSelect = (event) => {
  const file = event.target.files[0]
  if (file) {
    const validationError = isValidFile(file)
    if (validationError) {
      error.value = validationError
      selectedFile.value = null
    } else {
      selectedFile.value = file
      error.value = ''
    }
  }
}

const handleDrop = (event) => {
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
    }
  }
}

const handleDragOver = (event) => {
  event.preventDefault()
  dragging.value = true
}

const handleDragLeave = () => {
  dragging.value = false
}

const handleUpload = async () => {
  if (!selectedFile.value) {
    error.value = 'Please select a file'
    return
  }
  if (!selectedCategory.value) {
    error.value = 'Please select a category'
    return
  }

  uploading.value = true
  error.value = ''

  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    formData.append('category_id', selectedCategory.value)
    if (selectedPolicy.value) {
      formData.append('policy_id', selectedPolicy.value)
    }
    if (notes.value) {
      formData.append('notes', notes.value)
    }

    emit('upload', formData)
    closeDialog()
  } catch (err) {
    error.value = err.response?.data?.error || 'Upload failed'
  } finally {
    uploading.value = false
  }
}

const closeDialog = () => {
  selectedFile.value = null
  selectedCategory.value = null
  selectedPolicy.value = null
  notes.value = ''
  error.value = ''
  uploading.value = false
  show.value = false
}

const policyOptions = computed(() => {
  return [
    { title: 'General (No Policy)', value: null },
    ...props.policies.map(p => ({
      title: `${p.policy_number} - ${p.line_of_business}`,
      value: p.id,
    })),
  ]
})

const categoryOptions = computed(() => {
  return props.categories
    .filter(c => c.is_active)
    .map(c => ({
      title: c.name,
      value: c.id,
    }))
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
        <VIcon icon="ri-upload-cloud-line" class="me-2" />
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
              @click="$refs.fileInput.click()"
            >
              <VIcon
                icon="ri-upload-cloud-2-line"
                size="48"
                class="mb-2"
                :color="dragging ? 'primary' : 'grey'"
              />
              <div class="text-h6 mb-1">
                {{ selectedFile ? selectedFile.name : 'Drop file here or click to browse' }}
              </div>
              <div class="text-caption text-disabled">
                Max 10MB - PDF, Images, Office docs, Text
              </div>
              <input
                ref="fileInput"
                type="file"
                hidden
                @change="handleFileSelect"
              />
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

          <!-- Category Selector -->
          <VCol cols="12">
            <VSelect
              v-model="selectedCategory"
              label="Category *"
              :items="categoryOptions"
              item-title="title"
              item-value="value"
              required
            />
          </VCol>

          <!-- Policy Selector -->
          <VCol cols="12">
            <VSelect
              v-model="selectedPolicy"
              label="Associated Policy"
              :items="policyOptions"
              item-title="title"
              item-value="value"
              hint="Leave as 'General' if document applies to all policies or none specifically"
              persistent-hint
            />
          </VCol>

          <!-- Notes -->
          <VCol cols="12">
            <VTextarea
              v-model="notes"
              label="Notes (Optional)"
              placeholder="Add any notes about this document..."
              rows="3"
            />
          </VCol>
        </VRow>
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
          :disabled="!selectedFile || !selectedCategory"
        >
          Upload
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
