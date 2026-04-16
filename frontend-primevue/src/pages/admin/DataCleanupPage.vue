<template>
  <div class="space-y-6">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Data Cleanup</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Hard-delete policies and all associated records — irreversible</p>
      </div>
      <div class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-red-50 border border-red-200">
        <i class="pi pi-exclamation-triangle text-red-600 text-xs" />
        <span class="text-xs font-semibold text-red-700 uppercase tracking-wider">Destructive</span>
      </div>
    </div>

    <!-- Search -->
    <Card class="!shadow-sm">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Find Policy</span>
      </template>
      <template #content>
        <div class="flex gap-3">
          <InputText
            v-model="searchQuery"
            placeholder="Policy number (partial match)"
            class="w-full"
            @keyup.enter="search"
          />
          <Button
            label="Search"
            icon="pi pi-search"
            :loading="searching"
            @click="search"
          />
        </div>

        <!-- Results table -->
        <DataTable
          v-if="results.length > 0"
          :value="results"
          size="small"
          class="mt-4"
        >
          <Column field="policy_number" header="Policy #">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.policy_number }}</span>
            </template>
          </Column>
          <Column field="client_name" header="Client">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.client_name ?? data.client_customer_code }}</span>
            </template>
          </Column>
          <Column field="insurance_company_name" header="Insurer">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{ data.insurance_company_name }}</span>
            </template>
          </Column>
          <Column field="policy_status" header="Status">
            <template #body="{ data }">
              <Tag
                :severity="statusSeverity(data.policy_status)"
                :value="data.policy_status ?? '—'"
              />
            </template>
          </Column>
          <Column field="event_count" header="Events">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.event_count ?? '?' }}</span>
            </template>
          </Column>
          <Column header="" style="width: 120px">
            <template #body="{ data }">
              <Button
                label="Select"
                size="small"
                severity="secondary"
                @click="selectPolicy(data)"
              />
            </template>
          </Column>
        </DataTable>
        <p v-else-if="searched && results.length === 0" class="text-sm text-surface-500 mt-3">
          No policies found.
        </p>
      </template>
    </Card>

    <!-- Selected policy detail & confirm delete -->
    <Card v-if="selected" class="!shadow-sm border border-red-200">
      <template #title>
        <div class="flex items-center gap-2">
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Selected Policy</span>
          <span class="text-xs text-red-500 font-normal ml-2">All records below will be permanently deleted</span>
        </div>
      </template>
      <template #content>
        <!-- Policy summary -->
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-5">
          <div>
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Policy #</p>
            <p class="text-sm font-semibold text-surface-900">{{ selected.policy_number }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Client</p>
            <p class="text-sm text-surface-700">{{ selected.client_name ?? selected.client_customer_code }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Insurer</p>
            <p class="text-sm text-surface-700">{{ selected.insurance_company_name ?? '—' }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Status</p>
            <Tag :severity="statusSeverity(selected.policy_status)" :value="selected.policy_status ?? '—'" />
          </div>
        </div>

        <!-- Events list -->
        <div v-if="selectedEvents.length > 0" class="mb-5">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">Events to be Deleted</p>
          <DataTable :value="selectedEvents" size="small" class="text-xs">
            <Column field="transaction_type" header="Type">
              <template #body="{ data }">
                <span class="font-semibold text-surface-900">{{ data.transaction_type }}</span>
              </template>
            </Column>
            <Column field="transaction_date" header="Date">
              <template #body="{ data }">
                <span class="text-surface-700">{{ data.transaction_date ?? data.start_date }}</span>
              </template>
            </Column>
            <Column field="premium" header="Premium">
              <template #body="{ data }">
                <span class="text-surface-700">{{ formatCurrency(data.premium) }}</span>
              </template>
            </Column>
            <Column field="statement_month" header="Statement Month">
              <template #body="{ data }">
                <span class="text-surface-500">{{ data.statement_month ?? '—' }}</span>
              </template>
            </Column>
          </DataTable>
        </div>

        <!-- Confirmation input -->
        <div class="p-4 bg-red-50 border border-red-200 rounded-lg">
          <p class="text-sm font-semibold text-red-800 mb-2">
            Type the policy number <strong>{{ selected.policy_number }}</strong> to confirm deletion:
          </p>
          <div class="flex gap-3">
            <InputText
              v-model="confirmInput"
              placeholder="Policy number"
              class="w-full"
              :class="{ '!border-red-400': confirmInput && confirmInput !== selected.policy_number }"
            />
            <Button
              label="Hard Delete"
              icon="pi pi-trash"
              severity="danger"
              :disabled="confirmInput !== selected.policy_number"
              :loading="deleting"
              @click="confirmDelete"
            />
          </div>
          <p v-if="confirmInput && confirmInput !== selected.policy_number" class="text-xs text-red-600 mt-1">
            Policy number does not match.
          </p>
        </div>
      </template>
    </Card>

    <!-- After deletion result -->
    <Card v-if="deleteResult" class="!shadow-sm border border-emerald-200">
      <template #title>
        <span class="text-sm font-semibold text-emerald-600 uppercase tracking-wider">Deletion Complete</span>
      </template>
      <template #content>
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <p class="text-xs uppercase tracking-wide text-surface-400">Policy</p>
            <p class="text-sm font-semibold text-surface-900">{{ deleteResult.policy_number }}</p>
          </div>
          <div>
            <p class="text-xs uppercase tracking-wide text-surface-400">Events Deleted</p>
            <p class="text-2xl font-bold text-surface-700">{{ deleteResult.events }}</p>
          </div>
          <div>
            <p class="text-xs uppercase tracking-wide text-surface-400">Calculations Deleted</p>
            <p class="text-2xl font-bold text-surface-700">{{ deleteResult.commission_calculations }}</p>
          </div>
          <div>
            <p class="text-xs uppercase tracking-wide text-surface-400">Ledger Entries Deleted</p>
            <p class="text-2xl font-bold text-surface-700">{{ deleteResult.ledger_entries }}</p>
          </div>
        </div>
      </template>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import Card from 'primevue/card'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'
import { api } from '@/services/api'

const toast = useToast()

const searchQuery = ref('')
const searching   = ref(false)
const searched    = ref(false)
const results     = ref<any[]>([])
const selected    = ref<any | null>(null)
const selectedEvents = ref<any[]>([])
const confirmInput = ref('')
const deleting    = ref(false)
const deleteResult = ref<any | null>(null)

function statusSeverity(status: string | null): string {
  switch (status) {
    case 'active':    return 'success'
    case 'cancelled': return 'danger'
    case 'lapsed':    return 'warn'
    case 'quoted':    return 'info'
    default:          return 'secondary'
  }
}

function formatCurrency(val: number | null): string {
  if (val == null) return '—'
  return new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD' }).format(val)
}

async function search() {
  if (!searchQuery.value.trim()) return
  searching.value  = true
  searched.value   = false
  selected.value   = null
  deleteResult.value = null
  try {
    const q = searchQuery.value.trim()
    const res = await api.get('/policies', {
      params: {
        'filter[policy_number_icontains]': q,
        per_page: 20,
      },
    })
    const raw: any[] = res.data.policies ?? res.data.data ?? res.data ?? []
    results.value = raw
    searched.value = true
  } catch (err: any) {
    toast.add({ severity: 'error', summary: 'Search failed', detail: err?.response?.data?.message ?? String(err), life: 5000 })
  } finally {
    searching.value = false
  }
}

async function selectPolicy(policy: any) {
  selected.value    = policy
  confirmInput.value = ''
  deleteResult.value = null

  // Load events for this policy
  try {
    const res = await api.get('/policy-events', { params: { policy_id: policy.id, per_page: 200 } })
    selectedEvents.value = res.data ?? []
  } catch {
    selectedEvents.value = []
  }
}

async function confirmDelete() {
  if (!selected.value || confirmInput.value !== selected.value.policy_number) return
  deleting.value = true
  try {
    const res = await api.post(`/admin/policies/${selected.value.id}/hard-delete`)
    deleteResult.value = res.data.deleted
    toast.add({ severity: 'success', summary: 'Policy deleted', detail: `Policy ${selected.value.policy_number} and all records removed.`, life: 6000 })
    selected.value     = null
    selectedEvents.value = []
    confirmInput.value = ''
    // Remove from results list
    results.value = results.value.filter(p => p.id !== deleteResult.value?.policy_id)
  } catch (err: any) {
    toast.add({ severity: 'error', summary: 'Delete failed', detail: err?.response?.data?.message ?? String(err), life: 8000 })
  } finally {
    deleting.value = false
  }
}
</script>
