<script setup>
import { ref, onMounted, computed } from 'vue'
import { VueDraggable } from 'vue-draggable-plus'
import { getTemplates, deleteTemplate } from '@/services/templateApi'
import documentApi from '@/services/documentApi'
import TemplateUploadDialog from '@/components/TemplateUploadDialog.vue'
import FieldMappingDialog from '@/components/FieldMappingDialog.vue'
import GenerateDocumentDialog from '@/components/GenerateDocumentDialog.vue'

const loading = ref(false)
const templates = ref([])
const categories = ref([])
const expandedCategories = ref([])

// Dialogs
const showUploadDialog = ref(false)
const showFieldMappingDialog = ref(false)
const showGenerateDialog = ref(false)
const showEditTemplateDialog = ref(false)
const showDeleteTemplateDialog = ref(false)
const showCategoryDialog = ref(false)
const showDeleteCategoryDialog = ref(false)

// Selected items
const selectedTemplateId = ref(null)
const selectedTemplate = ref(null)
const editingTemplate = ref(null)
const templateToDelete = ref(null)
const editingCategory = ref(null)
const categoryToDelete = ref(null)

// Forms
const editTemplateForm = ref({
  name: '',
  description: '',
  category: '',
  requires_policy: false,
  show_coverages: false,
  show_certificate_holder: false,
  show_named_insured: false,
  is_active: true
})

const categoryForm = ref({
  name: '',
  description: '',
  category_type: 'client_document',
  requires_policy: false,
  sort_order: 0,
  is_active: true,
})

// Filters
const showInactive = ref(false)
const searchQuery = ref('')

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

// Validation
const formValid = ref(false)
const categoryFormValid = ref(false)
const rules = {
  required: v => !!v || 'Required',
  categoryName: v => /^[A-Z0-9 _-]+$/.test(v) || 'Only uppercase letters, numbers, spaces, hyphens, and underscores allowed',
}

// Computed: group templates by category
const templatesByCategory = computed(() => {
  const grouped = {}
  
  // Initialize with all categories
  categories.value.forEach(cat => {
    if (showInactive.value || cat.is_active) {
      grouped[cat.name] = {
        category: cat,
        templates: []
      }
    }
  })
  
  // Add uncategorized group
  grouped['UNCATEGORIZED'] = {
    category: { name: 'UNCATEGORIZED', description: 'Templates without a category', is_active: true },
    templates: []
  }
  
  // Group templates
  let templateList = templates.value
  
  // Filter by active status
  if (!showInactive.value) {
    templateList = templateList.filter(t => t.is_active)
  }
  
  // Filter by search
  if (searchQuery.value) {
    const query = searchQuery.value.toLowerCase()
    templateList = templateList.filter(t =>
      t.name.toLowerCase().includes(query) ||
      (t.description && t.description.toLowerCase().includes(query))
    )
  }
  
  templateList.forEach(template => {
    const categoryName = template.category || 'UNCATEGORIZED'
    if (grouped[categoryName]) {
      grouped[categoryName].templates.push(template)
    } else {
      // Category doesn't exist (legacy), add to uncategorized
      grouped['UNCATEGORIZED'].templates.push(template)
    }
  })
  
  return grouped
})

// Computed: category options for template upload/edit
const categoryOptions = computed(() => {
  return categories.value
    .filter(cat => cat.is_active)
    .map(cat => ({
      value: cat.name,
      title: cat.name
    }))
})

// Computed: visible categories (filtered by active status)
const visibleCategories = computed(() => {
  if (showInactive.value) {
    return categories.value
  }
  return categories.value.filter(cat => cat.is_active)
})

const loadTemplates = async () => {
  loading.value = true
  try {
    const response = await getTemplates({ is_active: showInactive.value ? undefined : true })
    templates.value = response.data || []
    console.log('Templates loaded:', templates.value.length, templates.value)
  } catch (error) {
    console.error('Failed to load templates:', error)
    showError('Failed to load templates')
  } finally {
    loading.value = false
  }
}

const loadCategories = async () => {
  loading.value = true
  try {
    const data = await documentApi.getAllCategories()
    categories.value = (data.data || []).sort((a, b) => a.sort_order - b.sort_order)
    console.log('Categories loaded:', categories.value.length, categories.value)
    console.log('Sample category:', categories.value[0])
    console.log('Active categories:', categories.value.filter(c => c.is_active).length)
  } catch (error) {
    console.error('Failed to load categories:', error)
    showError('Failed to load categories')
  } finally {
    loading.value = false
  }
}

const handleDragEnd = async () => {
  // Update sort_order based on new positions
  const updates = categories.value.map((cat, index) => ({
    id: cat.id,
    sort_order: index + 1
  }))
  
  try {
    await documentApi.reorderCategories(updates)
    categories.value.forEach((cat, index) => {
      cat.sort_order = index + 1
    })
    showSuccess('Category order updated')
  } catch (error) {
    console.error('Failed to reorder categories:', error)
    showError('Failed to update category order')
    await loadCategories()
  }
}

// Helper function to get templates for a specific category
const getTemplatesForCategory = (categoryName) => {
  let templateList = templates.value
  
  // Filter by active status
  if (!showInactive.value) {
    templateList = templateList.filter(t => t.is_active)
  }
  
  // Filter by search
  if (searchQuery.value) {
    const query = searchQuery.value.toLowerCase()
    templateList = templateList.filter(t =>
      t.name.toLowerCase().includes(query) ||
      (t.description && t.description.toLowerCase().includes(query))
    )
  }
  
  // Filter by category
  if (categoryName === 'UNCATEGORIZED') {
    return templateList.filter(t => !t.category || t.category === '')
  } else {
    return templateList.filter(t => t.category === categoryName)
  }
}

// Toggle category expand/collapse
const toggleCategory = (categoryId) => {
  const index = expandedCategories.value.indexOf(categoryId)
  if (index > -1) {
    expandedCategories.value.splice(index, 1)
  } else {
    expandedCategories.value.push(categoryId)
  }
}

// Template actions
const handleUploadComplete = template => {
  showSuccess(`Template "${template.name}" uploaded successfully`)
  loadTemplates()
  
  // Open field mapping dialog
  selectedTemplateId.value = template.id
  showFieldMappingDialog.value = true
}

const handleFieldMappingSaved = () => {
  showSuccess('Field mappings saved successfully')
  loadTemplates()
}

const openFieldMapping = template => {
  selectedTemplateId.value = template.id
  showFieldMappingDialog.value = true
}

const openGenerate = template => {
  selectedTemplate.value = template
  selectedTemplateId.value = template.id
  showGenerateDialog.value = true
}

const handleDocumentGenerated = document => {
  showSuccess(`Document "${document.filename}" generated successfully!`)
}

const openEditTemplate = template => {
  editingTemplate.value = template
  editTemplateForm.value = {
    name: template.name,
    description: template.description || '',
    category: template.category,
    requires_policy: template.requires_policy || false,
    show_coverages: template.show_coverages || false,
    show_certificate_holder: template.show_certificate_holder || false,
    show_named_insured: template.show_named_insured || false,
    is_active: template.is_active !== false
  }
  showEditTemplateDialog.value = true
}

const handleSaveEditTemplate = async () => {
  if (!editingTemplate.value) return
  
  loading.value = true
  try {
    const { updateTemplate } = await import('@/services/templateApi')
    await updateTemplate(editingTemplate.value.id, editTemplateForm.value)
    showSuccess(`Template "${editTemplateForm.value.name}" updated successfully`)
    await loadTemplates()
    showEditTemplateDialog.value = false
    editingTemplate.value = null
  } catch (error) {
    console.error('Update failed:', error)
    showError(error.response?.data?.message || 'Failed to update template')
  } finally {
    loading.value = false
  }
}

const confirmDeleteTemplate = template => {
  templateToDelete.value = template
  showDeleteTemplateDialog.value = true
}

const handleDeleteTemplate = async () => {
  if (!templateToDelete.value) return

  loading.value = true
  try {
    await deleteTemplate(templateToDelete.value.id)
    showSuccess(`Template "${templateToDelete.value.name}" deleted successfully`)
    await loadTemplates()
    showDeleteTemplateDialog.value = false
    templateToDelete.value = null
  } catch (error) {
    console.error('Delete failed:', error)
    showError(error.response?.data?.message || 'Failed to delete template')
  } finally {
    loading.value = false
  }
}

// Category actions
const openCreateCategory = () => {
  editingCategory.value = null
  categoryForm.value = {
    name: '',
    description: '',
    category_type: 'client_document',
    requires_policy: false,
    sort_order: getNextSortOrder(),
    is_active: true,
  }
  showCategoryDialog.value = true
}

const openEditCategory = (category) => {
  editingCategory.value = category
  categoryForm.value = {
    name: category.name,
    description: category.description || '',
    category_type: category.category_type || 'client_document',
    requires_policy: category.requires_policy || false,
    sort_order: category.sort_order,
    is_active: category.is_active,
  }
  showCategoryDialog.value = true
}

const getNextSortOrder = () => {
  if (categories.value.length === 0) return 1
  return Math.max(...categories.value.map(c => c.sort_order)) + 1
}

const saveCategory = async () => {
  if (!categoryFormValid.value) return

  loading.value = true
  try {
    if (editingCategory.value) {
      await documentApi.updateCategory(editingCategory.value.id, categoryForm.value)
      showSuccess(`Category "${categoryForm.value.name}" updated successfully`)
    } else {
      await documentApi.createCategory(categoryForm.value)
      showSuccess(`Category "${categoryForm.value.name}" created successfully`)
    }
    
    await loadCategories()
    showCategoryDialog.value = false
    editingCategory.value = null
  } catch (error) {
    console.error('Save failed:', error)
    showError(error.response?.data?.message || 'Failed to save category')
  } finally {
    loading.value = false
  }
}

const confirmDeleteCategory = (category) => {
  categoryToDelete.value = category
  showDeleteCategoryDialog.value = true
}

const handleDeleteCategory = async () => {
  if (!categoryToDelete.value) return

  loading.value = true
  try {
    await documentApi.deleteCategory(categoryToDelete.value.id)
    showSuccess(`Category "${categoryToDelete.value.name}" deleted successfully`)
    await loadCategories()
    await loadTemplates() // Reload to update templates
    showDeleteCategoryDialog.value = false
    categoryToDelete.value = null
  } catch (error) {
    console.error('Delete failed:', error)
    showError(error.response?.data?.message || 'Failed to delete category')
  } finally {
    loading.value = false
  }
}

const showSuccess = message => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = message => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

const formatDate = dateString => {
  if (!dateString) return 'N/A'
  const date = new Date(dateString)
  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

const getFieldCount = template => {
  try {
    const mappings = typeof template.field_mappings === 'string' 
      ? JSON.parse(template.field_mappings) 
      : template.field_mappings
    const dbFields = mappings?.database_fields?.length || 0
    const customFields = mappings?.custom_fields?.length || 0
    return dbFields + customFields
  } catch {
    return 0
  }
}

const getCategoryIcon = (categoryName) => {
  const iconMap = {
    'CERTIFICATE': 'ri-medal-line',
    'BINDER': 'ri-file-text-line',
    'INVOICE': 'ri-bill-line',
    'POLICY': 'ri-file-shield-line',
    'COMMERCIAL': 'ri-building-line',
    'AUTO': 'ri-car-line',
    'HOME': 'ri-home-line',
    'UNCATEGORIZED': 'ri-folder-unknow-line'
  }
  return iconMap[categoryName] || 'ri-folder-line'
}

const getCategoryColor = (categoryName) => {
  const colorMap = {
    'CERTIFICATE': 'success',
    'BINDER': 'info',
    'INVOICE': 'warning',
    'POLICY': 'primary',
    'COMMERCIAL': 'purple',
    'AUTO': 'blue',
    'HOME': 'green',
    'UNCATEGORIZED': 'grey'
  }
  return colorMap[categoryName] || 'default'
}

onMounted(() => {
  loadTemplates()
  loadCategories()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div>
          <div class="text-h5">
            Document Templates & Categories
          </div>
          <div class="text-caption text-medium-emphasis">
            Manage categories and .docx templates for automated document generation
          </div>
        </div>
        <div class="d-flex gap-2">
          <VBtn
            color="info"
            variant="outlined"
            prepend-icon="ri-add-line"
            @click="openCreateCategory"
          >
            New Category
          </VBtn>
          <VBtn
            color="primary"
            prepend-icon="ri-upload-line"
            @click="showUploadDialog = true"
          >
            Upload Template
          </VBtn>
        </div>
      </VCardTitle>

      <VDivider />

      <!-- Filters -->
      <VCardText>
        <VRow>
          <VCol cols="12" md="8">
            <VTextField
              v-model="searchQuery"
              label="Search Templates"
              prepend-inner-icon="ri-search-line"
              placeholder="Search by template name or description..."
              clearable
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="4" class="d-flex align-center">
            <VCheckbox
              v-model="showInactive"
              label="Show inactive items"
              density="compact"
              hide-details
              @change="() => { loadTemplates(); loadCategories(); }"
            />
          </VCol>
        </VRow>
      </VCardText>

      <VDivider />

      <!-- Categories with drag-drop reorder -->
      <VCardText>
        <VAlert v-if="categories.length === 0 && !loading" type="warning" class="mb-4">
          No categories found. Click "New Category" to create one.
        </VAlert>
        <VAlert v-if="loading" type="info" class="mb-4">
          Loading...
        </VAlert>
        
        <VueDraggable
          v-model="categories"
          :animation="200"
          handle=".drag-handle"
          @end="handleDragEnd"
          item-key="id"
        >
          <VCard
            v-for="category in categories"
            :key="category.id"
            variant="outlined"
            class="category-card mb-2"
          >
              <VCardTitle class="d-flex align-center py-3">
                <VIcon
                  icon="ri-draggable"
                  class="drag-handle me-3 cursor-move"
                  size="small"
                />
                <VIcon
                  :icon="getCategoryIcon(category.name)"
                  :color="getCategoryColor(category.name)"
                  class="me-3"
                />
                <div class="flex-grow-1">
                  <div class="font-weight-medium">
                    {{ category.name }}
                    <VChip
                      v-if="!category.is_active"
                      size="x-small"
                      color="error"
                      class="ms-2"
                    >
                      Inactive
                    </VChip>
                  </div>
                  <div class="text-caption text-medium-emphasis">
                    {{ category.description || 'No description' }} • {{ getTemplatesForCategory(category.name).length }} template(s)
                  </div>
                </div>
                <VBtn
                  icon
                  size="small"
                  variant="text"
                  @click.stop="toggleCategory(category.id)"
                >
                  <VIcon :icon="expandedCategories.includes(category.id) ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'" />
                </VBtn>
                <VBtn
                  icon
                  size="small"
                  variant="text"
                  @click.stop="openEditCategory(category)"
                >
                  <VIcon icon="ri-edit-line" />
                  <VTooltip activator="parent">Edit Category</VTooltip>
                </VBtn>
                <VBtn
                  v-if="getTemplatesForCategory(category.name).length === 0"
                  icon
                  size="small"
                  variant="text"
                  color="error"
                  @click.stop="confirmDeleteCategory(category)"
                >
                  <VIcon icon="ri-delete-bin-line" />
                  <VTooltip activator="parent">Delete Category</VTooltip>
                </VBtn>
              </VCardTitle>

              <VDivider v-if="expandedCategories.includes(category.id)" />

              <VCardText v-show="expandedCategories.includes(category.id)">
                <VList v-if="getTemplatesForCategory(category.name).length > 0" density="compact">
                  <VListItem
                    v-for="template in getTemplatesForCategory(category.name)"
                    :key="template.id"
                    :class="{ 'bg-surface-variant': !template.is_active }"
                  >
                    <template #prepend>
                      <VIcon
                        :icon="template.is_active ? 'ri-file-text-line' : 'ri-file-forbid-line'"
                        :color="template.is_active ? 'primary' : 'grey'"
                      />
                    </template>

                    <VListItemTitle>
                      {{ template.name }}
                      <VChip
                        v-if="!template.is_active"
                        size="x-small"
                        color="error"
                        class="ms-2"
                      >
                        Inactive
                      </VChip>
                    </VListItemTitle>
                    <VListItemSubtitle>
                      {{ template.description || 'No description' }} •
                      {{ getFieldCount(template) }} field(s) mapped •
                      Version {{ template.version }} •
                      Uploaded {{ formatDate(template.created_at) }}
                    </VListItemSubtitle>

                    <template #append>
                      <div class="d-flex gap-1">
                        <VBtn
                          icon
                          size="small"
                          variant="text"
                          color="success"
                          @click="openGenerate(template)"
                        >
                          <VIcon icon="ri-file-add-line" />
                          <VTooltip activator="parent">Generate Document</VTooltip>
                        </VBtn>
                        <VBtn
                          icon
                          size="small"
                          variant="text"
                          color="info"
                          @click="openFieldMapping(template)"
                        >
                          <VIcon icon="ri-settings-3-line" />
                          <VTooltip activator="parent">Field Mappings</VTooltip>
                        </VBtn>
                        <VBtn
                          icon
                          size="small"
                          variant="text"
                          color="warning"
                          @click="openEditTemplate(template)"
                        >
                          <VIcon icon="ri-edit-line" />
                          <VTooltip activator="parent">Edit Template</VTooltip>
                        </VBtn>
                        <VBtn
                          icon
                          size="small"
                          variant="text"
                          color="error"
                          @click="confirmDeleteTemplate(template)"
                        >
                          <VIcon icon="ri-delete-bin-line" />
                          <VTooltip activator="parent">Delete Template</VTooltip>
                        </VBtn>
                      </div>
                    </template>
                  </VListItem>
                </VList>

                <VAlert
                  v-else
                  type="info"
                  variant="tonal"
                  density="compact"
                >
                  No templates in this category. Upload a template with this category to populate it.
                </VAlert>
              </VCardText>
            </VCard>
        </VueDraggable>

        <!-- Uncategorized (not draggable) -->
        <VCard
          v-if="getTemplatesForCategory('UNCATEGORIZED').length > 0"
          variant="outlined"
          class="mt-2"
        >
          <VCardTitle class="d-flex align-center py-3">
            <VIcon
              icon="ri-folder-unknow-line"
              color="grey"
              class="me-3 ms-8"
            />
            <div class="flex-grow-1">
              <div class="font-weight-medium">UNCATEGORIZED</div>
              <div class="text-caption text-medium-emphasis">
                Templates without a category • {{ getTemplatesForCategory('UNCATEGORIZED').length }} template(s)
              </div>
            </div>
            <VBtn
              icon
              size="small"
              variant="text"
              @click.stop="toggleCategory('UNCATEGORIZED')"
            >
              <VIcon :icon="expandedCategories.includes('UNCATEGORIZED') ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'" />
            </VBtn>
          </VCardTitle>

          <VDivider v-if="expandedCategories.includes('UNCATEGORIZED')" />

          <VCardText v-show="expandedCategories.includes('UNCATEGORIZED')">
              <VList density="compact">
                <VListItem
                  v-for="template in getTemplatesForCategory('UNCATEGORIZED')"
                  :key="template.id"
                  :class="{ 'bg-surface-variant': !template.is_active }"
                >
                  <template #prepend>
                    <VIcon
                      :icon="template.is_active ? 'ri-file-text-line' : 'ri-file-forbid-line'"
                      :color="template.is_active ? 'primary' : 'grey'"
                    />
                  </template>

                  <VListItemTitle>
                    {{ template.name }}
                    <VChip
                      v-if="!template.is_active"
                      size="x-small"
                      color="error"
                      class="ms-2"
                    >
                      Inactive
                    </VChip>
                  </VListItemTitle>
                  <VListItemSubtitle>
                    {{ template.description || 'No description' }} •
                    {{ getFieldCount(template) }} field(s) mapped •
                    Version {{ template.version }} •
                    Uploaded {{ formatDate(template.created_at) }}
                  </VListItemSubtitle>

                  <template #append>
                    <div class="d-flex gap-1">
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="success"
                        @click="openGenerate(template)"
                      >
                        <VIcon icon="ri-file-add-line" />
                        <VTooltip activator="parent">Generate Document</VTooltip>
                      </VBtn>
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="info"
                        @click="openFieldMapping(template)"
                      >
                        <VIcon icon="ri-settings-3-line" />
                        <VTooltip activator="parent">Field Mappings</VTooltip>
                      </VBtn>
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="warning"
                        @click="openEditTemplate(template)"
                      >
                        <VIcon icon="ri-edit-line" />
                        <VTooltip activator="parent">Edit Template</VTooltip>
                      </VBtn>
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        color="error"
                        @click="confirmDeleteTemplate(template)"
                      >
                        <VIcon icon="ri-delete-bin-line" />
                        <VTooltip activator="parent">Delete Template</VTooltip>
                      </VBtn>
                    </div>
                  </template>
                </VListItem>
              </VList>
            </VCardText>
          </VCard>
      </VCardText>
    </VCard>

    <!-- Template Upload Dialog -->
    <TemplateUploadDialog
      v-model="showUploadDialog"
      :categories="categoryOptions"
      @upload-complete="handleUploadComplete"
    />

    <!-- Field Mapping Dialog -->
    <FieldMappingDialog
      v-model="showFieldMappingDialog"
      :template-id="selectedTemplateId"
      @saved="handleFieldMappingSaved"
    />

    <!-- Generate Document Dialog -->
    <GenerateDocumentDialog
      v-model="showGenerateDialog"
      :template="selectedTemplate"
      :template-id="selectedTemplateId"
      @document-generated="handleDocumentGenerated"
    />

    <!-- Edit Template Dialog -->
    <VDialog v-model="showEditTemplateDialog" max-width="600">
      <VCard>
        <VCardTitle>Edit Template</VCardTitle>
        <VCardText>
          <VForm v-model="formValid">
            <VRow>
              <VCol cols="12">
                <VTextField
                  v-model="editTemplateForm.name"
                  label="Template Name"
                  :rules="[rules.required]"
                />
              </VCol>
              <VCol cols="12">
                <VTextarea
                  v-model="editTemplateForm.description"
                  label="Description"
                  rows="2"
                />
              </VCol>
              <VCol cols="12">
                <VSelect
                  v-model="editTemplateForm.category"
                  label="Category"
                  :items="categoryOptions"
                  :rules="[rules.required]"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="editTemplateForm.requires_policy"
                  label="Requires Policy"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="editTemplateForm.is_active"
                  label="Active"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="editTemplateForm.show_coverages"
                  label="Show Coverages"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="editTemplateForm.show_certificate_holder"
                  label="Show Certificate Holder"
                  density="compact"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="editTemplateForm.show_named_insured"
                  label="Show Named Insured"
                  density="compact"
                />
              </VCol>
            </VRow>
          </VForm>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="showEditTemplateDialog = false">Cancel</VBtn>
          <VBtn color="primary" @click="handleSaveEditTemplate" :disabled="!formValid">Save</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Template Dialog -->
    <VDialog v-model="showDeleteTemplateDialog" max-width="400">
      <VCard>
        <VCardTitle>Delete Template</VCardTitle>
        <VCardText>
          Are you sure you want to delete "{{ templateToDelete?.name }}"? This action cannot be undone.
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="showDeleteTemplateDialog = false">Cancel</VBtn>
          <VBtn color="error" @click="handleDeleteTemplate">Delete</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Category Dialog -->
    <VDialog v-model="showCategoryDialog" max-width="600">
      <VCard>
        <VCardTitle>{{ editingCategory ? 'Edit' : 'Create' }} Category</VCardTitle>
        <VCardText>
          <VForm v-model="categoryFormValid">
            <VRow>
              <VCol cols="12">
                <VTextField
                  v-model="categoryForm.name"
                  label="Category Name"
                  :rules="[rules.required, rules.categoryName]"
                  hint="Uppercase letters, numbers, spaces, hyphens, and underscores only"
                  persistent-hint
                />
              </VCol>
              <VCol cols="12">
                <VTextarea
                  v-model="categoryForm.description"
                  label="Description"
                  rows="2"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VSelect
                  v-model="categoryForm.category_type"
                  label="Category Type"
                  :items="[
                    { value: 'client_document', title: 'Client Document' },
                    { value: 'policy_document', title: 'Policy Document' },
                    { value: 'certificate', title: 'Certificate' },
                    { value: 'commercial', title: 'Commercial' }
                  ]"
                  :rules="[rules.required]"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="categoryForm.is_active"
                  label="Active"
                  density="compact"
                />
              </VCol>
              <VCol cols="12">
                <VCheckbox
                  v-model="categoryForm.requires_policy"
                  label="Requires Policy Selection"
                  density="compact"
                />
              </VCol>
            </VRow>
          </VForm>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="showCategoryDialog = false">Cancel</VBtn>
          <VBtn color="primary" @click="saveCategory" :disabled="!categoryFormValid">
            {{ editingCategory ? 'Update' : 'Create' }}
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Category Dialog -->
    <VDialog v-model="showDeleteCategoryDialog" max-width="400">
      <VCard>
        <VCardTitle>Delete Category</VCardTitle>
        <VCardText>
          Are you sure you want to delete category "{{ categoryToDelete?.name }}"?
          <VAlert type="warning" variant="tonal" class="mt-4">
            This will not delete templates in this category, they will become uncategorized.
          </VAlert>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="showDeleteCategoryDialog = false">Cancel</VBtn>
          <VBtn color="error" @click="handleDeleteCategory">Delete</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Snackbar -->
    <VSnackbar v-model="snackbar" :color="snackbarColor" :timeout="3000">
      {{ snackbarMessage }}
    </VSnackbar>
  </div>
</template>

<style scoped>
.cursor-move {
  cursor: move;
}

.drag-handle {
  opacity: 0.3;
  transition: opacity 0.2s;
}

.drag-handle:hover {
  opacity: 1;
}
</style>
