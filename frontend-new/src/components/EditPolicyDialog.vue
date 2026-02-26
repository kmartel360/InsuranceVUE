<script setup lang="ts">
import { ref, watch, computed, onMounted } from 'vue'
import type { Ref } from 'vue'
import { insuranceCompanyApi, policyApi } from '@/services/api'
import commissionsApi from '@/services/commissionsApi'
import type { Policy } from '@/types'
import type { AxiosError } from 'axios'
import axios from 'axios'

interface CommissionAgreement {
  id: number
  label?: string
  commission_rate: number
  effective_date: string
  end_date?: string | null
}

interface InsuranceCompany {
  id: number
  name: string
}

interface LineOfBusiness {
  id: number
  name: string
}

interface FormData {
  policy_number: string
  insurance_company_id: number | null
  line_of_business_id: number | null
  commission_agreement_id: number | null
  commission_rate: number | null
  start_date: string
  expiry_date: string
  premium: number | null
  billing_type: string
}

interface Props {
  modelValue: boolean
  policy: Policy
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'success'): void
  (e: 'error', message: string): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const loading: Ref<boolean> = ref(false)
const errorMessage = ref<string | null>(null)
const insuranceCompanies: Ref<InsuranceCompany[]> = ref([])
const linesOfBusiness: Ref<LineOfBusiness[]> = ref([])
const policyAgreements: Ref<CommissionAgreement[]> = ref([])
const loadingData: Ref<boolean> = ref(false)
const loadingAgreements: Ref<boolean> = ref(false)
const loadingCompanyLobs = ref(false)
const companyLobIds = ref<Set<number> | null>(null)

const filteredLinesOfBusiness = computed(() =>
  companyLobIds.value === null
    ? linesOfBusiness.value
    : linesOfBusiness.value.filter(lob => companyLobIds.value!.has(lob.id))
)

const agreementItems = computed(() =>
  policyAgreements.value.map(a => ({
    title: a.label
      ? `${a.label} — ${(a.commission_rate * 100).toFixed(2)}%`
      : `${(a.commission_rate * 100).toFixed(2)}%${a.end_date ? ` (ends ${a.end_date})` : ''}`,
    value: a.id,
  }))
)

const makeFormData = (policy: Policy): FormData => ({
  policy_number: policy.policy_number ?? '',
  insurance_company_id: policy.insurance_company_id ?? null,
  line_of_business_id: policy.line_of_business_id ?? null,
  commission_agreement_id: policy.commission_agreement_id ?? null,
  commission_rate: policy.commission_rate != null
    ? parseFloat(String(policy.commission_rate)) * 100
    : null,
  start_date: (policy.start_date ?? (policy as any).effective_date ?? ''),
  expiry_date: policy.expiry_date ?? '',
  premium: policy.premium != null ? parseFloat(String(policy.premium)) : null,
  billing_type: (policy as any).billing_type ?? 'company_bill',
})

const formData: Ref<FormData> = ref(makeFormData(props.policy))

// Re-seed form whenever dialog opens
watch(() => props.modelValue, async (open) => {
  if (open) {
    errorMessage.value = null
    policyAgreements.value = []
    formData.value = makeFormData(props.policy)
    // Pre-load company LOBs for the current company
    if (formData.value.insurance_company_id) {
      await loadCompanyLobs(formData.value.insurance_company_id)
    }
    // Pre-load agreements for current company+lob
    if (formData.value.insurance_company_id && formData.value.line_of_business_id) {
      await loadAgreements(formData.value.insurance_company_id, formData.value.line_of_business_id, formData.value.commission_agreement_id)
    }
  }
})

const loadLookupData = async () => {
  loadingData.value = true
  try {
    const [companiesRes, lobRes] = await Promise.all([
      insuranceCompanyApi.getAll(),
      axios.get('/api/policy-types'),
    ])
    insuranceCompanies.value = companiesRes.data?.data || companiesRes.data || []
    if (Array.isArray(lobRes.data)) {
      linesOfBusiness.value = lobRes.data
    } else if (lobRes.data?.data && Array.isArray(lobRes.data.data)) {
      linesOfBusiness.value = lobRes.data.data
    } else {
      linesOfBusiness.value = []
    }
  } catch (e) {
    console.error('Failed to load lookup data', e)
  } finally {
    loadingData.value = false
  }
}

const loadCompanyLobs = async (companyId: number) => {
  companyLobIds.value = new Set()
  loadingCompanyLobs.value = true
  try {
    const res = await commissionsApi.getAgreements({ insurance_company_id: companyId, per_page: 500 })
    companyLobIds.value = new Set((res.data || []).map((a: any) => a.line_of_business_id as number))
  } catch (e) {
    console.error('Failed to load company LOBs', e)
    companyLobIds.value = null
  } finally {
    loadingCompanyLobs.value = false
  }
}

const loadAgreements = async (companyId: number, lobId: number, keepAgreementId: number | null = null) => {
  loadingAgreements.value = true
  try {
    policyAgreements.value = await commissionsApi.getForPolicy(companyId, lobId)
    // Auto-select if only one, or keep the existing selection
    if (!keepAgreementId && policyAgreements.value.length === 1) {
      const only = policyAgreements.value[0]
      if (only) {
        formData.value.commission_agreement_id = only.id
        formData.value.commission_rate = parseFloat(String(only.commission_rate)) * 100
      }
    }
  } catch (e) {
    console.error('Failed to load agreements', e)
    policyAgreements.value = []
  } finally {
    loadingAgreements.value = false
  }
}

onMounted(loadLookupData)

// When company changes, re-filter LOBs and reset downstream
watch(() => formData.value.insurance_company_id, async (companyId) => {
  formData.value.line_of_business_id = null
  formData.value.commission_agreement_id = null
  formData.value.commission_rate = null
  policyAgreements.value = []
  if (!companyId) {
    companyLobIds.value = null
    return
  }
  await loadCompanyLobs(companyId)
})

// When company+lob both set, load agreements
watch(
  [() => formData.value.insurance_company_id, () => formData.value.line_of_business_id],
  async ([companyId, lobId]) => {
    policyAgreements.value = []
    formData.value.commission_agreement_id = null
    formData.value.commission_rate = null
    if (!companyId || !lobId) return
    await loadAgreements(companyId, lobId)
  }
)

// Auto-fill commission rate when agreement selected
watch(() => formData.value.commission_agreement_id, (agreementId) => {
  if (!agreementId) {
    formData.value.commission_rate = null
    return
  }
  const agreement = policyAgreements.value.find(a => a.id === agreementId)
  if (agreement) {
    formData.value.commission_rate = parseFloat(String(agreement.commission_rate)) * 100
  }
})

// Auto-advance expiry when start date changes
watch(() => formData.value.start_date, (newDate) => {
  if (newDate) {
    const start = new Date(newDate)
    const expiry = new Date(start)
    expiry.setFullYear(expiry.getFullYear() + 1)
    formData.value.expiry_date = expiry.toISOString().split('T')[0] ?? ''
  }
})

const closeDialog = () => {
  emit('update:modelValue', false)
}

const validate = (): string | null => {
  if (!formData.value.policy_number?.trim()) return 'Policy number is required'
  if (!formData.value.insurance_company_id) return 'Insurance company is required'
  if (!formData.value.line_of_business_id) return 'Line of business is required'
  if (!formData.value.start_date) return 'Start date is required'
  if (!formData.value.expiry_date) return 'Expiry date is required'
  if (!formData.value.premium || formData.value.premium <= 0) return 'Premium must be greater than 0'
  if (policyAgreements.value.length > 0 && !formData.value.commission_agreement_id) return 'Please select a commission agreement'
  const start = new Date(formData.value.start_date)
  const expiry = new Date(formData.value.expiry_date)
  if (expiry <= start) return 'Expiry date must be after start date'
  return null
}

const submitEdit = async () => {
  errorMessage.value = null
  const err = validate()
  if (err) {
    errorMessage.value = err
    return
  }

  loading.value = true
  try {
    const payload: Record<string, any> = {
      policy_number: formData.value.policy_number,
      insurance_company_id: formData.value.insurance_company_id,
      line_of_business_id: formData.value.line_of_business_id,
      commission_agreement_id: formData.value.commission_agreement_id ?? null,
      start_date: formData.value.start_date,
      expiry_date: formData.value.expiry_date,
      premium: formData.value.premium,
      billing_type: formData.value.billing_type,
    }

    // Store commission_rate as decimal
    if (formData.value.commission_rate !== null) {
      payload.commission_rate = formData.value.commission_rate / 100
    }

    await policyApi.update(props.policy.id, payload as any)
    emit('success')
    closeDialog()
  } catch (error) {
    console.error('Error updating policy:', error)
    const axiosError = error as AxiosError<{ error?: string; message?: string }>
    const msg = axiosError.response?.data?.message || axiosError.response?.data?.error || 'Failed to update policy'
    errorMessage.value = msg
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <VDialog
    :model-value="modelValue"
    max-width="700"
    persistent
    @update:model-value="closeDialog"
  >
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="lucide:file-edit" color="warning" class="me-2" />
        Edit Quote — {{ policy.policy_number }}
      </VCardTitle>

      <VCardText>
        <VAlert
          v-if="errorMessage"
          type="error"
          variant="tonal"
          density="compact"
          class="mb-4"
          closable
          @click:close="errorMessage = null"
        >
          {{ errorMessage }}
        </VAlert>

        <VAlert
          color="warning"
          variant="tonal"
          density="compact"
          class="mb-4"
          icon="lucide:info"
        >
          This policy is a quote — all fields are editable. Use <strong>Issue Policy</strong> to lock it into the ledger.
        </VAlert>

        <VForm @submit.prevent="submitEdit">
          <VRow>
            <!-- Policy Number -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.policy_number"
                label="Policy Number *"
                :disabled="loading"
              />
            </VCol>

            <!-- Billing Type -->
            <VCol cols="12" md="6">
              <VSelect
                v-model="formData.billing_type"
                :items="[
                  { title: 'Direct Bill (Insurer Collects)', value: 'company_bill' },
                  { title: 'Agency Bill (We Collect)', value: 'agency_bill' },
                ]"
                label="Billing Type"
                hint="Who collects the premium from the client"
                persistent-hint
                :disabled="loading"
              />
            </VCol>

            <!-- Insurance Company -->
            <VCol cols="12" md="6">
              <VSelect
                v-model="formData.insurance_company_id"
                :items="insuranceCompanies"
                item-title="name"
                item-value="id"
                label="Insurance Company *"
                :loading="loadingData"
                :disabled="loading"
              />
            </VCol>

            <!-- Line of Business -->
            <VCol cols="12" md="6">
              <VSelect
                v-model="formData.line_of_business_id"
                :items="filteredLinesOfBusiness"
                item-title="name"
                item-value="id"
                label="Line of Business *"
                :loading="loadingData || loadingCompanyLobs"
                :disabled="loading || !formData.insurance_company_id"
                :hint="formData.insurance_company_id && !loadingCompanyLobs && filteredLinesOfBusiness.length === 0
                  ? 'No agreements for this company' : ''"
                persistent-hint
              />
            </VCol>

            <!-- Commission Agreement -->
            <VCol cols="12">
              <VSelect
                v-if="policyAgreements.length > 0 || loadingAgreements"
                v-model="formData.commission_agreement_id"
                :items="agreementItems"
                item-title="title"
                item-value="value"
                label="Commission Agreement *"
                :loading="loadingAgreements"
                :disabled="loading || !formData.line_of_business_id"
                hint="Select the commission rate for this policy"
                persistent-hint
              />
              <VAlert
                v-else-if="formData.insurance_company_id && formData.line_of_business_id && !loadingAgreements"
                type="warning"
                variant="tonal"
                density="compact"
              >
                No commission agreements configured for this company / LOB.
                <RouterLink to="/admin/commissions/agreements" class="ms-1">Set one up first</RouterLink>
                or enter a rate manually below.
              </VAlert>
            </VCol>

            <!-- Commission Rate -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.commission_rate"
                label="Commission Rate"
                type="number"
                step="0.01"
                suffix="%"
                :hint="formData.commission_agreement_id ? 'Auto-filled from agreement' : 'Enter manually'"
                persistent-hint
                :disabled="loading"
                :readonly="!!formData.commission_agreement_id"
              />
            </VCol>

            <!-- Premium -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.premium"
                label="Premium *"
                type="number"
                step="0.01"
                prefix="$"
                :disabled="loading"
              />
            </VCol>

            <!-- Start Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.start_date"
                label="Start Date *"
                type="date"
                :disabled="loading"
              />
            </VCol>

            <!-- Expiry Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.expiry_date"
                label="Expiry Date *"
                type="date"
                :disabled="loading"
              />
            </VCol>
          </VRow>
        </VForm>
      </VCardText>

      <VCardActions>
        <VSpacer />
        <VBtn variant="text" :disabled="loading" @click="closeDialog">Cancel</VBtn>
        <VBtn color="warning" :loading="loading" @click="submitEdit">
          <VIcon icon="lucide:save" class="me-1" size="18" />
          Save Changes
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>
