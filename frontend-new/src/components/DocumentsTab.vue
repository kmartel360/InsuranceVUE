<script setup lang="ts">
import { ref, onMounted, computed, type Ref, type ComputedRef } from 'vue'
import documentApi from '@/services/documentApi'
import type { Document, Policy, DocumentCategory } from '@/types'
import DocumentUploadDialog from '@/components/DocumentUploadDialog.vue'
import EditDocumentDialog from '@/components/EditDocumentDialog.vue'
import GenerateDocumentDialog from '@/components/GenerateDocumentDialog.vue'
import DocumentMergeDialog from '@/components/DocumentMergeDialog.vue'
import ImportDocumentsDialog from '@/components/ImportDocumentsDialog.vue'

interface Props {
  customerCode: string
  policies?: Policy[]
  categories?: DocumentCategory[] | null
}

interface FilterOption {
  title: string
  value: number | string | null
}

interface UpdateData {
  category_id?: number
  policy_id?: number | null
  notes?: string | null
}

interface LoadDocumentsParams {
  category_id?: number
  policy_id?: number
}

interface Header {
  title: string
  key: string
  sortable: boolean
  align?: 'start' | 'center' | 'end'
}

const props = withDefaults(defineProps<Props>(), {
  policies: () => [],
  categories: null,
})

const documents: Ref<Document[]> = ref([])
const categories: Ref<DocumentCategory[]> = ref([])
const loading: Ref<boolean> = ref(false)
const showUploadDialog: Ref<boolean> = ref(false)
const showDeleteDialog: Ref<boolean> = ref(false)
const documentToDelete: Ref<Document | null> = ref(null)
const showEditDialog: Ref<boolean> = ref(false)
const documentToEdit: Ref<Document | null> = ref(null)
const showGenerateDialog: Ref<boolean> = ref(false)
const showMergeDialog: Ref<boolean> = ref(false)
const showViewDialog: Ref<boolean> = ref(false)
const documentToView: Ref<Document | null> = ref(null)
const showImportDialog: Ref<boolean> = ref(false)

// Filters
const selectedCategoryFilter: Ref<number | null> = ref(null)
const selectedPolicyFilter: Ref<number | string | null> = ref(null)
const searchQuery: Ref<string> = ref('')

// Snackbar
const snackbar: Ref<boolean> = ref(false)
const snackbarMessage: Ref<string> = ref('')
const snackbarColor: Ref<string> = ref('success')

const headers: Header[] = [
  { title: 'Policy', key: 'policy_number', sortable: true },
  { title: 'Category', key: 'category_name', sortable: true },
  { title: 'File Name', key: 'filename', sortable: true },
  { title: 'Notes', key: 'notes', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, align: 'end' },
]

const loadCategories = async (): Promise<void> => {
  // If categories provided as prop, use them instead of fetching
  if (props.categories !== null) {
    categories.value = props.categories
    return
  }
  
  try {
    // Only load client document categories
    const data = await documentApi.getCategories('client_document')
    categories.value = data || []
  } catch (error) {
    console.error('Failed to load categories:', error)
    showError('Failed to load categories')
  }
}

const loadDocuments = async (): Promise<void> => {
  loading.value = true
  try {
    const params: LoadDocumentsParams = {}
    if (selectedCategoryFilter.value) {
      params.category_id = selectedCategoryFilter.value
    }
    if (selectedPolicyFilter.value && selectedPolicyFilter.value !== 'general') {
      params.policy_id = selectedPolicyFilter.value as number
    }

    const response = await documentApi.getClientDocuments(props.customerCode, params) as any
    // Handle paginated response: {data: Array, total: number} or direct array
    documents.value = Array.isArray(response) ? response : (response?.data || [])
  } catch (error) {
    console.error('Failed to load documents:', error)
    showError('Failed to load documents')
  } finally {
    loading.value = false
  }
}

const handleUpload = async (formData: FormData): Promise<void> => {
  try {
    await documentApi.uploadDocument(props.customerCode, formData)
    showSuccess('Document uploaded successfully')
    await loadDocuments()
  } catch (error: any) {
    console.error('Upload failed:', error)
    showError(error.response?.data?.error || 'Upload failed')
  }
}

const onDocumentGenerated = async (): Promise<void> => {
  showGenerateDialog.value = false
  showSuccess('Document generated successfully')
  await loadDocuments()
}

const handleMerge = async (): Promise<void> => {
  showMergeDialog.value = false
  await loadDocuments()
}

const handleMergeSuccess = (message: string): void => {
  showSuccess(message)
}

const handleMergeError = (message: string): void => {
  showError(message)
}

const handleImported = async (): Promise<void> => {
  showImportDialog.value = false
  await loadDocuments()
  showSuccess('Documents imported successfully')
}

const handleView = (document: Document): void => {
  // Open document in new tab to bypass CSP frame-src restrictions
  const viewUrl = `/api/documents/${document.id}/view`
  window.open(viewUrl, '_blank')
  
  // Old iframe approach - disabled due to CSP
  // documentToView.value = document
  // showViewDialog.value = true
}

const handleDownload = async (document: Document): Promise<void> => {
  try {
    const blob = await documentApi.downloadDocument(document.id)
    
    // Create download link
    const url = window.URL.createObjectURL(blob)
    const link = window.document.createElement('a')
    link.href = url
    link.download = document.filename
    window.document.body.appendChild(link)
    link.click()
    window.document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    
    showSuccess('Document downloaded')
  } catch (error) {
    console.error('Download failed:', error)
    showError('Failed to download document')
  }
}

const viewerUrl: ComputedRef<string | undefined> = computed(() => {
  if (!documentToView.value) return undefined
  return `/api/documents/${documentToView.value.id}/view`
})

const isViewableInline: ComputedRef<string | false> = computed(() => {
  if (!documentToView.value) return false
  const mimeType = documentToView.value.mime_type?.toLowerCase() || ''
  const filename = documentToView.value.filename?.toLowerCase() || ''
  
  // Check if it's a PDF
  if (mimeType.includes('pdf') || filename.endsWith('.pdf')) {
    return 'pdf'
  }
  
  // Check if it's an image
  if (mimeType.includes('image') || /\.(jpg|jpeg|png|gif|bmp|webp|svg)$/i.test(filename)) {
    return 'image'
  }
  
  // Check if it's a Word document (now viewable via PDF conversion)
  if (mimeType.includes('wordprocessingml') || mimeType.includes('msword') || /\.(docx?|doc)$/i.test(filename)) {
    return 'docx'
  }
  
  // For other types, show download option
  return false
})

const confirmDelete = (document: Document): void => {
  documentToDelete.value = document
  showDeleteDialog.value = true
}

const handleDelete = async (): Promise<void> => {
  if (!documentToDelete.value) return

  try {
    await documentApi.deleteDocument(documentToDelete.value.id)
    showSuccess('Document deleted successfully')
    await loadDocuments()
  } catch (error) {
    console.error('Delete failed:', error)
    showError('Failed to delete document')
  } finally {
    showDeleteDialog.value = false
    documentToDelete.value = null
  }
}

const openEditDialog = (document: Document): void => {
  documentToEdit.value = document
  showEditDialog.value = true
}

const handleUpdate = async (updateData: UpdateData): Promise<void> => {
  if (!documentToEdit.value) return

  try {
    await documentApi.updateDocument(documentToEdit.value.id, updateData as Partial<Document>)
    showSuccess('Document updated successfully')
    await loadDocuments()
    showEditDialog.value = false
    documentToEdit.value = null
  } catch (error: any) {
    console.error('Update failed:', error)
    showError(error.response?.data?.error || 'Failed to update document')
  }
}

const formatFileSize = (bytes?: number): string => {
  if (!bytes) return '—'
  const kb = bytes / 1024
  if (kb < 1024) {
    return `${kb.toFixed(1)} KB`
  }
  return `${(kb / 1024).toFixed(2)} MB`
}
// @ts-ignore - Used in template but TypeScript doesn't detect it
const _unusedFormatFileSize = formatFileSize

const formatDate = (dateString?: string): string => {
  if (!dateString) return '—'
  return new Date(dateString).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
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

const categoryFilterOptions: ComputedRef<FilterOption[]> = computed(() => {
  return [
    { title: 'All Categories', value: null },
    ...categories.value
      .filter((c: DocumentCategory) => c.is_active)
      .map((c: DocumentCategory) => ({ title: c.name, value: c.id })),
  ]
})

const policyFilterOptions: ComputedRef<FilterOption[]> = computed(() => {
  const policiesArray = Array.isArray(props.policies) ? props.policies : []
  return [
    { title: 'All Policies', value: null },
    { title: 'General (No Policy)', value: 'general' },
    ...policiesArray.map((p: Policy) => ({
      title: `${p.policy_number} - ${p.policy_type}`,
      value: p.id,
    })),
  ]
})

const filteredDocuments: ComputedRef<Document[]> = computed(() => {
  if (!searchQuery.value) {
    return documents.value
  }
  
  const query = searchQuery.value.toLowerCase()
  return documents.value.filter((doc: Document) => {
    return doc.filename?.toLowerCase().includes(query) ||
           doc.notes?.toLowerCase().includes(query) ||
           doc.category?.name?.toLowerCase().includes(query) ||
           doc.policy?.policy_number?.toLowerCase().includes(query)
  })
})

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

onMounted(async () => {
  await Promise.all([loadCategories(), loadDocuments()])
})
</script>

<template>
  <div>
    <!-- Filters and Actions -->
    <VRow class="mb-4">
      <VCol cols="12" md="3">
        <VTextField
          v-model="searchQuery"
          label="Search documents"
          prepend-inner-icon="lucide:search"
          clearable
          density="compact"
          placeholder="Search by filename, notes, category..."
        />
      </VCol>
      <VCol cols="12" md="3">
        <VSelect
          v-model="selectedCategoryFilter"
          label="Filter by Category"
          :items="categoryFilterOptions"
          item-title="title"
          item-value="value"
          density="compact"
          @update:model-value="loadDocuments"
        />
      </VCol>
      <VCol cols="12" md="3">
        <VSelect
          v-model="selectedPolicyFilter"
          label="Filter by Policy"
          :items="policyFilterOptions"
          item-title="title"
          item-value="value"
          density="compact"
          @update:model-value="loadDocuments"
        />
      </VCol>
      <VCol cols="12" md="3" class="d-flex gap-2 align-center">
        <VBtn
          color="primary"
          variant="tonal"
          prepend-icon="lucide:copy"
          @click="showMergeDialog = true"
          :disabled="documents.length < 2"
        >
          Merge PDFs
        </VBtn>
        <VBtn
          color="secondary"
          variant="tonal"
          prepend-icon="lucide:folder-open"
          @click="showImportDialog = true"
        >
          Import
        </VBtn>
        <VBtn
          color="primary"
          variant="tonal"
          prepend-icon="lucide:upload-cloud"
          @click="showUploadDialog = true"
        >
          Upload
        </VBtn>
        <VBtn
          color="primary"
          variant="tonal"
          prepend-icon="lucide:file-plus"
          @click="showGenerateDialog = true"
        >
          Generate
        </VBtn>
      </VCol>
    </VRow>

    <!-- Documents Table -->
    <VCard flat>
      <VCardText>
        <VDataTable
          :headers="headers"
          :items="filteredDocuments"
          :loading="loading"
          density="comfortable"
          :items-per-page="25"
          :items-per-page-options="[10, 25, 50, 100]"
          :show-current-page="true"
        >
          <template #item.filename="{ item }">
            <div class="d-flex align-center">
              <VIcon
                :icon="getFileIcon(item.filename)"
                size="20"
                class="me-2"
              />
              <span>{{ item.filename }}</span>
            </div>
          </template>

          <template #item.category_name="{ item }">
            <VChip
              v-if="item.category?.name"
              size="small"
              variant="tonal"
              color="primary"
            >
              {{ item.category.name }}
            </VChip>
            <span v-else class="text-disabled">—</span>
          </template>

          <template #item.policy_number="{ item }">
            <span v-if="item.policy?.policy_number">{{ item.policy.policy_number }}</span>
            <VChip v-else size="small" variant="tonal">General</VChip>
          </template>

          <template #item.created_at="{ item }">
            {{ formatDate(item.uploaded_at) }}
          </template>

          <template #item.notes="{ item }">
            <span v-if="item.notes" class="text-body-medium">{{ item.notes }}</span>
            <span v-else class="text-disabled">—</span>
          </template>

          <template #item.actions="{ item }">
            <div class="d-flex gap-1">
              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="info"
                    @click="handleView(item)"
                  >
                    <VIcon icon="lucide:eye" size="20" />
                  </VBtn>
                </template>
                <span>View</span>
              </VTooltip>

              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="primary"
                    @click="openEditDialog(item)"
                  >
                    <VIcon icon="lucide:pencil" size="20" />
                  </VBtn>
                </template>
                <span>Edit</span>
              </VTooltip>

              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="primary"
                    @click="handleDownload(item)"
                  >
                    <VIcon icon="lucide:download" size="20" />
                  </VBtn>
                </template>
                <span>Download</span>
              </VTooltip>

              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="error"
                    @click="confirmDelete(item)"
                  >
                    <VIcon icon="lucide:trash-2" size="20" />
                  </VBtn>
                </template>
                <span>Delete</span>
              </VTooltip>
            </div>
          </template>

          <template #no-data>
            <div class="text-center py-8">
              <VIcon
                icon="lucide:files"
                size="48"
                color="grey"
                class="mb-2"
              />
              <div class="text-headline-small mb-1">No documents yet</div>
              <div class="text-body-small text-disabled mb-4">
                Upload your first document to get started
              </div>
              <VBtn
                color="primary"
                variant="tonal"
                prepend-icon="lucide:upload-cloud"
                @click="showUploadDialog = true"
              >
                Upload Document
              </VBtn>
            </div>
          </template>
        </VDataTable>
      </VCardText>
    </VCard>

    <!-- Upload Dialog -->
    <DocumentUploadDialog
      v-model="showUploadDialog"
      :categories="categories"
      :policies="policies"
      @upload="handleUpload"
    />

    <!-- Edit Document Dialog -->
    <EditDocumentDialog
      v-model="showEditDialog"
      :document="documentToEdit"
      :categories="categories"
      :policies="policies"
      @save="handleUpdate"
    />

    <!-- Generate Document Dialog -->
    <GenerateDocumentDialog
      v-if="showGenerateDialog"
      v-model="showGenerateDialog"
      :pre-selected-client="customerCode"
      @generated="onDocumentGenerated"
    />

    <!-- Merge Documents Dialog -->
    <DocumentMergeDialog
      v-model="showMergeDialog"
      :documents="documents"
      :client-customer-code="customerCode"
      :policies="policies as any"
      :category-id="selectedCategoryFilter"
      @merged="handleMerge"
      @success="handleMergeSuccess"
      @error="handleMergeError"
    />

    <!-- Import Documents Dialog -->
    <ImportDocumentsDialog
      v-model="showImportDialog"
      :customer-code="customerCode"
      :categories="categories"
      :policies="policies"
      @imported="handleImported"
    />

    <!-- View Document Dialog -->
    <VDialog
      v-model="showViewDialog"
      max-width="1200px"
      scrollable
    >
      <VCard v-if="documentToView">
        <VCardTitle class="d-flex align-center justify-space-between">
          <div class="d-flex align-items-center gap-2">
            <VIcon icon="lucide:file" />
            <span>{{ documentToView.filename }}</span>
          </div>
          <VBtn
            icon="lucide:x"
            variant="text"
            size="small"
            @click="showViewDialog = false"
          />
        </VCardTitle>
        
        <VDivider />
        
        <VCardText style="min-height: 600px; max-height: 80vh;" class="pa-0">
          <!-- PDF Viewer -->
          <template v-if="isViewableInline === 'pdf'">
            <iframe
              :src="viewerUrl"
              style="width: 100%; height: 600px; border: none;"
              title="Document Viewer"
            />
          </template>
          
          <!-- DOCX Viewer (converted to PDF) -->
          <template v-else-if="isViewableInline === 'docx'">
            <div class="d-flex align-center justify-center pa-2" style="background: #f5f5f5;">
              <VChip size="small" color="info" variant="tonal">
                <VIcon icon="lucide:info" size="16" class="me-1" />
                Word document converted to PDF for viewing
              </VChip>
            </div>
            <iframe
              :src="viewerUrl"
              style="width: 100%; height: 570px; border: none;"
              title="Document Viewer"
            />
          </template>
          
          <!-- Image Viewer -->
          <template v-else-if="isViewableInline === 'image'">
            <div class="d-flex justify-center align-center pa-4" style="min-height: 600px; background: #f5f5f5;">
              <img
                :src="viewerUrl"
                :alt="documentToView.filename"
                style="max-width: 100%; max-height: 600px; object-fit: contain;"
              />
            </div>
          </template>
          
          <!-- Non-viewable files -->
          <template v-else>
            <div class="d-flex flex-column justify-center align-center pa-8" style="min-height: 600px;">
              <VIcon
                icon="lucide:file-question"
                size="64"
                color="grey"
                class="mb-4"
              />
              <div class="text-headline-small mb-2">Preview not available</div>
              <div class="text-body-medium text-disabled mb-6">
                This file type cannot be previewed in the browser.
              </div>
              <VBtn
                color="primary"
                prepend-icon="lucide:download"
                @click="handleDownload(documentToView); showViewDialog = false"
              >
                Download to view
              </VBtn>
            </div>
          </template>
        </VCardText>
        
        <VDivider />
        
        <VCardActions class="d-flex justify-space-between">
          <div class="text-body-small text-disabled px-2">
            <span v-if="documentToView?.category?.name">{{ documentToView.category.name }}</span>
            <span v-if="documentToView?.category?.name && documentToView?.policy?.policy_number"> • </span>
            <span v-if="documentToView?.policy?.policy_number">{{ documentToView.policy.policy_number }}</span>
          </div>
          <div class="d-flex gap-2">
            <VBtn
              variant="tonal"
              prepend-icon="lucide:download"
              @click="handleDownload(documentToView)"
            >
              Download
            </VBtn>
            <VBtn
              variant="text"
              @click="showViewDialog = false"
            >
              Close
            </VBtn>
          </div>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="showDeleteDialog"
      max-width="400"
    >
      <VCard>
        <VCardTitle class="d-flex align-center">
          <VIcon icon="lucide:triangle-alert" color="error" class="me-2" />
          Confirm Delete
        </VCardTitle>
        <VCardText>
          Are you sure you want to delete <strong>{{ documentToDelete?.filename }}</strong>?
          This action cannot be undone.
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showDeleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            @click="handleDelete"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Snackbar -->
    <VSnackbar
      v-model="snackbar"
      :color="snackbarColor"
      :timeout="3000"
    >
      {{ snackbarMessage }}
    </VSnackbar>
  </div>
</template>


<style scoped>
.cursor-pointer {
  cursor: pointer;
}
</style>
