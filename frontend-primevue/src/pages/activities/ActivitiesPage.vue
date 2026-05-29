<template>
  <div class="space-y-4">
    <!-- Page header -->
    <div class="flex items-center justify-between gap-4">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Activities</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Track all client follow-ups, calls, and system events</p>
      </div>
      <Button
        label="New Activity"
        icon="pi pi-plus"
        @click="openCreate"
      />
    </div>

    <!-- Filters -->
    <Card class="shadow-sm!">
      <template #content>
        <div class="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Status</label>
            <Select
              v-model="filters.status"
              :options="statusOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              @change="applyFilters"
            />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Type</label>
            <Select
              v-model="filters.activity_type"
              :options="typeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              @change="applyFilters"
            />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Priority</label>
            <Select
              v-model="filters.priority"
              :options="priorityOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              @change="applyFilters"
            />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Client Code</label>
            <InputText
              v-model="filters.client_customer_code"
              placeholder="e.g. ABC001"
              class="w-full"
              @keyup.enter="applyFilters"
            />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Search Title</label>
            <IconField>
              <InputIcon class="pi pi-search" />
              <InputText
                v-model="filters.search"
                placeholder="Search…"
                class="w-full"
                @keyup.enter="applyFilters"
              />
            </IconField>
          </div>
        </div>

        <!-- Bulk actions bar -->
        <div v-if="selected.length" class="mt-3 flex items-center gap-3 p-3 bg-surface-50 rounded-lg border border-surface-200">
          <span class="text-sm text-surface-700">
            <span class="font-semibold text-surface-900">{{ selected.length }}</span> selected
          </span>
          <Button
            v-if="canBulkClose"
            label="Close Selected"
            icon="pi pi-check"
            size="small"
            severity="success"
            @click="bulkClose"
          />
          <Button
            v-if="canBulkOpen"
            label="Reopen Selected"
            icon="pi pi-refresh"
            size="small"
            severity="warn"
            @click="bulkOpen"
          />
          <Button
            label="Clear"
            size="small"
            severity="secondary"
            text
            @click="selected = []"
          />
        </div>
      </template>
    </Card>

    <!-- Table -->
    <Card class="shadow-sm!">
      <template #content>
        <DataTable
          v-model:selection="selected"
          :value="activities"
          :loading="loading"
          size="small"
          data-key="id"
          :row-class="() => 'cursor-pointer'"
          @row-click="onRowClick"
        >
          <template #empty>
            <div class="text-sm text-surface-400 py-8 text-center">No activities found</div>
          </template>

          <Column selection-mode="multiple" style="width: 44px" />

          <Column field="created_at" header="Created" style="width: 140px">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ fmtDateTime(data.created_at) }}</span>
            </template>
          </Column>

          <Column field="activity_type" header="Type" style="width: 160px">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">
                {{ data.related_document_category || typeLabel(data.activity_type) }}
              </span>
            </template>
          </Column>

          <Column header="Client" style="min-width: 140px">
            <template #body="{ data }">
              <RouterLink
                v-if="data.client_customer_code"
                :to="`/clients/${data.client_customer_code}`"
                class="text-sm font-semibold text-primary hover:underline"
                @click.stop
              >
                {{ data.client_name || data.client_customer_code }}
              </RouterLink>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column field="title" header="Title" style="min-width: 200px">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.title }}</span>
            </template>
          </Column>

          <Column header="Policy" style="width: 140px">
            <template #body="{ data }">
              <span v-if="data.related_policy_number" class="text-sm text-surface-700">
                {{ data.related_policy_number }}
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column field="priority" header="Priority" style="width: 100px">
            <template #body="{ data }">
              <Tag
                :value="data.priority?.toUpperCase()"
                :severity="prioritySeverity(data.priority)"
              />
            </template>
          </Column>

          <Column field="status" header="Status" style="width: 100px">
            <template #body="{ data }">
              <Tag
                :value="data.status === 'open' ? 'Open' : 'Closed'"
                :severity="data.status === 'open' ? 'success' : 'secondary'"
                class="cursor-pointer"
                @click.stop="toggleStatus(data)"
              />
            </template>
          </Column>

          <Column field="follow_up_date" header="Follow Up" style="width: 120px">
            <template #body="{ data }">
              <span
                v-if="data.follow_up_date"
                :class="isOverdue(data.follow_up_date) && data.status === 'open' ? 'text-sm font-semibold text-red-600' : 'text-sm text-surface-700'"
              >
                {{ fmtDate(data.follow_up_date) }}
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column header="" style="width: 80px">
            <template #body="{ data }">
              <div class="flex items-center gap-1" @click.stop>
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Edit'"
                  @click="openEdit(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>

        <!-- Pagination -->
        <div v-if="total > perPage" class="flex items-center justify-between mt-4">
          <span class="text-sm text-surface-500">
            Showing {{ (page - 1) * perPage + 1 }}–{{ Math.min(page * perPage, total) }} of
            <span class="font-semibold text-surface-900">{{ total }}</span>
          </span>
          <Paginator
            :rows="perPage"
            :total-records="total"
            :first="(page - 1) * perPage"
            @page="onPageChange"
          />
        </div>
      </template>
    </Card>

    <!-- Activity dialog -->
    <ActivityDialog
      v-model:visible="showDialog"
      :activity="editingActivity"
      @saved="onActivitySaved"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from 'vue'
import { useToast } from 'primevue/usetoast'
import Card from 'primevue/card'
import Button from 'primevue/button'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Tag from 'primevue/tag'
import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import Paginator from 'primevue/paginator'
import { activitiesApi, type ClientActivity } from '@/services/activitiesApi'
import ActivityDialog from '@/components/ActivityDialog.vue'

const toast = useToast()

// ─── State ───────────────────────────────────────────────────────────────────

const activities = ref<ClientActivity[]>([])
const loading = ref(false)
const total = ref(0)
const page = ref(1)
const perPage = 25
const selected = ref<ClientActivity[]>([])
const showDialog = ref(false)
const editingActivity = ref<ClientActivity | null>(null)

const filters = ref({
  status: 'open',
  activity_type: 'all',
  priority: 'all',
  client_customer_code: '',
  search: '',
})

// ─── Options ─────────────────────────────────────────────────────────────────

const statusOptions = [
  { label: 'All Status', value: 'all' },
  { label: 'Open', value: 'open' },
  { label: 'Closed', value: 'closed' },
]

const typeOptions = [
  { label: 'All Types', value: 'all' },
  { label: 'Manual', value: 'manual' },
  { label: 'Follow Up', value: 'follow_up' },
  { label: 'Phone Call', value: 'call' },
  { label: 'Meeting', value: 'meeting' },
  { label: 'Note', value: 'note' },
  { label: 'Email Sent', value: 'email_sent' },
  { label: 'Policy Change', value: 'policy_change' },
  { label: 'Policy Renewal', value: 'policy_renewal' },
  { label: 'Policy Cancellation', value: 'policy_cancellation' },
  { label: 'Document Generated', value: 'document_generated' },
  { label: 'Document Uploaded', value: 'document_uploaded' },
  { label: 'Certificate Issued', value: 'certificate_issued' },
]

const priorityOptions = [
  { label: 'All Priorities', value: 'all' },
  { label: 'Low', value: 'low' },
  { label: 'Medium', value: 'medium' },
  { label: 'High', value: 'high' },
  { label: 'Urgent', value: 'urgent' },
]

// ─── Computed ────────────────────────────────────────────────────────────────

const canBulkClose = computed(() =>
  selected.value.some(a => a.status === 'open')
)
const canBulkOpen = computed(() =>
  selected.value.some(a => a.status === 'closed')
)

// ─── Load ────────────────────────────────────────────────────────────────────

async function loadActivities() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      page: page.value,
      limit: perPage,
      include: 'client',
      sort: 'created_at',
      order: 'desc',
    }

    if (filters.value.status !== 'all') params['filter[status_eq]'] = filters.value.status
    if (filters.value.activity_type !== 'all') params['filter[activity_type_eq]'] = filters.value.activity_type
    if (filters.value.priority !== 'all') params['filter[priority_eq]'] = filters.value.priority
    if (filters.value.client_customer_code) params['filter[client_customer_code_eq]'] = filters.value.client_customer_code
    if (filters.value.search) params['filter[title_icontains]'] = filters.value.search

    const result = await activitiesApi.list(params)
    activities.value = result.data
    total.value = result.total
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load activities', life: 3000 })
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  page.value = 1
  loadActivities()
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function typeLabel(type: string): string {
  return typeOptions.find(o => o.value === type)?.label ?? type
}

function prioritySeverity(priority: string | undefined): string {
  switch (priority) {
    case 'urgent': return 'danger'
    case 'high':   return 'warn'
    case 'medium': return 'info'
    case 'low':    return 'success'
    default:       return 'secondary'
  }
}

function fmtDate(d: string | null | undefined): string {
  if (!d) return '—'
  return new Date(d).toLocaleDateString('en-CA')
}

function fmtDateTime(d: string | null | undefined): string {
  if (!d) return '—'
  return new Date(d).toLocaleString('en-CA', { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function isOverdue(dateStr: string): boolean {
  return new Date(dateStr) < new Date()
}

// ─── Actions ─────────────────────────────────────────────────────────────────

function openCreate() {
  editingActivity.value = null
  showDialog.value = true
}

function openEdit(activity: ClientActivity) {
  editingActivity.value = activity
  showDialog.value = true
}

function onRowClick(event: { data: ClientActivity }) {
  openEdit(event.data)
}

function onActivitySaved() {
  showDialog.value = false
  loadActivities()
}

function onPageChange(event: { page: number }) {
  page.value = event.page + 1
  loadActivities()
}

async function toggleStatus(activity: ClientActivity) {
  try {
    const newStatus = activity.status === 'open' ? 'closed' : 'open'
    await activitiesApi.update(activity.id, { status: newStatus })
    loadActivities()
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to update status', life: 3000 })
  }
}

async function bulkClose() {
  const ids = selected.value.filter(a => a.status === 'open').map(a => a.id)
  if (!ids.length) return
  try {
    await Promise.all(ids.map(id => activitiesApi.update(id, { status: 'closed' })))
    selected.value = []
    loadActivities()
    toast.add({ severity: 'success', summary: 'Done', detail: `${ids.length} activities closed`, life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to close activities', life: 3000 })
  }
}

async function bulkOpen() {
  const ids = selected.value.filter(a => a.status === 'closed').map(a => a.id)
  if (!ids.length) return
  try {
    await Promise.all(ids.map(id => activitiesApi.update(id, { status: 'open' })))
    selected.value = []
    loadActivities()
    toast.add({ severity: 'success', summary: 'Done', detail: `${ids.length} activities reopened`, life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to reopen activities', life: 3000 })
  }
}

onMounted(loadActivities)
onActivated(loadActivities)
</script>
