<script setup>
import { ref, onMounted, computed } from 'vue'
import documentApi from '@/services/documentApi'

const loading = ref(false)
const categories = ref([])
const showDialog = ref(false)
const editingCategory = ref(null)
const showDeleteDialog = ref(false)
const categoryToDelete = ref(null)

// Drag and drop state
const draggedIndex = ref(null)
const dragOverIndex = ref(null)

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

const filteredCategories = computed(() => {
  if (showInactive.value) {
    return categories.value
  }
  return categories.value.filter(c => c.is_active)
})

const loadCategories = async () => {
  loading.value = true
  try {
    const data = await documentApi.getAllCategories()
    categories.value = data.data || []
  } catch (error) {
    console.error('Failed to load categories:', error)
    showError('Failed to load categories')
  } finally {
    loading.value = false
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

// Drag and drop handlers
const handleDragStart = (index) => {
  draggedIndex.value = index
}

const handleDragOver = (index) => {
  if (draggedIndex.value === null) return
  dragOverIndex.value = index
}

const handleDragEnd = async () => {
  if (draggedIndex.value === null || dragOverIndex.value === null) {
    draggedIndex.value = null
    dragOverIndex.value = null
    return
  }

  if (draggedIndex.value === dragOverIndex.value) {
    draggedIndex.value = null
    dragOverIndex.value = null
    return
  }

  // Reorder the array
  const items = [...filteredCategories.value]
  const [movedItem] = items.splice(draggedIndex.value, 1)
  items.splice(dragOverIndex.value, 0, movedItem)

  // Update sort_order for all items
  const updates = items.map((item, index) => ({
    id: item.id,
    sort_order: index + 1
  }))

  try {
    // Update all categories with new sort order
    loading.value = true
    await Promise.all(
      updates.map(update => 
        documentApi.updateCategory(update.id, { sort_order: update.sort_order })
      )
    )
    
    showSuccess('Category order updated successfully')
    await loadCategories()
  } catch (error) {
    console.error('Failed to update sort order:', error)
    showError('Failed to update category order')
  } finally {
    loading.value = false
    draggedIndex.value = null
    dragOverIndex.value = null
  }
}

const handleDragLeave = () => {
  dragOverIndex.value = null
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
            prepend-icon="ri-add-line"
            @click="openCreateDialog"
          >
            Add Category
          </VBtn>
        </div>
      </VCol>
    </VRow>

    <!-- Filters -->
    <VRow class="mb-4">
      <VCol cols="12" md="3">
        <VCheckbox
          v-model="showInactive"
          label="Show inactive categories"
          density="compact"
        />
      </VCol>
    </VRow>

    <!-- Categories List (Draggable) -->
    <VCard>
      <VCardText>
        <VAlert
          v-if="filteredCategories.length > 0"
          type="info"
          variant="tonal"
          density="compact"
          class="mb-4"
        >
          <VIcon icon="ri-drag-move-line" class="me-2" />
          Drag and drop categories to reorder them
        </VAlert>

        <VProgressLinear
          v-if="loading"
          indeterminate
          color="primary"
          class="mb-4"
        />

        <div v-if="filteredCategories.length === 0" class="text-center pa-8 text-medium-emphasis">
          <VIcon icon="ri-folder-line" size="48" class="mb-2" />
          <div class="text-h6">No categories found</div>
          <div class="text-body-2">Create a category to get started</div>
        </div>

        <VList v-else class="pa-0">
          <VListItem
            v-for="(item, index) in filteredCategories"
            :key="item.id"
            draggable="true"
            @dragstart="handleDragStart(index)"
            @dragover.prevent="handleDragOver(index)"
            @dragend="handleDragEnd"
            @dragleave="handleDragLeave"
            :class="{
              'drag-over': dragOverIndex === index && draggedIndex !== index,
              'dragging': draggedIndex === index
            }"
            class="category-item mb-2 pa-4"
          >
            <template #prepend>
              <VIcon icon="ri-drag-move-line" class="drag-handle me-3" size="20" />
            </template>

            <VListItemTitle class="d-flex align-center gap-2">
              <span class="font-weight-medium">{{ item.name }}</span>
              <VChip
                size="x-small"
                :color="item.category_type === 'client_document' ? 'primary' : item.category_type === 'tax_document' ? 'warning' : 'default'"
              >
                {{ item.category_type === 'client_document' ? 'Client' : item.category_type === 'tax_document' ? 'Tax' : 'General' }}
              </VChip>
              <VChip
                :color="item.is_active ? 'success' : 'default'"
                size="x-small"
              >
                {{ item.is_active ? 'Active' : 'Inactive' }}
              </VChip>
            </VListItemTitle>

            <VListItemSubtitle class="mt-1">
              <div class="d-flex align-center gap-4">
                <span class="text-caption">{{ item.description || 'No description' }}</span>
                <VChip
                  size="x-small"
                  variant="tonal"
                  :color="item.document_count > 0 ? 'primary' : 'default'"
                >
                  {{ item.document_count || 0 }} docs
                </VChip>
              </div>
            </VListItemSubtitle>

            <template #append>
              <div class="d-flex gap-1">
                <VTooltip location="top">
                  <template #activator="{ props }">
                    <VBtn
                      v-bind="props"
                      icon
                      size="small"
                      variant="text"
                      color="primary"
                      @click.stop="openEditDialog(item)"
                    >
                      <VIcon icon="ri-edit-line" size="18" />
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
                      :color="item.is_active ? 'warning' : 'success'"
                      @click.stop="toggleActive(item)"
                    >
                      <VIcon :icon="item.is_active ? 'ri-eye-off-line' : 'ri-eye-line'" size="18" />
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
                      @click.stop="confirmDelete(item)"
                      :disabled="item.document_count > 0"
                    >
                      <VIcon icon="ri-delete-bin-line" size="18" />
                    </VBtn>
                  </template>
                  <span>{{ item.document_count > 0 ? 'Cannot delete - has documents' : 'Delete' }}</span>
                </VTooltip>
              </div>
            </template>
          </VListItem>
        </VList>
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
          <VIcon icon="ri-folder-line" class="me-2" />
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
                <VTextField
                  v-model.number="categoryForm.sort_order"
                  label="Sort Order"
                  type="number"
                  hint="Lower numbers appear first"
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
          <VIcon icon="ri-alert-line" color="error" class="me-2" />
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
.category-item {
  cursor: move;
  transition: all 0.3s ease;
  border: 2px solid transparent;
  border-radius: 8px;
  background-color: rgb(var(--v-theme-surface));
}

.category-item:hover {
  background-color: rgb(var(--v-theme-surface-variant));
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.category-item.dragging {
  opacity: 0.5;
  transform: scale(0.98);
}

.category-item.drag-over {
  border-color: rgb(var(--v-theme-primary));
  background-color: rgba(var(--v-theme-primary), 0.08);
  transform: scale(1.02);
}

.drag-handle {
  cursor: grab;
  color: rgb(var(--v-theme-on-surface-variant));
}

.drag-handle:active {
  cursor: grabbing;
}
</style>