<template>
  <Dialog
    v-model:visible="visible"
    header="Issue Policy"
    :style="{ width: '560px' }"
    modal
    :closable="!loading"
    @hide="onHide"
  >
    <div class="flex flex-col gap-5">

      <!-- Quote summary (read-only) -->
      <div class="bg-surface-50 rounded-lg p-4 flex flex-col gap-3">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Quote Summary</p>
        <div class="grid grid-cols-2 gap-x-6 gap-y-2">
          <div>
            <p class="text-xs text-surface-400 m-0">Policy Number</p>
            <p class="text-sm font-semibold text-surface-900 m-0">{{ quote.policy_number }}</p>
          </div>
          <div>
            <p class="text-xs text-surface-400 m-0">Premium</p>
            <p class="text-sm font-semibold text-surface-900 m-0">{{ formatCurrency(quote.premium) }}</p>
          </div>
          <div>
            <p class="text-xs text-surface-400 m-0">Insurer</p>
            <p class="text-sm text-surface-700 m-0">{{ quote.insurance_company ?? '—' }}</p>
          </div>
          <div>
            <p class="text-xs text-surface-400 m-0">Line of Business</p>
            <p class="text-sm text-surface-700 m-0">{{ quote.line_of_business ?? '—' }}</p>
          </div>
          <div>
            <p class="text-xs text-surface-400 m-0">Term</p>
            <p class="text-sm text-surface-700 m-0">{{ formatDate(quote.start_date) }} – {{ formatDate(quote.expiry_date) }}</p>
          </div>
          <div>
            <p class="text-xs text-surface-400 m-0">Billing</p>
            <p class="text-sm text-surface-700 m-0">{{ quote.billing_type === 'agency_bill' ? 'Agency Bill' : 'Direct Bill' }}</p>
          </div>
        </div>
      </div>

      <!-- Commission Agreement -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Commission Agreement</label>
        <Select
          v-model="form.commission_agreement_id"
          :options="agreementOptions"
          option-label="label"
          option-value="value"
          placeholder="No agreement selected"
          class="w-full"
          :loading="loadingAgreements"
          show-clear
        />
        <p v-if="!loadingAgreements && agreementOptions.length === 0" class="text-xs text-amber-600 m-0 mt-0.5">
          No active agreements for this insurer + LOB — policy will be issued without one.
        </p>
      </div>

      <!-- Transaction date + Statement month -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Transaction Date <span class="text-red-500">*</span>
          </label>
          <InputText v-model="form.transaction_date" type="date" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Statement Month <span class="text-red-500">*</span>
            <span class="font-normal normal-case text-surface-400 ml-1">(YYYY-MM)</span>
          </label>
          <InputText
            v-model="form.statement_month"
            placeholder="2026-03"
            maxlength="7"
            class="w-full"
          />
        </div>
      </div>

      <!-- Notes -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Notes (optional)</label>
        <Textarea
          v-model="form.notes"
          rows="2"
          class="w-full resize-none"
          placeholder="e.g. Confirm coverage effective date with client"
        />
      </div>

      <!-- Validation error -->
      <p v-if="validationError" class="text-sm text-red-600 m-0">{{ validationError }}</p>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" :disabled="loading" @click="close" />
      <Button label="Issue Policy" icon="pi pi-check" severity="success" size="small" :loading="loading" @click="submit" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { api } from '@/services/api'
import type { Policy } from '@/services/clientsApi'
import Dialog from 'primevue/dialog'
import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'
import Button from 'primevue/button'

interface AgreementOption { label: string; value: number }

interface FormData {
  commission_agreement_id: number | null
  transaction_date: string
  statement_month: string
  notes: string
}

const props = defineProps<{
  modelValue: boolean
  quote: Policy
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  'success': []
  'error': [message: string]
}>()

const loading = ref(false)
const loadingAgreements = ref(false)
const agreementOptions = ref<AgreementOption[]>([])
const validationError = ref('')

const form = ref<FormData>({
  commission_agreement_id: null,
  transaction_date: '',
  statement_month: '',
  notes: '',
})

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})

// When dialog opens: pre-fill defaults and load agreements
watch(() => props.modelValue, async (open) => {
  if (!open) return
  validationError.value = ''
  form.value = {
    commission_agreement_id: props.quote.commission_agreement_id ?? null,
    transaction_date: todayIso(),
    statement_month: currentMonth(),
    notes: '',
  }
  await loadAgreements()
})

function todayIso(): string {
  return new Date().toISOString().slice(0, 10)
}

function currentMonth(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

async function loadAgreements() {
  const { insurance_company_id: cid, line_of_business_id: lobId } = props.quote
  if (!cid || !lobId) { agreementOptions.value = []; return }
  loadingAgreements.value = true
  try {
    const { data } = await api.get('/commissions/agreements', {
      params: { insurance_company_id: cid, line_of_business_id: lobId, is_active: 'true' },
    })
    const rows: any[] = data.agreements ?? data.data ?? []
    agreementOptions.value = rows.map((a: any) => ({
      label: `${(Number(a.commission_rate) * 100).toFixed(2)}%${a.end_date ? ` (ends ${a.end_date})` : ''}`,
      value: a.id,
    }))
    // Auto-select if only one and none already chosen
    if (!form.value.commission_agreement_id && agreementOptions.value.length === 1) {
      form.value.commission_agreement_id = agreementOptions.value[0]!.value
    }
    // Keep existing selection if still valid
    if (
      form.value.commission_agreement_id &&
      !agreementOptions.value.some(o => o.value === form.value.commission_agreement_id)
    ) {
      form.value.commission_agreement_id = null
    }
  } catch {
    agreementOptions.value = []
  } finally {
    loadingAgreements.value = false
  }
}

function formatDate(val: string | null | undefined): string {
  if (!val) return '—'
  return new Date(val).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })
}

function formatCurrency(val: string | number | null | undefined): string {
  if (val == null || val === '') return '—'
  const n = Number(val)
  if (isNaN(n)) return '—'
  return new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD' }).format(n)
}

function validate(): string | null {
  if (!form.value.transaction_date) return 'Transaction date is required.'
  if (!form.value.statement_month) return 'Statement month is required.'
  if (!/^\d{4}-\d{2}$/.test(form.value.statement_month)) return 'Statement month must be YYYY-MM format.'
  return null
}

function onHide() { emit('update:modelValue', false) }
function close() { emit('update:modelValue', false) }

async function submit() {
  validationError.value = ''
  const err = validate()
  if (err) { validationError.value = err; return }

  loading.value = true
  try {
    const payload: Record<string, any> = {
      transaction_date: form.value.transaction_date,
      statement_month:  form.value.statement_month,
    }
    if (form.value.commission_agreement_id != null) {
      payload.commission_agreement_id = form.value.commission_agreement_id
    }
    if (form.value.notes.trim()) {
      payload.notes = form.value.notes.trim()
    }

    await api.post(`/policies/${props.quote.id}/issue`, payload)
    emit('success')
    close()
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
    emit('error', resp?.error ?? resp?.message ?? 'Failed to issue policy')
  } finally {
    loading.value = false
  }
}
</script>
