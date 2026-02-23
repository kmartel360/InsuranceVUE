<template>
  <v-dialog v-model="dialog" max-width="800" persistent>
    <v-card>
      <v-card-title class="d-flex align-center">
        <v-icon icon="lucide:file-text" class="mr-2"></v-icon>
        Merge Documents
      </v-card-title>

      <v-divider></v-divider>

      <v-card-text>
        <v-stepper v-model="step" flat>
          <!-- Step 1: Select Documents -->
          <v-stepper-header>
            <v-stepper-item :value="1" title="Select Documents"></v-stepper-item>
            <v-divider></v-divider>
            <v-stepper-item :value="2" title="Order & Name"></v-stepper-item>
          </v-stepper-header>

          <v-stepper-window>
            <!-- Step 1: Document Selection -->
            <v-stepper-window-item :value="1">
              <v-alert
                v-if="availableDocs.length === 0"
                type="info"
                variant="tonal"
                class="mb-4"
              >
                No documents available for this client.
              </v-alert>

              <v-alert
                v-else
                type="info"
                variant="tonal"
                class="mb-4"
              >
                Select at least 2 documents to merge. Supported formats: PDF, JPG, PNG, DOCX. All documents will be converted to PDF and merged.
              </v-alert>

              <v-list density="compact">
                <v-list-item
                  v-for="doc in availableDocs"
                  :key="doc.id"
                  :value="doc.id"
                >
                  <template #prepend>
                    <v-checkbox-btn
                      :model-value="selectedDocuments.includes(doc.id)"
                      @update:model-value="toggleDocument(doc.id)"
                      color="primary"
                    ></v-checkbox-btn>
                  </template>

                  <v-list-item-title>
                    <v-icon 
                      :icon="getDocumentIcon(doc)"
                      size="small" 
                      class="mr-2" 
                      :color="getDocumentIconColor(doc)"
                    ></v-icon>
                    {{ doc.filename }}
                  </v-list-item-title>

                  <v-list-item-subtitle>
                    {{ formatFileSize(doc.file_size) }} • 
                    {{ doc.category?.name || 'Uncategorized' }} •
                    {{ formatDate(doc.uploaded_at) }}
                  </v-list-item-subtitle>
                </v-list-item>
              </v-list>
            </v-stepper-window-item>

            <!-- Step 2: Order & Name -->
            <v-stepper-window-item :value="2">
              <v-alert type="info" variant="tonal" class="mb-4">
                Drag to reorder documents. The documents will be merged in this order.
              </v-alert>

              <v-text-field
                v-model="outputFilename"
                label="Merged Document Name"
                hint="Enter a name for the merged PDF (without .pdf extension)"
                persistent-hint
                variant="outlined"
                density="comfortable"
                class="mb-4"
                :rules="[v => !!v || 'Filename is required']"
              ></v-text-field>

              <v-select
                v-model="selectedPolicyId"
                :items="policies"
                item-title="policy_number"
                item-value="id"
                label="Attach to Policy (Optional)"
                variant="outlined"
                density="comfortable"
                class="mb-4"
                clearable
                hint="Select a policy to attach this merged document to"
                persistent-hint
              >
                <template #item="{ props: itemProps, item }">
                  <v-list-item v-bind="itemProps">
                    <v-list-item-title>{{ item.raw.policy_number }}</v-list-item-title>
                    <v-list-item-subtitle>
                      {{ item.raw.insurance_company?.name || 'Unknown Company' }} - 
                      {{ item.raw.policy_type?.name || 'Unknown Type' }}
                    </v-list-item-subtitle>
                  </v-list-item>
                </template>
              </v-select>

              <v-textarea
                v-model="notes"
                label="Notes (Optional)"
                variant="outlined"
                density="comfortable"
                rows="2"
                class="mb-4"
              ></v-textarea>

              <v-card variant="outlined">
                <v-card-subtitle>Document Order</v-card-subtitle>
                <v-divider></v-divider>
                
                <draggable
                  v-model="orderedDocuments"
                  item-key="id"
                  handle=".drag-handle"
                  class="document-list"
                  @start="drag = true"
                  @end="drag = false"
                >
                  <template #item="{ element, index }">
                    <v-list-item>
                      <template #prepend>
                        <v-icon 
                          icon="lucide:grip-vertical" 
                          class="drag-handle" 
                          style="cursor: grab;"
                        ></v-icon>
                        <v-chip size="small" class="ml-2 mr-2">{{ index + 1 }}</v-chip>
                      </template>

                      <v-list-item-title>
                        <v-icon icon="lucide:file-type" size="small" class="mr-2" color="red"></v-icon>
                        {{ element.filename }}
                      </v-list-item-title>

                      <v-list-item-subtitle>
                        {{ formatFileSize(element.file_size) }}
                      </v-list-item-subtitle>

                      <template #append>
                        <v-btn
                          icon="lucide:x"
                          size="small"
                          variant="text"
                          @click="removeDocument(element.id)"
                        ></v-btn>
                      </template>
                    </v-list-item>
                  </template>
                </draggable>
              </v-card>
            </v-stepper-window-item>
          </v-stepper-window>
        </v-stepper>
      </v-card-text>

      <v-divider></v-divider>

      <v-card-actions>
        <v-spacer></v-spacer>
        <v-btn
          text="Cancel"
          variant="text"
          @click="closeDialog"
          :disabled="loading"
        ></v-btn>
        
        <v-btn
          v-if="step === 1"
          text="Next"
          color="primary"
          variant="elevated"
          @click="goToStep2"
          :disabled="selectedDocuments.length < 2"
        ></v-btn>

        <v-btn
          v-if="step === 2"
          text="Back"
          variant="text"
          @click="step = 1"
          :disabled="loading"
        ></v-btn>

        <v-btn
          v-if="step === 2"
          text="Merge Documents"
          color="primary"
          variant="elevated"
          @click="mergeDocs"
          :loading="loading"
          :disabled="!outputFilename || orderedDocuments.length < 2"
        ></v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch, type Ref, type ComputedRef } from 'vue'
import draggable from 'vuedraggable'
import axios from 'axios'
import type { Document } from '@/types'

interface Props {
  modelValue: boolean
  documents: Document[]
  clientCustomerCode: string
  policies: PolicyWithRelations[]
  policyId?: number | null
  categoryId?: number | null
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'merged', document: Document): void
  (e: 'error', message: string): void
  (e: 'success', message: string): void
}

interface PolicyWithRelations {
  id: number
  policy_number: string
  insurance_company?: { id: number; name: string }
  policy_type?: { id: number; name: string }
}

interface MergeResponse {
  success: boolean
  message?: string
  document?: Document
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: false,
  documents: () => [],
  policies: () => [],
  policyId: null,
  categoryId: null
})

const emit = defineEmits<Emits>()

const dialog: ComputedRef<boolean> = computed({
  get: (): boolean => props.modelValue,
  set: (val: boolean): void => emit('update:modelValue', val)
})

const step: Ref<number> = ref(1)
const selectedDocuments: Ref<number[]> = ref([])
const orderedDocuments: Ref<Document[]> = ref([])
const outputFilename: Ref<string> = ref('Merged_Document')
const selectedPolicyId: Ref<number | null> = ref(props.policyId || null)
const notes: Ref<string> = ref('')
const loading: Ref<boolean> = ref(false)
const drag: Ref<boolean> = ref(false)

// Filter supported document types (PDF, JPG, PNG, DOCX)
const availableDocs: ComputedRef<Document[]> = computed(() => {
  return props.documents.filter(doc => {
    if (!doc.mime_type) return false
    const mime = doc.mime_type.toLowerCase()
    const filename = doc.filename ? doc.filename.toLowerCase() : ''
    
    return (
      mime.includes('pdf') ||
      mime.includes('image') ||
      mime.includes('jpeg') ||
      mime.includes('png') ||
      mime.includes('wordprocessingml') ||
      filename.endsWith('.jpg') ||
      filename.endsWith('.jpeg') ||
      filename.endsWith('.png') ||
      filename.endsWith('.docx') ||
      filename.endsWith('.doc')
    )
  })
})

// Get icon for document type
const getDocumentIcon = (doc: Document): string => {
  if (!doc.mime_type) return 'lucide:file'
  const mime = doc.mime_type.toLowerCase()
  const filename = doc.filename ? doc.filename.toLowerCase() : ''
  
  if (mime.includes('pdf')) return 'lucide:file-type'
  if (mime.includes('image') || mime.includes('jpeg') || mime.includes('png') || 
      filename.endsWith('.jpg') || filename.endsWith('.jpeg') || filename.endsWith('.png')) {
    return 'lucide:image'
  }
  if (mime.includes('wordprocessingml') || filename.endsWith('.docx') || filename.endsWith('.doc')) {
    return 'lucide:file-type-2'
  }
  return 'lucide:file'
}

// Get icon color for document type
const getDocumentIconColor = (doc: Document): string => {
  if (!doc.mime_type) return 'grey'
  const mime = doc.mime_type.toLowerCase()
  const filename = doc.filename ? doc.filename.toLowerCase() : ''
  
  if (mime.includes('pdf')) return 'red'
  if (mime.includes('image') || mime.includes('jpeg') || mime.includes('png') || 
      filename.endsWith('.jpg') || filename.endsWith('.jpeg') || filename.endsWith('.png')) {
    return 'green'
  }
  if (mime.includes('wordprocessingml') || filename.endsWith('.docx') || filename.endsWith('.doc')) {
    return 'blue'
  }
  return 'grey'
}

// Toggle document selection
const toggleDocument = (docId: number): void => {
  const index = selectedDocuments.value.indexOf(docId)
  if (index > -1) {
    selectedDocuments.value.splice(index, 1)
  } else {
    selectedDocuments.value.push(docId)
  }
}

// Remove document from ordered list
const removeDocument = (docId: number): void => {
  const index = selectedDocuments.value.indexOf(docId)
  if (index > -1) {
    selectedDocuments.value.splice(index, 1)
  }
  orderedDocuments.value = orderedDocuments.value.filter(doc => doc.id !== docId)
}

// Go to step 2 and build ordered list
const goToStep2 = (): void => {
  orderedDocuments.value = selectedDocuments.value.map(id => {
    return props.documents.find(doc => doc.id === id)
  }).filter((doc): doc is Document => doc !== undefined)
  step.value = 2
}

// Merge documents
const mergeDocs = async (): Promise<void> => {
  if (!outputFilename.value || orderedDocuments.value.length < 2) {
    return
  }

  loading.value = true

  try {
    const documentIds = orderedDocuments.value.map(doc => doc.id)

    const response = await axios.post<MergeResponse>('/api/documents/merge', {
      document_ids: documentIds,
      output_filename: outputFilename.value,
      client_customer_code: props.clientCustomerCode,
      policy_id: selectedPolicyId.value,
      category_id: props.categoryId,
      notes: notes.value
    })

    if (response.data.success) {
      emit('success', response.data.message || 'Documents merged successfully')
      if (response.data.document) {
        emit('merged', response.data.document)
      }
      closeDialog()
    }
  } catch (error) {
    console.error('Error merging documents:', error)
    const err = error as { response?: { data?: { error?: string } } }
    emit('error', err.response?.data?.error || 'Failed to merge documents')
  } finally {
    loading.value = false
  }
}

// Close dialog and reset
const closeDialog = (): void => {
  emit('update:modelValue', false)
  setTimeout(() => {
    step.value = 1
    selectedDocuments.value = []
    orderedDocuments.value = []
    outputFilename.value = 'Merged_Document'
    notes.value = ''
  }, 300)
}

// Format file size
const formatFileSize = (bytes: number | undefined): string => {
  if (!bytes) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

// Format date
const formatDate = (dateString: string | undefined): string => {
  if (!dateString) return 'Unknown'
  const date = new Date(dateString)
  return date.toLocaleDateString()
}

// Reset when dialog opens
watch(dialog, (newVal: boolean) => {
  if (newVal) {
    step.value = 1
    selectedDocuments.value = []
    orderedDocuments.value = []
    outputFilename.value = 'Merged_Document'
    notes.value = ''
  }
})
</script>

<style scoped>
.document-list {
  max-height: 400px;
  overflow-y: auto;
}

.drag-handle:hover {
  cursor: grab;
}

.drag-handle:active {
  cursor: grabbing;
}
</style>
