<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { commercialCoverageApi, policyApi, insuranceCompanyApi } from '@/services/api'
import type { Policy, InsuranceCompany } from '@/types'

interface LiabilityData {
  general_aggregate: string
  each_occurrence: string
  products_and_completed_operations_aggregate: string
  personal_and_advertising_injury_liability: string
  medical_payments: string
  tenants_legal_liability: string
  non_owned_automobiles: string
  hired_automobiles: string
}

interface AdditionalCoveragesDeductibles {
  each_occurrence_deductible: string
  products_and_completed_operations_aggregate_deductible: string
  personal_and_advertising_injury_liability_deductible: string
  tenants_legal_liability_deductible: string
  non_owned_automobiles_deductible: string
  hired_automobiles_deductible: string
}

interface AdditionalCoveragesCheckboxes {
  chk_products_and_completed_operations_aggregate: boolean
  chk_personal_and_advertising_injury_liability: boolean
  chk_medical_payments: boolean
  chk_tenants_legal_liability: boolean
  chk_non_owned_automobiles: boolean
  chk_hired_automobiles: boolean
  chk_claims_made: boolean
  chk_occurrence: boolean
  chk_productions_and_completed_operations: boolean
  chk_employers_liability: boolean
  chk_cross_liability: boolean
  chk_waiver_of_subrogation: boolean
  chk_excess_liability: boolean
}

interface CheckboxOnlyFields {
  claims_made: string
  occurrence: string
  employers_liability: string
  cross_liability: string
  waiver_of_subrogation: string
}

interface ExcessLiability {
  amount: string
  insurance_company: string
  start_date: string
  end_date: string
}

interface AdditionalCoverages {
  deductibles: AdditionalCoveragesDeductibles
  checkboxes: AdditionalCoveragesCheckboxes
  checkbox_only_fields: CheckboxOnlyFields
  excess_liability: ExcessLiability
}

interface PropertyData {
  building_limit: number | null
  business_personal_property: number | null
  building_deductible: number | null
  bpp_deductible: number | null
}

interface CustomCoverage {
  name: string
  limit: number | null
  deductible: number | null
  checked: boolean
}

interface CustomCoverages {
  coverages: CustomCoverage[]
}

interface CoverageForm {
  liability_data: LiabilityData
  additional_coverages: AdditionalCoverages
  property_data: PropertyData
  custom_coverages: CustomCoverages
  description_of_operations: string
  insurance_company_id: number | null
}

const route = useRoute()
const router = useRouter()

const loading = ref<boolean>(false)
const saving = ref<boolean>(false)
const policy = ref<Policy | null>(null)
const insuranceCompanies = ref<InsuranceCompany[]>([])
const formValid = ref<boolean>(false)

const coverageForm = ref<CoverageForm>({
  // Liability Data
  liability_data: {
    general_aggregate: '',
    each_occurrence: '',
    products_and_completed_operations_aggregate: '',
    personal_and_advertising_injury_liability: '',
    medical_payments: '',
    tenants_legal_liability: '',
    non_owned_automobiles: '',
    hired_automobiles: '',
  },
  // Additional Coverages with checkboxes and deductibles
  additional_coverages: {
    deductibles: {
      each_occurrence_deductible: '',
      products_and_completed_operations_aggregate_deductible: '',
      personal_and_advertising_injury_liability_deductible: '',
      tenants_legal_liability_deductible: '',
      non_owned_automobiles_deductible: '',
      hired_automobiles_deductible: '',
    },
    checkboxes: {
      chk_products_and_completed_operations_aggregate: false,
      chk_personal_and_advertising_injury_liability: false,
      chk_medical_payments: false,
      chk_tenants_legal_liability: false,
      chk_non_owned_automobiles: false,
      chk_hired_automobiles: false,
      chk_claims_made: false,
      chk_occurrence: false,
      chk_productions_and_completed_operations: false,
      chk_employers_liability: false,
      chk_cross_liability: false,
      chk_waiver_of_subrogation: false,
      chk_excess_liability: false,
    },
    checkbox_only_fields: {

      claims_made: '',
      occurrence: '',
      employers_liability: '',
      cross_liability: '',
      waiver_of_subrogation: '',
    },
    excess_liability: {
      amount: '',
      insurance_company: '',
      start_date: '',
      end_date: '',
    },
  },
  // Property Data
  property_data: {
    building_limit: null,
    business_personal_property: null,
    building_deductible: null,
    bpp_deductible: null,
  },
  // Custom Coverages
  custom_coverages: {
    coverages: []
  },
  // Required fields
  description_of_operations: '',
  insurance_company_id: null,
})

const rules = {
  required: (v: any) => !!v || 'Required',
  number: (v: any) => !v || !isNaN(v) || 'Must be a number',
}

const loadPolicy = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await policyApi.getOne(route.params.policyId as string)
    policy.value = response.data
  } catch (error) {
    console.error('Error loading policy:', error)
  } finally {
    loading.value = false
  }
}

const loadInsuranceCompanies = async (): Promise<void> => {
  try {
    const response = await insuranceCompanyApi.getAll()
    insuranceCompanies.value = response.data.data || response.data
  } catch (error) {
    console.error('Error loading insurance companies:', error)
  }
}

const loadCoverage = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await commercialCoverageApi.getByPolicy(route.params.policyId as string)
    if (response.data && response.data.id) {
      // Merge loaded data with defaults
      if (response.data.liability_data) {
        coverageForm.value.liability_data = { ...coverageForm.value.liability_data, ...response.data.liability_data }
      }
      if (response.data.property_data) {
        coverageForm.value.property_data = { ...coverageForm.value.property_data, ...response.data.property_data }
      }
      if (response.data.additional_coverages) {
        // Deep merge for nested objects
        if (response.data.additional_coverages.deductibles) {
          coverageForm.value.additional_coverages.deductibles = { 
            ...coverageForm.value.additional_coverages.deductibles, 
            ...response.data.additional_coverages.deductibles 
          }
        }
        if (response.data.additional_coverages.checkboxes) {
          coverageForm.value.additional_coverages.checkboxes = { 
            ...coverageForm.value.additional_coverages.checkboxes, 
            ...response.data.additional_coverages.checkboxes 
          }
        }
        if (response.data.additional_coverages.checkbox_only_fields) {
          coverageForm.value.additional_coverages.checkbox_only_fields = { 
            ...coverageForm.value.additional_coverages.checkbox_only_fields, 
            ...response.data.additional_coverages.checkbox_only_fields 
          }
        }
        if (response.data.additional_coverages.excess_liability) {
          coverageForm.value.additional_coverages.excess_liability = { 
            ...coverageForm.value.additional_coverages.excess_liability, 
            ...response.data.additional_coverages.excess_liability 
          }
        }
      }
      if (response.data.custom_coverages) {
        coverageForm.value.custom_coverages = response.data.custom_coverages
      }
      coverageForm.value.description_of_operations = response.data.description_of_operations || ''
      coverageForm.value.insurance_company_id = response.data.insurance_company_id
    }
  } catch (error) {
    console.error('Error loading coverage:', error)
  } finally {
    loading.value = false
  }
}

const addCustomCoverage = (): void => {
  coverageForm.value.custom_coverages.coverages.push({
    name: '',
    limit: null,
    deductible: null,
    checked: false,
  })
}

const removeCustomCoverage = (index: number): void => {
  coverageForm.value.custom_coverages.coverages.splice(index, 1)
}

const saveCoverage = async (): Promise<void> => {
  if (!formValid.value) return

  saving.value = true
  try {
    await commercialCoverageApi.createOrUpdate(route.params.policyId as string, coverageForm.value)
    
    // Navigate back to client detail page
    if (policy.value && policy.value.client_customer_code) {
      router.push(`/clients/${policy.value.client_customer_code}`)
    } else {
      router.back()
    }
  } catch (error: any) {
    console.error('Error saving coverage:', error)
    alert('Failed to save commercial coverage: ' + (error.response?.data?.error || error.message))
  } finally {
    saving.value = false
  }
}

const goBack = (): void => {
  if (policy.value && policy.value.client_customer_code) {
    router.push(`/clients/${policy.value.client_customer_code}`)
  } else {
    router.back()
  }
}

const insuranceCompanyName: ComputedRef<string> = computed(() => {
  if (!policy.value || !policy.value.insurance_company_id) return 'N/A'
  const company = insuranceCompanies.value.find(c => c.id === policy.value!.insurance_company_id)
  return company ? company.name : 'N/A'
})

onMounted(async (): Promise<void> => {
  // Ensure policyId is available before loading data
  if (!route.params.policyId) {
    console.error('Policy ID is undefined in route params:', route.params)
    alert('Invalid policy ID. Please navigate to this page from the client or policy list.')
    router.back()
    return
  }
  
  await loadPolicy()
  await loadInsuranceCompanies()
  await loadCoverage()
})
</script>

<template>
  <div>
    <VCard :loading="loading">
      <VCardTitle class="d-flex align-center">
        <VBtn
          icon
          variant="text"
          @click="goBack"
        >
          <VIcon icon="lucide:arrow-left" />
        </VBtn>
        <VIcon icon="lucide:shield-check" class="me-2" color="primary" />
        Commercial Coverage
        <VChip v-if="policy" size="small" class="ms-2">
          Policy {{ policy.policy_number }}
        </VChip>
        <VSpacer />
        <VBtn
          color="primary"
          :loading="saving"
          :disabled="!formValid"
          @click="saveCoverage"
        >
          <VIcon start icon="lucide:save" />
          Save Coverage
        </VBtn>
      </VCardTitle>

      <VCardText v-if="policy">
        <VForm v-model="formValid">
          <!-- Policy Info Banner -->
          <VAlert type="info" variant="tonal" class="mb-6">
            <div class="d-flex align-center">
              <div>
                <strong>Client:</strong> {{ policy.client_customer_code }}
                <span class="mx-2">|</span>
                <strong>Insurance Company:</strong> {{ insuranceCompanyName }}
                <span class="mx-2">|</span>
                <strong>Policy:</strong> {{ policy.policy_number }}

              </div>
            </div>
          </VAlert>

          <!-- Description of Operations (Top Section) -->
          <VCard flat border class="mb-6">
            <VCardTitle class="bg-secondary-lighten">
              <VIcon icon="lucide:info" class="me-2" />
              Description of Operations
            </VCardTitle>
            <VCardText>
              <VTextarea
                v-model="coverageForm.description_of_operations"
                label="Description of Operations *"
                :rules="[rules.required]"
                rows="4"
                hint="Describe the business operations being insured"
                persistent-hint
                required
              />
            </VCardText>
          </VCard>

          <!-- Liability Coverage Section -->
          <VCard flat border class="mb-6">
            <VCardTitle class="bg-primary-lighten">
              <VIcon icon="lucide:shield" class="me-2" />
              Liability Coverage
            </VCardTitle>
            <VCardText>
              <VRow>
                <!-- General Aggregate with Claims Made/Occurrence -->
                <VCol cols="12" md="6">
                  <div class="d-flex align-center gap-2 mb-2">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_claims_made"
                      label="Claims Made"
                      density="compact"
                      hide-details
                    />
                    <span class="text-body-large mx-2">OR</span>
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_occurrence"
                      label="Occurrence"
                      density="compact"
                      hide-details
                    />
                  </div>
                </VCol>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.liability_data.general_aggregate"
                    label="General Aggregate"
                    hint="Total limit for all claims"
                  />
                  <VRow class="mt-2">
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model="coverageForm.additional_coverages.deductibles.each_occurrence_deductible"
                        label="Each Occurrence Deductible"
                        density="compact"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model="coverageForm.liability_data.each_occurrence"
                        label="Each Occurrence Limit"
                        density="compact"
                      />
                    </VCol>
                  </VRow>
                </VCol>

                <VCol cols="12"><VDivider class="my-2" /></VCol>

                <!-- Products & Completed Operations -->
                <VCol cols="12" md="6">
                  <div class="d-flex align-center">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_products_and_completed_operations_aggregate"
                      density="compact"
                      hide-details
                      class="me-2"
                    />
                    <span class="text-body-large">Products & Completed Operations Aggregate</span>
                  </div>
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.additional_coverages.deductibles.products_and_completed_operations_aggregate_deductible"
                    label="Deductible"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.liability_data.products_and_completed_operations_aggregate"
                    label="Products & Completed Operations"
                    density="compact"
                    hide-details
                  />
                </VCol>

                <!-- Personal & Advertising Injury -->
                <VCol cols="12" md="6">
                  <div class="d-flex align-center">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_personal_and_advertising_injury_liability"
                      density="compact"
                      hide-details
                      class="me-2"
                    />
                    <span class="text-body-large">Personal & Advertising Injury</span>
                  </div>
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.additional_coverages.deductibles.personal_and_advertising_injury_liability_deductible"
                    label="Deductible"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.liability_data.personal_and_advertising_injury_liability"
                    label="Personal & Advertising Injury"
                    density="compact"
                    hide-details
                  />
                </VCol>

                <!-- Additional Options Below Personal & Advertising Injury -->
                <VCol cols="12" md="6">
                  <div class="d-flex flex-column gap-1">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_employers_liability"
                      label="Employers Liability"
                      density="compact"
                      hide-details
                    />
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_cross_liability"
                      label="Cross Liability"
                      density="compact"
                      hide-details
                    />
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_waiver_of_subrogation"
                      label="Waiver of Subrogation"
                      density="compact"
                      hide-details
                    />
                  </div>
                </VCol>
                <VCol cols="12" md="6"></VCol>

                <!-- Medical Payments -->
                <VCol cols="12" md="6">
                  <div class="d-flex align-center">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_medical_payments"
                      density="compact"
                      hide-details
                      class="me-2"
                    />
                    <span class="text-body-large">Medical Payments</span>
                  </div>
                </VCol>
                <VCol cols="12" md="3">
                  <span class="text-disabled">—</span>
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.liability_data.medical_payments"
                    label="Medical Payments"
                    density="compact"
                    hide-details
                  />
                </VCol>

                <!-- Tenants Legal Liability -->
                <VCol cols="12" md="6">
                  <div class="d-flex align-center">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_tenants_legal_liability"
                      density="compact"
                      hide-details
                      class="me-2"
                    />
                    <span class="text-body-large">Tenants Legal Liability</span>
                  </div>
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.additional_coverages.deductibles.tenants_legal_liability_deductible"
                    label="Deductible"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.liability_data.tenants_legal_liability"
                    label="Tenants Legal Liability"
                    density="compact"
                    hide-details
                  />
                </VCol>

                <!-- Non-Owned Automobiles -->
                <VCol cols="12" md="6">
                  <div class="d-flex align-center">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_non_owned_automobiles"
                      density="compact"
                      hide-details
                      class="me-2"
                    />
                    <span class="text-body-large">Non-Owned Automobiles</span>
                  </div>
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.additional_coverages.deductibles.non_owned_automobiles_deductible"
                    label="Deductible"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.liability_data.non_owned_automobiles"
                    label="Non-Owned Automobiles"
                    density="compact"
                    hide-details
                  />
                </VCol>

                <!-- Hired Automobiles -->
                <VCol cols="12" md="6">
                  <div class="d-flex align-center">
                    <VCheckbox
                      v-model="coverageForm.additional_coverages.checkboxes.chk_hired_automobiles"
                      density="compact"
                      hide-details
                      class="me-2"
                    />
                    <span class="text-body-large">Hired Automobiles</span>
                  </div>
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.additional_coverages.deductibles.hired_automobiles_deductible"
                    label="Deductible"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverageForm.liability_data.hired_automobiles"
                    label="Hired Automobiles"
                    density="compact"
                    hide-details
                  />
                </VCol>
              </VRow>
            </VCardText>
          </VCard>

          <!-- Additional Coverage Options -->
          <VCard flat border class="mb-6">
            <VCardTitle class="bg-warning-lighten">
              <VIcon icon="lucide:list-checks" class="me-2" />
              Additional Coverage Options
            </VCardTitle>
            <VCardText>
              <VRow>
                <VCol cols="12" md="6">
                  <VCheckbox
                    v-model="coverageForm.additional_coverages.checkboxes.chk_productions_and_completed_operations"
                    label="Productions & Completed Operations"
                    density="compact"
                  />
                </VCol>
                <VCol cols="12" md="6">
                  <VCheckbox
                    v-model="coverageForm.additional_coverages.checkboxes.chk_excess_liability"
                    label="Excess Liability"
                    density="compact"
                  />
                </VCol>
              </VRow>
            </VCardText>
          </VCard>

          <!-- Excess Liability Section -->
          <VCard v-if="coverageForm.additional_coverages.checkboxes.chk_excess_liability" flat border class="mb-6">
            <VCardTitle class="bg-error-lighten">
              <VIcon icon="lucide:shield-plus" class="me-2" />
              Excess Liability
            </VCardTitle>
            <VCardText>
              <VRow>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.additional_coverages.excess_liability.amount"
                    label="Excess Liability Amount"
                  />
                </VCol>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.additional_coverages.excess_liability.insurance_company"
                    label="Excess Liability Insurance Company"
                  />
                </VCol>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.additional_coverages.excess_liability.start_date"
                    label="Start Date"
                    type="date"
                  />
                </VCol>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.additional_coverages.excess_liability.end_date"
                    label="End Date"
                    type="date"
                  />
                </VCol>
              </VRow>
            </VCardText>
          </VCard>

          <!-- Property Coverage Section -->
          <VCard flat border class="mb-6">
            <VCardTitle class="bg-success-lighten">
              <VIcon icon="lucide:building" class="me-2" />
              Property Coverage
            </VCardTitle>
            <VCardText>
              <VRow>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.property_data.building_limit"
                    label="Building Limit"
                    type="number"
                    prefix="$"
                    :rules="[rules.number]"
                  />
                </VCol>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.property_data.business_personal_property"
                    label="Business Personal Property"
                    type="number"
                    prefix="$"
                    :rules="[rules.number]"
                  />
                </VCol>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.property_data.building_deductible"
                    label="Building Deductible"
                    type="number"
                    prefix="$"
                    :rules="[rules.number]"
                  />
                </VCol>
                <VCol cols="12" md="6">
                  <VTextField
                    v-model="coverageForm.property_data.bpp_deductible"
                    label="BPP Deductible"
                    type="number"
                    prefix="$"
                    :rules="[rules.number]"
                  />
                </VCol>
              </VRow>
            </VCardText>
          </VCard>

          
          <!-- Custom Coverages Section -->
          <VCard flat border class="mb-6">
            <VCardTitle class="bg-info-lighten d-flex align-center">
              <VIcon icon="lucide:square-plus" class="me-2" />
              Custom Coverages
              <VSpacer />
              <VBtn
                size="small"
                color="info"
                @click="addCustomCoverage"
              >
                <VIcon start icon="lucide:plus" />
                Add Custom Coverage
              </VBtn>
            </VCardTitle>
            <VCardText>
              <div v-if="coverageForm.custom_coverages.coverages.length === 0" class="text-center text-disabled py-4">
                No custom coverages added. Click "Add Custom Coverage" to create one.
              </div>
              <VRow v-for="(coverage, index) in coverageForm.custom_coverages.coverages" :key="index" class="mb-2">
                <VCol cols="12" md="4">
                  <VTextField
                    v-model="coverage.name"
                    label="Coverage Name"
                    density="compact"
                  />
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverage.limit"
                    label="Limit"
                    type="number"
                    prefix="$"
                    density="compact"
                  />
                </VCol>
                <VCol cols="12" md="3">
                  <VTextField
                    v-model="coverage.deductible"
                    label="Deductible"
                    type="number"
                    prefix="$"
                    density="compact"
                  />
                </VCol>
                <VCol cols="12" md="1">
                  <VCheckbox
                    v-model="coverage.checked"
                    label="Active"
                    density="compact"
                  />
                </VCol>
                <VCol cols="12" md="1" class="d-flex align-center">
                  <VBtn
                    icon
                    size="small"
                    color="error"
                    variant="text"
                    @click="removeCustomCoverage(index)"
                  >
                    <VIcon icon="lucide:trash-2" />
                  </VBtn>
                </VCol>
              </VRow>
            </VCardText>
          </VCard>

          <!-- Action Buttons -->
          <div class="d-flex gap-2 justify-end">
            <VBtn
              variant="text"
              @click="goBack"
            >
              Cancel
            </VBtn>
            <VBtn
              color="primary"
              :loading="saving"
              :disabled="!formValid"
              @click="saveCoverage"
            >
              <VIcon start icon="lucide:save" />
              Save Coverage
            </VBtn>
          </div>
        </VForm>
      </VCardText>
    </VCard>
  </div>
</template>

<style scoped>
.bg-primary-lighten {
  background-color: rgba(var(--v-theme-primary), 0.1);
}

.bg-success-lighten {
  background-color: rgba(var(--v-theme-success), 0.1);
}

.bg-warning-lighten {
  background-color: rgba(var(--v-theme-warning), 0.1);
}

.bg-info-lighten {
  background-color: rgba(var(--v-theme-info), 0.1);
}

.bg-secondary-lighten {
  background-color: rgba(var(--v-theme-secondary), 0.1);
}

.bg-error-lighten {
  background-color: rgba(var(--v-theme-error), 0.1);
}
</style>