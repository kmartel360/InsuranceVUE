<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import commissionsApi, { type AgreementSearchParams, type ConflictCheckRequest } from '@/services/commissionsApi'
import type { CompanyAgreement, InsuranceCompany, LineOfBusiness } from '@/types'

// State
const agreements = ref<CompanyAgreement[]>([])
const companies = ref<InsuranceCompany[]>([])
const linesOfBusiness = ref<LineOfBusiness[]>([])
const loading = ref(false)
const companyFilter = ref<number | undefined>(undefined)
const lobFilter = ref<number | undefined>(undefined)
const activeFilter = ref<boolean | undefined>(true)

// Dialog state
const agreementDialog = ref(false)
const conflictDialog = ref(false)
const editingAgreement = ref<Partial<CompanyAgreement> | null>(null)
const conflictResults = ref<CompanyAgreement[]>([])
const checkingConflicts = ref(false)

// Computed
const dialogTitle = computed(() => {
  return editingAgreement.value?.id ? 'Edit Agreement' : 'New Agreement'
})

const hasConflicts = computed(() => {
  return conflictResults.value.length > 0
})

// Methods
const fetchAgreements = async () => {
  loading.value = true
  try {
    const params: AgreementSearchParams = {
      insurance_company_id: companyFilter.value,
      line_of_business_id: lobFilter.value,
      is_active: activeFilter.value,
    }
    const response = await commissionsApi.getAgreements(params)
    agreements.value = response.data || []
  } catch (error: any) {
    console.error('Error fetching agreements:', error)
    agreements.value = []
  } finally {
    loading.value = false
  }
}

const openCreateDialog = () => {
  editingAgreement.value = {
    insurance_company_id: undefined,
    line_of_business_id: undefined,
    label: '',
    commission_rate: 12.5,
    effective_date: new Date().toISOString().split('T')[0],
    transaction_types: '',
  }
  conflictResults.value = []
  agreementDialog.value = true
}

const openEditDialog = (agreement: CompanyAgreement) => {
  editingAgreement.value = {
    ...agreement,
    commission_rate: agreement.commission_rate * 100,  // convert decimal → percentage for display
  }
  conflictResults.value = []
  agreementDialog.value = true
}

const closeDialog = () => {
  agreementDialog.value = false
  editingAgreement.value = null
  conflictResults.value = []
}

const checkForConflicts = async () => {
  if (!editingAgreement.value) return

  checkingConflicts.value = true
  try {
    const request: ConflictCheckRequest = {
      insurance_company_id: editingAgreement.value.insurance_company_id!,
      line_of_business_id: editingAgreement.value.line_of_business_id!,
      effective_date: editingAgreement.value.effective_date!,
      end_date: editingAgreement.value.end_date,
      transaction_types: editingAgreement.value.transaction_types || undefined,
      exclude_agreement_id: editingAgreement.value.id,
    }
    const response = await commissionsApi.checkConflicts(request)
    conflictResults.value = response.conflicts
    
    if (conflictResults.value.length > 0) {
      conflictDialog.value = true
    }
  } catch (error: any) {
    console.error('Error checking conflicts:', error)
  } finally {
    checkingConflicts.value = false
  }
}

const saveAgreement = async (ignoreConflicts: boolean = false) => {
  if (!editingAgreement.value) return

  try {
    // Check conflicts first if not ignoring
    if (!ignoreConflicts) {
      await checkForConflicts()
      if (hasConflicts.value) {
        return // Don't save, let user review conflicts
      }
    }

    const data = {
      insurance_company_id: editingAgreement.value.insurance_company_id!,
      line_of_business_id: editingAgreement.value.line_of_business_id!,
      label: editingAgreement.value.label || undefined,
      commission_rate: editingAgreement.value.commission_rate! / 100,  // convert percentage → decimal
      effective_date: editingAgreement.value.effective_date!,
      end_date: editingAgreement.value.end_date,
      transaction_types: editingAgreement.value.transaction_types || undefined,
      notes: editingAgreement.value.notes,
      check_conflicts: false, // We already checked
    }

    if (editingAgreement.value.id) {
      await commissionsApi.updateAgreement(editingAgreement.value.id, data)
    } else {
      await commissionsApi.createAgreement(data)
    }

    closeDialog()
    fetchAgreements()
  } catch (error: any) {
    console.error('Error saving agreement:', error)
  }
}

const endAgreement = async (agreement: CompanyAgreement) => {
  const endDate = new Date().toISOString().split('T')[0]!
  
  try {
    await commissionsApi.endAgreement(agreement.id, endDate)
    fetchAgreements()
  } catch (error: any) {
    console.error('Error ending agreement:', error)
  }
}

const getCompanyName = (companyId: number) => {
  const company = companies.value.find(c => c.id === companyId)
  return company?.name || 'Unknown'
}

const getPolicyTypeName = (lobId: number) => {
  const lob = linesOfBusiness.value.find(l => l.id === lobId)
  return lob?.name || 'Unknown'
}

const formatRate = (rate: number) => {
  return `${(rate * 100).toFixed(2)}%`
}

const formatDate = (date: string) => {
  return new Date(date).toLocaleDateString()
}

const isActive = (agreement: CompanyAgreement) => {
  const today = new Date().toISOString().split('T')[0]!
  return agreement.effective_date <= today && (!agreement.end_date || agreement.end_date >= today)
}

// Lifecycle
onMounted(() => {
  fetchAgreements()
  // TODO: Fetch companies and policy types
})
</script>

<template>
  <div>
    <!-- Header -->
    <VRow>
      <VCol cols="12">
        <div class="d-flex justify-space-between align-center mb-6">
          <div>
            <h2 class="text-headline-large font-weight-bold mb-1">
              Company Agreements
            </h2>
            <p class="text-body-large text-medium-emphasis">
              Manage commission rates with insurance companies
            </p>
          </div>
          <VBtn
            color="primary"
            prepend-icon="lucide:plus"
            @click="openCreateDialog"
          >
            New Agreement
          </VBtn>
        </div>
      </VCol>
    </VRow>

    <!-- Filters -->
    <VRow>
      <VCol
        cols="12"
        md="4"
      >
        <VSelect
          v-model="companyFilter"
          :items="[
            { title: 'All Companies', value: undefined },
            ...companies.map(c => ({ title: c.name, value: c.id })),
          ]"
          label="Insurance Company"
          @update:model-value="fetchAgreements"
        />
      </VCol>
      <VCol
        cols="12"
        md="4"
      >
        <VSelect
          v-model="lobFilter"
          :items="[
            { title: 'All Lines of Business', value: undefined },
            ...linesOfBusiness.map(l => ({ title: l.name, value: l.id })),
          ]"
          label="Line of Business"
          @update:model-value="fetchAgreements"
        />
      </VCol>
      <VCol
        cols="12"
        md="4"
      >
        <VSelect
          v-model="activeFilter"
          :items="[
            { title: 'Active Only', value: true },
            { title: 'All', value: undefined },
            { title: 'Expired', value: false },
          ]"
          label="Status"
          @update:model-value="fetchAgreements"
        />
      </VCol>
    </VRow>

    <!-- Loading State -->
    <VRow v-if="loading">
      <VCol cols="12">
        <div class="text-center py-8">
          <VProgressCircular
            indeterminate
            color="primary"
            size="64"
          />
        </div>
      </VCol>
    </VRow>

    <!-- Agreements Table -->
    <VRow v-else-if="agreements.length > 0">
      <VCol cols="12">
        <VCard>
          <VTable>
            <thead>
              <tr>
                <th>Company</th>
                <th>Line of Business</th>
                <th>Rate</th>
                <th>Effective Date</th>
                <th>End Date</th>
                <th>Transaction Types</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="agreement in agreements"
                :key="agreement.id"
              >
                <td>{{ getCompanyName(agreement.insurance_company_id) }}</td>
                <td>{{ getPolicyTypeName(agreement.line_of_business_id) }}</td>
                <td class="font-weight-bold">
                  {{ formatRate(agreement.commission_rate) }}
                </td>
                <td>{{ formatDate(agreement.effective_date) }}</td>
                <td>
                  {{ agreement.end_date ? formatDate(agreement.end_date) : '-' }}
                </td>
                <td>
                  <span v-if="agreement.transaction_types">
                    {{ agreement.transaction_types }}
                  </span>
                  <span
                    v-else
                    class="text-medium-emphasis"
                  >All</span>
                </td>
                <td>
                  <VChip
                    :color="isActive(agreement) ? 'success' : 'error'"
                    size="small"
                  >
                    {{ isActive(agreement) ? 'Active' : 'Expired' }}
                  </VChip>
                </td>
                <td>
                  <div class="d-flex gap-1">
                    <VBtn
                      size="small"
                      icon
                      variant="text"
                      @click="openEditDialog(agreement)"
                    >
                      <VIcon icon="lucide:pencil" />
                      <VTooltip activator="parent">
                        Edit
                      </VTooltip>
                    </VBtn>
                    <VBtn
                      v-if="isActive(agreement)"
                      size="small"
                      icon
                      variant="text"
                      color="error"
                      @click="endAgreement(agreement)"
                    >
                      <VIcon icon="lucide:x" />
                      <VTooltip activator="parent">
                        End Agreement
                      </VTooltip>
                    </VBtn>
                  </div>
                </td>
              </tr>
            </tbody>
          </VTable>
        </VCard>
      </VCol>
    </VRow>

    <!-- Empty State -->
    <VRow v-else>
      <VCol cols="12">
        <VCard class="text-center py-12">
          <VIcon
            icon="lucide:heart-handshake"
            size="64"
            color="grey-lighten-2"
            class="mb-4"
          />
          <h3 class="text-headline-medium mb-2">
            No Agreements Found
          </h3>
          <p class="text-body-large text-medium-emphasis mb-4">
            Create commission rate agreements with insurance companies
          </p>
          <VBtn
            color="primary"
            @click="openCreateDialog"
          >
            Create Agreement
          </VBtn>
        </VCard>
      </VCol>
    </VRow>

    <!-- Agreement Dialog -->
    <VDialog
      v-model="agreementDialog"
      max-width="600"
    >
      <VCard v-if="editingAgreement">
        <VCardTitle>
          {{ dialogTitle }}
        </VCardTitle>
        <VCardText>
          <VForm @submit.prevent="saveAgreement(false)">
            <VSelect
              v-model="editingAgreement.insurance_company_id"
              :items="companies"
              item-title="name"
              item-value="id"
              label="Insurance Company"
              required
            />

            <VSelect
              v-model="editingAgreement.line_of_business_id"
              :items="linesOfBusiness"
              item-title="name"
              item-value="id"
              label="Line of Business"
              class="mt-4"
              required
            />

            <VTextField
              v-model="editingAgreement.label"
              label="Label"
              hint="Recommended when you have multiple rates for the same company/LOB — e.g. 'Client ABC Rate', 'Standard', 'Fleet-5+'"
              persistent-hint
              class="mt-4"
            />

            <VTextField
              v-model.number="editingAgreement.commission_rate"
              label="Commission Rate (%)"
              type="number"
              step="0.01"
              min="0"
              max="100"
              class="mt-4"
              required
            >
              <template #append>
                <span>%</span>
              </template>
            </VTextField>

            <VRow class="mt-4">
              <VCol cols="6">
                <VTextField
                  v-model="editingAgreement.effective_date"
                  label="Effective Date"
                  type="date"
                  required
                />
              </VCol>
              <VCol cols="6">
                <VTextField
                  v-model="editingAgreement.end_date"
                  label="End Date"
                  type="date"
                  hint="Optional"
                  persistent-hint
                />
              </VCol>
            </VRow>

            <VTextField
              v-model="editingAgreement.transaction_types"
              label="Transaction Types"
              hint="Comma-separated (e.g., NBS,RWL) or leave empty for all"
              persistent-hint
              class="mt-4"
            />

            <VTextarea
              v-model="editingAgreement.notes"
              label="Notes"
              rows="3"
              class="mt-4"
            />
          </VForm>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="closeDialog"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="checkingConflicts"
            @click="saveAgreement(false)"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Existing Agreements Info Dialog -->
    <VDialog
      v-model="conflictDialog"
      max-width="700"
    >
      <VCard>
        <VCardTitle class="text-headline-medium bg-info-lighten">
          <VIcon
            icon="lucide:info"
            class="me-2"
          />
          Other Agreements for This Company / LOB
        </VCardTitle>
        <VCardText class="pt-4">
          <VAlert
            type="info"
            variant="tonal"
            class="mb-4"
          >
            The following agreements already cover the same company, line of business, and date range.
            This is perfectly fine — each policy is assigned its own specific agreement at creation time,
            so multiple rates for the same company/LOB are intentional (e.g. different negotiated rates for different clients).
          </VAlert>

          <div
            v-for="conflict in conflictResults"
            :key="conflict.id"
            class="conflict-item mb-3"
          >
            <VCard variant="outlined">
              <VCardText>
                <div class="d-flex justify-space-between">
                  <div>
                    <div class="font-weight-bold">
                      {{ getCompanyName(conflict.insurance_company_id) }} - {{ getPolicyTypeName(conflict.line_of_business_id) }}
                    </div>
                    <div class="text-body-medium">
                      Rate: {{ formatRate(conflict.commission_rate) }}
                      <span v-if="conflict.label" class="ms-2 text-medium-emphasis">({{ conflict.label }})</span>
                    </div>
                    <div class="text-body-small text-medium-emphasis">
                      {{ formatDate(conflict.effective_date) }} to {{ conflict.end_date ? formatDate(conflict.end_date) : 'Ongoing' }}
                    </div>
                  </div>
                  <VChip
                    color="info"
                    size="small"
                  >
                    Existing
                  </VChip>
                </div>
              </VCardText>
            </VCard>
          </div>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="conflictDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveAgreement(true); conflictDialog = false"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<style scoped>
.conflict-item {
  border-left: 3px solid rgb(var(--v-theme-warning));
  padding-left: 8px;
}
</style>
