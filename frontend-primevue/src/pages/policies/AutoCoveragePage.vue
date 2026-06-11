<template>
  <div class="p-6">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text severity="secondary" @click="goBack" />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Auto Coverage</h2>
        <p v-if="policy" class="text-sm text-surface-500 m-0 mt-0.5">
          Policy {{ policy.policy_number }}
          <span v-if="policy.insurance_company_name" class="mx-1">·</span>
          <span v-if="policy.insurance_company_name">{{ policy.insurance_company_name }}</span>
        </p>
      </div>
      <div class="ml-auto flex gap-2">
        <Button label="Save Changes" icon="pi pi-save" :loading="saving" :disabled="!hasChanges" @click="save" />
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex justify-center py-16">
      <ProgressSpinner style="width: 48px; height: 48px" />
    </div>

    <!-- Error -->
    <Message v-else-if="loadError" severity="error" class="mb-4">{{ loadError }}</Message>

    <!-- Content -->
    <div v-else>
      <Tabs v-model:value="activeTab">
        <TabList>
          <Tab value="vehicles">
            <i class="pi pi-car mr-2" />
            Vehicles
            <Badge v-if="coverage.vehicles.length" :value="coverage.vehicles.length" class="ml-2" />
          </Tab>
          <Tab value="drivers">
            <i class="pi pi-id-card mr-2" />
            Drivers
            <Badge v-if="coverage.drivers.length" :value="coverage.drivers.length" class="ml-2" />
          </Tab>
        </TabList>
        <TabPanels>
          <TabPanel value="vehicles">
            <VehiclesSection v-model="coverage.vehicles" class="pt-2" />
          </TabPanel>
          <TabPanel value="drivers">
            <DriversSection v-model="coverage.drivers" :account-members="accountMembers" class="pt-2" />
          </TabPanel>
        </TabPanels>
      </Tabs>
    </div>

    <!-- Unsaved changes notice -->
    <div v-if="hasChanges && !loading" class="fixed bottom-6 right-6">
      <div class="bg-amber-50 border border-amber-200 rounded-lg px-4 py-2 flex items-center gap-3 shadow-md">
        <i class="pi pi-exclamation-triangle text-amber-500" />
        <span class="text-sm text-amber-700">You have unsaved changes</span>
        <Button label="Save" size="small" :loading="saving" @click="save" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import { autoCoverageApi, type AutoCoverage } from '@/services/coverageApi'
import { api } from '@/services/api'
import { clientsApi, type AccountMember } from '@/services/clientsApi'
import DriversSection from '@/components/coverage/DriversSection.vue'
import VehiclesSection from '@/components/coverage/VehiclesSection.vue'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const policyId = computed(() => Number(route.params.policyId))

// State
const loading = ref(true)
const saving = ref(false)
const loadError = ref<string | null>(null)
const policy = ref<any>(null)
const accountMembers = ref<AccountMember[]>([])
const activeTab = ref('vehicles')

const coverage = reactive<AutoCoverage>({
  drivers: [],
  vehicles: [],
})

let savedSnapshot = ''

const hasChanges = computed(() => JSON.stringify(coverage) !== savedSnapshot)

function snapshot() {
  savedSnapshot = JSON.stringify(coverage)
}

async function loadData() {
  loading.value = true
  loadError.value = null
  try {
    const res = await autoCoverageApi.getByPolicy(policyId.value)
    const data = res.data
    coverage.drivers = data.drivers ?? []
    coverage.vehicles = data.vehicles ?? []
    if (data.policy_id !== undefined) coverage.policy_id = data.policy_id
    snapshot()
  } catch (err: any) {
    if (err?.response?.status === 404) {
      // No coverage record yet — start fresh
      coverage.drivers = []
      coverage.vehicles = []
      snapshot()
    } else {
      loadError.value = err?.response?.data?.message ?? 'Failed to load coverage data.'
    }
  } finally {
    loading.value = false
  }
}

async function loadPolicy() {
  try {
    const res = await api.get(`/policies/${policyId.value}`)
    policy.value = res.data
    // Load client members for driver import (non-critical)
    if (res.data?.customer_code) {
      try {
        const membersRes = await clientsApi.listMembers(res.data.customer_code)
        accountMembers.value = (membersRes as any)?.data ?? membersRes as any
      } catch { /* non-critical */ }
    }
  } catch {
    // Non-critical — header info only
  }
}

async function save() {
  saving.value = true
  try {
    await autoCoverageApi.save(policyId.value, {
      policy_id: policyId.value,
      drivers: coverage.drivers,
      vehicles: coverage.vehicles,
    })
    snapshot()
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Auto coverage saved.', life: 3000 })
  } catch (err: any) {
    toast.add({ severity: 'error', summary: 'Save failed', detail: err?.response?.data?.message ?? 'An error occurred.', life: 5000 })
  } finally {
    saving.value = false
  }
}

function goBack() {
  router.back()
}

onMounted(() => {
  loadData()
  loadPolicy()
})
</script>
