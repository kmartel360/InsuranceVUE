<template>
  <div class="p-6">
    <!-- Header ------------------------------------------------------------->
    <div class="mb-6">
      <h2 class="text-xl font-semibold text-surface-900 m-0">Renewals</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">Policies expiring in the selected month</p>
    </div>

    <!-- Month selector ----------------------------------------------------->
    <div class="flex items-end gap-3 mb-6">
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Month</label>
        <InputText
          v-model="selectedMonth"
          type="month"
          class="w-52"
          @change="loadRenewals"
        />
      </div>
      <Button label="Load" icon="pi pi-search" @click="loadRenewals" />
    </div>

    <!-- Loading ------------------------------------------------------------>
    <div v-if="loading" class="flex items-center justify-center py-20">
      <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
    </div>

    <!-- Empty state --------------------------------------------------------->
    <div v-else-if="terms.length === 0" class="text-center py-20">
      <i class="pi pi-calendar-times text-5xl text-surface-300 mb-4 block" />
      <p class="text-sm font-semibold text-surface-700 m-0">No policies expiring in {{ selectedMonthLabel }}</p>
      <p class="text-sm text-surface-400 m-0 mt-1">Try selecting a different month</p>
    </div>

    <!-- Results ----------------------------------------------------------->
    <template v-else>
      <p class="text-sm text-surface-500 mb-3">
        <span class="font-semibold text-surface-900">{{ terms.length }}</span>
        {{ terms.length === 1 ? 'policy' : 'policies' }} expiring in {{ selectedMonthLabel }}
      </p>

      <DataTable
        :value="terms"
        size="small"
        row-hover
        striped-rows
        :sort-field="'expiry_date'"
        :sort-order="1"
      >
        <!-- Policy # -------------------------------------------------------->
        <Column header="Policy #" sortable sort-field="policy_number">
          <template #body="{ data }: { data: RenewalTerm }">
            <span class="text-sm font-semibold text-surface-900">{{ data.policy_number }}</span>
          </template>
        </Column>

        <!-- Client ---------------------------------------------------------->
        <Column header="Client" sortable sort-field="client_name">
          <template #body="{ data }: { data: RenewalTerm }">
            <RouterLink
              :to="`/clients/${data.customer_code}`"
              class="text-sm font-semibold text-primary hover:underline"
            >
              {{ data.client_name || data.customer_code }}
            </RouterLink>
          </template>
        </Column>

        <!-- LOB ------------------------------------------------------------->
        <Column header="Line of Business" sortable sort-field="line_of_business">
          <template #body="{ data }: { data: RenewalTerm }">
            <span class="text-sm text-surface-700">{{ data.line_of_business || '—' }}</span>
          </template>
        </Column>

        <!-- Expiry ---------------------------------------------------------->
        <Column header="Expiry Date" sortable sort-field="expiry_date">
          <template #body="{ data }: { data: RenewalTerm }">
            <span class="text-sm text-surface-700">{{ formatDate(data.expiry_date) }}</span>
          </template>
        </Column>

        <!-- Premium --------------------------------------------------------->
        <Column header="Premium" sortable sort-field="premium">
          <template #body="{ data }: { data: RenewalTerm }">
            <span v-if="data.premium" class="text-sm font-semibold text-surface-900">
              ${{ formatCurrency(data.premium) }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>

        <!-- Actions --------------------------------------------------------->
        <Column header="Actions" style="width: 14rem">
          <template #body="{ data }: { data: RenewalTerm }">
            <div class="flex gap-2">
              <Button
                label="Renew"
                icon="pi pi-refresh"
                size="small"
                @click="openRenewalDialog(data)"
              />
              <Button
                label="Non-Renew"
                icon="pi pi-times-circle"
                size="small"
                severity="warning"
                outlined
                @click="openNonRenewDialog(data)"
              />
            </div>
          </template>
        </Column>

        <template #empty>
          <div class="text-center py-8 text-sm text-surface-400">No renewals found</div>
        </template>
      </DataTable>
    </template>

    <!-- Policy Action Dialog ---------------------------------------------->
    <PolicyActionDialog
      v-model="showActionDialog"
      :policy="selectedPolicy"
      :action="selectedAction"
      :client-customer-code="selectedCustomerCode"
      @success="onActionSuccess"
      @error="onActionError"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import PolicyActionDialog from '@/components/policies/PolicyActionDialog.vue'
import { api } from '@/services/api'
import type { Policy } from '@/services/clientsApi'

// ─── Types ────────────────────────────────────────────────────────────────────

interface RenewalTerm {
  id: number
  policy_number: string
  customer_code: string
  client_name?: string
  expiry_date: string
  start_date?: string
  line_of_business?: string
  line_of_business_id?: number
  insurance_company?: string
  insurance_company_id?: number
  premium?: number
  commission_rate?: number
  commission_agreement_id?: number | null
}

type PolicyAction = 'renewal' | 'non_renew'

// ─── Setup ────────────────────────────────────────────────────────────────────

const toast = useToast()

// ─── State ────────────────────────────────────────────────────────────────────

function getCurrentMonth(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

const selectedMonth = ref(getCurrentMonth())
const terms = ref<RenewalTerm[]>([])
const loading = ref(false)

const showActionDialog = ref(false)
const selectedPolicy = ref<Policy | null>(null)
const selectedCustomerCode = ref<string>('')
const selectedAction = ref<PolicyAction>('renewal')

// ─── Computed ─────────────────────────────────────────────────────────────────

const selectedMonthLabel = computed(() => {
  if (!selectedMonth.value) return ''
  const [year, month] = selectedMonth.value.split('-')
  return new Date(Number(year), Number(month) - 1, 1).toLocaleDateString('en-CA', { year: 'numeric', month: 'long' })
})

// ─── Data loading ─────────────────────────────────────────────────────────────

async function loadRenewals() {
  loading.value = true
  try {
    const res = await api.get('/renewals', { params: { month: selectedMonth.value } })
    terms.value = res.data.terms || []
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load renewals', life: 4000 })
    terms.value = []
  } finally {
    loading.value = false
  }
}

onMounted(loadRenewals)

// ─── Dialog helpers ───────────────────────────────────────────────────────────

function buildPolicy(term: RenewalTerm): Policy {
  return {
    id: term.id,
    policy_number: term.policy_number,
    line_of_business: term.line_of_business ?? null,
    line_of_business_id: term.line_of_business_id ?? null,
    insurance_company: term.insurance_company ?? null,
    insurance_company_id: term.insurance_company_id ?? null,
    lob_coverage_type: null,
    start_date: term.start_date ?? null,
    expiry_date: term.expiry_date,
    term_type: null,
    issued_at: null,
    premium: term.premium != null ? String(term.premium) : null,
    latest_premium: term.premium != null ? String(term.premium) : null,
    is_active: true,
    policy_status: 'active',
    cancellation_date: null,
    billing_type: '',
    commission_rate: term.commission_rate != null ? String(term.commission_rate) : null,
    actual_commission: null,
    commission_agreement_id: term.commission_agreement_id ?? null,
    created_at: null,
    updated_at: null,
    version: 1,
    is_renewal: false,
  }
}

function openRenewalDialog(term: RenewalTerm) {
  selectedPolicy.value = buildPolicy(term)
  selectedCustomerCode.value = term.customer_code
  selectedAction.value = 'renewal'
  showActionDialog.value = true
}

function openNonRenewDialog(term: RenewalTerm) {
  selectedPolicy.value = buildPolicy(term)
  selectedCustomerCode.value = term.customer_code
  selectedAction.value = 'non_renew'
  showActionDialog.value = true
}

async function onActionSuccess() {
  showActionDialog.value = false
  const label = selectedAction.value === 'renewal' ? 'Renewal created' : 'Policy marked as non-renewal'
  toast.add({ severity: 'success', summary: 'Done', detail: label, life: 3000 })
  await loadRenewals()
}

function onActionError(msg: string) {
  toast.add({ severity: 'error', summary: 'Action Failed', detail: msg, life: 5000 })
}

// ─── Formatters ───────────────────────────────────────────────────────────────

function formatDate(dateStr?: string): string {
  if (!dateStr) return '—'
  const d = dateStr.includes('T') ? new Date(dateStr) : new Date(dateStr + 'T00:00:00')
  return d.toLocaleDateString('en-CA')
}

function formatCurrency(amount?: number): string {
  return Number(amount ?? 0).toFixed(2)
}
</script>
