<script setup lang="ts">

import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000'

// Create axios instance
const api = axios.create({
  baseURL: API_BASE_URL,
})

// Request interceptor
api.interceptors.request.use(config => {
  const token = localStorage.getItem('auth_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  const operator = localStorage.getItem('operator_name') || 'Unknown'
  config.headers['X-Operator'] = operator
  return config
})

// State
const loading = ref(false)
const documents = ref<any[]>([])
const taxCategories = ref<any[]>([])
const documentCategories = ref<any[]>([])
const taxSummary = ref<any>(null)
const showUploadDialog = ref(false)
const selectedYear = ref(new Date().getFullYear())
const availableYears = computed(() => {
  const currentYear = new Date().getFullYear()
  return Array.from({ length: 5 }, (_, i) => currentYear - i)
})

// Upload form
const uploadForm = ref<{
  file: File | null
  document_category_id: number | null
  tax_category_id: number | null
  expense_date: string
  expense_amount: string
  notes: string
}>({
  file: null,
  document_category_id: null,
  tax_category_id: null,
  expense_date: new Date().toISOString().split('T')[0] ?? '',
  expense_amount: '',
  notes: ''
})

const uploadErrors = ref<Record<string, string>>({})

// Snackbar
const snackbar = ref({
  show: false,
  message: '',
  color: 'success'
})

// Load data
const loadTaxCategories = async () => {
  try {
    const response = await api.get('/api/tax-categories')
    taxCategories.value = response.data || []
  } catch (error) {
    console.error('Error loading tax categories:', error)
  }
}

const loadDocumentCategories = async () => {
  try {
    const response = await api.get('/api/document-categories', {
      params: { category_type: 'tax_document' }
    })
    documentCategories.value = response.data.data || []
  } catch (error) {
    console.error('Error loading document categories:', error)
  }
}

const loadDocuments = async () => {
  loading.value = true
  try {
    const response = await api.get('/api/business/documents', {
      params: { 
        tax_year: selectedYear.value,
        per_page: 1000
      }
    })
    documents.value = response.data.data || []
    await loadTaxSummary()
  } catch (error) {
    console.error('Error loading documents:', error)
    showSnackbar('Failed to load documents', 'error')
  } finally {
    loading.value = false
  }
}

const loadTaxSummary = async () => {
  try {
    const response = await api.get('/api/business/tax-summary', {
      params: { tax_year: selectedYear.value }
    })
    taxSummary.value = response.data
  } catch (error) {
    console.error('Error loading tax summary:', error)
  }
}

// Upload handlers
const onFileSelected = (event: Event) => {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (file) {
    uploadForm.value.file = file
  }
}

const validateUpload = () => {
  const errors: Record<string, string> = {}
  
  if (!uploadForm.value.file) {
    errors.file = 'Please select a file'
  }
  
  if (!uploadForm.value.document_category_id) {
    errors.document_category_id = 'Please select a document type'
  }
  
  if (!uploadForm.value.tax_category_id) {
    errors.tax_category_id = 'Please select a tax category'
  }
  
  if (!uploadForm.value.expense_date) {
    errors.expense_date = 'Please enter the expense date'
  }
  
  if (!uploadForm.value.expense_amount || parseFloat(uploadForm.value.expense_amount) <= 0) {
    errors.expense_amount = 'Please enter a valid amount'
  }
  
  uploadErrors.value = errors
  return Object.keys(errors).length === 0
}

const uploadDocument = async () => {
  if (!validateUpload()) {
    return
  }
  
  loading.value = true
  try {
    const formData = new FormData()
    formData.append('file', uploadForm.value.file!)
    formData.append('document_category_id', String(uploadForm.value.document_category_id))
    formData.append('tax_category_id', String(uploadForm.value.tax_category_id))
    formData.append('expense_date', uploadForm.value.expense_date)
    formData.append('expense_amount', uploadForm.value.expense_amount)
    formData.append('notes', uploadForm.value.notes || '')
    formData.append('uploaded_by', localStorage.getItem('operator_name') || 'System')
    
    await api.post('/api/business/documents', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    
    showSnackbar('Receipt uploaded successfully', 'success')
    closeUploadDialog()
    await loadDocuments()
  } catch (error) {
    const err = error as any
    console.error('Error uploading document:', error)
    showSnackbar(err?.response?.data?.error || 'Failed to upload receipt', 'error')
  } finally {
    loading.value = false
  }
}

const downloadDocument = async (document: any) => {
  try {
    const response = await api.get(`/api/documents/${document.id}/download`, {
      responseType: 'blob'
    })
    
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', document.filename)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  } catch (error) {
    console.error('Error downloading document:', error)
    showSnackbar('Failed to download document', 'error')
  }
}

const deleteDocument = async (document: any) => {
  if (!confirm(`Are you sure you want to delete "${document.filename}"?`)) {
    return
  }
  
  try {
    await api.delete(`/api/documents/${document.id}`)
    showSnackbar('Receipt deleted successfully', 'success')
    await loadDocuments()
  } catch (error) {
    const err = error as any
    console.error('Error deleting document:', error)
    showSnackbar(err?.response?.data?.error || 'Failed to delete receipt', 'error')
  }
}

const openUploadDialog = () => {
  resetUploadForm()
  showUploadDialog.value = true
}

const closeUploadDialog = () => {
  showUploadDialog.value = false
  resetUploadForm()
}

const resetUploadForm = () => {
  uploadForm.value = {
    file: null,
    document_category_id: null,
    tax_category_id: null,
    expense_date: new Date().toISOString().split('T')[0] ?? '',
    expense_amount: '',
    notes: ''
  }
  uploadErrors.value = {}
}

const showSnackbar = (message: string, color = 'success') => {
  snackbar.value = {
    show: true,
    message,
    color
  }
}

// Utility functions
const formatCurrency = (amount: any) => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD'
  }).format(amount)
}

const formatDate = (dateStr: any) => {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric'
  })
}

const getFileIcon = (filename: any) => {
  const ext = String(filename).split('.').pop()?.toLowerCase() ?? ''
  const iconMap: Record<string, string> = {
    pdf: 'lucide:file-type',
    jpg: 'lucide:image',
    jpeg: 'lucide:image',
    png: 'lucide:image',
    gif: 'lucide:image',
    doc: 'lucide:file-type-2',
    docx: 'lucide:file-type-2',
    xls: 'lucide:file-spreadsheet',
    xlsx: 'lucide:file-spreadsheet'
  }
  return iconMap[ext] || 'lucide:file'
}

const exportToCSV = async () => {
  try {
    loading.value = true
    
    // Fetch combined data (budget items + documents)
    const response = await axios.get('/api/business/tax-export-data', {
      params: {
        tax_year: selectedYear.value
      }
    })
    
    const exportData = response.data
    
    if (!exportData.items || exportData.items.length === 0) {
      showSnackbar('No data to export', 'warning')
      return
    }

    // Prepare CSV data
    const csvRows = []
    
    // Header row
    csvRows.push([
      'Date',
      'Tax Category',
      'Description',
      'Amount',
      'Notes',
      'Source'
    ].join(','))
    
    // Data rows
    exportData.items.forEach((item: any) => {
      csvRows.push([
        item.date || '',
        `"${item.tax_category_label}"`,
        `"${item.description.replace(/"/g, '""')}"`,
        item.amount.toFixed(2),
        `"${(item.notes || '').replace(/"/g, '""')}"`,
        `"${item.source}"`
      ].join(','))
    })
    
    // Add empty row
    csvRows.push([])
    
    // Add category summary
    csvRows.push(['CATEGORY SUMMARY', '', '', '', '', ''].join(','))
    csvRows.push(['Category', 'Budget Items', 'Receipts', 'Total Amount', '', ''].join(','))
    
    exportData.category_totals.forEach((cat: any) => {
      csvRows.push([
        `"${cat.label}"`,
        cat.budget_count,
        cat.document_count,
        cat.total_amount.toFixed(2),
        '',
        ''
      ].join(','))
    })
    
    // Add grand total
    csvRows.push([])
    csvRows.push(['GRAND TOTAL', '', '', exportData.grand_total.toFixed(2), '', ''].join(','))
    csvRows.push(['Total Items', exportData.total_items, '', '', '', ''].join(','))
    
    // Create blob and download
    const csvContent = csvRows.join('\n')
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Tax_Export_${selectedYear.value}.csv`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
    
    showSnackbar('Tax data exported successfully', 'success')
  } catch (error) {
    console.error('Error exporting CSV:', error)
    showSnackbar('Failed to export tax data', 'error')
  } finally {
    loading.value = false
  }
}

// Lifecycle
onMounted(async () => {
  await Promise.all([
    loadTaxCategories(),
    loadDocumentCategories(),
    loadDocuments()
  ])
})
</script>

<template>
  <div>
    <!-- Header with Year Selector -->
    <VCard class="mb-6">
      <VCardTitle class="d-flex justify-space-between align-center">
        <div class="d-flex align-center">
          <VIcon icon="lucide:receipt" class="me-2" />
          <span>Tax Receipts - {{ selectedYear }}</span>
        </div>
        <div class="d-flex align-center gap-3">
          <VSelect
            v-model="selectedYear"
            :items="availableYears"
            density="compact"
            style="width: 120px"
            @update:model-value="loadDocuments"
          />
          <VBtn
            color="primary"
            prepend-icon="lucide:upload"
            @click="openUploadDialog"
          >
            Upload Receipt
          </VBtn>
        </div>
      </VCardTitle>
    </VCard>

    <!-- Tax Summary -->
    <VCard v-if="taxSummary" class="mb-6">
      <VCardTitle>
        <VIcon icon="lucide:bar-chart-3" class="me-2" />
        Tax Summary - {{ selectedYear }}
      </VCardTitle>
      <VCardText>
        <VRow>
          <VCol cols="12" md="3">
            <div class="text-center pa-4">
              <div class="text-headline-large font-weight-bold primary--text">
                {{ formatCurrency(taxSummary.grand_total || 0) }}
              </div>
              <div class="text-body-small text-medium-emphasis">Total Expenses</div>
            </div>
          </VCol>
          <VCol cols="12" md="3">
            <div class="text-center pa-4">
              <div class="text-headline-large font-weight-bold">
                {{ taxSummary.total_receipts || 0 }}
              </div>
              <div class="text-body-small text-medium-emphasis">Total Receipts</div>
            </div>
          </VCol>
          <VCol cols="12" md="3">
            <div class="text-center pa-4">
              <div class="text-headline-large font-weight-bold">
                {{ taxSummary.categories?.length || 0 }}
              </div>
              <div class="text-body-small text-medium-emphasis">Categories Used</div>
            </div>
          </VCol>
          <VCol cols="12" md="3">
            <div class="text-center pa-4">
              <VBtn
                color="success"
                variant="tonal"
                prepend-icon="lucide:file-spreadsheet"
                block
                @click="exportToCSV"
              >
                Export to CSV
              </VBtn>
            </div>
          </VCol>
        </VRow>

        <!-- Category Breakdown -->
        <VDivider class="my-4" />
        <div v-if="taxSummary.categories?.length > 0">
          <div class="text-body-large font-weight-medium mb-3">Breakdown by Category</div>
          <VExpansionPanels>
            <VExpansionPanel
              v-for="category in taxSummary.categories"
              :key="category.tax_category.id"
            >
              <VExpansionPanelTitle>
                <div class="d-flex justify-space-between w-100 pe-4">
                  <div>
                    <VChip size="small" class="me-2">
                      {{ category.receipt_count }} receipt{{ category.receipt_count !== 1 ? 's' : '' }}
                    </VChip>
                    {{ category.tax_category.label }}
                  </div>
                  <div class="text-headline-small font-weight-bold">
                    {{ formatCurrency(category.total_amount) }}
                  </div>
                </div>
              </VExpansionPanelTitle>
              <VExpansionPanelText>
                <VList density="compact">
                  <VListItem
                    v-for="doc in documents.filter(d => d.tax_category_id === category.tax_category.id)"
                    :key="doc.id"
                  >
                    <template #prepend>
                      <VIcon :icon="getFileIcon(doc.filename)" />
                    </template>
                    <VListItemTitle>{{ doc.filename }}</VListItemTitle>
                    <VListItemSubtitle>
                      {{ formatDate(doc.expense_date) }} • {{ formatCurrency(doc.expense_amount) }}
                    </VListItemSubtitle>
                    <template #append>
                      <VBtn
                        icon="lucide:download"
                        size="small"
                        variant="text"
                        @click="downloadDocument(doc)"
                      />
                      <VBtn
                        icon="lucide:trash-2"
                        size="small"
                        variant="text"
                        color="error"
                        @click="deleteDocument(doc)"
                      />
                    </template>
                  </VListItem>
                </VList>
              </VExpansionPanelText>
            </VExpansionPanel>
          </VExpansionPanels>
        </div>
        <VAlert v-else type="info" variant="tonal" class="mt-4">
          No receipts uploaded for {{ selectedYear }} yet.
        </VAlert>
      </VCardText>
    </VCard>

    <!-- Upload Dialog -->
    <VDialog v-model="showUploadDialog" max-width="600">
      <VCard>
        <VCardTitle>
          <VIcon icon="lucide:upload" class="me-2" />
          Upload Business Receipt
        </VCardTitle>
        <VCardText>
          <VRow>
            <VCol cols="12">
              <VFileInput
                label="Receipt File *"
                prepend-icon=""
                prepend-inner-icon="lucide:file"
                :error-messages="uploadErrors.file"
                accept=".pdf,.jpg,.jpeg,.png,.gif"
                @change="onFileSelected"
              />
            </VCol>

            <VCol cols="12">
              <VSelect
                v-model="uploadForm.document_category_id"
                :items="documentCategories"
                item-title="name"
                item-value="id"
                label="Document Type *"
                prepend-inner-icon="lucide:folder"
                :error-messages="uploadErrors.document_category_id"
              />
            </VCol>

            <VCol cols="12">
              <VSelect
                v-model="uploadForm.tax_category_id"
                :items="taxCategories"
                item-title="label"
                item-value="id"
                label="Tax Category *"
                prepend-inner-icon="lucide:tag"
                :error-messages="uploadErrors.tax_category_id"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VTextField
                v-model="uploadForm.expense_date"
                type="date"
                label="Expense Date *"
                prepend-inner-icon="lucide:calendar"
                :error-messages="uploadErrors.expense_date"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VTextField
                v-model="uploadForm.expense_amount"
                type="number"
                step="0.01"
                label="Amount *"
                prepend-inner-icon="lucide:circle-dollar-sign"
                prefix="$"
                :error-messages="uploadErrors.expense_amount"
              />
            </VCol>

            <VCol cols="12">
              <VTextarea
                v-model="uploadForm.notes"
                label="Notes (optional)"
                prepend-inner-icon="lucide:file-text"
                rows="3"
              />
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="closeUploadDialog"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="loading"
            @click="uploadDocument"
          >
            Upload
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Snackbar -->
    <VSnackbar
      v-model="snackbar.show"
      :color="snackbar.color"
      :timeout="3000"
    >
      {{ snackbar.message }}
    </VSnackbar>
  </div>
</template>
