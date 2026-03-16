<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import type { Ref } from 'vue'
import type { Document, Policy, DocumentCategory } from '@/types'

interface Props {
  modelValue: boolean
  document: Document | null
  categories?: DocumentCategory[]
  policies?: Policy[]
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'save', data: UpdateData): void
}

interface UpdateData {
  document_category_id: number | null
  policy_id: number | null
  notes: string | null
}

const props = withDefaults(defineProps<Props>(), {
  document: null,
  categories: () => [],
  policies: () => [],
})

const emit = defineEmits<Emits>()

const localValue: Ref<boolean> = ref(props.modelValue)
const selectedCategory: Ref<number | null> = ref(null)
const selectedPolicy: Ref<number | string | null> = ref(null)
const notes: Ref<string> = ref('')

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

watch(() => props.modelValue, (newVal: boolean) => {
  localValue.value = newVal
  if (newVal && props.document) {
    // Populate form with current document values
    // Handle both category.id (nested) and document_category_id (direct)
    selectedCategory.value = props.document.category?.id || props.document.document_category_id
    selectedPolicy.value = props.document.policy_id || 'general'
    notes.value = props.document.notes || ''
  }
})

watch(localValue, (newVal: boolean) => {
  emit('update:modelValue', newVal)
})

const categoryOptions = computed(() => {
  return props.categories
    .filter((c: DocumentCategory) => c.is_active)
    .map((c: DocumentCategory) => ({ title: c.name, value: c.id }))
})

const policyOptions = computed(() => {
  return [
    { title: 'General (No Policy)', value: 'general' },
    ...props.policies.map((p: Policy) => ({
      title: `${p.policy_number} - ${p.policy_type}`,
      value: p.id,
    })),
  ]
})

const handleSave = (): void => {
  const updateData: UpdateData = {
    document_category_id: selectedCategory.value,
    policy_id: selectedPolicy.value === 'general' ? null : (selectedPolicy.value as number),
    notes: notes.value || null,
  }
  emit('save', updateData)
  localValue.value = false
}

const handleCancel = (): void => {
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
        <VIcon icon="lucide:pencil" class="me-2" />
        Edit Document
      </VCardTitle>

      <VCardText>
        <VRow>
          <!-- File name display (read-only) -->
          <VCol cols="12">
            <div class="mb-2">
              <div class="text-body-small text-disabled">File Name</div>
              <div class="d-flex align-center mt-1">
                <VIcon
                  :icon="getFileIcon(document?.filename || '')"
                  size="20"
                  class="me-2"
                />
                <span class="text-body-large">{{ document?.filename }}</span>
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
