<template>
  <v-dialog v-model="dialog" max-width="800" persistent>
    <v-card>
      <v-card-title class="d-flex align-center">
        <v-icon icon="mdi-file-document-multiple" class="mr-2"></v-icon>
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
                v-if="availablePdfs.length === 0"
                type="info"
                variant="tonal"
                class="mb-4"
              >
                No PDF documents available for this client.
              </v-alert>

              <v-alert
                v-else
                type="info"
                variant="tonal"
                class="mb-4"
              >
                Select at least 2 PDF documents to merge. Only PDF files can be merged.
              </v-alert>

              <v-list density="compact">
                <v-list-item
                  v-for="doc in availablePdfs"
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
                    <v-icon icon="mdi-file-pdf-box" size="small" class="mr-2" color="red"></v-icon>
                    {{ doc.filename }}
                  </v-list-item-title>

                  <v-list-item-subtitle>
                    {{ formatFileSize(doc.file_size) }} • 
                    {{ doc.category_name || 'Uncategorized' }} •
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
                          icon="mdi-drag" 
                          class="drag-handle" 
                          style="cursor: grab;"
                        ></v-icon>
                        <v-chip size="small" class="ml-2 mr-2">{{ index + 1 }}</v-chip>
                      </template>

                      <v-list-item-title>
                        <v-icon icon="mdi-file-pdf-box" size="small" class="mr-2" color="red"></v-icon>
                        {{ element.filename }}
                      </v-list-item-title>

                      <v-list-item-subtitle>
                        {{ formatFileSize(element.file_size) }}
                      </v-list-item-subtitle>

                      <template #append>
                        <v-btn
                          icon="mdi-close"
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

<script setup>
import { ref, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import draggable from 'vuedraggable'
import axios from 'axios'
import { useSnackbarStore } from '@/stores/snackbar'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  documents: {
    type: Array,
    default: () => []
  },
  clientCustomerCode: {
    type: String,
    required: true
  },
  policyId: {
    type: Number,
    default: null
  },
  categoryId: {
    type: Number,
    default: null
  }
})

const emit = defineEmits(['update:modelValue', 'merged'])

const snackbar = useSnackbarStore()
const router = useRouter()

const dialog = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const step = ref(1)
const selectedDocuments = ref([])
const orderedDocuments = ref([])
const outputFilename = ref('Merged_Document')
const notes = ref('')
const loading = ref(false)
const drag = ref(false)

// Filter only PDF documents
const availablePdfs = computed(() => {
  return props.documents.filter(doc => 
    doc.mime_type && doc.mime_type.toLowerCase().includes('pdf')
  )
})

// Toggle document selection
const toggleDocument = (docId) => {
  const index = selectedDocuments.value.indexOf(docId)
  if (index > -1) {
    selectedDocuments.value.splice(index, 1)
  } else {
    selectedDocuments.value.push(docId)
  }
}

// Remove document from ordered list
const removeDocument = (docId) => {
  const index = selectedDocuments.value.indexOf(docId)
  if (index > -1) {
    selectedDocuments.value.splice(index, 1)
  }
  orderedDocuments.value = orderedDocuments.value.filter(doc => doc.id !== docId)
}

// Go to step 2 and build ordered list
const goToStep2 = () => {
  orderedDocuments.value = selectedDocuments.value.map(id => {
    return props.documents.find(doc => doc.id === id)
  }).filter(Boolean)
  step.value = 2
}

// Merge documents
const mergeDocs = async () => {
  if (!outputFilename.value || orderedDocuments.value.length < 2) {
    return
  }

  loading.value = true

  try {
    const documentIds = orderedDocuments.value.map(doc => doc.id)

    const response = await axios.post('/api/documents/merge', {
      document_ids: documentIds,
      output_filename: outputFilename.value,
      client_customer_code: props.clientCustomerCode,
      policy_id: props.policyId,
      category_id: props.categoryId,
      notes: notes.value
    })

    if (response.data.success) {
      snackbar.show({
        message: response.data.message || 'Documents merged successfully',
        color: 'success'
      })

      emit('merged', response.data.document)
      closeDialog()
    }
  } catch (error) {
    console.error('Error merging documents:', error)
    snackbar.show({
      message: error.response?.data?.error || 'Failed to merge documents',
      color: 'error'
    })
  } finally {
    loading.value = false
  }
}

// Close dialog and reset
const closeDialog = () => {
  dialog.value = false
  setTimeout(() => {
    step.value = 1
    selectedDocuments.value = []
    orderedDocuments.value = []
    outputFilename.value = 'Merged_Document'
    notes.value = ''
  }, 300)
}

// Format file size
const formatFileSize = (bytes) => {
  if (!bytes) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

// Format date
const formatDate = (dateString) => {
  if (!dateString) return 'Unknown'
  const date = new Date(dateString)
  return date.toLocaleDateString()
}

// Reset when dialog opens
watch(dialog, (newVal) => {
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
