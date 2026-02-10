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
          <VIcon size="64" color="grey-lighten-1">ri-calendar-check-line</VIcon>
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

    <!-- Policy Action Dialog -->
    <PolicyActionDialog
      v-model="showActionDialog"
      :policy="selectedPolicy"
      :action="selectedAction"
      @success="handleActionSuccess"
      @error="handleActionError"
    />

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
import PolicyActionDialog from '@/components/PolicyActionDialog.vue'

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
const showActionDialog = ref(false)
const selectedPolicy = ref(null)
const selectedAction = ref('renewal')
const confirmDialog = ref(false)
const confirmMessage = ref('')
const confirmAction = ref(null)
const snackbar = ref(false)
const snackbarText = ref('')
const snackbarColor = ref('success')

// Methods
const formatDate = (dateStr) => {
  if (!dateStr) return '—'
  return formatDateUtil(dateStr)
}

const formatCurrency = (amount) => {
  return Number(amount || 0).toFixed(2)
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
  // Create policy object for PolicyActionDialog
  // The dialog will automatically calculate start/expiry dates for renewals
  selectedPolicy.value = {
    id: term.id,
    policy_number: term.policy_number,
    client_customer_code: term.customer_code,
    line_of_business_id: term.line_of_business_id,
    insurance_company_id: term.insurance_company_id,
    start_date: term.start_date,
    expiry_date: term.expiry_date,
    premium: term.premium,
    latest_premium: term.premium,
    commission_rate: term.commission_rate,
  }
  selectedAction.value = 'renewal'
  showActionDialog.value = true
}

const handleActionSuccess = async ({ action, policy }) => {
  showSnackbar('Renewal created successfully', 'success')
  // Remove from list and reload
  terms.value = terms.value.filter(t => t.id !== policy.id)
  await loadRenewals()
}

const handleActionError = (error) => {
  showSnackbar(error || 'Failed to create renewal', 'error')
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
