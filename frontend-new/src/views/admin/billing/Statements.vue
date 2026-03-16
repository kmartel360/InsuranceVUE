<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import statementsApi, {
  type InsurerStatement,
  type CreateStatementRequest,
  type StatementStatus,
} from '@/services/statementsApi'
import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

const router = useRouter()

// ── State ──────────────────────────────────────────────────────────────────
const statements = ref<InsurerStatement[]>([])
const companies = ref<Array<{ id: number; name: string }>>([])
const loading = ref(false)
const totalItems = ref(0)
const totalPages = ref(1)

// Filters
const filterCompany = ref<number | undefined>(undefined)
const filterMonth = ref<string>('')
const filterStatus = ref<StatementStatus | undefined>(undefined)
const page = ref(1)
const perPage = ref(25)

// Create dialog
const createDialog = ref(false)
const creating = ref(false)
const createForm = ref<CreateStatementRequest>({
  insurance_company_id: 0,
  statement_month: '',
  statement_date: new Date().toISOString().split('T')[0]!,
  reported_premium: 0,
  reported_commission: 0,
  file_name: '',
  notes: '',
})

// Delete confirmation
const deleteDialog = ref(false)
const deletingId = ref<number | null>(null)
const deletingStatement = ref<InsurerStatement | null>(null)

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref<'success' | 'error'>('success')

// ── Static options ──────────────────────────────────────────────────────────
const statusOptions = [
  { value: 'uploaded', title: 'Uploaded' },
  { value: 'in_review', title: 'In Review' },
  { value: 'reconciled', title: 'Reconciled' },
  { value: 'discrepancy', title: 'Discrepancy' },
]

// Last 24 months as options
const monthOptions = computed(() => {
  const opts: Array<{ value: string; title: string }> = []
  const now = new Date()
  for (let i = 0; i < 24; i++) {
    const d = new Date(now.getFullYear(), now.getMonth() - i, 1)
    const val = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
    opts.push({
      value: val,
      title: d.toLocaleString('default', { month: 'long', year: 'numeric' }),
    })
  }
  return opts
})

const headers = [
  { title: 'Company', key: 'insurance_company_name', sortable: true },
  { title: 'Month', key: 'statement_month', sortable: true },
  { title: 'Statement Date', key: 'statement_date', sortable: true },
  { title: 'Reported Premium', key: 'reported_premium', sortable: false, align: 'end' as const },
  { title: 'Reported Commission', key: 'reported_commission', sortable: false, align: 'end' as const },
  { title: 'Status', key: 'status', sortable: true },
  { title: 'Uploaded By', key: 'uploaded_by', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, align: 'center' as const },
]

// ── Methods ─────────────────────────────────────────────────────────────────
const fetchStatements = async () => {
  loading.value = true
  try {
    const response = await statementsApi.list({
      insurance_company_id: filterCompany.value,
      statement_month: filterMonth.value || undefined,
      status: filterStatus.value,
      page: page.value,
      per_page: perPage.value,
    })
    statements.value = response.data.statements ?? []
    totalItems.value = response.data.total ?? 0
    totalPages.value = response.data.pages ?? 1
  } catch (err) {
    console.error('Failed to fetch statements', err)
    statements.value = []
  } finally {
    loading.value = false
  }
}

const fetchCompanies = async () => {
  try {
    const base = API_BASE_URL ? `${API_BASE_URL}/api` : '/api'
    const token = localStorage.getItem('auth_token')
    const resp = await axios.get(`${base}/insurance-companies?per_page=500`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    companies.value = (resp.data.companies ?? resp.data.data ?? resp.data ?? []).map((c: any) => ({
      id: c.id,
      name: c.name,
    }))
  } catch (err) {
    console.error('Failed to fetch companies', err)
  }
}

const applyFilters = () => {
  page.value = 1
  fetchStatements()
}

const clearFilters = () => {
  filterCompany.value = undefined
  filterMonth.value = ''
  filterStatus.value = undefined
  page.value = 1
  fetchStatements()
}

const openCreateDialog = () => {
  const now = new Date()
  createForm.value = {
    insurance_company_id: 0,
    statement_month: `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`,
    statement_date: now.toISOString().split('T')[0]!,
    reported_premium: 0,
    reported_commission: 0,
    file_name: '',
    notes: '',
  }
  createDialog.value = true
}

const submitCreate = async () => {
  if (!createForm.value.insurance_company_id || !createForm.value.statement_month) return
  creating.value = true
  try {
    const response = await statementsApi.create(createForm.value)
    createDialog.value = false
    showSnackbar('Statement created successfully', 'success')
    // Navigate straight to the detail page
    router.push(`/admin/billing/statements/${response.data.statement.id}`)
  } catch (err: any) {
    const msg = err?.response?.data?.error || 'Failed to create statement'
    showSnackbar(msg, 'error')
  } finally {
    creating.value = false
  }
}

const openDeleteDialog = (item: InsurerStatement) => {
  deletingId.value = item.id
  deletingStatement.value = item
  deleteDialog.value = true
}

const confirmDelete = async () => {
  if (!deletingId.value) return
  try {
    await statementsApi.delete(deletingId.value)
    deleteDialog.value = false
    showSnackbar('Statement deleted', 'success')
    fetchStatements()
  } catch (err: any) {
    const msg = err?.response?.data?.error || 'Failed to delete'
    showSnackbar(msg, 'error')
  }
}

const viewStatement = (item: InsurerStatement) => {
  router.push(`/admin/billing/statements/${item.id}`)
}

const showSnackbar = (msg: string, color: 'success' | 'error') => {
  snackbarMessage.value = msg
  snackbarColor.value = color
  snackbar.value = true
}

// ── Status helpers ──────────────────────────────────────────────────────────
const statusColor = (status: StatementStatus) => {
  switch (status) {
    case 'uploaded': return 'info'
    case 'in_review': return 'warning'
    case 'reconciled': return 'success'
    case 'discrepancy': return 'error'
    default: return 'default'
  }
}

const statusLabel = (status: StatementStatus) => {
  return statusOptions.find(s => s.value === status)?.title ?? status
}

const formatCurrency = (v: number) =>
  new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD' }).format(v ?? 0)

const formatMonth = (ym: string) => {
  if (!ym) return ''
  const [year, month] = ym.split('-')
  const d = new Date(parseInt(year ?? '0'), parseInt(month ?? '0') - 1, 1)
  return d.toLocaleString('default', { month: 'long', year: 'numeric' })
}

// ── Lifecycle ───────────────────────────────────────────────────────────────
onMounted(() => {
  fetchCompanies()
  fetchStatements()
})
</script>

<template>
  <div>
    <!-- Page Header -->
    <div class="d-flex align-center justify-space-between mb-6">
      <div>
        <h4 class="text-headline-large font-weight-bold">Insurer Statements</h4>
        <p class="text-body-large text-medium-emphasis mb-0">
          Upload and reconcile monthly commission statements from insurers
        </p>
      </div>
      <VBtn
        color="primary"
        prepend-icon="lucide:plus"
        @click="openCreateDialog"
      >
        New Statement
      </VBtn>
    </div>

    <!-- Filters -->
    <VCard class="mb-4">
      <VCardText>
        <VRow class="align-center">
          <VCol cols="12" md="3">
            <VSelect
              v-model="filterCompany"
              :items="companies"
              item-value="id"
              item-title="name"
              label="Insurance Company"
              clearable
              hide-details
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filterMonth"
              :items="monthOptions"
              label="Statement Month"
              clearable
              hide-details
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filterStatus"
              :items="statusOptions"
              label="Status"
              clearable
              hide-details
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="3" class="d-flex gap-2">
            <VBtn color="primary" variant="tonal" @click="applyFilters">
              <VIcon icon="lucide:search" />
              Filter
            </VBtn>
            <VBtn variant="text" @click="clearFilters">Clear</VBtn>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <!-- Table -->
    <VCard>
      <VDataTable
        :headers="headers"
        :items="statements"
        :loading="loading"
        :items-per-page="perPage"
        hover
      >
        <!-- Company -->
        <template #item.insurance_company_name="{ item }">
          <span class="font-weight-medium">{{ item.insurance_company_name }}</span>
        </template>

        <!-- Month -->
        <template #item.statement_month="{ item }">
          {{ formatMonth(item.statement_month) }}
        </template>

        <!-- Premium -->
        <template #item.reported_premium="{ item }">
          {{ formatCurrency(item.reported_premium) }}
        </template>

        <!-- Commission -->
        <template #item.reported_commission="{ item }">
          {{ formatCurrency(item.reported_commission) }}
        </template>

        <!-- Status -->
        <template #item.status="{ item }">
          <VChip
            :color="statusColor(item.status)"
            size="small"
            label
          >
            {{ statusLabel(item.status) }}
          </VChip>
        </template>

        <!-- Uploaded By -->
        <template #item.uploaded_by="{ item }">
          <span class="text-medium-emphasis text-body-small">{{ item.uploaded_by ?? '—' }}</span>
        </template>

        <!-- Actions -->
        <template #item.actions="{ item }">
          <div class="d-flex gap-1 justify-center">
            <VTooltip text="View / Reconcile">
              <template #activator="{ props }">
                <VBtn
                  v-bind="props"
                  icon
                  size="small"
                  variant="text"
                  color="primary"
                  @click="viewStatement(item)"
                >
                  <VIcon icon="lucide:eye" />
                </VBtn>
              </template>
            </VTooltip>
            <VTooltip text="Delete">
              <template #activator="{ props }">
                <VBtn
                  v-bind="props"
                  icon
                  size="small"
                  variant="text"
                  color="error"
                  :disabled="item.status === 'reconciled'"
                  @click="openDeleteDialog(item)"
                >
                  <VIcon icon="lucide:trash-2" />
                </VBtn>
              </template>
            </VTooltip>
          </div>
        </template>

        <!-- Empty state -->
        <template #no-data>
          <div class="text-center pa-8">
            <VIcon icon="lucide:files" size="64" color="primary" class="mb-4 opacity-40" />
            <p class="text-body-large text-medium-emphasis">No statements found</p>
            <VBtn color="primary" variant="tonal" class="mt-2" @click="openCreateDialog">
              Create your first statement
            </VBtn>
          </div>
        </template>
      </VDataTable>

      <!-- Pagination -->
      <VDivider v-if="totalPages > 1" />
      <div v-if="totalPages > 1" class="d-flex justify-center pa-4">
        <VPagination
          v-model="page"
          :length="totalPages"
          :total-visible="7"
          @update:model-value="fetchStatements"
        />
      </div>
    </VCard>

    <!-- ── Create Dialog ─────────────────────────────────────────────────── -->
    <VDialog v-model="createDialog" max-width="560" persistent>
      <VCard>
        <VCardTitle class="pt-6 px-6">
          <VIcon icon="lucide:file-plus" class="me-2" />
          New Insurer Statement
        </VCardTitle>
        <VDivider />

        <VCardText class="pt-4">
          <VRow>
            <VCol cols="12">
              <VSelect
                v-model="createForm.insurance_company_id"
                :items="companies"
                item-value="id"
                item-title="name"
                label="Insurance Company *"
                :rules="[v => !!v || 'Required']"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="createForm.statement_month"
                :items="monthOptions"
                label="Statement Month *"
                :rules="[v => !!v || 'Required']"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model="createForm.statement_date"
                label="Statement Date *"
                type="date"
                :rules="[v => !!v || 'Required']"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model.number="createForm.reported_premium"
                label="Reported Premium"
                type="number"
                min="0"
                step="0.01"
                prefix="$"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VTextField
                v-model.number="createForm.reported_commission"
                label="Reported Commission"
                type="number"
                min="0"
                step="0.01"
                prefix="$"
              />
            </VCol>
            <VCol cols="12">
              <VTextField
                v-model="createForm.file_name"
                label="File Name / Reference"
              />
            </VCol>
            <VCol cols="12">
              <VTextarea
                v-model="createForm.notes"
                label="Notes"
                rows="2"
                auto-grow
              />
            </VCol>
          </VRow>
        </VCardText>

        <VDivider />
        <VCardActions class="pa-4 gap-2 justify-end">
          <VBtn variant="text" @click="createDialog = false">Cancel</VBtn>
          <VBtn
            color="primary"
            :loading="creating"
            :disabled="!createForm.insurance_company_id || !createForm.statement_month"
            @click="submitCreate"
          >
            Create Statement
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- ── Delete Confirmation ───────────────────────────────────────────── -->
    <VDialog v-model="deleteDialog" max-width="440">
      <VCard>
        <VCardTitle class="pt-6 px-6 text-error">
          <VIcon icon="lucide:alert-circle" class="me-2" />
          Delete Statement?
        </VCardTitle>
        <VCardText>
          <p>
            Delete statement for
            <strong>{{ deletingStatement?.insurance_company_name }}</strong>
            —
            <strong>{{ formatMonth(deletingStatement?.statement_month ?? '') }}</strong>?
          </p>
          <p class="text-medium-emphasis text-body-medium mb-0">This action cannot be undone.</p>
        </VCardText>
        <VCardActions class="pa-4 gap-2 justify-end">
          <VBtn variant="text" @click="deleteDialog = false">Cancel</VBtn>
          <VBtn color="error" @click="confirmDelete">Delete</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- ── Snackbar ──────────────────────────────────────────────────────── -->
    <VSnackbar v-model="snackbar" :color="snackbarColor" :timeout="3500" location="bottom end">
      {{ snackbarMessage }}
    </VSnackbar>
  </div>
</template>
