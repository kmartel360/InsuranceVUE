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
        <Button label="Import from PDF" icon="pi pi-upload" severity="secondary" @click="triggerPdfUpload" />
        <input ref="pdfFileInput" type="file" accept=".pdf" class="hidden" @change="onPdfSelected" />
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

    <!-- PDF parsing indicator -->
    <Dialog v-model:visible="importing" modal :closable="false" :style="{ width: '340px' }">
      <template #header><span class="text-sm font-semibold">Reading PDF…</span></template>
      <div class="flex flex-col items-center gap-4 py-4">
        <ProgressSpinner style="width:48px;height:48px" />
        <p class="text-sm text-surface-500 m-0">Extracting vehicles and drivers…</p>
      </div>
    </Dialog>

    <!-- Import preview / merge dialog -->
    <Dialog v-model:visible="showImportDialog" modal header="Import from PDF" :style="{ width: '640px' }">
      <div class="flex flex-col gap-4 pt-2">
        <!-- Summary -->
        <div class="flex gap-4">
          <div class="flex-1 p-3 border border-surface-200 rounded-lg bg-surface-50">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-1">Vehicles found</p>
            <p class="text-2xl font-bold text-primary m-0">{{ importPreview.vehicles.length }}</p>
          </div>
          <div class="flex-1 p-3 border border-surface-200 rounded-lg bg-surface-50">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-1">Drivers found</p>
            <p class="text-2xl font-bold text-primary m-0">{{ importPreview.drivers.length }}</p>
          </div>
        </div>

        <!-- Vehicle previews -->
        <div v-if="importPreview.vehicles.length">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">Vehicles</p>
          <div class="flex flex-col gap-1">
            <div v-for="v in importPreview.vehicles" :key="v.id"
              class="flex items-center gap-3 px-3 py-2 border border-surface-200 rounded-lg bg-white text-sm">
              <i class="pi pi-car text-surface-400" />
              <span class="font-semibold text-surface-900">{{ [v.year, v.make, v.model].filter(Boolean).join(' ') || 'Unknown Vehicle' }}</span>
              <span v-if="v.vin" class="text-xs text-surface-400 ml-auto">{{ v.vin }}</span>
            </div>
          </div>
        </div>

        <!-- Driver previews -->
        <div v-if="importPreview.drivers.length">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">Drivers</p>
          <div class="flex flex-col gap-1">
            <div v-for="d in importPreview.drivers" :key="d.id"
              class="flex items-center gap-3 px-3 py-2 border border-surface-200 rounded-lg bg-white text-sm">
              <i class="pi pi-id-card text-surface-400" />
              <span class="font-semibold text-surface-900">{{ [d.first_name, d.last_name].filter(Boolean).join(' ') || 'Unknown Driver' }}</span>
              <span v-if="d.date_of_birth" class="text-xs text-surface-400 ml-auto">DOB: {{ d.date_of_birth }}</span>
              <span v-if="d.claims?.length" class="text-xs text-orange-600 font-semibold">{{ d.claims.length }} claim(s)</span>
            </div>
          </div>
        </div>

        <!-- Merge mode -->
        <div class="border-t border-surface-200 pt-3">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">Import mode</p>
          <div class="flex flex-col gap-2">
            <div class="flex items-center gap-2">
              <RadioButton v-model="importMode" value="replace" input-id="mode_replace" />
              <label for="mode_replace" class="text-sm text-surface-700 cursor-pointer">
                <span class="font-semibold">Replace</span> — clear existing data and import
              </label>
            </div>
            <div class="flex items-center gap-2">
              <RadioButton v-model="importMode" value="merge" input-id="mode_merge" />
              <label for="mode_merge" class="text-sm text-surface-700 cursor-pointer">
                <span class="font-semibold">Merge</span> — add to existing vehicles &amp; drivers
              </label>
            </div>
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showImportDialog = false" />
        <Button label="Import" icon="pi pi-check" @click="applyImport" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import { autoCoverageApi, type AutoCoverage, type OntarioVehicle, type OntarioDriver } from '@/services/coverageApi'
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

// PDF import state
const pdfFileInput = ref<HTMLInputElement | null>(null)
const importing = ref(false)
const showImportDialog = ref(false)
const importMode = ref<'replace' | 'merge'>('replace')
const importPreview = reactive<{ vehicles: OntarioVehicle[], drivers: OntarioDriver[] }>({ vehicles: [], drivers: [] })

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

function triggerPdfUpload() {
  pdfFileInput.value?.click()
}

async function onPdfSelected(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  // Reset input so the same file can be re-selected
  ;(event.target as HTMLInputElement).value = ''

  importing.value = true
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await api.post('/auto-coverage/extract-pdf', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    const data = res.data?.data ?? {}
    importPreview.vehicles = data.vehicles ?? []
    importPreview.drivers = data.drivers ?? []

    if (!importPreview.vehicles.length && !importPreview.drivers.length) {
      toast.add({ severity: 'warn', summary: 'Nothing found', detail: 'Could not extract any vehicles or drivers from this PDF.', life: 5000 })
      return
    }

    importMode.value = (coverage.vehicles.length || coverage.drivers.length) ? 'merge' : 'replace'
    showImportDialog.value = true
  } catch (err: any) {
    toast.add({ severity: 'error', summary: 'Import failed', detail: err?.response?.data?.error ?? 'Failed to parse the PDF.', life: 5000 })
  } finally {
    importing.value = false
  }
}

function applyImport() {
  if (importMode.value === 'replace') {
    coverage.vehicles = [...importPreview.vehicles]
    coverage.drivers = [...importPreview.drivers]
  } else {
    coverage.vehicles = [...coverage.vehicles, ...importPreview.vehicles]
    coverage.drivers = [...coverage.drivers, ...importPreview.drivers]
  }
  showImportDialog.value = false
  const vCount = importPreview.vehicles.length
  const dCount = importPreview.drivers.length
  toast.add({ severity: 'success', summary: 'Imported', detail: `Added ${vCount} vehicle(s) and ${dCount} driver(s). Review and save.`, life: 4000 })
}

onMounted(() => {
  loadData()
  loadPolicy()
})
</script>
