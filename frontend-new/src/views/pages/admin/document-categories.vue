<script setup lang="ts">
// @ts-nocheck
import { ref, onMounted, computed } from 'vue'
import { VueDraggable } from 'vue-draggable-plus'
import documentApi from '@/services/documentApi'

const loading = ref(false)
const categories = ref([])
const showDialog = ref(false)
const editingCategory = ref(null)
const showDeleteDialog = ref(false)
const categoryToDelete = ref(null)
const reordering = ref(false)

// Form
const categoryForm = ref({
  name: '',
  description: '',
  category_type: 'client_document',
  requires_policy: false,
  sort_order: 0,
  is_active: true,
})

const formValid = ref(false)
const rules = {
  required: v => !!v || 'Required',
  name: v => /^[A-Z0-9 _-]+$/.test(v) || 'Only uppercase letters, numbers, spaces, hyphens, and underscores allowed',
}

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

// Filter
const showInactive = ref(false)

const headers = [
  { title: 'Sort Order', key: 'sort_order', sortable: true, width: '120px' },
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Type', key: 'category_type', sortable: true, width: '150px' },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Document Count', key: 'document_count', sortable: true, width: '150px' },
  { title: 'Status', key: 'is_active', sortable: true, width: '120px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '200px', align: 'end' },
]

// Use a writable computed that works with draggable
const filteredCategories = computed({
  get: () => {
    if (showInactive.value) {
      return categories.value
    }
    return categories.value.filter(c => c.is_active)
  },
  set: (value) => {
    // When dragging, update the main categories array
    // Need to preserve inactive items if they exist
    if (showInactive.value) {
      categories.value = value
    } else {
      // Merge the reordered active items back with inactive items
      const inactiveItems = categories.value.filter(c => !c.is_active)
      categories.value = [...value, ...inactiveItems]
    }
  }
})

const loadCategories = async () => {
  loading.value = true
  try {
    const data = await documentApi.getAllCategories()
    // Sort by sort_order to ensure proper display
    categories.value = (data.data || []).sort((a, b) => a.sort_order - b.sort_order)
  } catch (error) {
    console.error('Failed to load categories:', error)
    showError('Failed to load categories')
  } finally {
    loading.value = false
  }
}

const handleDragEnd = async () => {
  // Update sort_order based on new positions
  const updates = filteredCategories.value.map((cat, index) => ({
    id: cat.id,
    sort_order: index + 1
  }))
  
  reordering.value = true
  try {
    await documentApi.reorderCategories(updates)
    // Update local sort_order values
    filteredCategories.value.forEach((cat, index) => {
      cat.sort_order = index + 1
    })
    showSuccess('Category order updated')
  } catch (error) {
    console.error('Failed to reorder categories:', error)
    showError('Failed to update category order')
    // Reload to get correct order
    await loadCategories()
  } finally {
    reordering.value = false
  }
}

const openCreateDialog = () => {
  editingCategory.value = null
  categoryForm.value = {
    name: '',
    description: '',
    category_type: 'client_document',
    requires_policy: false,
    sort_order: getNextSortOrder(),
    is_active: true,
  }
  showDialog.value = true
}

const openEditDialog = (category) => {
  editingCategory.value = category
  categoryForm.value = {
    name: category.name,
    description: category.description || '',
    category_type: category.category_type || 'client_document',
    requires_policy: category.requires_policy || false,
    sort_order: category.sort_order,
    is_active: category.is_active,
  }
  showDialog.value = true
}

const getNextSortOrder = () => {
  if (categories.value.length === 0) return 1
  return Math.max(...categories.value.map(c => c.sort_order)) + 1
}

const saveCategory = async () => {
  if (!formValid.value) return

  loading.value = true
  try {
    if (editingCategory.value) {
      // Update existing
      await documentApi.updateCategory(editingCategory.value.id, categoryForm.value)
      showSuccess(`Category "${categoryForm.value.name}" updated successfully`)
    } else {
      // Create new
      await documentApi.createCategory(categoryForm.value)
      showSuccess(`Category "${categoryForm.value.name}" created successfully`)
    }
    
    await loadCategories()
    closeDialog()
  } catch (error) {
    console.error('Save failed:', error)
    showError(error.response?.data?.error || 'Failed to save category')
  } finally {
    loading.value = false
  }
}

const toggleActive = async (category) => {
  try {
    await documentApi.toggleCategoryActive(category.id)
    const status = category.is_active ? 'deactivated' : 'activated'
    showSuccess(`Category "${category.name}" ${status}`)
    await loadCategories()
  } catch (error) {
    console.error('Toggle failed:', error)
    showError('Failed to toggle category status')
  }
}

const confirmDelete = (category) => {
  categoryToDelete.value = category
  showDeleteDialog.value = true
}

const deleteCategory = async () => {
  if (!categoryToDelete.value) return

  try {
    await documentApi.deleteCategory(categoryToDelete.value.id)
    showSuccess(`Category "${categoryToDelete.value.name}" deleted successfully`)
    await loadCategories()
  } catch (error) {
    console.error('Delete failed:', error)
    const errorMsg = error.response?.data?.error || 'Failed to delete category'
    showError(errorMsg)
  } finally {
    showDeleteDialog.value = false
    categoryToDelete.value = null
  }
}

const closeDialog = () => {
  showDialog.value = false
  editingCategory.value = null
  categoryForm.value = {
    name: '',
    description: '',
    sort_order: 0,
    is_active: true,
  }
}

const showSuccess = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

onMounted(async () => {
  await loadCategories()
})
</script>

<template>
  <div>
    <!-- Page Header -->
    <VRow class="mb-6">
      <VCol cols="12">
        <div class="d-flex justify-space-between align-center">
          <div>
            <h2 class="text-h4 mb-2">Document Categories</h2>
            <p class="text-body-1 text-medium-emphasis">
              Manage document categories for organizing client and business documents
            </p>
          </div>
          <VBtn
            color="primary"
            prepend-icon="lucide:plus"
            @click="openCreateDialog"
          >
            Add Category
          </VBtn>
        </div>
      </VCol>
    </VRow>

    <!-- Filters -->
    <VRow class="mb-4">
      <VCol cols="12" md="auto">
        <VCheckbox
          v-model="showInactive"
          label="Show inactive categories"
          density="compact"
        />
      </VCol>
      <VCol cols="12" md="auto">
        <VAlert
          type="info"
          variant="tonal"
          density="compact"
          class="mb-0"
        >
          <VIcon icon="lucide:grip-vertical" size="16" class="me-2" />
          Drag categories to reorder
        </VAlert>
      </VCol>
    </VRow>

    <!-- Categories List -->
    <VCard>
      <VCardText>
        <VAlert
          v-if="reordering"
          type="info"
          variant="tonal"
          density="compact"
          class="mb-4"
        >
          <VIcon icon="lucide:loader-2" class="animate-spin me-2" />
          Saving new order...
        </VAlert>
        
        <div v-if="loading" class="text-center pa-8">
          <VProgressCircular indeterminate color="primary" />
        </div>
        
        <div v-else-if="filteredCategories.length === 0" class="text-center pa-8">
          <VIcon icon="lucide:folder" size="64" color="grey" class="mb-4" />
          <div class="text-h6 text-medium-emphasis">No categories found</div>
        </div>
        
        <VueDraggable
          v-else
          v-model="filteredCategories"
          handle=".drag-handle"
          @end="handleDragEnd"
          class="category-list"
        >
          <VCard
            v-for="item in filteredCategories"
            :key="item.id"
            variant="outlined"
            class="mb-3 category-item"
            :class="{ 'opacity-50': !item.is_active }"
          >
              <VCardText class="pa-4">
                <VRow align="center">
                  <!-- Drag Handle -->
                  <VCol cols="auto">
                    <VIcon
                      icon="lucide:grip-vertical"
                      size="20"
                      class="drag-handle cursor-move text-medium-emphasis"
                    />
                  </VCol>
                  
                  <!-- Sort Order -->
                  <VCol cols="auto">
                    <VChip size="small" variant="tonal">
                      {{ item.sort_order }}
                    </VChip>
                  </VCol>
                  
                  <!-- Name & Description -->
                  <VCol>
                    <div class="font-weight-medium">{{ item.name }}</div>
                    <div v-if="item.description" class="text-caption text-medium-emphasis">
                      {{ item.description }}
                    </div>
                  </VCol>
                  
                  <!-- Type -->
                  <VCol cols="auto">
                    <VChip
                      size="small"
                      :color="item.category_type === 'client_document' ? 'primary' : item.category_type === 'tax_document' ? 'warning' : 'default'"
                    >
                      {{ item.category_type === 'client_document' ? 'Client' : item.category_type === 'tax_document' ? 'Tax' : 'General' }}
                    </VChip>
                  </VCol>
                  
                  <!-- Document Count -->
                  <VCol cols="auto">
                    <VChip
                      size="small"
                      variant="tonal"
                      :color="item.document_count > 0 ? 'primary' : 'default'"
                    >
                      {{ item.document_count || 0 }} docs
                    </VChip>
                  </VCol>
                  
                  <!-- Status -->
                  <VCol cols="auto">
                    <VChip
                      :color="item.is_active ? 'success' : 'default'"
                      size="small"
                    >
                      {{ item.is_active ? 'Active' : 'Inactive' }}
                    </VChip>
                  </VCol>
                  
                  <!-- Actions -->
                  <VCol cols="auto">
                    <div class="d-flex gap-1">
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
                        <span>Edit Category</span>
                      </VTooltip>

                      <VTooltip location="top">
                        <template #activator="{ props }">
                          <VBtn
                            v-bind="props"
                            icon
                            size="small"
                            variant="text"
                            :color="item.is_active ? 'warning' : 'success'"
                            @click="toggleActive(item)"
                          >
                            <VIcon :icon="item.is_active ? 'lucide:eye-off' : 'lucide:eye'" size="20" />
                          </VBtn>
                        </template>
                        <span>{{ item.is_active ? 'Deactivate' : 'Activate' }}</span>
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
                            :disabled="item.document_count > 0"
                          >
                            <VIcon icon="lucide:trash-2" size="20" />
                          </VBtn>
                        </template>
                        <span>{{ item.document_count > 0 ? 'Cannot delete - has documents' : 'Delete Category' }}</span>
                      </VTooltip>
                    </div>
                  </VCol>
                </VRow>
              </VCardText>
            </VCard>
        </VueDraggable>
      </VCardText>
    </VCard>

    <!-- Create/Edit Dialog -->
    <VDialog
      v-model="showDialog"
      max-width="600"
      persistent
    >
      <VCard>
        <VCardTitle class="d-flex align-center">
          <VIcon icon="lucide:folder" class="me-2" />
          {{ editingCategory ? 'Edit Category' : 'Create Category' }}
        </VCardTitle>

        <VCardText>
          <VForm v-model="formValid">
            <VRow>
              <VCol cols="12">
                <VTextField
                  v-model="categoryForm.name"
                  label="Category Name *"
                  placeholder="e.g., MVR, LICENSE, AUTO NB"
                  :rules="[rules.required, rules.name]"
                  hint="Uppercase letters, numbers, spaces, hyphens, and underscores only"
                  persistent-hint
                  required
                />
              </VCol>

              <VCol cols="12">
                <VTextarea
                  v-model="categoryForm.description"
                  label="Description"
                  placeholder="Brief description of this category..."
                  rows="3"
                />
              </VCol>

              <VCol cols="12" md="6">
                <VSelect
                  v-model="categoryForm.category_type"
                  label="Category Type *"
                  :items="[
                    { title: 'Client Documents', value: 'client_document' },
                    { title: 'Tax Documents', value: 'tax_document' },
                    { title: 'General', value: 'general' }
                  ]"
                  :rules="[rules.required]"
                  hint="Determines where this category appears"
                  persistent-hint
                  required
                />
              </VCol>

              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="categoryForm.requires_policy"
                  label="Requires Policy"
                  hint="Policy selection mandatory when uploading"
                  persistent-hint
                />
              </VCol>

              <VCol cols="12" md="6">
                <VCheckbox
                  v-model="categoryForm.is_active"
                  label="Active"
                  color="success"
                />
              </VCol>
            </VRow>
          </VForm>
        </VCardText>

        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="closeDialog"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveCategory"
            :disabled="!formValid"
            :loading="loading"
          >
            {{ editingCategory ? 'Update' : 'Create' }}
          </VBtn>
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
          <p class="mb-2">
            Are you sure you want to delete <strong>{{ categoryToDelete?.name }}</strong>?
          </p>
          <VAlert
            v-if="categoryToDelete?.document_count > 0"
            type="error"
            variant="tonal"
            density="compact"
          >
            This category has {{ categoryToDelete.document_count }} document(s) and cannot be deleted. 
            Deactivate it instead.
          </VAlert>
          <p v-else class="text-medium-emphasis">
            This action cannot be undone.
          </p>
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
            @click="deleteCategory"
            :disabled="categoryToDelete?.document_count > 0"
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
.drag-handle {
  cursor: move;
  transition: color 0.2s;
}

.drag-handle:hover {
  color: rgb(var(--v-theme-primary)) !important;
}

.category-item {
  transition: all 0.3s ease;
}

.category-item:hover {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.cursor-move {
  cursor: move;
}

.animate-spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
</style>