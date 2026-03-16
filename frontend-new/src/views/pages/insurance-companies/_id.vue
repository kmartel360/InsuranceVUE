<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import axios from 'axios'
import PhoneEmailEditor from '@/components/PhoneEmailEditor.vue'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.is_admin === true)
import commissionsApi, { type CreateAgreementRequest, type ConflictCheckRequest } from '@/services/commissionsApi'
import type { CompanyAgreement, LineOfBusiness } from '@/types'

const route = useRoute()
const router = useRouter()

// ─── State ────────────────────────────────────────────────────────────────────
const activeTab = ref('contact')
const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

// Company
const company = ref<any>(null)
const editForm = ref<any>({})
const showDeleteDialog = ref(false)

// Agreements
const agreements = ref<CompanyAgreement[]>([])
const linesOfBusiness = ref<LineOfBusiness[]>([])
const loadingAgreements = ref(false)
const agreementDialog = ref(false)
const conflictDialog = ref(false)
const editingAgreement = ref<Partial<CompanyAgreement> | null>(null)
const conflictResults = ref<CompanyAgreement[]>([])
const checkingConflicts = ref(false)
const activeFilter = ref<boolean | undefined>(true)
const agreementError = ref('')

// ─── Computed ─────────────────────────────────────────────────────────────────
const companyId = computed(() => Number(route.params.id))

const dialogTitle = computed(() => editingAgreement.value?.id ? 'Edit Agreement' : 'New Agreement')

const hasConflicts = computed(() => conflictResults.value.length > 0)

const filteredAgreements = computed(() => {
  const today = new Date().toISOString().split('T')[0]!
  if (activeFilter.value === undefined) return agreements.value
  return agreements.value.filter(a => {
    const active = a.effective_date <= today && (!a.end_date || a.end_date >= today)
    return activeFilter.value === true ? active : !active
  })
})

// ─── Company Methods ──────────────────────────────────────────────────────────
const loadCompany = async () => {
  loading.value = true
  try {
    const response = await axios.get(`/api/insurance-companies/${companyId.value}`)
    company.value = response.data
    editForm.value = {
      ...response.data,
      phones: response.data.phones || [],
      emails: response.data.emails || [],
    }
  } catch (error) {
    console.error('Error loading insurance company:', error)
  } finally {
    loading.value = false
  }
}

const saveCompany = async () => {
  if (!editForm.value.name?.trim()) {
    errorMessage.value = 'Company name is required'
    return
  }
  saving.value = true
  errorMessage.value = ''
  try {
    const { id, created_at, ...payload } = editForm.value
    await axios.put(`/api/insurance-companies/${companyId.value}`, payload)
    successMessage.value = 'Company updated successfully'
    await loadCompany()
    setTimeout(() => { successMessage.value = '' }, 3000)
  } catch (error: any) {
    errorMessage.value = error.response?.data?.error || 'Failed to save'
  } finally {
    saving.value = false
  }
}

const confirmDelete = async () => {
  try {
    await axios.delete(`/api/insurance-companies/${companyId.value}`)
    router.push('/insurance-companies')
  } catch (error: any) {
    showDeleteDialog.value = false
    errorMessage.value = error.response?.data?.error || 'Cannot delete this company'
  }
}

// ─── Agreement Methods ────────────────────────────────────────────────────────
const fetchAgreements = async () => {
  loadingAgreements.value = true
  try {
    const response = await commissionsApi.getAgreements({ insurance_company_id: companyId.value })
    agreements.value = response.data || []
  } catch (error) {
    console.error('Error fetching agreements:', error)
    agreements.value = []
  } finally {
    loadingAgreements.value = false
  }
}

const loadLinesOfBusiness = async () => {
  try {
    const response = await axios.get('/api/line-of-business')
    linesOfBusiness.value = response.data || []
  } catch (error) {
    console.error('Error loading lines of business:', error)
  }
}

const openCreateAgreement = () => {
  editingAgreement.value = {
    insurance_company_id: companyId.value,
    line_of_business_id: undefined,
    label: '',
    commission_rate: 12.5,
    effective_date: new Date().toISOString().split('T')[0],
    transaction_types: '',
  }
  conflictResults.value = []
  agreementDialog.value = true
}

const openEditAgreement = (agreement: CompanyAgreement) => {
  editingAgreement.value = {
    ...agreement,
    commission_rate: agreement.commission_rate * 100,  // convert decimal → percentage for display
  }
  conflictResults.value = []
  agreementDialog.value = true
}

const closeAgreementDialog = () => {
  agreementDialog.value = false
  editingAgreement.value = null
  conflictResults.value = []
  agreementError.value = ''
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
    conflictResults.value = response.conflicts || []
    if (conflictResults.value.length > 0) {
      conflictDialog.value = true
    }
  } catch (error: any) {
    const msg = error?.response?.data?.error || 'Failed to check for conflicts'
    agreementError.value = msg
    console.error('Error checking conflicts:', error)
  } finally {
    checkingConflicts.value = false
  }
}

const saveAgreement = async (ignoreConflicts = false) => {
  if (!editingAgreement.value) return
  agreementError.value = ''

  // Client-side validation
  if (!editingAgreement.value.line_of_business_id) {
    agreementError.value = 'Line of Business is required'
    return
  }
  if (editingAgreement.value.commission_rate === undefined || editingAgreement.value.commission_rate === null || (editingAgreement.value.commission_rate as any) === '') {
    agreementError.value = 'Commission Rate is required'
    return
  }
  if (!editingAgreement.value.effective_date) {
    agreementError.value = 'Effective Date is required'
    return
  }

  try {
    if (!ignoreConflicts) {
      await checkForConflicts()
      if (agreementError.value) return  // conflict check itself failed
      if (hasConflicts.value) return
    }

    const data: CreateAgreementRequest = {
      insurance_company_id: editingAgreement.value.insurance_company_id!,
      line_of_business_id: editingAgreement.value.line_of_business_id!,
      label: editingAgreement.value.label || undefined,
      commission_rate: editingAgreement.value.commission_rate! / 100,  // convert percentage → decimal
      effective_date: editingAgreement.value.effective_date!,
      end_date: editingAgreement.value.end_date,
      transaction_types: editingAgreement.value.transaction_types || undefined,
      notes: editingAgreement.value.notes,
      check_conflicts: false,
    }

    if (editingAgreement.value.id) {
      await commissionsApi.updateAgreement(editingAgreement.value.id, data)
    } else {
      await commissionsApi.createAgreement(data)
    }
    closeAgreementDialog()
    fetchAgreements()
  } catch (error: any) {
    const msg = error?.response?.data?.error || 'Failed to save agreement'
    agreementError.value = msg
    console.error('Error saving agreement:', error)
  }
}

const deleteAgreement = async (agreement: CompanyAgreement) => {
  if (!confirm(`Delete agreement "${agreement.label || getLobName(agreement.line_of_business_id)}"? This cannot be undone.`)) return
  try {
    await commissionsApi.deleteAgreement(agreement.id)
    fetchAgreements()
  } catch (error: any) {
    console.error('Error deleting agreement:', error)
    alert(error.response?.data?.error || 'Failed to delete agreement')
  }
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
const getLobName = (lobId: number) => {
  const lob = linesOfBusiness.value.find(l => l.id === lobId)
  return lob?.name || 'Unknown'
}

const formatRate = (rate: number) => `${(rate * 100).toFixed(2)}%`

const formatDate = (date: string) => new Date(date).toLocaleDateString('en-CA')

const isActive = (agreement: CompanyAgreement) => {
  const today = new Date().toISOString().split('T')[0]!
  return agreement.effective_date <= today && (!agreement.end_date || agreement.end_date >= today)
}

// ─── Lifecycle ────────────────────────────────────────────────────────────────
onMounted(async () => {
  await loadCompany()
  await Promise.all([fetchAgreements(), loadLinesOfBusiness()])
})
</script>

<template>
  <div>
    <!-- Alerts -->
    <VAlert v-if="errorMessage" type="error" closable class="mb-4" @click:close="errorMessage = ''">
      {{ errorMessage }}
    </VAlert>
    <VAlert v-if="successMessage" type="success" closable class="mb-4" @click:close="successMessage = ''">
      {{ successMessage }}
    </VAlert>

    <!-- Loading -->
    <VCard v-if="loading">
      <VCardText class="text-center py-12">
        <VProgressCircular indeterminate color="primary" size="64" />
      </VCardText>
    </VCard>

    <template v-else-if="company">
      <!-- Header Card -->
      <VCard class="mb-4">
        <VCardTitle class="d-flex align-center py-4 px-6">
          <VBtn
            icon
            variant="text"
            size="small"
            class="me-2"
            @click="router.push('/insurance-companies')"
          >
            <VIcon icon="lucide:arrow-left" />
          </VBtn>
          <VIcon icon="lucide:building" size="28" class="me-3" color="primary" />
          <div class="flex-grow-1">
            <div class="text-headline-medium font-weight-bold">{{ company.name }}</div>
            <div class="text-body-small text-medium-emphasis">
              {{ [company.city, company.province].filter(Boolean).join(', ') || 'No location set' }}
            </div>
          </div>
          <VBtn
            v-if="isAdmin"
            color="error"
            variant="tonal"
            size="small"
            @click="showDeleteDialog = true"
          >
            <VIcon start icon="lucide:trash-2" />
            Delete
          </VBtn>
        </VCardTitle>

        <!-- Tabs -->
        <VTabs v-model="activeTab" color="primary">
          <VTab value="contact">
            <VIcon start icon="lucide:contact-2" />
            Contact Information
          </VTab>
          <VTab
            v-if="isAdmin"
            value="agreements"
          >
            <VIcon start icon="lucide:files" />
            Commission Agreements
            <VChip
              v-if="agreements.length > 0"
              size="x-small"
              class="ms-2"
              :color="agreements.filter(a => isActive(a)).length > 0 ? 'success' : 'default'"
            >
              {{ agreements.filter(a => isActive(a)).length }} active
            </VChip>
          </VTab>
        </VTabs>
      </VCard>

      <!-- Tab Content -->
      <VWindow v-model="activeTab">
        <!-- ─── Contact Information Tab ─────────────────────────────────── -->
        <VWindowItem value="contact">
          <VCard>
            <VCardTitle class="d-flex align-center px-6 py-4">
              <VIcon :icon="isAdmin ? 'lucide:pencil' : 'lucide:info'" class="me-2" />
              {{ isAdmin ? 'Edit Company Details' : 'Company Details' }}
            </VCardTitle>
            <VDivider />
            <VCardText class="pa-6">
              <VRow>
                <VCol cols="12">
                  <VTextField
                    v-model="editForm.name"
                    label="Company Name"
                    prepend-inner-icon="lucide:building"
                    required
                    :rules="[(v: string) => !!v || 'Required']"
                  />
                </VCol>

                <VCol cols="12">
                  <div class="text-label-large text-medium-emphasis mb-3 d-flex align-center">
                    <VIcon icon="lucide:map-pin" size="16" class="me-1" />
                    Address
                  </div>
                </VCol>
                <VCol cols="12">
                  <VTextField
                    v-model="editForm.address1"
                    label="Address Line 1"
                    density="comfortable"
                  />
                </VCol>
                <VCol cols="12">
                  <VTextField
                    v-model="editForm.address2"
                    label="Address Line 2"
                    density="comfortable"
                  />
                </VCol>
                <VCol cols="12" md="5">
                  <VTextField
                    v-model="editForm.city"
                    label="City"
                    density="comfortable"
                  />
                </VCol>
                <VCol cols="6" md="3">
                  <VTextField
                    v-model="editForm.province"
                    label="Province"
                    maxlength="2"
                    density="comfortable"
                  />
                </VCol>
                <VCol cols="6" md="4">
                  <VTextField
                    v-model="editForm.postal_code"
                    label="Postal Code"
                    density="comfortable"
                  />
                </VCol>

                <VCol cols="12" class="mt-2">
                  <PhoneEmailEditor
                    v-model:phones="editForm.phones"
                    v-model:emails="editForm.emails"
                  />
                </VCol>

                <VCol cols="12">
                  <VDivider class="my-2" />
                  <div class="text-body-small text-medium-emphasis">
                    <VIcon icon="lucide:calendar" size="14" class="me-1" />
                    Created: {{ company.created_at || '—' }}
                  </div>
                </VCol>
              </VRow>
            </VCardText>
            <VCardActions v-if="isAdmin" class="px-6 pb-6">
              <VSpacer />
              <VBtn
                variant="text"
                @click="editForm = { ...company, phones: company.phones || [], emails: company.emails || [] }"
              >
                Reset
              </VBtn>
              <VBtn
                v-if="isAdmin"
                color="primary"
                :loading="saving"
                @click="saveCompany"
              >
                <VIcon start icon="lucide:save" />
                Save Changes
              </VBtn>
            </VCardActions>
          </VCard>
        </VWindowItem>

        <!-- ─── Commission Agreements Tab ──────────────────────────────── -->
        <VWindowItem value="agreements">
          <VCard>
            <VCardTitle class="d-flex align-center px-6 py-4">
              <VIcon icon="lucide:files" class="me-2" />
              Commission Agreements
              <VSpacer />
              <VSelect
                v-model="activeFilter"
                :items="[
                  { title: 'Active', value: true },
                  { title: 'All', value: undefined },
                  { title: 'Expired', value: false },
                ]"
                label="Status"
                density="compact"
                style="max-width: 140px"
                class="me-3"
                hide-details
              />
              <VBtn color="primary" @click="openCreateAgreement">
                <VIcon start icon="lucide:plus" />
                New Agreement
              </VBtn>
            </VCardTitle>
            <VDivider />

            <VCardText v-if="loadingAgreements" class="text-center py-10">
              <VProgressCircular indeterminate color="primary" />
            </VCardText>

            <VTable v-else-if="filteredAgreements.length > 0" hover>
              <thead>
                <tr>
                  <th>Policy Type</th>
                  <th>Rate</th>
                  <th>Effective Date</th>
                  <th>End Date</th>
                  <th>Transaction Types</th>
                  <th>Notes</th>
                  <th>Status</th>
                  <th class="text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="agreement in filteredAgreements" :key="agreement.id">
                  <td class="font-weight-medium">
                    {{ getLobName(agreement.line_of_business_id) }}
                    <span v-if="agreement.label" class="text-body-small text-medium-emphasis ms-1">({{ agreement.label }})</span>
                  </td>
                  <td class="font-weight-bold text-success">
                    {{ formatRate(agreement.commission_rate) }}
                  </td>
                  <td>{{ formatDate(agreement.effective_date) }}</td>
                  <td>{{ agreement.end_date ? formatDate(agreement.end_date) : '—' }}</td>
                  <td>
                    <span v-if="agreement.transaction_types" class="text-body-small">{{ agreement.transaction_types }}</span>
                    <span v-else class="text-body-small text-medium-emphasis">All</span>
                  </td>
                  <td class="text-body-small text-medium-emphasis" style="max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                    {{ agreement.notes || '—' }}
                  </td>
                  <td>
                    <VChip :color="isActive(agreement) ? 'success' : 'default'" size="small" variant="tonal">
                      {{ isActive(agreement) ? 'Active' : 'Expired' }}
                    </VChip>
                  </td>
                  <td class="text-right">
                    <VBtn size="small" icon variant="text" @click="openEditAgreement(agreement)">
                      <VIcon icon="lucide:pencil" />
                      <VTooltip activator="parent">Edit</VTooltip>
                    </VBtn>
                    <VBtn v-if="isAdmin" size="small" icon variant="text" color="error" @click="deleteAgreement(agreement)">
                      <VIcon icon="lucide:trash-2" />
                      <VTooltip activator="parent">Delete Agreement</VTooltip>
                    </VBtn>
                  </td>
                </tr>
              </tbody>
            </VTable>

            <VCardText v-else class="text-center py-12">
              <VIcon icon="lucide:files" size="56" color="grey-lighten-2" class="mb-3" />
              <div class="text-headline-small mb-1">No Agreements Found</div>
              <div class="text-body-medium text-medium-emphasis mb-4">
                Create commission rate agreements for {{ company.name }}
              </div>
              <VBtn color="primary" @click="openCreateAgreement">
                <VIcon start icon="lucide:plus" />
                Create Agreement
              </VBtn>
            </VCardText>
          </VCard>
        </VWindowItem>
      </VWindow>
    </template>

    <!-- ─── Delete Dialog ──────────────────────────────────────────────── -->
    <VDialog v-model="showDeleteDialog" max-width="400">
      <VCard>
        <VCardTitle class="d-flex align-center">
          <VIcon icon="lucide:triangle-alert" color="error" class="me-2" />
          Confirm Delete
        </VCardTitle>
        <VCardText>
          Are you sure you want to delete <strong>{{ company?.name }}</strong>? This cannot be undone.
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="showDeleteDialog = false">Cancel</VBtn>
          <VBtn color="error" @click="confirmDelete">Delete</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- ─── Agreement Dialog ───────────────────────────────────────────── -->
    <VDialog v-model="agreementDialog" max-width="580">
      <VCard v-if="editingAgreement">
        <VCardTitle class="d-flex align-center px-6 py-4">
          <VIcon icon="lucide:files" class="me-2" />
          {{ dialogTitle }}
        </VCardTitle>
        <VDivider />
        <VCardText class="pa-6">
          <VAlert
            v-if="agreementError"
            type="error"
            variant="tonal"
            closable
            class="mb-4"
            @click:close="agreementError = ''"
          >
            {{ agreementError }}
          </VAlert>
          <VSelect
            v-model="editingAgreement.line_of_business_id"
            :items="linesOfBusiness"
            item-title="name"
            item-value="id"
            label="Line of Business"
            required
          />
          <VTextField
            v-model="editingAgreement.label"
            label="Label"
            hint="Recommended when you have multiple rates for the same LOB — e.g. 'Client ABC Rate', 'Standard', 'Fleet-5+'"
            persistent-hint
            class="mt-4"
          />
          <VTextField
            v-model.number="editingAgreement.commission_rate"
            label="Commission Rate"
            type="number"
            step="0.01"
            min="0"
            max="100"
            class="mt-4"
            required
          >
            <template #append-inner>
              <span class="text-medium-emphasis">%</span>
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
            hint="NBS, RWL, or NBS,RWL — leave empty for all types"
            persistent-hint
            class="mt-4"
          />
          <VTextarea
            v-model="editingAgreement.notes"
            label="Notes"
            rows="3"
            auto-grow
            class="mt-4"
          />
        </VCardText>
        <VCardActions class="px-6 pb-4">
          <VSpacer />
          <VBtn variant="text" @click="closeAgreementDialog">Cancel</VBtn>
          <VBtn color="primary" :loading="checkingConflicts" @click="saveAgreement(false)">
            Save Agreement
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- ─── Existing Agreements Info Dialog ─────────────────────────── -->
    <VDialog v-model="conflictDialog" max-width="680">
      <VCard>
        <VCardTitle class="d-flex align-center px-6 py-4">
          <VIcon icon="lucide:info" color="info" class="me-2" />
          Other Agreements for This Line of Business
        </VCardTitle>
        <VDivider />
        <VCardText class="pa-6">
          <VAlert type="info" variant="tonal" class="mb-4">
            The following agreements already cover the same date range and line of business.
            Multiple rates are intentional — each policy is assigned its own agreement at creation,
            so different clients can have different negotiated rates.
          </VAlert>
          <div v-for="conflict in conflictResults" :key="conflict.id" class="mb-3">
            <VCard variant="outlined">
              <VCardText class="d-flex justify-space-between align-center">
                <div>
                  <div class="font-weight-bold">
                    {{ getLobName(conflict.line_of_business_id) }}
                    <span v-if="conflict.label" class="text-medium-emphasis ms-1">({{ conflict.label }})</span>
                  </div>
                  <div class="text-body-medium">Rate: {{ formatRate(conflict.commission_rate) }}</div>
                  <div class="text-body-small text-medium-emphasis">
                    {{ formatDate(conflict.effective_date) }} → {{ conflict.end_date ? formatDate(conflict.end_date) : 'Ongoing' }}
                  </div>
                </div>
                <VChip color="info" size="small">Existing</VChip>
              </VCardText>
            </VCard>
          </div>
        </VCardText>
        <VCardActions class="px-6 pb-4">
          <VSpacer />
          <VBtn variant="text" @click="conflictDialog = false">Cancel</VBtn>
          <VBtn color="primary" @click="saveAgreement(true); conflictDialog = false">Save</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

