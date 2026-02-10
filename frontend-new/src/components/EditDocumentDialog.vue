<script setup>
import { ref, watch, computed } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    required: true,
  },
  document: {
    type: Object,
    default: null,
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

const emit = defineEmits(['update:modelValue', 'save'])

const localValue = ref(props.modelValue)
const selectedCategory = ref(null)
const selectedPolicy = ref(null)
const notes = ref('')

watch(() => props.modelValue, (newVal) => {
  localValue.value = newVal
  if (newVal && props.document) {
    // Populate form with current document values
    // Handle both category.id (nested) and document_category_id (direct)
    selectedCategory.value = props.document.category?.id || props.document.document_category_id
    selectedPolicy.value = props.document.policy_id || 'general'
    notes.value = props.document.notes || ''
  }
})

watch(localValue, (newVal) => {
  emit('update:modelValue', newVal)
})

const categoryOptions = computed(() => {
  return props.categories
    .filter(c => c.is_active)
    .map(c => ({ title: c.name, value: c.id }))
})

const policyOptions = computed(() => {
  return [
    { title: 'General (No Policy)', value: 'general' },
    ...props.policies.map(p => ({
      title: `${p.policy_number} - ${p.line_of_business}`,
      value: p.id,
    })),
  ]
})

const handleSave = () => {
  const updateData = {
    document_category_id: selectedCategory.value,
    policy_id: selectedPolicy.value === 'general' ? null : selectedPolicy.value,
    notes: notes.value || null,
  }
  emit('save', updateData)
  localValue.value = false
}

const handleCancel = () => {
  localValue.value = false
}
</script>

<template>
  <VDialog
    v-model="localValue"
    max-width="600"
    persistent
  >
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="ri-edit-line" class="me-2" />
        Edit Document
      </VCardTitle>

      <VCardText>
        <VRow>
          <!-- File name display (read-only) -->
          <VCol cols="12">
            <div class="mb-2">
              <div class="text-caption text-disabled">File Name</div>
              <div class="d-flex align-center mt-1">
                <VIcon
                  :icon="getFileIcon(document?.filename || '')"
                  size="20"
                  class="me-2"
                />
                <span class="text-body-1">{{ document?.filename }}</span>
              </div>
            </div>
          </VCol>

          <!-- Category selector -->
          <VCol cols="12">
            <VSelect
              v-model="selectedCategory"
              label="Category *"
              :items="categoryOptions"
              item-title="title"
              item-value="value"
              density="compact"
              :rules="[v => !!v || 'Category is required']"
            />
          </VCol>

          <!-- Policy selector -->
          <VCol cols="12">
            <VSelect
              v-model="selectedPolicy"
              label="Policy"
              :items="policyOptions"
              item-title="title"
              item-value="value"
              density="compact"
            />
          </VCol>

          <!-- Notes textarea -->
          <VCol cols="12">
            <VTextarea
              v-model="notes"
              label="Notes"
              rows="3"
              density="compact"
              counter="500"
              :rules="[v => !v || v.length <= 500 || 'Notes must be less than 500 characters']"
            />
          </VCol>
        </VRow>
      </VCardText>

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
          :disabled="!selectedCategory"
          @click="handleSave"
        >
          Save Changes
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<script>
// File icon helper (same as DocumentsTab)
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
