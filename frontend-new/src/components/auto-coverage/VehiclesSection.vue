<template>
  <div>
    <div class="d-flex align-center justify-space-between mb-4">
      <div>
        <h3 class="text-headline-small">Vehicles</h3>
        <p class="text-body-small text-medium-emphasis">
          Manage vehicles covered under this auto policy
        </p>
      </div>
      <VBtn
        color="primary"
        prepend-icon="lucide:plus"
        @click="addVehicle"
      >
        Add Vehicle
      </VBtn>
    </div>

    <VAlert
      v-if="localVehicles.length === 0"
      type="info"
      variant="tonal"
      class="mb-4"
    >
      No vehicles added yet. Click "Add Vehicle" to get started.
    </VAlert>

    <VRow>
      <VCol
        v-for="(vehicle, index) in localVehicles"
        :key="vehicle.id || index"
        cols="12"
      >
        <VCard variant="outlined">
          <VCardTitle class="d-flex align-center">
            <VIcon icon="lucide:car" class="me-2" />
            {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }}
            <VSpacer />
            <VBtn
              icon="lucide:pencil"
              size="small"
              variant="text"
              @click="editVehicle(index)"
            />
            <VBtn
              icon="lucide:trash-2"
              size="small"
              variant="text"
              color="error"
              @click="removeVehicle(index)"
            />
          </VCardTitle>

          <VCardText>
            <VRow density="compact">
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">VIN</div>
                <div class="text-mono">{{ vehicle.vin || 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Vehicle Type</div>
                <div>{{ formatVehicleType(vehicle.vehicle_type) }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Usage</div>
                <div>{{ formatUsage(vehicle.usage) }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Annual KM</div>
                <div>{{ vehicle.annual_kilometers?.toLocaleString() || 'Not specified' }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Ownership</div>
                <div>{{ formatOwnership(vehicle.ownership) }}</div>
              </VCol>
              <VCol cols="12" sm="6" md="4">
                <div class="text-body-small text-medium-emphasis">Current Value</div>
                <div>{{ vehicle.current_value ? `$${vehicle.current_value.toLocaleString()}` : 'Not specified' }}</div>
              </VCol>
            </VRow>

            <!-- Collapsible Coverage Details -->
            <VExpansionPanels class="mt-4">
              <VExpansionPanel>
                <VExpansionPanelTitle>
                  <div class="d-flex align-center">
                    <VIcon icon="lucide:shield-check" class="me-2" />
                    <span class="font-weight-medium">Coverage Details</span>
                  </div>
                </VExpansionPanelTitle>
                <VExpansionPanelText>
                  <!-- Liability & Statutory Coverages -->
                  <div class="mb-4">
                    <div class="text-label-large mb-2">Liability & Statutory</div>
                    <VRow density="compact">
                      <VCol v-if="vehicle.liability" cols="12" md="6">
                        <VCard variant="tonal" color="primary">
                          <VCardText class="py-2">
                            <div class="text-body-small">Liability</div>
                            <div class="font-weight-medium">
                              ${{ vehicle.liability.limit?.toLocaleString() || 'Not set' }}
                            </div>
                            <div v-if="vehicle.liability.premium" class="text-body-small">
                              Premium: ${{ vehicle.liability.premium?.toLocaleString() }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCol>
                      <VCol v-if="vehicle.accident_benefits" cols="12" md="6">
                        <VCard variant="tonal" color="primary">
                          <VCardText class="py-2">
                            <div class="text-body-small">Accident Benefits</div>
                            <div class="font-weight-medium">{{ vehicle.accident_benefits.type || 'Standard' }}</div>
                            <div v-if="vehicle.accident_benefits.premium" class="text-body-small">
                              Premium: ${{ vehicle.accident_benefits.premium?.toLocaleString() }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCol>
                      <VCol v-if="vehicle.dcpd" cols="12" md="6">
                        <VCard variant="tonal" color="info">
                          <VCardText class="py-2">
                            <div class="text-body-small">DCPD</div>
                            <div class="font-weight-medium">
                              Deductible: ${{ vehicle.dcpd.deductible?.toLocaleString() || '0' }}
                            </div>
                            <div v-if="vehicle.dcpd.premium" class="text-body-small">
                              Premium: ${{ vehicle.dcpd.premium?.toLocaleString() }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCol>
                      <VCol v-if="vehicle.uninsured_auto?.included" cols="12" md="6">
                        <VCard variant="tonal" color="info">
                          <VCardText class="py-2">
                            <div class="text-body-small">Uninsured Auto</div>
                            <div class="font-weight-medium">
                              ${{ vehicle.uninsured_auto.limit?.toLocaleString() || 'Not set' }}
                            </div>
                            <div v-if="vehicle.uninsured_auto.premium" class="text-body-small">
                              Premium: ${{ vehicle.uninsured_auto.premium?.toLocaleString() }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCol>
                      <VCol v-if="vehicle.family_protection?.included" cols="12" md="6">
                        <VCard variant="tonal" color="info">
                          <VCardText class="py-2">
                            <div class="text-body-small">Family Protection</div>
                            <div class="font-weight-medium">
                              ${{ vehicle.family_protection.limit?.toLocaleString() || 'Not set' }}
                            </div>
                            <div v-if="vehicle.family_protection.premium" class="text-body-small">
                              Premium: ${{ vehicle.family_protection.premium?.toLocaleString() }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCol>
                    </VRow>
                  </div>

                  <!-- Physical Damage Coverages -->
                  <div v-if="vehicle.physical_damage_coverages && vehicle.physical_damage_coverages.some(c => c.included)" class="mb-4">
                    <div class="text-label-large mb-2">Physical Damage</div>
                    <VRow density="compact">
                      <VCol
                        v-for="(coverage, idx) in vehicle.physical_damage_coverages.filter(c => c.included)"
                        :key="idx"
                        cols="12"
                        md="6"
                      >
                        <VCard variant="tonal" color="success">
                          <VCardText class="py-2">
                            <div class="text-body-small">{{ coverage.name }}</div>
                            <div class="font-weight-medium">
                              Deductible: ${{ coverage.deductible?.toLocaleString() || '0' }}
                            </div>
                            <div v-if="coverage.premium" class="text-body-small">
                              Premium: ${{ coverage.premium?.toLocaleString() }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCol>
                    </VRow>
                  </div>

                  <!-- Endorsements -->
                  <div v-if="vehicle.endorsements && vehicle.endorsements.some(e => e.included)" class="mb-2">
                    <div class="text-label-large mb-2">Endorsements</div>
                    <VRow density="compact">
                      <VCol
                        v-for="(endorsement, idx) in vehicle.endorsements.filter(e => e.included)"
                        :key="idx"
                        cols="12"
                        md="6"
                      >
                        <VCard variant="tonal" color="secondary">
                          <VCardText class="py-2">
                            <div class="text-body-small">{{ endorsement.name }}</div>
                            <div v-if="endorsement.limit" class="font-weight-medium">
                              Limit: ${{ endorsement.limit?.toLocaleString() }}
                            </div>
                            <div v-if="endorsement.premium" class="text-body-small">
                              Premium: ${{ endorsement.premium?.toLocaleString() }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCol>
                    </VRow>
                  </div>

                  <VAlert v-if="!hasAnyCoverages(vehicle)" type="info" variant="tonal" class="mt-2">
                    No coverages configured for this vehicle. Click Edit to add coverages.
                  </VAlert>
                </VExpansionPanelText>
              </VExpansionPanel>
            </VExpansionPanels>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Vehicle Dialog -->
    <VDialog
      v-model="showDialog"
      max-width="900"
      persistent
      scrollable
    >
      <VCard>
        <VCardTitle>
          {{ editingIndex !== null ? 'Edit Vehicle' : 'Add Vehicle' }}
        </VCardTitle>

        <VCardText v-if="editingVehicle.liability">
          <VTabs v-model="dialogTab" class="mb-4">
            <VTab value="details">Details</VTab>
            <VTab value="liability">Liability & Statutory</VTab>
            <VTab value="physical_damage">Physical Damage</VTab>
            <VTab value="endorsements">Endorsements</VTab>
          </VTabs>

          <VWindow v-model="dialogTab">
            <!-- Details Tab -->
            <VWindowItem value="details">
              <VRow>
                <VCol cols="12">
                  <VTextField
                    v-model="editingVehicle.vin"
                    label="VIN (17 characters)"
                    prepend-inner-icon="lucide:barcode"
                    density="compact"
                    maxlength="17"
                    counter
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model.number="editingVehicle.year"
                    label="Year"
                    type="number"
                    min="1900"
                    :max="new Date().getFullYear() + 1"
                    prepend-inner-icon="lucide:calendar"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model="editingVehicle.make"
                    label="Make"
                    prepend-inner-icon="lucide:car"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model="editingVehicle.model"
                    label="Model"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VTextField
                    v-model="editingVehicle.trim"
                    label="Trim/Style"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.vehicle_type"
                    label="Vehicle Type"
                    :items="vehicleTypes"
                    item-title="label"
                    item-value="value"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.usage"
                    label="Usage"
                    :items="usageTypes"
                    item-title="label"
                    item-value="value"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="6">
                  <VTextField
                    v-model.number="editingVehicle.annual_kilometers"
                    label="Annual Kilometers"
                    type="number"
                    min="0"
                    prepend-inner-icon="lucide:map"
                    density="compact"
                  />
                </VCol>

                <VCol v-if="editingVehicle.usage === 'commute'" cols="12" md="6">
                  <VTextField
                    v-model.number="editingVehicle.commute_distance"
                    label="One-way Commute Distance (km)"
                    type="number"
                    min="0"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" :md="editingVehicle.usage === 'commute' ? 6 : 12">
                  <VSelect
                    v-model="editingVehicle.ownership"
                    label="Ownership"
                    :items="ownershipTypes"
                    item-title="label"
                    item-value="value"
                    density="compact"
                  />
                </VCol>

                <VCol v-if="editingVehicle.ownership !== 'owned'" cols="12">
                  <VTextField
                    v-model="editingVehicle.lienholder_name"
                    label="Lienholder/Lessor Name"
                    prepend-inner-icon="lucide:landmark"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model="editingVehicle.purchase_date"
                    label="Purchase Date"
                    type="date"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model.number="editingVehicle.purchase_price"
                    label="Purchase Price"
                    type="number"
                    min="0"
                    prefix="$"
                    density="compact"
                  />
                </VCol>

                <VCol cols="12" md="4">
                  <VTextField
                    v-model.number="editingVehicle.current_value"
                    label="Current Value"
                    type="number"
                    min="0"
                    prefix="$"
                    density="compact"
                  />
                </VCol>

                <VCol v-if="drivers && drivers.length > 0" cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.primary_driver_id"
                    label="Primary Driver"
                    :items="driverOptions"
                    item-title="label"
                    item-value="value"
                    prepend-inner-icon="lucide:user"
                    density="compact"
                    clearable
                  />
                </VCol>

                <VCol v-if="drivers && drivers.length > 0" cols="12" md="6">
                  <VSelect
                    v-model="editingVehicle.occasional_driver_ids"
                    label="Occasional Drivers"
                    :items="driverOptions"
                    item-title="label"
                    item-value="value"
                    prepend-inner-icon="lucide:users"
                    density="compact"
                    multiple
                    chips
                    clearable
                  />
                </VCol>

                <VCol cols="12">
                  <VTextarea
                    v-model="editingVehicle.notes"
                    label="Notes"
                    rows="2"
                    density="compact"
                  />
                </VCol>
              </VRow>
            </VWindowItem>

            <!-- Liability & Statutory Tab -->
            <VWindowItem value="liability">
              <VAlert type="info" variant="tonal" class="mb-4">
                Configure liability and statutory coverages for this vehicle
              </VAlert>

              <VRow>
                <!-- Liability Coverage -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-body-large">Liability Coverage</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.liability.limit"
                            label="Liability Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                            hint="Combined single limit"
                            persistent-hint
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.liability.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- Accident Benefits -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-body-large">Accident Benefits</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" md="4">
                          <VSelect
                            v-model="editingVehicle.accident_benefits!.type"
                            label="Coverage Type"
                            :items="[
                              { title: 'Standard', value: 'standard' },
                              { title: 'Increased Medical', value: 'increased_medical' },
                              { title: 'Optional Enhanced', value: 'optional_enhanced' }
                            ]"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.accident_benefits!.medical_limit"
                            label="Medical Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VCheckbox
                            v-model="editingVehicle.accident_benefits!.income_replacement"
                            label="Income Replacement"
                            density="compact"
                            hide-details
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.accident_benefits!.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- DCPD -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-body-large">Direct Compensation Property Damage (DCPD)</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.dcpd!.deductible"
                            label="Deductible"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol cols="12" md="4">
                          <VTextField
                            v-model.number="editingVehicle.dcpd!.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- Uninsured Auto -->
                <VCol cols="12">
                  <VCard variant="outlined" class="mb-4">
                    <VCardTitle class="text-body-large">Uninsured Automobile Coverage</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" class="d-flex align-center">
                          <VCheckbox
                            v-model="editingVehicle.uninsured_auto!.included"
                            label="Include Uninsured Auto Coverage"
                            density="compact"
                            hide-details
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.uninsured_auto!.included" cols="12" md="6">
                          <VTextField
                            v-model.number="editingVehicle.uninsured_auto!.limit"
                            label="Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.uninsured_auto!.included" cols="12" md="6">
                          <VTextField
                            v-model.number="editingVehicle.uninsured_auto!.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>

                <!-- Family Protection -->
                <VCol cols="12">
                  <VCard variant="outlined">
                    <VCardTitle class="text-body-large">Family Protection Coverage</VCardTitle>
                    <VCardText>
                      <VRow>
                        <VCol cols="12" class="d-flex align-center">
                          <VCheckbox
                            v-model="editingVehicle.family_protection!.included"
                            label="Include Family Protection Coverage"
                            density="compact"
                            hide-details
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.family_protection!.included" cols="12" md="6">
                          <VTextField
                            v-model.number="editingVehicle.family_protection!.limit"
                            label="Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol v-if="editingVehicle.family_protection!.included" cols="12" md="6">
                          <VTextField
                            v-model.number="editingVehicle.family_protection!.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>
              </VRow>
            </VWindowItem>

            <!-- Physical Damage Tab -->
            <VWindowItem value="physical_damage">
              <VAlert type="info" variant="tonal" class="mb-4">
                Select physical damage coverages for this vehicle
              </VAlert>

              <VRow>
                <VCol
                  v-for="(coverage, idx) in editingVehicle.physical_damage_coverages"
                  :key="idx"
                  cols="12"
                >
                  <VCard variant="outlined">
                    <VCardText>
                      <VRow density="compact">
                        <VCol cols="12" class="d-flex align-center">
                          <VCheckbox
                            v-model="coverage.included"
                            :label="coverage.name"
                            density="compact"
                            hide-details
                          />
                        </VCol>

                        <VCol v-if="coverage.included" cols="12" md="6">
                          <VTextField
                            v-model.number="coverage.deductible"
                            label="Deductible"
                            type="number"
                            min="0"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>

                        <VCol v-if="coverage.included" cols="12" md="6">
                          <VTextField
                            v-model.number="coverage.premium"
                            label="Premium"
                            type="number"
                            min="0"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>
              </VRow>
            </VWindowItem>

            <!-- Endorsements Tab -->
            <VWindowItem value="endorsements">
              <VAlert type="info" variant="tonal" class="mb-4">
                Select applicable endorsements for this vehicle
              </VAlert>

              <VRow>
                <VCol
                  v-for="(endorsement, idx) in editingVehicle.endorsements"
                  :key="idx"
                  cols="12"
                >
                  <VCard variant="outlined">
                    <VCardText>
                      <VRow density="compact">
                        <VCol cols="12" class="d-flex align-center">
                          <VCheckbox
                            v-model="endorsement.included"
                            :label="endorsement.name"
                            density="compact"
                            hide-details
                          />
                        </VCol>
                        <VCol v-if="endorsement.included" cols="12" md="6">
                          <VTextField
                            v-model.number="endorsement.limit"
                            label="Limit"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                        <VCol v-if="endorsement.included" cols="12" md="6">
                          <VTextField
                            v-model.number="endorsement.premium"
                            label="Premium"
                            type="number"
                            prefix="$"
                            density="compact"
                          />
                        </VCol>
                      </VRow>
                    </VCardText>
                  </VCard>
                </VCol>
              </VRow>
            </VWindowItem>
          </VWindow>
        </VCardText>

        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="cancelEdit">
            Cancel
          </VBtn>
          <VBtn color="primary" @click="saveVehicle">
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, type Ref, type ComputedRef } from 'vue'
import { VEHICLE_USAGE_TYPES } from '@/types/auto-coverage'
import type { Vehicle, Driver, VehicleCoverage, Endorsement } from '@/types'

interface Props {
  modelValue?: Vehicle[]
  drivers?: Driver[]
}

interface Emits {
  (e: 'update:modelValue', value: Vehicle[]): void
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: () => [],
  drivers: () => [],
})

const emit = defineEmits<Emits>()

interface SelectOption {
  label: string
  value: string
}

// Local state
const localVehicles: Ref<Vehicle[]> = ref([])
const showDialog: Ref<boolean> = ref(false)
const dialogTab: Ref<string> = ref('details')
const editingIndex: Ref<number | null> = ref(null)
const editingVehicle: Ref<Partial<Vehicle>> = ref({})

// Options
const vehicleTypes: SelectOption[] = [
  { label: 'Private Passenger', value: 'private_passenger' },
  { label: 'Commercial', value: 'commercial' },
  { label: 'Motorcycle', value: 'motorcycle' },
  { label: 'Trailer', value: 'trailer' },
  { label: 'Other', value: 'other' }
]

const usageTypes = VEHICLE_USAGE_TYPES

const ownershipTypes: SelectOption[] = [
  { label: 'Owned', value: 'owned' },
  { label: 'Leased', value: 'leased' },
  { label: 'Financed', value: 'financed' }
]

// Default physical damage coverages for new vehicle
const defaultPhysicalDamageCoverages: VehicleCoverage[] = [
  { code: 'collision', name: 'Collision', included: false, limit: undefined, deductible: 500, premium: undefined },
  { code: 'comprehensive', name: 'Comprehensive', included: false, limit: undefined, deductible: 300, premium: undefined },
  { code: 'specified_perils', name: 'Specified Perils', included: false, limit: undefined, deductible: 300, premium: undefined },
  { code: 'all_perils', name: 'All Perils', included: false, limit: undefined, deductible: 500, premium: undefined }
]

// Default liability coverage
const defaultLiability = {
  limit: 1000000,
  premium: undefined
}

// Default accident benefits
const defaultAccidentBenefits = {
  type: 'standard' as const,
  medical_limit: 65000,
  income_replacement: false,
  premium: undefined
}

// Default DCPD
const defaultDCPD = {
  included: true,
  deductible: 0,
  premium: undefined
}

// Default uninsured auto
const defaultUninsuredAuto = {
  included: false,
  limit: 200000,
  premium: undefined
}

// Default family protection
const defaultFamilyProtection = {
  included: false,
  limit: 1000000,
  premium: undefined
}

// Default endorsements list
const defaultEndorsements: Endorsement[] = [
  { id: 'opcf20', code: 'OPCF 20', name: 'OPCF 20 - Transportation Replacement', included: false, limit: undefined, premium: undefined },
  { id: 'opcf27', code: 'OPCF 27', name: 'OPCF 27 - Non-Owned Auto', included: false, limit: undefined, premium: undefined },
  { id: 'opcf43', code: 'OPCF 43', name: 'OPCF 43 - Remove Depreciation', included: false, limit: undefined, premium: undefined },
  { id: 'accident_forgiveness', code: 'Accident Forgiveness', name: 'Accident Forgiveness', included: false, limit: undefined, premium: undefined },
  { id: 'conviction_protection', code: 'Conviction Protection', name: 'Conviction Protection', included: false, limit: undefined, premium: undefined }
]

// Driver options for select
const driverOptions: ComputedRef<SelectOption[]> = computed(() => {
  return props.drivers.map((d: Driver) => ({
    label: d.name || 'Unnamed Driver',
    value: d.id!
  }))
})

// Generate unique ID
const generateId = (): string => {
  return `vehicle-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
}

// Format display text
const formatVehicleType = (type?: string): string => {
  const found = vehicleTypes.find(t => t.value === type)
  return found ? found.label : type || 'Not specified'
}

const formatUsage = (usage?: string): string => {
  const found = usageTypes.find(t => t.value === usage)
  return found ? found.label : usage || 'Not specified'
}

const formatOwnership = (ownership?: string): string => {
  const found = ownershipTypes.find(t => t.value === ownership)
  return found ? found.label : ownership || 'Not specified'
}

// Check if vehicle has any coverages configured
const hasAnyCoverages = (vehicle?: Partial<Vehicle>): boolean => {
  if (!vehicle) return false
  
  // Check physical damage coverages
  const hasPhysicalDamage = vehicle.physical_damage_coverages?.some((c: VehicleCoverage) => c.included)
  
  // Check endorsements
  const hasEndorsements = vehicle.endorsements?.some((e: Endorsement) => e.included)
  
  // Check optional coverages
  const hasUninsured = vehicle.uninsured_auto?.included
  const hasFamilyProtection = vehicle.family_protection?.included
  
  return !!(hasPhysicalDamage || hasEndorsements || hasUninsured || hasFamilyProtection)
}

// Normalize vehicle data to ensure all coverage objects exist
const normalizeVehicle = (vehicle: Partial<Vehicle>): Vehicle => {
  if (!vehicle) return vehicle as Vehicle
  
  return {
    ...vehicle,
    physical_damage_coverages: vehicle.physical_damage_coverages || [],
    liability: vehicle.liability || { ...defaultLiability },
    accident_benefits: vehicle.accident_benefits || { ...defaultAccidentBenefits },
    dcpd: vehicle.dcpd || { ...defaultDCPD },
    uninsured_auto: vehicle.uninsured_auto || { ...defaultUninsuredAuto },
    family_protection: vehicle.family_protection || { ...defaultFamilyProtection },
    endorsements: vehicle.endorsements || []
  } as Vehicle
}

// Initialize localVehicles with normalized data
localVehicles.value = props.modelValue.map(normalizeVehicle)

// Add new vehicle
const addVehicle = (): void => {
  editingVehicle.value = {
    id: generateId(),
    vin: '',
    year: new Date().getFullYear(),
    make: '',
    model: '',
    trim: '',
    vehicle_type: 'private_passenger',
    usage: 'pleasure',
    annual_kilometers: 12000,
    ownership: 'owned',
    physical_damage_coverages: [...defaultPhysicalDamageCoverages],
    liability: { ...defaultLiability },
    accident_benefits: { ...defaultAccidentBenefits },
    dcpd: { ...defaultDCPD },
    uninsured_auto: { ...defaultUninsuredAuto },
    family_protection: { ...defaultFamilyProtection },
    endorsements: JSON.parse(JSON.stringify(defaultEndorsements))
  }
  editingIndex.value = null
  dialogTab.value = 'details'
  showDialog.value = true
}

// Edit existing vehicle
const editVehicle = (index: number): void => {
  // Use normalizeVehicle to ensure all coverage objects exist
  const vehicle = normalizeVehicle({ ...localVehicles.value[index] })
  
  editingVehicle.value = vehicle
  editingIndex.value = index
  dialogTab.value = 'details'
  showDialog.value = true
}

// Save vehicle
const saveVehicle = (): void => {
  // Normalize the vehicle before saving
  const normalizedVehicle = normalizeVehicle({ ...editingVehicle.value })
  
  if (editingIndex.value !== null) {
    // Update existing vehicle
    localVehicles.value[editingIndex.value] = normalizedVehicle
  } else {
    // Add new vehicle
    localVehicles.value.push(normalizedVehicle)
  }
  
  emit('update:modelValue', localVehicles.value)
  
  // Reset dialog state
  showDialog.value = false
  editingVehicle.value = {}
  editingIndex.value = null
}

// Cancel edit
const cancelEdit = (): void => {
  showDialog.value = false
  editingVehicle.value = {}
  editingIndex.value = null
}

// Remove vehicle
const removeVehicle = (index: number): void => {
  if (confirm('Are you sure you want to remove this vehicle?')) {
    localVehicles.value.splice(index, 1)
    emit('update:modelValue', localVehicles.value)
  }
}

// Watch for external changes
watch(() => props.modelValue, (newVal: Vehicle[]) => {
  localVehicles.value = newVal.map(normalizeVehicle)
}, { deep: true })
</script>

<style scoped>
.text-mono {
  font-family: monospace;
  font-size: 0.875rem;
}
</style>
