<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { todoApi, clientApi } from '@/services/api'

const router = useRouter()

const loading = ref(false)
const todos = ref([])
const totalItems = ref(0)
const page = ref(1)
const itemsPerPage = ref(10)
const sortBy = ref([{ key: 'follow_up_date', order: 'asc' }])

const filters = ref({
  task: '',
  completed: null,
  priority: null,
  customer_code: '',
})

const headers = [
  { title: 'Done', key: 'completed', sortable: true, width: '80px' },
  { title: 'Task', key: 'note', sortable: false },
  { title: 'Priority', key: 'priority', sortable: true, width: '120px' },
  { title: 'Client', key: 'client_customer_code', sortable: true, width: '150px' },
  { title: 'Follow-up Date', key: 'follow_up_date', sortable: true, width: '150px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '150px' },
]

// Todo dialog state
const showTodoDialog = ref(false)
const editingTodo = ref(null)
const todoForm = ref({
  note: '',
  description: '',
  priority: 'normal',
  category: 'follow_up',
  follow_up_date: null,
  client_customer_code: '',
  completed: false,
})

const priorityOptions = [
  { title: 'Urgent', value: 'urgent' },
  { title: 'High', value: 'high' },
  { title: 'Normal', value: 'normal' },
  { title: 'Low', value: 'low' },
]

const categoryOptions = [
  { title: 'Follow Up', value: 'follow_up' },
  { title: 'Renewal', value: 'renewal' },
  { title: 'Quote', value: 'quote' },
  { title: 'Policy Review', value: 'policy_review' },
  { title: 'Claim', value: 'claim' },
  { title: 'Other', value: 'other' },
]

// Client search state
const clients = ref([])
const loadingClients = ref(false)

const loadClients = async () => {
  loadingClients.value = true
  try {
    const response = await clientApi.getAll({ limit: 1000 })
    if (response.data.pagination) {
      clients.value = response.data.data.map(client => ({
        title: `${client.customer_code} - ${client.first_name} ${client.last_name}`,
        value: client.customer_code,
      }))
    } else {
      clients.value = response.data.map(client => ({
        title: `${client.customer_code} - ${client.first_name} ${client.last_name}`,
        value: client.customer_code,
      }))
    }
  } catch (error) {
    console.error('Error loading clients:', error)
  } finally {
    loadingClients.value = false
  }
}

const priorityColor = priority => {
  const colors = {
    urgent: 'error',
    high: 'warning',
    normal: 'info',
    low: 'default',
  }
  
  return colors[priority] || 'default'
}

const loadTodos = async () => {
  loading.value = true
  try {
    const params = {
      page: page.value,
      limit: itemsPerPage.value,
    }
    
    console.log('Loading todos with params:', params)

    if (sortBy.value.length > 0) {
      params.sort = sortBy.value[0].key
      params.order = sortBy.value[0].order
    }

    if (filters.value.task) {
      params['filter[task_icontains]'] = filters.value.task
    }
    if (filters.value.completed !== null) {
      params['filter[completed_eq]'] = filters.value.completed
    }
    if (filters.value.priority) {
      params['filter[priority_eq]'] = filters.value.priority
    }
    if (filters.value.customer_code) {
      params['filter[customer_code_eq]'] = filters.value.customer_code
    }

    const response = await todoApi.getAll(params)
    console.log('API response:', response.data)

    if (response.data.pagination) {
      todos.value = response.data.data
      totalItems.value = response.data.pagination.total
      console.log('Loaded todos (paginated):', todos.value.length, 'of', totalItems.value)
    } else {
      todos.value = response.data
      totalItems.value = response.data.length
      console.log('Loaded todos:', todos.value.length)
    }
  } catch (error) {
    console.error('Error loading todos:', error)
  } finally {
    loading.value = false
  }
}

const applyFilters = () => {
  page.value = 1
  loadTodos()
}

const toggleCompleted = async todo => {
  try {
    await todoApi.update(todo.id, { ...todo, completed: !todo.completed })
    loadTodos()
  } catch (error) {
    console.error('Error updating todo:', error)
  }
}

const viewClient = customerCode => {
  router.push(`/clients/${customerCode}`)
}

const openTodoDialog = (todo = null) => {
  if (todo) {
    editingTodo.value = todo
    todoForm.value = {
      note: todo.note || '',
      description: todo.description || '',
      priority: todo.priority || 'normal',
      category: todo.category || 'follow_up',
      follow_up_date: todo.follow_up_date || null,
      client_customer_code: todo.client_customer_code || '',
      completed: todo.completed || false,
    }
  } else {
    editingTodo.value = null
    todoForm.value = {
      note: '',
      description: '',
      priority: 'normal',
      category: 'follow_up',
      follow_up_date: null,
      client_customer_code: '',
      completed: false,
    }
  }
  showTodoDialog.value = true
}

const saveTodo = async () => {
  try {
    if (editingTodo.value) {
      await todoApi.update(editingTodo.value.id, todoForm.value)
    } else {
      const { id, ...todoData } = todoForm.value
      await todoApi.create(todoData)
    }
    
    showTodoDialog.value = false
    await loadTodos()
  } catch (error) {
    console.error('Error saving todo:', error)
    alert('Error saving todo. Please try again.')
  }
}

const deleteTodo = async (todo) => {
  if (!confirm(`Are you sure you want to delete this todo: "${todo.note}"?`)) {
    return
  }
  
  try {
    await todoApi.delete(todo.id)
    await loadTodos()
  } catch (error) {
    console.error('Error deleting todo:', error)
    alert('Error deleting todo. Please try again.')
  }
}

onMounted(() => {
  loadClients()
  loadTodos()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between pe-2">
        <div class="d-flex align-center">
          <VIcon icon="ri-todo-line" class="me-2" />
          Todo Items
        </div>
        <VBtn
          color="primary"
          @click="openTodoDialog()"
        >
          <VIcon start icon="ri-add-line" />
          New Todo
        </VBtn>
      </VCardTitle>

      <VCardText>
        <VRow>
          <VCol cols="12" md="3">
            <VTextField
              v-model="filters.task"
              label="Task"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filters.completed"
              label="Status"
              :items="[{ title: 'Completed', value: true }, { title: 'Pending', value: false }]"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filters.priority"
              label="Priority"
              :items="['urgent', 'high', 'normal', 'low']"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VTextField
              v-model="filters.customer_code"
              label="Customer Code"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
        </VRow>
      </VCardText>

      <VDataTableServer
        v-model:items-per-page="itemsPerPage"
        v-model:page="page"
        v-model:sort-by="sortBy"
        :headers="headers"
        :items="todos"
        :items-length="totalItems"
        :loading="loading"
        @update:options="loadTodos"
      >
        <template #item.completed="{ item }">
          <VCheckbox
            :model-value="item.completed"
            color="success"
            hide-details
            @update:model-value="toggleCompleted(item)"
          />
        </template>

        <template #item.note="{ item }">
          <div>
            <div class="font-weight-medium">{{ item.note }}</div>
            <div v-if="item.description" class="text-caption text-medium-emphasis">
              {{ item.description }}
            </div>
            <VChip
              v-if="item.category"
              size="x-small"
              variant="tonal"
              class="mt-1"
            >
              {{ item.category }}
            </VChip>
          </div>
        </template>

        <template #item.priority="{ item }">
          <VChip
            :color="priorityColor(item.priority)"
            size="small"
          >
            {{ item.priority }}
          </VChip>
        </template>

        <template #item.follow_up_date="{ item }">
          <span v-if="item.follow_up_date">
            {{ new Date(item.follow_up_date).toLocaleDateString() }}
          </span>
          <span v-else class="text-disabled">
            —
          </span>
        </template>

        <template #item.actions="{ item }">
          <div class="d-flex gap-1">
            <VBtn
              icon
              size="small"
              variant="text"
              color="primary"
              @click="openTodoDialog(item)"
            >
              <VIcon icon="ri-edit-line" />
              <VTooltip activator="parent" location="top">
                Edit Todo
              </VTooltip>
            </VBtn>
            <VBtn
              icon
              size="small"
              variant="text"
              color="error"
              @click="deleteTodo(item)"
            >
              <VIcon icon="ri-delete-bin-line" />
              <VTooltip activator="parent" location="top">
                Delete Todo
              </VTooltip>
            </VBtn>
            <VBtn
              icon
              size="small"
              variant="text"
              @click="viewClient(item.client_customer_code)"
            >
              <VIcon icon="ri-user-line" />
              <VTooltip activator="parent" location="top">
                View Client
              </VTooltip>
            </VBtn>
          </div>
        </template>
      </VDataTableServer>
    </VCard>

    <!-- Todo Dialog -->
    <VDialog
      v-model="showTodoDialog"
      max-width="600"
    >
      <VCard>
        <VCardTitle>
          <VIcon icon="ri-todo-line" class="me-2" />
          {{ editingTodo ? 'Edit Todo' : 'New Todo' }}
        </VCardTitle>
        <VCardText>
          <VRow>
            <VCol cols="12">
              <VTextField
                v-model="todoForm.note"
                label="Task Summary"
                placeholder="e.g., Follow up with client about renewal"
                required
                autofocus
              />
            </VCol>
            <VCol cols="12">
              <VTextarea
                v-model="todoForm.description"
                label="Description"
                placeholder="Additional details..."
                rows="3"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VAutocomplete
                v-model="todoForm.client_customer_code"
                :items="clients"
                :loading="loadingClients"
                label="Select Client"
                placeholder="Search for client..."
                prepend-inner-icon="ri-user-line"
                clearable
                no-data-text="No clients found"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model="todoForm.follow_up_date"
                label="Follow Up Date"
                type="date"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="todoForm.priority"
                label="Priority"
                :items="priorityOptions"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="todoForm.category"
                label="Category"
                :items="categoryOptions"
              />
            </VCol>
            <VCol cols="12">
              <VCheckbox
                v-model="todoForm.completed"
                label="Mark as Completed"
                color="success"
              />
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showTodoDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveTodo"
            :disabled="!todoForm.note"
          >
            {{ editingTodo ? 'Update' : 'Create' }}
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>
