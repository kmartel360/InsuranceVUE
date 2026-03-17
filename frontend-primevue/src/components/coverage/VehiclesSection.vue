<template>
  <div>
    <div class="flex items-center justify-between mb-4">
      <div>
        <h3 class="text-base font-semibold text-surface-900 m-0">Vehicles</h3>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Manage vehicles covered under this auto policy</p>
      </div>
      <Button label="Add Vehicle" icon="pi pi-plus" size="small" @click="openAdd" />
    </div>

    <div v-if="vehicles.length === 0" class="text-sm text-surface-500 italic py-4 text-center">
      No vehicles added yet.
    </div>

    <div v-else class="flex flex-col gap-3">
      <div
        v-for="(vehicle, index) in vehicles"
        :key="vehicle.id ?? index"
        class="border border-surface-200 rounded-lg p-4"
      >
        <div class="flex items-start justify-between">
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 mb-1">
              <i class="pi pi-car text-surface-400" />
              <span class="text-sm font-semibold text-surface-900">
                {{ [vehicle.year, vehicle.make, vehicle.model, vehicle.trim].filter(Boolean).join(' ') || 'Unnamed Vehicle' }}
              </span>
            </div>
            <div class="grid grid-cols-2 gap-x-6 gap-y-1 mt-2">
              <div v-if="vehicle.vin" class="text-xs text-surface-500">
                VIN: <span class="text-surface-700 font-semibold">{{ vehicle.vin }}</span>
              </div>
              <div class="text-xs text-surface-500">
                Type: <span class="text-surface-700">{{ formatOption(vehicleTypeOptions, vehicle.vehicle_type) }}</span>
              </div>
              <div class="text-xs text-surface-500">
                Usage: <span class="text-surface-700">{{ formatOption(usageOptions, vehicle.usage) }}</span>
              </div>
              <div v-if="vehicle.annual_kilometers != null" class="text-xs text-surface-500">
                Annual KM: <span class="text-surface-700">{{ vehicle.annual_kilometers.toLocaleString() }}</span>
              </div>
              <div class="text-xs text-surface-500">
                Ownership: <span class="text-surface-700">{{ formatOption(ownershipOptions, vehicle.ownership) }}</span>
              </div>
              <div v-if="vehicle.current_value != null" class="text-xs text-surface-500">
                Value: <span class="text-surface-700">${{ vehicle.current_value.toLocaleString() }}</span>
              </div>
            </div>
            <!-- Coverage summary badges -->
            <div v-if="hasAnyCoverages(vehicle)" class="flex flex-wrap gap-1 mt-2">
              <span v-if="vehicle.liability?.limit" class="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded">
                Liability ${{ (vehicle.liability.limit / 1000000).toFixed(0) }}M
              </span>
              <span v-for="c in (vehicle.physical_damage_coverages ?? []).filter(c => c.included)" :key="c.code" class="text-xs bg-green-50 text-green-700 px-2 py-0.5 rounded">
                {{ c.name }}
              </span>
              <span v-if="vehicle.uninsured_auto?.included" class="text-xs bg-surface-100 text-surface-600 px-2 py-0.5 rounded">Uninsured Auto</span>
              <span v-if="vehicle.family_protection?.included" class="text-xs bg-surface-100 text-surface-600 px-2 py-0.5 rounded">Family Protection</span>
            </div>
          </div>
          <div class="flex gap-1 ml-2 shrink-0">
            <Button icon="pi pi-pencil" text severity="secondary" size="small" @click="openEdit(index)" />
            <Button icon="pi pi-trash" text severity="danger" size="small" @click="removeVehicle(index)" />
          </div>
        </div>
      </div>
    </div>

    <!-- Vehicle Dialog -->
    <Dialog v-model:visible="showDialog" modal :header="editingIndex === null ? 'Add Vehicle' : 'Edit Vehicle'" :style="{ width: '680px' }" :closable="true">
      <div v-if="editingVehicle">
        <Tabs v-model:value="activeTab">
          <TabList>
            <Tab value="details">Details</Tab>
            <Tab value="liability">Liability & Statutory</Tab>
            <Tab value="physical">Physical Damage</Tab>
            <Tab value="endorsements">Endorsements</Tab>
          </TabList>

          <TabPanels>
            <!-- Details Tab -->
            <TabPanel value="details">
              <div class="flex flex-col gap-4 pt-3">
                <div class="grid grid-cols-2 gap-4">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Year</label>
                    <InputNumber v-model="editingVehicle.year" :min="1900" :max="2100" :useGrouping="false" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">VIN</label>
                    <InputText v-model="editingVehicle.vin" placeholder="Vehicle Identification Number" class="w-full" />
                  </div>
                </div>
                <div class="grid grid-cols-3 gap-4">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Make</label>
                    <InputText v-model="editingVehicle.make" placeholder="e.g. Toyota" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Model</label>
                    <InputText v-model="editingVehicle.model" placeholder="e.g. Camry" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Trim</label>
                    <InputText v-model="editingVehicle.trim" placeholder="e.g. LE" class="w-full" />
                  </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Vehicle Type</label>
                    <Select v-model="editingVehicle.vehicle_type" :options="vehicleTypeOptions" optionLabel="label" optionValue="value" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Ownership</label>
                    <Select v-model="editingVehicle.ownership" :options="ownershipOptions" optionLabel="label" optionValue="value" class="w-full" />
                  </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Usage</label>
                    <Select v-model="editingVehicle.usage" :options="usageOptions" optionLabel="label" optionValue="value" class="w-full" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Annual KM</label>
                    <InputNumber v-model="editingVehicle.annual_kilometers" :min="0" suffix=" km" class="w-full" />
                  </div>
                </div>
                <div class="flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Current Value ($)</label>
                  <InputNumber v-model="editingVehicle.current_value" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                </div>
                <div v-if="driverOptions.length > 0" class="grid grid-cols-2 gap-4">
                  <div class="flex flex-col gap-1">
                    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Primary Driver</label>
                    <Select v-model="editingVehicle.primary_driver_id" :options="driverOptions" optionLabel="label" optionValue="value" placeholder="Select driver" showClear class="w-full" />
                  </div>
                </div>
              </div>
            </TabPanel>

            <!-- Liability & Statutory Tab -->
            <TabPanel value="liability">
              <div class="flex flex-col gap-4 pt-3">
                <!-- Liability -->
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1">Third-Party Liability</legend>
                  <div class="grid grid-cols-2 gap-4 mt-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Limit ($)</label>
                      <InputNumber v-model="editingVehicle.liability!.limit" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium ($)</label>
                      <InputNumber v-model="editingVehicle.liability!.premium" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                  </div>
                </fieldset>

                <!-- Accident Benefits -->
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1">Accident Benefits</legend>
                  <div class="grid grid-cols-2 gap-4 mt-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
                      <Select v-model="editingVehicle.accident_benefits!.type" :options="[{ label: 'Standard', value: 'standard' }, { label: 'Enhanced', value: 'enhanced' }]" optionLabel="label" optionValue="value" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium ($)</label>
                      <InputNumber v-model="editingVehicle.accident_benefits!.premium" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                  </div>
                </fieldset>

                <!-- DCPD -->
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1">Direct Compensation – Property Damage (DCPD)</legend>
                  <div class="grid grid-cols-2 gap-4 mt-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Deductible ($)</label>
                      <InputNumber v-model="editingVehicle.dcpd!.deductible" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium ($)</label>
                      <InputNumber v-model="editingVehicle.dcpd!.premium" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                  </div>
                </fieldset>

                <!-- Uninsured Auto -->
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1">Uninsured Automobile</legend>
                  <div class="flex items-center gap-2 mb-3">
                    <Checkbox v-model="editingVehicle.uninsured_auto!.included" :binary="true" inputId="ua_included" />
                    <label for="ua_included" class="text-sm text-surface-700 cursor-pointer">Include Coverage</label>
                  </div>
                  <div v-if="editingVehicle.uninsured_auto!.included" class="grid grid-cols-2 gap-4">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Limit ($)</label>
                      <InputNumber v-model="editingVehicle.uninsured_auto!.limit" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium ($)</label>
                      <InputNumber v-model="editingVehicle.uninsured_auto!.premium" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                  </div>
                </fieldset>

                <!-- Family Protection -->
                <fieldset class="border border-surface-200 rounded-lg p-4">
                  <legend class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1">Family Protection</legend>
                  <div class="flex items-center gap-2 mb-3">
                    <Checkbox v-model="editingVehicle.family_protection!.included" :binary="true" inputId="fp_included" />
                    <label for="fp_included" class="text-sm text-surface-700 cursor-pointer">Include Coverage</label>
                  </div>
                  <div v-if="editingVehicle.family_protection!.included" class="grid grid-cols-2 gap-4">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Limit ($)</label>
                      <InputNumber v-model="editingVehicle.family_protection!.limit" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium ($)</label>
                      <InputNumber v-model="editingVehicle.family_protection!.premium" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                  </div>
                </fieldset>
              </div>
            </TabPanel>

            <!-- Physical Damage Tab -->
            <TabPanel value="physical">
              <div class="flex flex-col gap-3 pt-3">
                <p class="text-sm text-surface-500 m-0">Select physical damage coverages for this vehicle.</p>
                <div
                  v-for="(coverage, idx) in editingVehicle.physical_damage_coverages"
                  :key="coverage.code ?? idx"
                  class="border border-surface-200 rounded-lg p-4"
                >
                  <div class="flex items-center gap-2 mb-2">
                    <Checkbox v-model="coverage.included" :binary="true" :inputId="`phys_${idx}`" />
                    <label :for="`phys_${idx}`" class="text-sm font-semibold text-surface-900 cursor-pointer">{{ coverage.name }}</label>
                  </div>
                  <div v-if="coverage.included" class="grid grid-cols-2 gap-4 mt-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Deductible ($)</label>
                      <InputNumber v-model="coverage.deductible" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium ($)</label>
                      <InputNumber v-model="coverage.premium" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                  </div>
                </div>
              </div>
            </TabPanel>

            <!-- Endorsements Tab -->
            <TabPanel value="endorsements">
              <div class="flex flex-col gap-3 pt-3">
                <p class="text-sm text-surface-500 m-0">Select applicable endorsements for this vehicle.</p>
                <div
                  v-for="(endorsement, idx) in editingVehicle.endorsements"
                  :key="endorsement.id ?? idx"
                  class="border border-surface-200 rounded-lg p-4"
                >
                  <div class="flex items-center gap-2 mb-2">
                    <Checkbox v-model="endorsement.included" :binary="true" :inputId="`end_${idx}`" />
                    <label :for="`end_${idx}`" class="text-sm font-semibold text-surface-900 cursor-pointer">{{ endorsement.name }}</label>
                  </div>
                  <div v-if="endorsement.included" class="grid grid-cols-2 gap-4 mt-2">
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Limit ($)</label>
                      <InputNumber v-model="endorsement.limit" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                    <div class="flex flex-col gap-1">
                      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium ($)</label>
                      <InputNumber v-model="endorsement.premium" :min="0" mode="currency" currency="CAD" locale="en-CA" class="w-full" />
                    </div>
                  </div>
                </div>
              </div>
            </TabPanel>
          </TabPanels>
        </Tabs>
      </div>

      <template #footer>
        <Button label="Cancel" text severity="secondary" @click="showDialog = false" />
        <Button label="Save Vehicle" @click="saveVehicle" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, reactive } from 'vue'
import type { Vehicle, Driver, VehicleCoverage, Endorsement } from '@/services/coverageApi'

const props = defineProps<{
  modelValue: Vehicle[]
  drivers?: Driver[]
}>()
const emit = defineEmits<{ (e: 'update:modelValue', v: Vehicle[]): void }>()

const vehicles = computed(() => props.modelValue ?? [])

const showDialog = ref(false)
const editingIndex = ref<number | null>(null)
const activeTab = ref('details')
const editingVehicle = ref<Vehicle & Required<Pick<Vehicle, 'liability' | 'accident_benefits' | 'dcpd' | 'uninsured_auto' | 'family_protection' | 'physical_damage_coverages' | 'endorsements'>> | null>(null)

// ─── Option lists ─────────────────────────────────────────────────────────────
const vehicleTypeOptions = [
  { label: 'Private Passenger', value: 'private_passenger' },
  { label: 'Commercial', value: 'commercial' },
  { label: 'Motorcycle', value: 'motorcycle' },
  { label: 'Trailer', value: 'trailer' },
  { label: 'Other', value: 'other' },
]
const usageOptions = [
  { label: 'Pleasure', value: 'pleasure' },
  { label: 'Commute to Work', value: 'commute' },
  { label: 'Business', value: 'business' },
  { label: 'Farm', value: 'farm' },
]
const ownershipOptions = [
  { label: 'Owned', value: 'owned' },
  { label: 'Leased', value: 'leased' },
  { label: 'Financed', value: 'financed' },
]

const driverOptions = computed(() =>
  (props.drivers ?? []).map(d => ({ label: d.name || 'Unnamed Driver', value: d.id! }))
)

// ─── Defaults ─────────────────────────────────────────────────────────────────
function defaultPhysicalDamage(): VehicleCoverage[] {
  return [
    { code: 'collision',       name: 'Collision',        included: false, deductible: 500,  premium: undefined },
    { code: 'comprehensive',   name: 'Comprehensive',    included: false, deductible: 300,  premium: undefined },
    { code: 'specified_perils',name: 'Specified Perils', included: false, deductible: 300,  premium: undefined },
    { code: 'all_perils',      name: 'All Perils',       included: false, deductible: 500,  premium: undefined },
  ]
}

function defaultEndorsements(): Endorsement[] {
  return [
    { id: 'opcf20',               code: 'OPCF 20',               name: 'OPCF 20 – Transportation Replacement', included: false },
    { id: 'opcf27',               code: 'OPCF 27',               name: 'OPCF 27 – Non-Owned Auto',              included: false },
    { id: 'opcf43',               code: 'OPCF 43',               name: 'OPCF 43 – Remove Depreciation',         included: false },
    { id: 'accident_forgiveness', code: 'Accident Forgiveness',  name: 'Accident Forgiveness',                  included: false },
    { id: 'conviction_protection',code: 'Conviction Protection', name: 'Conviction Protection',                 included: false },
  ]
}

function normalize(v: Vehicle): Vehicle & any {
  return {
    ...v,
    liability:                  v.liability                 ?? { limit: 1_000_000, premium: undefined },
    accident_benefits:          v.accident_benefits         ?? { type: 'standard', premium: undefined },
    dcpd:                       v.dcpd                      ?? { included: true, deductible: 0, premium: undefined },
    uninsured_auto:             v.uninsured_auto            ?? { included: false, limit: 200_000, premium: undefined },
    family_protection:          v.family_protection         ?? { included: false, limit: 1_000_000, premium: undefined },
    physical_damage_coverages:  v.physical_damage_coverages?.length ? v.physical_damage_coverages : defaultPhysicalDamage(),
    endorsements:               v.endorsements?.length      ? JSON.parse(JSON.stringify(v.endorsements)) : defaultEndorsements(),
  }
}

function openAdd() {
  editingVehicle.value = normalize({
    id: `vehicle-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    year: new Date().getFullYear(),
    vehicle_type: 'private_passenger',
    usage: 'pleasure',
    ownership: 'owned',
    annual_kilometers: 12000,
  })
  editingIndex.value = null
  activeTab.value = 'details'
  showDialog.value = true
}

function openEdit(index: number) {
  editingVehicle.value = normalize({ ...props.modelValue[index] })
  editingIndex.value = index
  activeTab.value = 'details'
  showDialog.value = true
}

function saveVehicle() {
  if (!editingVehicle.value) return
  const list = [...props.modelValue]
  if (editingIndex.value !== null) {
    list[editingIndex.value] = { ...editingVehicle.value }
  } else {
    list.push({ ...editingVehicle.value })
  }
  emit('update:modelValue', list)
  showDialog.value = false
  editingVehicle.value = null
}

function removeVehicle(index: number) {
  const list = [...props.modelValue]
  list.splice(index, 1)
  emit('update:modelValue', list)
}

function hasAnyCoverages(v: Vehicle): boolean {
  return !!(
    v.physical_damage_coverages?.some(c => c.included) ||
    v.endorsements?.some(e => e.included) ||
    v.uninsured_auto?.included ||
    v.family_protection?.included
  )
}

function formatOption(opts: { label: string; value: string }[], val?: string) {
  return opts.find(o => o.value === val)?.label ?? val ?? '—'
}
</script>
