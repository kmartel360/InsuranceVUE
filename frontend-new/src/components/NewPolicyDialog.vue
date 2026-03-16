<script setup lang="ts">
import { ref, watch, computed, onMounted } from 'vue'
import type { Ref } from 'vue'
import { clientApi, insuranceCompanyApi } from '@/services/api'
import commissionsApi from '@/services/commissionsApi'
import type { Client } from '@/types'
import type { AxiosError, AxiosResponse } from 'axios'
import axios from 'axios'
import ActivityFieldsSection from './ActivityFieldsSection.vue'

interface CommissionAgreement {
  id: number
  label?: string
  commission_rate: number
  effective_date: string
  end_date?: string | null
  transaction_types?: string | null
}

interface InsuranceCompany {
  id: number
  name: string
}

interface LineOfBusiness {
  id: number
  name: string
  commission_rate?: string | number
}

interface ActivityData {
  status: 'open' | 'closed'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  description: string
  follow_up_date: string | null
}

interface FormData {
  policy_number: string
  billing_type: string
  insurance_company_id: number | null
  line_of_business_id: number | null
  commission_agreement_id: number | null
  start_date: string
  expiry_date: string
  premium: number | null
  commission_rate: number | null
  statement_month: string
  transaction_date: string
  activity: ActivityData
}

interface Props {
  modelValue: boolean
  client: Client
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'success'): void
  (e: 'error', message: string): void
}

const props = defineProps<Props>()

const emit = defineEmits<Emits>()

const loading: Ref<boolean> = ref(false)
const insuranceCompanies: Ref<InsuranceCompany[]> = ref([])
const linesOfBusiness: Ref<LineOfBusiness[]> = ref([])
const policyAgreements: Ref<CommissionAgreement[]> = ref([])
const loadingData: Ref<boolean> = ref(false)
const loadingAgreements: Ref<boolean> = ref(false)

// LOB IDs that have active agreements for the selected company.
// null = no company selected (show all); Set = filtered list.
const companyLobIds = ref<Set<number> | null>(null)
const loadingCompanyLobs = ref(false)

// Filtered LOBs: all when no company selected, otherwise only those with agreements.
const filteredLinesOfBusiness = computed(() =>
  companyLobIds.value === null
    ? linesOfBusiness.value
    : linesOfBusiness.value.filter(lob => companyLobIds.value!.has(lob.id))
)

const formData: Ref<FormData> = ref({
  policy_number: '',
  billing_type: 'company_bill',
  insurance_company_id: null,
  line_of_business_id: null,
  commission_agreement_id: null,
  start_date: '',
  expiry_date: '',
  premium: null,
  commission_rate: null,
  statement_month: '',
  transaction_date: '',
  // Activity tracking
  activity: {
    status: 'closed',
    priority: 'medium',
    description: '',
    follow_up_date: null,
  },
})

// Reset form when dialog opens/closes
watch(() => props.modelValue, (newVal: boolean) => {
  if (newVal) {
    // Set default dates
    const today = new Date()
    const oneYearLater = new Date(today)
    oneYearLater.setFullYear(oneYearLater.getFullYear() + 1)
    
    formData.value = {
      policy_number: '',
      billing_type: 'company_bill',
      insurance_company_id: null,
      line_of_business_id: null,
      commission_agreement_id: null,
      start_date: today.toISOString().split('T')[0] || '',
      expiry_date: oneYearLater.toISOString().split('T')[0] || '',
      premium: null,
      commission_rate: null,
      statement_month: today.toISOString().substring(0, 7) || '', // YYYY-MM
      transaction_date: today.toISOString().split('T')[0] || '',
      // Activity tracking
      activity: {
        status: 'closed',
        priority: 'medium',
        description: '',
        follow_up_date: null,
      },
    }
    policyAgreements.value = []
  }
})

// Load insurance companies and lines of business
const loadLookupData = async (): Promise<void> => {
  loadingData.value = true
  try {
    const [companiesRes, lobRes]: [AxiosResponse<any>, AxiosResponse<any>] = await Promise.all([
      insuranceCompanyApi.getAll(),
      axios.get('/api/policy-types')
    ])
    
    insuranceCompanies.value = companiesRes.data?.data || companiesRes.data || []
    
    // Handle both array and paginated response, and guard against error objects
    if (Array.isArray(lobRes.data)) {
      linesOfBusiness.value = lobRes.data
    } else if (lobRes.data?.data && Array.isArray(lobRes.data.data)) {
      linesOfBusiness.value = lobRes.data.data
    } else if (lobRes.data?.error) {
      console.error('Error loading policy types:', lobRes.data.error)
      linesOfBusiness.value = []
    } else {
      linesOfBusiness.value = []
    }
  } catch (error) {
    console.error('Error loading lookup data:', error)
    insuranceCompanies.value = []
    linesOfBusiness.value = []
  } finally {
    loadingData.value = false
  }
}

onMounted(() => {
  loadLookupData()
})

const closeDialog = (): void => {
  emit('update:modelValue', false)
}

const validateForm = (): string | null => {
  if (!formData.value.policy_number?.trim()) {
    return 'Policy number is required'
  }
  if (!formData.value.insurance_company_id) {
    return 'Insurance company is required'
  }
  if (!formData.value.line_of_business_id) {
    return 'Line of business is required'
  }
  if (!formData.value.start_date) {
    return 'Start date is required'
  }
  if (!formData.value.expiry_date) {
    return 'Expiry date is required'
  }
  if (!formData.value.premium || formData.value.premium <= 0) {
    return 'Premium must be greater than 0'
  }
  // When agreements are available, one must be selected
  if (policyAgreements.value.length > 0 && !formData.value.commission_agreement_id) {
    return 'Please select a commission agreement'
  }
  // When no agreements are configured, require manual rate entry
  if (policyAgreements.value.length === 0) {
    if (formData.value.commission_rate === null || formData.value.commission_rate < 0 || formData.value.commission_rate > 100) {
      return 'Commission rate must be between 0 and 100'
    }
  }
  if (!formData.value.statement_month) {
    return 'Statement month is required'
  }
  
  // Validate dates
  const startDate = new Date(formData.value.start_date)
  const expiryDate = new Date(formData.value.expiry_date)
  if (expiryDate <= startDate) {
    return 'Expiry date must be after start date'
  }
  
  return null
}

const submitPolicy = async (): Promise<void> => {
  const error = validateForm()
  if (error) {
    emit('error', error)
    return
  }

  loading.value = true
  try {
    // Prepare data, removing empty optional fields
    const payload: any = { ...formData.value }
    if (!payload.transaction_date || payload.transaction_date === '') {
      delete payload.transaction_date
    }
    
    // Convert commission_rate from percentage (12.5) to decimal (0.125)
    if (payload.commission_rate) {
      payload.commission_rate = payload.commission_rate / 100
    }
    
    // Add activity tracking data
    if (formData.value.activity) {
      payload.activity = {
        status: formData.value.activity.status,
        priority: formData.value.activity.priority,
        description: formData.value.activity.description || '',
        follow_up_date: formData.value.activity.follow_up_date || null,
      }
    }
    
    await clientApi.createPolicy(props.client.customer_code, payload)
    
    emit('success')
    closeDialog()
  } catch (error) {
    console.error('Error creating policy:', error)
    const axiosError = error as AxiosError<{ error?: string }>
    emit('error', axiosError.response?.data?.error || 'Failed to create policy')
  } finally {
    loading.value = false
  }
}

// Auto-calculate expiry date when start date changes
watch(() => formData.value.start_date, (newDate: string) => {
  if (newDate) {
    const start = new Date(newDate)
    const expiry = new Date(start)
    expiry.setFullYear(expiry.getFullYear() + 1)
    formData.value.expiry_date = expiry.toISOString().split('T')[0] || ''
  }
})

// Agreement items for the dropdown
const agreementItems = computed(() =>
  policyAgreements.value.map(a => ({
    title: a.label
      ? `${a.label} — ${(a.commission_rate * 100).toFixed(2)}%`
      : `${(a.commission_rate * 100).toFixed(2)}%${a.end_date ? ` (ends ${a.end_date})` : ''}`,
    value: a.id,
  }))
)

// When the insurance company changes, fetch its LOBs and reset downstream selections.
watch(() => formData.value.insurance_company_id, async (companyId) => {
  formData.value.line_of_business_id = null
  if (!companyId) {
    companyLobIds.value = null
    return
  }
  companyLobIds.value = new Set() // empty while loading
  try {
    loadingCompanyLobs.value = true
    const res = await commissionsApi.getAgreements({ insurance_company_id: companyId, per_page: 500 })
    companyLobIds.value = new Set((res.data || []).map((a: any) => a.line_of_business_id as number))
  } catch (e) {
    console.error('Failed to load company LOBs', e)
    companyLobIds.value = null // fallback: show all on error
  } finally {
    loadingCompanyLobs.value = false
  }
})

// Load commission agreements when both company and line of business are selected
watch(
  [() => formData.value.insurance_company_id, () => formData.value.line_of_business_id],
  async ([companyId, lobId]) => {
    policyAgreements.value = []
    formData.value.commission_agreement_id = null
    formData.value.commission_rate = null

    if (!companyId || !lobId) return

    try {
      loadingAgreements.value = true
      policyAgreements.value = await commissionsApi.getForPolicy(companyId as number, lobId as number)

      // Auto-select when only one agreement exists for this combination
      if (policyAgreements.value.length === 1) {
        const only = policyAgreements.value[0]
        if (only) {
          formData.value.commission_agreement_id = only.id
          formData.value.commission_rate = parseFloat(String(only.commission_rate)) * 100
        }
      }
    } catch (e) {
      console.error('Error loading commission agreements:', e)
    } finally {
      loadingAgreements.value = false
    }
  }
)

// Auto-fill commission rate when an agreement is selected
watch(() => formData.value.commission_agreement_id, (agreementId: number | null) => {
  if (!agreementId) {
    formData.value.commission_rate = null
    return
  }
  const agreement = policyAgreements.value.find(a => a.id === agreementId)
  if (agreement) {
    formData.value.commission_rate = parseFloat(String(agreement.commission_rate)) * 100
  }
})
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
        <VIcon
          icon="lucide:file-plus"
          color="primary"
          class="me-2"
        />
        New Policy for {{ client.first_name }} {{ client.last_name }}
      </VCardTitle>

      <VCardText>
        <VAlert
          color="info"
          variant="tonal"
          density="compact"
          class="mb-4"
        >
          Creating a new policy will automatically create an NBS (New Business) event
        </VAlert>

        <VForm @submit.prevent="submitPolicy">
          <VRow>
            <!-- Policy Number -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.policy_number"
                label="Policy Number *"
                hint="Unique policy identifier"
                persistent-hint
                :disabled="loading"
                required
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
                label="Billing Type *"
                hint="Who collects the premium from the client"
                persistent-hint
                :disabled="loading"
              />
            </VCol>
            <VCol cols="12" md="6">
              <VSelect
                v-model="formData.insurance_company_id"
                :items="insuranceCompanies"
                item-title="name"
                item-value="id"
                label="Insurance Company *"
                :loading="loadingData"
                :disabled="loading"
                required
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
                :hint="formData.insurance_company_id && !loadingCompanyLobs && filteredLinesOfBusiness.length === 0 ? 'No agreements configured for this company' : ''"
                persistent-hint
                required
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
                hint="Select the commission rate that applies to this specific policy"
                persistent-hint
                required
              />
              <VAlert
                v-else-if="formData.insurance_company_id && formData.line_of_business_id && !loadingAgreements"
                type="warning"
                variant="tonal"
                density="compact"
              >
                No commission agreements configured for this company/line of business.
                <RouterLink to="/admin/commissions/agreements" class="ms-1">Set one up first</RouterLink>
                or enter a rate manually below.
              </VAlert>
            </VCol>

            <!-- Commission Rate (auto-filled from agreement, or manual if no agreements) -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.commission_rate"
                label="Commission Rate"
                type="number"
                step="0.01"
                suffix="%"
                :hint="formData.commission_agreement_id ? 'Auto-filled from selected agreement' : 'Enter manually — no agreements configured'"
                persistent-hint
                :disabled="loading"
                :readonly="!!formData.commission_agreement_id"
                :required="policyAgreements.length === 0"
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
                required
              />
            </VCol>

            <!-- Start Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.start_date"
                label="Start Date *"
                type="date"
                :disabled="loading"
                required
              />
            </VCol>

            <!-- Expiry Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.expiry_date"
                label="Expiry Date *"
                type="date"
                :disabled="loading"
                required
              />
            </VCol>

            <!-- Statement Month -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.statement_month"
                label="Statement Month *"
                type="month"
                hint="YYYY-MM"
                persistent-hint
                :disabled="loading"
                required
              />
            </VCol>

            <!-- Transaction Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.transaction_date"
                label="Transaction Date"
                type="date"
                hint="Defaults to start date"
                persistent-hint
                :disabled="loading"
              />
            </VCol>
            
            <!-- Activity Tracking -->
            <VCol cols="12">
              <VDivider class="my-2" />
              <div class="text-label-large mb-2">Activity Tracking</div>
              <ActivityFieldsSection
                v-model="formData.activity"
                :default-open="false"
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
          :disabled="loading"
        >
          Cancel
        </VBtn>
        <VBtn
          color="primary"
          @click="submitPolicy"
          :loading="loading"
        >
          Create Policy
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>
