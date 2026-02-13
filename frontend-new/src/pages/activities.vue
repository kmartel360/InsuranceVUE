<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import activitiesApi from '@/services/activitiesApi'
import ActivityDialog from '@/components/ActivityDialog.vue'
import type { ClientActivity } from '@/types'

interface ActivityFilters {
  status: string
  activity_type: string
  priority: string
  search: string
  client_customer_code: string
}

interface SelectOption {
  value: string
  title: string
}

interface SortItem {
  key: string
  order?: 'asc' | 'desc'
}

interface TableHeader {
  title: string
  key: string
  sortable: boolean
  width?: string
}

type PriorityColor = 'error' | 'warning' | 'info' | 'success' | 'default'
type StatusColor = 'success' | 'default'

// Data
const activities = ref<ClientActivity[]>([])
const loading = ref<boolean>(false)
const totalItems = ref<number>(0)
const page = ref<number>(1)
const itemsPerPage = ref<number>(25)
const sortBy = ref<SortItem[]>([{ key: 'created_at', order: 'desc' }])
const selected = ref<number[]>([])

// Filters
const filters = ref<ActivityFilters>({
  status: 'open',
  activity_type: 'all',
  priority: 'all',
  search: '',
  client_customer_code: ''
})

// UI state
const showActivityDialog = ref<boolean>(false)
const editingActivity = ref<ClientActivity | null>(null)

// Activity type options
const activityTypes: SelectOption[] = [
  { value: 'all', title: 'All Types' },
  { value: 'manual', title: 'Manual' },
  { value: 'policy_change', title: 'Policy Change' },
  { value: 'policy_renewal', title: 'Policy Renewal' },
  { value: 'policy_cancellation', title: 'Policy Cancellation' },
  { value: 'document_generated', title: 'Document Generated' },
  { value: 'document_uploaded', title: 'Document Uploaded' },
  { value: 'email_sent', title: 'Email Sent' },
  { value: 'certificate_issued', title: 'Certificate Issued' },
  { value: 'follow_up', title: 'Follow Up' },
  { value: 'call', title: 'Call' },
  { value: 'meeting', title: 'Meeting' },
  { value: 'note', title: 'Note' }
]

const priorityOptions: SelectOption[] = [
  { value: 'all', title: 'All Priorities' },
  { value: 'low', title: 'Low' },
  { value: 'medium', title: 'Medium' },
  { value: 'high', title: 'High' },
  { value: 'urgent', title: 'Urgent' }
]

const statusOptions: SelectOption[] = [
  { value: 'all', title: 'All Status' },
  { value: 'open', title: 'Open' },
  { value: 'closed', title: 'Closed' }
]

// Table headers
const headers: TableHeader[] = [
  { title: '', key: 'selection', sortable: false, width: '50px' },
  { title: 'Created', key: 'created_at', sortable: true },
  { title: 'Type', key: 'activity_type', sortable: true },
  { title: 'Policy', key: 'policy', sortable: false },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Priority', key: 'priority', sortable: true },
  { title: 'Status', key: 'status', sortable: true },
  { title: 'Follow Up', key: 'follow_up_date', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false }
]

// Computed
const hasSelection = computed<boolean>(() => selected.value.length > 0)
const canBulkClose = computed<boolean>(() => {
  return selected.value.some(id => {
    const activity = activities.value.find(a => a.id === id)
    return activity && activity.status === 'open'
  })
})
const canBulkOpen = computed<boolean>(() => {
  return selected.value.some(id => {
    const activity = activities.value.find(a => a.id === id)
    return activity && activity.status === 'closed'
  })
})

// Load activities
const loadActivities = async (): Promise<void> => {
  loading.value = true
  try {
    const params: Record<string, any> = {
      page: page.value,
      limit: itemsPerPage.value,
      include: 'client'
    }

    if (sortBy.value.length > 0 && sortBy.value[0]) {
      params.sort = sortBy.value[0].key
      params.order = sortBy.value[0].order || 'desc'
    }

    // Apply filters
    if (filters.value.status !== 'all') {
      params['filter[status_eq]'] = filters.value.status
    }
    if (filters.value.activity_type !== 'all') {
      params['filter[activity_type_eq]'] = filters.value.activity_type
    }
    if (filters.value.priority !== 'all') {
      params['filter[priority_eq]'] = filters.value.priority
    }
    if (filters.value.client_customer_code) {
      params['filter[client_customer_code_eq]'] = filters.value.client_customer_code
    }
    if (filters.value.search) {
      params['filter[title_icontains]'] = filters.value.search
    }

    const response = await activitiesApi.getAll(params)

    if (response.data && 'data' in response.data && Array.isArray(response.data.data)) {
      activities.value = response.data.data
      totalItems.value = response.data.total || response.data.data.length
    } else if (Array.isArray(response.data)) {
      activities.value = response.data
      totalItems.value = response.data.length
    } else {
      activities.value = []
      totalItems.value = 0
    }
  } catch (error) {
    console.error('Error loading activities:', error)
  } finally {
    loading.value = false
  }
}

const applyFilters = (): void => {
  page.value = 1
  loadActivities()
}

// Activity type display
const activityTypeDisplay = (type: string): string => {
  const found = activityTypes.find(t => t.value === type)
  return found ? found.title : type
}

// Priority color
const priorityColor = (priority: string | undefined): PriorityColor => {
  if (!priority) return 'default'
  const colors: Record<string, PriorityColor> = {
    urgent: 'error',
    high: 'warning',
    medium: 'info',
    low: 'success'
  }
  return colors[priority] || 'default'
}

// Status color
const statusColor = (status: string | undefined): StatusColor => {
  return status === 'open' ? 'success' : 'default'
}

// Format date
const formatDate = (dateStr: string | null | undefined): string => {
  if (!dateStr) return '—'
  const date = new Date(dateStr)
  return date.toLocaleDateString()
}

// Format datetime
const formatDateTime = (dateStr: string | null | undefined): string => {
  if (!dateStr) return '—'
  const date = new Date(dateStr)
  return date.toLocaleString()
}

// View activity details
const viewActivity = (activity: ClientActivity): void => {
  editingActivity.value = activity
  showActivityDialog.value = true
}

// Edit activity
const editActivity = (activity: ClientActivity): void => {
  editingActivity.value = activity
  showActivityDialog.value = true
}

// View client
// NOTE: Currently unused - may be used in future implementations
// const viewClient = (customerCode: string | undefined): void => {
//   if (customerCode) {
//     router.push(`/clients/${customerCode}`)
//   }
// }

// New activity
const newActivity = (): void => {
  editingActivity.value = null
  showActivityDialog.value = true
}

// Handle activity saved
const handleActivitySaved = (): void => {
  showActivityDialog.value = false
  loadActivities()
}

// Delete activity
// NOTE: Currently unused - may be used in future implementations
// const deleteActivity = async (id: number): Promise<void> => {
//   if (!confirm('Are you sure you want to delete this activity?')) return
//   
//   try {
//     await activitiesApi.delete(id)
//     loadActivities()
//   } catch (error) {
//     console.error('Error deleting activity:', error)
//     alert('Failed to delete activity')
//   }
// }

// Bulk close activities
const bulkCloseActivities = async (): Promise<void> => {
  const openIds = selected.value.filter(id => {
    const activity = activities.value.find(a => a.id === id)
    return activity && activity.status === 'open'
  })
  
  if (openIds.length === 0) return
  
  try {
    // Close each activity individually
    await Promise.all(openIds.map(id => 
      activitiesApi.update(id, { status: 'closed' })
    ))
    selected.value = []
    loadActivities()
  } catch (error) {
    console.error('Error closing activities:', error)
    alert('Failed to close activities')
  }
}

// Bulk open activities
const bulkOpenActivities = async (): Promise<void> => {
  const closedIds = selected.value.filter(id => {
    const activity = activities.value.find(a => a.id === id)
    return activity && activity.status === 'closed'
  })
  
  if (closedIds.length === 0) return
  
  try {
    // Reopen each activity individually
    await Promise.all(closedIds.map(id => 
      activitiesApi.update(id, { status: 'open' })
    ))
    selected.value = []
    loadActivities()
  } catch (error) {
    console.error('Error reopening activities:', error)
    alert('Failed to reopen activities')
  }
}

// Toggle activity status
const toggleActivityStatus = async (activity: ClientActivity): Promise<void> => {
  try {
    const newStatus = activity.status === 'open' ? 'closed' : 'open'
    await activitiesApi.update(activity.id, { status: newStatus })
    loadActivities()
  } catch (error) {
    console.error('Error toggling status:', error)
    alert('Failed to update activity status')
  }
}

onMounted(() => {
  loadActivities()
})
</script>

<template>
  <div>
    <!-- Header Card -->
    <VCard class="mb-4">
      <VCardTitle class="d-flex align-center justify-space-between">
        <div class="d-flex align-center">
          <VIcon icon="ri-list-check-2" class="me-2" />
          <span>Client Activities</span>
          <VChip v-if="totalItems > 0" size="small" class="ms-2">{{ totalItems }}</VChip>
        </div>
        <VBtn color="primary" prepend-icon="ri-add-line" @click="newActivity">
          New Activity
        </VBtn>
      </VCardTitle>

      <VDivider />

      <!-- Filters -->
      <VCardText>
        <VRow>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filters.status"
              :items="statusOptions"
              label="Status"
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filters.activity_type"
              :items="activityTypes"
              label="Activity Type"
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="2">
            <VSelect
              v-model="filters.priority"
              :items="priorityOptions"
              label="Priority"
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="2">
            <VTextField
              v-model="filters.client_customer_code"
              label="Client Code"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="2">
            <VTextField
              v-model="filters.search"
              label="Search Title"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
        </VRow>

        <!-- Bulk Actions -->
        <VRow v-if="hasSelection" class="mt-2">
          <VCol cols="12">
            <VAlert type="info" variant="tonal">
              <div class="d-flex align-center justify-space-between">
                <span>{{ selected.length }} selected</span>
                <div class="d-flex gap-2">
                  <VBtn
                    v-if="canBulkClose"
                    size="small"
                    color="success"
                    variant="tonal"
                    @click="bulkCloseActivities"
                  >
                    Close Selected
                  </VBtn>
                  <VBtn
                    v-if="canBulkOpen"
                    size="small"
                    color="warning"
                    variant="tonal"
                    @click="bulkOpenActivities"
                  >
                    Reopen Selected
                  </VBtn>
                  <VBtn
                    size="small"
                    variant="text"
                    @click="selected = []"
                  >
                    Clear
                  </VBtn>
                </div>
              </div>
            </VAlert>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <!-- Data Table -->
    <VCard>
      <VDataTableServer
        v-model="selected"
        v-model:items-per-page="itemsPerPage"
        v-model:page="page"
        v-model:sort-by="sortBy"
        :headers="headers"
        :items="activities"
        :items-length="totalItems"
        :loading="loading"
        show-select
        @update:options="loadActivities"
      >
        <template #item.created_at="{ item }">
          <span class="text-caption">{{ formatDateTime(item.created_at) }}</span>
        </template>

        <template #item.activity_type="{ item }">
          <VChip size="small" variant="tonal">
            {{ item.related_document_category || activityTypeDisplay(item.activity_type) }}
          </VChip>
        </template>

        <template #item.policy="{ item }">
          <span v-if="item.related_policy_number" class="text-body-2">
            {{ item.related_policy_number }}
          </span>
          <span v-else class="text-disabled">—</span>
        </template>

        <template #item.description="{ item }">
          <div class="text-truncate" style="max-width: 300px;" :title="item.description">
            {{ item.description || '—' }}
          </div>
        </template>

        <template #item.priority="{ item }">
          <VChip
            :color="priorityColor(item.priority)"
            size="small"
          >
            {{ item.priority?.toUpperCase() }}
          </VChip>
        </template>

        <template #item.status="{ item }">
          <VChip
            :color="statusColor(item.status)"
            size="small"
            @click="toggleActivityStatus(item)"
            style="cursor: pointer;"
          >
            <VIcon :icon="item.status === 'open' ? 'ri-checkbox-blank-circle-line' : 'ri-checkbox-circle-fill'" size="14" class="me-1" />
            {{ item.status?.toUpperCase() }}
          </VChip>
        </template>

        <template #item.follow_up_date="{ item }">
          <span :class="item.follow_up_date ? 'text-warning' : 'text-disabled'">
            {{ formatDate(item.follow_up_date) }}
          </span>
        </template>

        <template #item.actions="{ item }">
          <div @click.stop>
            <VBtn
              icon
              size="small"
              variant="text"
              @click="editActivity(item)"
            >
              <VIcon icon="ri-edit-line" />
              <VTooltip activator="parent" location="top">
                Edit Activity
              </VTooltip>
            </VBtn>
            <VBtn
              icon
              size="small"
              variant="text"
              @click="viewActivity(item)"
            >
              <VIcon icon="ri-eye-line" />
              <VTooltip activator="parent" location="top">
                View Details
              </VTooltip>
            </VBtn>
          </div>
        </template>
      </VDataTableServer>
    </VCard>

    <!-- Activity Dialog -->
    <ActivityDialog
      v-model="showActivityDialog"
      :activity="editingActivity"
      @saved="handleActivitySaved"
    />
  </div>
</template>
