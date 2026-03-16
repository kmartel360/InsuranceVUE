<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { policyApi, insuranceCompanyApi } from '@/services/api'
import AutoCoverageEditor from '@/components/AutoCoverageEditor.vue'
import type { Policy, InsuranceCompany } from '@/types'

const route = useRoute()
const router = useRouter()

const loading = ref<boolean>(false)
const policy = ref<Policy | null>(null)
const insuranceCompanies = ref<InsuranceCompany[]>([])

const loadPolicy = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await policyApi.getOne(route.params.policyId as string)
    policy.value = response.data
  } catch (error) {
    console.error('Error loading policy:', error)
    alert('Failed to load policy information')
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

const handleSaved = (): void => {
  // Navigate back to client detail page after successful save
  if (policy.value?.client_customer_code) {
    router.push(`/clients/${policy.value.client_customer_code}`)
  } else {
    router.back()
  }
}

const handleError = (error: any): void => {
  console.error('Auto coverage error:', error)
  alert('Failed to save auto coverage: ' + (error.response?.data?.error || error.message))
}

const goBack = (): void => {
  if (policy.value?.client_customer_code) {
    router.push(`/clients/${policy.value.client_customer_code}`)
  } else {
    router.back()
  }
}

const insuranceCompanyName: ComputedRef<string> = computed(() => {
  if (!policy.value?.insurance_company_id) return 'N/A'
  const company = insuranceCompanies.value.find((c: InsuranceCompany) => c.id === policy.value!.insurance_company_id)
  return company?.name || 'N/A'
})

const policyPeriod: ComputedRef<string> = computed(() => {
  if (!policy.value) return ''
  const start = policy.value.start_date ? new Date(policy.value.start_date).toLocaleDateString() : ''
  const end = policy.value.expiry_date ? new Date(policy.value.expiry_date).toLocaleDateString() : ''
  return start && end ? `${start} - ${end}` : ''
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
        <VIcon icon="lucide:car" class="me-2" color="primary" />
        Auto Coverage
        <VChip v-if="policy" size="small" class="ms-2">
          Policy {{ policy.policy_number }}
        </VChip>
        <VSpacer />
      </VCardTitle>

      <!-- Policy Information Bar -->
      <VCardText v-if="policy" class="bg-grey-lighten-4 mb-4">
        <VRow density="compact">
          <VCol cols="12" md="3">
            <div class="text-body-small text-medium-emphasis">Policy Number</div>
            <div class="font-weight-medium">{{ policy.policy_number }}</div>
          </VCol>
          <VCol cols="12" md="3">
            <div class="text-body-small text-medium-emphasis">Insurance Company</div>
            <div class="font-weight-medium">{{ insuranceCompanyName }}</div>
          </VCol>
          <VCol cols="12" md="3">
            <div class="text-body-small text-medium-emphasis">Policy Period</div>
            <div class="font-weight-medium">{{ policyPeriod }}</div>
          </VCol>
          <VCol cols="12" md="3">
            <div class="text-body-small text-medium-emphasis">Status</div>
            <VChip 
              :color="policy.is_active ? 'success' : 'default'" 
              size="small"
              variant="flat"
            >
              {{ policy.is_active ? 'Active' : 'Inactive' }}
            </VChip>
          </VCol>
        </VRow>
      </VCardText>

      <!-- Auto Coverage Editor Component -->
      <VCardText v-if="route.params.policyId">
        <AutoCoverageEditor
          :policy-id="parseInt(String(route.params.policyId))"
          @saved="handleSaved"
          @error="handleError"
        />
      </VCardText>

      <VCardText v-else>
        <VAlert type="error" variant="tonal">
          Invalid policy ID. Please navigate to this page from the client or policy list.
        </VAlert>
      </VCardText>
    </VCard>
  </div>
</template>

<style scoped>
.bg-grey-lighten-4 {
  background-color: rgb(var(--v-theme-grey-lighten-4));
}
</style>