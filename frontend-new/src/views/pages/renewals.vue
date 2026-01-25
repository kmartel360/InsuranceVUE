<template>
  <div>
    <VCard>
      <VCardTitle>
        <div class="d-flex align-center justify-space-between">
          <span>Renewals</span>
        </div>
      </VCardTitle>
      
      <VCardText>
        <!-- Month selector -->
        <div class="mb-4">
          <VRow>
            <VCol cols="12" md="4">
              <VTextField
                v-model="selectedMonth"
                label="Month"
                type="month"
                density="compact"
                @change="loadRenewals"
              />
            </VCol>
            <VCol cols="12" md="2">
              <VBtn color="primary" @click="loadRenewals">
                Load
              </VBtn>
            </VCol>
          </VRow>
        </div>

        <!-- Loading state -->
        <div v-if="loading" class="text-center py-4">
          <VProgressCircular indeterminate color="primary" />
          <div class="mt-2">Loading...</div>
        </div>

        <!-- No results -->
        <div v-else-if="!loading && terms.length === 0" class="text-center py-4">
          <VIcon size="64" color="grey-lighten-1">mdi-calendar-check</VIcon>
          <div class="text-h6 mt-2">No policies expiring in {{ selectedMonth }}</div>
        </div>

        <!-- Renewals list -->
        <div v-else>
          <div class="text-subtitle-2 mb-3">
            {{ terms.length }} {{ terms.length === 1 ? 'policy' : 'policies' }} expiring in {{ selectedMonth }}
          </div>
          
          <VCard
            v-for="term in terms"
            :key="term.id"
            class="mb-3"
            variant="outlined"
          >
            <VCardText>
              <div class="d-flex justify-space-between align-start">
                <div>
                  <div class="text-h6">{{ term.policy_number }}</div>
                  <div class="text-subtitle-1">
                    <VBtn
                      variant="text"
                      size="small"
                      :to="`/clients/${term.customer_code}`"
                      class="pa-0"
                      style="text-transform: none;"
                    >
                      {{ term.client_name || term.customer_code }}
                    </VBtn>
                  </div>
                  <div class="text-body-2 text-grey">
                    <div>Expiry: {{ formatDate(term.expiry_date) }}</div>
                    <div v-if="term.line_of_business">LOB: {{ term.line_of_business }}</div>
                    <div v-if="term.premium">Premium: ${{ formatCurrency(term.premium) }}</div>
                  </div>
                </div>
                
                <div class="d-flex gap-2">
                  <VBtn
                    color="primary"
                    size="small"
                    @click="openRenewalDialog(term)"
                  >
                    Create Renewal
                  </VBtn>
                  <VBtn
                    color="warning"
                    size="small"
                    @click="confirmNonRenew(term)"
                  >
                    Non-Renew
                  </VBtn>
                </div>
              </div>
            </VCardText>
          </VCard>
        </div>
      </VCardText>
    </VCard>

    <!-- Renewal Dialog -->
    <VDialog v-model="renewalDialog" max-width="600">
      <VCard>
        <VCardTitle>
          Create Renewal
          <div v-if="renewalForm.client_name" class="text-subtitle-2 text-grey">
            {{ renewalForm.client_name }}
          </div>
        </VCardTitle>
        
        <VCardText>
          <VForm ref="renewalFormRef">
            <VRow>
              <VCol cols="12">
                <VTextField
                  v-model="renewalForm.client_name"
                  label="Client Name"
                  readonly
                  density="compact"
                />
              </VCol>
              
              <VCol cols="12">
                <VTextField
                  v-model="renewalForm.client_code"
                  label="Client Code"
                  readonly
                  density="compact"
                />
              </VCol>
              
              <VCol cols="12">
                <VTextField
                  v-model="renewalForm.policy_number"
                  label="Policy Number"
                  readonly
                  density="compact"
                />
              </VCol>
              
              <VCol cols="12" md="6">
                <VTextField
                  v-model="renewalForm.start_date"
                  label="Start Date"
                  type="date"
                  :rules="[v => !!v || 'Start date is required']"
                  density="compact"
                  @change="onStartDateChange"
                />
              </VCol>
              
              <VCol cols="12" md="6">
                <VTextField
                  v-model="renewalForm.expiry_date"
                  label="Expiry Date"
                  type="date"
                  :rules="[
                    v => !!v || 'Expiry date is required',
                    v => !renewalForm.start_date || new Date(v) > new Date(renewalForm.start_date) || 'Expiry must be after start'
                  ]"
                  density="compact"
                  @focus="expiryTouched = true"
                />
              </VCol>
              
              <VCol cols="12">
                <VTextField
                  v-model="renewalForm.statement_month"
                  label="Statement Month"
                  type="date"
                  :rules="[v => !!v || 'Statement month is required']"
                  density="compact"
                />
              </VCol>
              
              <VCol cols="12">
                <VSelect
                  v-model="renewalForm.line_of_business_id"
                  :items="lobs"
                  item-title="name"
                  item-value="id"
                  label="Line of Business"
                  density="compact"
                  clearable
                />
              </VCol>
              
              <VCol cols="12">
                <VTextField
                  v-model.number="renewalForm.premium"
                  label="Premium"
                  type="number"
                  step="0.01"
                  density="compact"
                />
              </VCol>
            </VRow>
          </VForm>
        </VCardText>
        
        <VCardActions>
          <VSpacer />
          <VBtn @click="renewalDialog = false">
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="creating"
            :disabled="!isFormValid"
            @click="createRenewal"
          >
            Create
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Confirm Dialog -->
    <VDialog v-model="confirmDialog" max-width="400">
      <VCard>
        <VCardTitle>Confirm Action</VCardTitle>
        <VCardText>{{ confirmMessage }}</VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn @click="confirmDialog = false">Cancel</VBtn>
          <VBtn color="warning" @click="executeConfirmAction">Confirm</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Snackbar -->
    <VSnackbar
      v-model="snackbar"
      :color="snackbarColor"
      :timeout="3000"
      location="bottom"
    >
      {{ snackbarText }}
    </VSnackbar>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import { formatDate as formatDateUtil } from '@/utils/dateFormat'

const router = useRouter()

// Get current month in YYYY-MM format
const getCurrentMonth = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

// State
const selectedMonth = ref(getCurrentMonth())
const terms = ref([])
const lobs = ref([])
const loading = ref(false)
const renewalDialog = ref(false)
const renewalForm = ref({
  client_name: '',
  client_code: '',
  policy_number: '',
  start_date: '',
  expiry_date: '',
  statement_month: '',
  line_of_business_id: null,
  premium: 0
})
const renewalFormRef = ref(null)
const creating = ref(false)
const expiryTouched = ref(false)
const confirmDialog = ref(false)
const confirmMessage = ref('')
const confirmAction = ref(null)
const snackbar = ref(false)
const snackbarText = ref('')
const snackbarColor = ref('success')

// Computed
const isFormValid = computed(() => {
  return renewalForm.value.policy_number &&
         renewalForm.value.start_date &&
         renewalForm.value.expiry_date &&
         renewalForm.value.statement_month &&
         new Date(renewalForm.value.expiry_date) > new Date(renewalForm.value.start_date)
})

// Methods
const formatDate = (dateStr) => {
  if (!dateStr) return '—'
  return formatDateUtil(dateStr)
}

const formatCurrency = (amount) => {
  return Number(amount || 0).toFixed(2)
}

const addYearToDate = (dateStr) => {
  if (!dateStr) return null
  const date = new Date(dateStr)
  date.setFullYear(date.getFullYear() + 1)
  return date.toISOString().split('T')[0]
}

const loadRenewals = async () => {
  loading.value = true
  try {
    const response = await axios.get(`/api/renewals?month=${selectedMonth.value}`)
    terms.value = response.data.terms || []
  } catch (error) {
    console.error('Failed to load renewals:', error)
    showSnackbar('Failed to load renewals', 'error')
    terms.value = []
  } finally {
    loading.value = false
  }
}

const loadLobs = async () => {
  try {
    const response = await axios.get('/api/policy-types')
    lobs.value = response.data || []
  } catch (error) {
    console.error('Failed to load LOBs:', error)
    lobs.value = []
  }
}

const openRenewalDialog = (term) => {
  // Calculate new start date (1 year from current start or expiry)
  const newStartDate = addYearToDate(term.start_date || term.expiry_date)
  const newExpiryDate = addYearToDate(newStartDate)
  const statementMonth = newStartDate ? `${newStartDate.slice(0, 7)}-01` : ''
  
  renewalForm.value = {
    client_name: term.client_name || term.customer_code,
    client_code: term.customer_code,
    policy_number: term.policy_number,
    start_date: newStartDate,
    expiry_date: newExpiryDate,
    statement_month: statementMonth,
    line_of_business_id: term.line_of_business_id,
    premium: term.premium || 0
  }
  expiryTouched.value = false
  renewalDialog.value = true
}

const onStartDateChange = () => {
  // Auto-update expiry and statement month if user hasn't manually changed expiry
  if (!expiryTouched.value && renewalForm.value.start_date) {
    renewalForm.value.expiry_date = addYearToDate(renewalForm.value.start_date)
  }
  if (renewalForm.value.start_date) {
    renewalForm.value.statement_month = `${renewalForm.value.start_date.slice(0, 7)}-01`
  }
}

const createRenewal = async () => {
  if (!isFormValid.value || creating.value) return
  
  creating.value = true
  try {
    const clientCode = renewalForm.value.client_code
    
    // Create new policy with RWL event
    const policyData = {
      policy_number: renewalForm.value.policy_number,
      start_date: renewalForm.value.start_date,
      expiry_date: renewalForm.value.expiry_date,
      is_renewal: true,
      statement_month: renewalForm.value.statement_month,
      premium: renewalForm.value.premium || undefined,
      line_of_business_id: renewalForm.value.line_of_business_id || undefined
    }
    
    const policyResponse = await axios.post(`/api/clients/${clientCode}/policies`, policyData)
    
    renewalDialog.value = false
    showSnackbar('Renewal created successfully', 'success')
    
    // Remove from list and reload
    terms.value = terms.value.filter(t => t.customer_code !== clientCode)
    await loadRenewals()
  } catch (error) {
    console.error('Failed to create renewal:', error)
    showSnackbar(error.response?.data?.error || 'Failed to create renewal', 'error')
  } finally {
    creating.value = false
  }
}

const confirmNonRenew = (term) => {
  confirmMessage.value = `Mark policy ${term.policy_number} for ${term.client_name || term.customer_code} as Non-Renew (set inactive)?`
  confirmAction.value = () => nonRenew(term)
  confirmDialog.value = true
}

const nonRenew = async (term) => {
  try {
    await axios.put(`/api/policies/${term.id}`, { is_active: false })
    showSnackbar('Marked policy as Non-Renew (inactive)', 'success')
    terms.value = terms.value.filter(t => t.id !== term.id)
    await loadRenewals()
  } catch (error) {
    console.error('Failed to mark as non-renew:', error)
    showSnackbar('Non-Renew failed: ' + (error.response?.data?.error || error.message), 'error')
  } finally {
    confirmDialog.value = false
  }
}

const executeConfirmAction = async () => {
  if (confirmAction.value) {
    await confirmAction.value()
  }
}

const showSnackbar = (text, color = 'success') => {
  snackbarText.value = text
  snackbarColor.value = color
  snackbar.value = true
}

// Lifecycle
onMounted(() => {
  loadRenewals()
  loadLobs()
})
</script>

<style scoped>
.gap-2 {
  gap: 0.5rem;
}
</style>
