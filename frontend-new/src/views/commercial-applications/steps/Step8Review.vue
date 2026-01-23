<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h5 mb-6">Review & Submit Application</h3>
        
        <v-alert
          type="info"
          variant="tonal"
          prominent
          class="mb-6"
        >
          <v-alert-title class="text-h6">Application Ready for Review</v-alert-title>
          <div class="mt-2">
            Please review all information below before submitting. You can go back to any step to make changes by clicking on the step in the navigation above.
          </div>
        </v-alert>

        <!-- Collapseable Review Sections -->

        <!-- Collapseable Review Sections -->
        <v-expansion-panels variant="accordion" class="mb-6">
          <!-- Step 1: Business Information -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <v-icon class="mr-2">mdi-office-building</v-icon>
              <span class="font-weight-bold">Step 1: Business Information</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row dense class="mt-2">
                <v-col cols="12"><h6 class="text-subtitle-2 mb-2">Broker Information</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Broker Name</div>
                  <div class="text-body-1">{{ localFormData.broker_info?.name || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">All-Risks Branch</div>
                  <div class="text-body-1">{{ localFormData.broker_info?.all_risks_branch || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Phone</div>
                  <div class="text-body-1">{{ localFormData.broker_info?.phone || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Email</div>
                  <div class="text-body-1">{{ localFormData.broker_info?.email || 'N/A' }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Insured Information</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Insured Name</div>
                  <div class="text-body-1 font-weight-medium">{{ localFormData.insured_info?.name || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Operating Name</div>
                  <div class="text-body-1">{{ localFormData.insured_info?.operating_name || 'N/A' }}</div>
                </v-col>
                <v-col cols="12">
                  <div class="text-caption text-grey">Mailing Address</div>
                  <div class="text-body-1">{{ formatAddress(localFormData.insured_info) }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Phone</div>
                  <div class="text-body-1">{{ localFormData.insured_info?.phone || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Email</div>
                  <div class="text-body-1">{{ localFormData.insured_info?.email || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Years in Business</div>
                  <div class="text-body-1">{{ localFormData.insured_info?.years_in_business || 'N/A' }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Policy Period</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Effective Date</div>
                  <div class="text-body-1 font-weight-medium">{{ formatDate(localFormData.policy_info?.effective_date) }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Expiry Date</div>
                  <div class="text-body-1 font-weight-medium">{{ formatDate(localFormData.policy_info?.expiry_date) }}</div>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- Step 2: Operations & Revenue -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <v-icon class="mr-2">mdi-hammer-wrench</v-icon>
              <span class="font-weight-bold">Step 2: Operations & Revenue</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row dense class="mt-2">
                <v-col cols="12"><h6 class="text-subtitle-2 mb-2">Revenue Breakdown</h6></v-col>
                <v-col cols="12" v-if="localFormData.operations?.revenue_breakdown?.length">
                  <v-table density="compact">
                    <thead>
                      <tr>
                        <th>Operation</th>
                        <th class="text-right">Revenue</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="(item, idx) in localFormData.operations.revenue_breakdown" :key="idx">
                        <td>{{ item.operation || '-' }}</td>
                        <td class="text-right">{{ item.revenue ? `$${Number(item.revenue).toLocaleString()}` : '-' }}</td>
                      </tr>
                    </tbody>
                  </v-table>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Subcontractors</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Subcontractors Hired</div>
                  <div class="text-body-1">{{ localFormData.operations?.subcontractors_hired || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Percentage Subcontracted</div>
                  <div class="text-body-1">{{ localFormData.operations?.percentage_subcontracted || 'N/A' }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Employees</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Full-Time</div>
                  <div class="text-h6">{{ localFormData.employees?.full_time || 0 }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Part-Time</div>
                  <div class="text-h6">{{ localFormData.employees?.part_time || 0 }}</div>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- Step 3: Insurance History -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <v-icon class="mr-2">mdi-shield-check</v-icon>
              <span class="font-weight-bold">Step 3: Insurance History</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row dense class="mt-2">
                <v-col cols="12"><h6 class="text-subtitle-2 mb-2">Current Policy</h6></v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Policy Type</div>
                  <div class="text-body-1">{{ localFormData.insurance_history?.policy?.policy_type || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Insurer</div>
                  <div class="text-body-1">{{ localFormData.insurance_history?.policy?.insurer || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Expiring Premium</div>
                  <div class="text-body-1">{{ localFormData.insurance_history?.policy?.expiring_premium || 'N/A' }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4" v-if="localFormData.insurance_history?.claims?.length"><v-divider /><h6 class="text-subtitle-2 my-2">Claims History</h6></v-col>
                <v-col cols="12" v-if="localFormData.insurance_history?.claims?.length">
                  <div class="text-body-2">{{ localFormData.insurance_history.claims.filter(c => c.date).length }} claim(s) reported</div>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- Step 4: Other Exposures -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <v-icon class="mr-2">mdi-alert-circle</v-icon>
              <span class="font-weight-bold">Step 4: Other Exposures</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row dense class="mt-2">
                <v-col cols="12"><h6 class="text-subtitle-2 mb-2">High Hazard Operations</h6></v-col>
                <v-col cols="12">
                  <template v-for="(value, key) in localFormData.high_hazard?.operations" :key="key">
                    <v-chip
                      v-if="value === true"
                      size="small"
                      class="mr-2 mb-2"
                      color="warning"
                    >
                      {{ formatHazardName(key) }}
                    </v-chip>
                  </template>
                  <div v-if="!hasAnyHazardOperations" class="text-body-2 text-grey">No high hazard operations selected</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Geographic Operations</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Operations in USA</div>
                  <div class="text-body-1">{{ localFormData.high_hazard?.has_usa_work || 'No' }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Foreign Operations</div>
                  <div class="text-body-1">{{ localFormData.high_hazard?.has_foreign_work || 'No' }}</div>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- Step 5: Location & Premises -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <v-icon class="mr-2">mdi-home-city</v-icon>
              <span class="font-weight-bold">Step 5: Location & Premises</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row dense class="mt-2">
                <v-col cols="12"><h6 class="text-subtitle-2 mb-2">Physical Address</h6></v-col>
                <v-col cols="12">
                  <div class="text-body-1">{{ formatPremisesAddress(localFormData.location) }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Building Information</h6></v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Year Built</div>
                  <div class="text-body-1">{{ localFormData.location?.construction?.year_built || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Square Footage</div>
                  <div class="text-body-1">{{ localFormData.location?.construction?.total_sq_ft?.toLocaleString() || 'N/A' }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Stories</div>
                  <div class="text-body-1">{{ localFormData.location?.construction?.stories || 'N/A' }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Fire Protection</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Sprinkler System</div>
                  <div class="text-body-1">{{ localFormData.location?.fire_protection?.has_sprinkler || 'No' }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Fire Alarm</div>
                  <div class="text-body-1">{{ localFormData.location?.fire_protection?.fire_alarm_type || 'N/A' }}</div>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- Step 6: Additional Parties -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <v-icon class="mr-2">mdi-account-multiple</v-icon>
              <span class="font-weight-bold">Step 6: Additional Parties</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row dense class="mt-2">
                <v-col cols="12"><h6 class="text-subtitle-2 mb-2">Lease Information</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">Is Tenant</div>
                  <div class="text-body-1">{{ localFormData.additional_parties?.is_tenant || 'No' }}</div>
                </v-col>
                <v-col cols="12" md="6" v-if="localFormData.additional_parties?.is_tenant === 'Yes'">
                  <div class="text-caption text-grey">Lease Reviewed</div>
                  <div class="text-body-1">{{ localFormData.additional_parties?.lease_reviewed || 'N/A' }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Additional Parties</h6></v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Mortgagees</div>
                  <div class="text-body-1">{{ countFilledParties(localFormData.additional_parties?.mortgagees) }} listed</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Loss Payees</div>
                  <div class="text-body-1">{{ countFilledParties(localFormData.additional_parties?.loss_payees) }} listed</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Additional Insureds</div>
                  <div class="text-body-1">{{ countFilledParties(localFormData.additional_parties?.additional_insureds) }} listed</div>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- Step 7: Coverage Schedule -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <v-icon class="mr-2">mdi-file-document-outline</v-icon>
              <span class="font-weight-bold">Step 7: Coverage Schedule</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row dense class="mt-2">
                <v-col cols="12"><h6 class="text-subtitle-2 mb-2">Property Coverage</h6></v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Building Limit</div>
                  <div class="text-body-1">{{ formatCurrency(localFormData.coverage?.property?.building_limit) }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Contents Total</div>
                  <div class="text-body-1">{{ formatCurrency(localFormData.coverage?.property?.contents_total) }}</div>
                </v-col>
                <v-col cols="12" md="4">
                  <div class="text-caption text-grey">Building Deductible</div>
                  <div class="text-body-1">{{ formatCurrency(localFormData.coverage?.property?.building_deductible) }}</div>
                </v-col>
                
                <v-col cols="12" class="mt-4"><v-divider /><h6 class="text-subtitle-2 my-2">Liability Coverage</h6></v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">CGL Limit</div>
                  <div class="text-body-1 font-weight-medium">{{ formatCurrency(localFormData.coverage?.liability?.cgl_limit) }}</div>
                </v-col>
                <v-col cols="12" md="6">
                  <div class="text-caption text-grey">CGL Deductible</div>
                  <div class="text-body-1">{{ formatCurrency(localFormData.coverage?.liability?.cgl_deductible) }}</div>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>
        </v-expansion-panels>

        <!-- Declaration Section -->
        <v-card class="mt-6 mb-4" elevation="3">
          <v-card-title class="bg-grey-lighten-2">
            <v-icon class="mr-2">mdi-pen</v-icon>
            Application Declaration
          </v-card-title>
          <v-card-text class="mt-4">
            <v-row>
              <!-- Auto-filled Broker Name -->
              <v-col cols="12" md="6">
                <v-text-field
                  :model-value="localFormData.broker_info?.name"
                  label="Broker Name"
                  variant="outlined"
                  density="comfortable"
                  readonly
                  bg-color="grey-lighten-4"
                  hint="Auto-filled from Step 1"
                  persistent-hint
                />
              </v-col>
              
              <!-- Applicant Name and Position -->
              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.declarations.applicant_name_position"
                  label="Applicant Name and Position *"
                  variant="outlined"
                  density="comfortable"
                  :rules="[rules.required]"
                  placeholder="e.g., John Smith, President"
                />
              </v-col>
              
              <!-- Risk Recommendation -->
              <v-col cols="12">
                <v-card variant="outlined" class="pa-4">
                  <div class="text-subtitle-2 mb-3">Do you recommend this risk in every respect? *</div>
                  <v-radio-group
                    v-model="localFormData.declarations.recommend_risk"
                    :rules="[rules.required]"
                    inline
                    hide-details="auto"
                  >
                    <v-radio label="Yes" value="Yes" />
                    <v-radio label="No" value="No" class="ml-4" />
                  </v-radio-group>
                </v-card>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <v-alert
          type="warning"
          variant="tonal"
          class="mt-6"
        >
          <v-alert-title>Important Notice</v-alert-title>
          <div class="mt-2">
            <ul class="pl-4">
              <li>By submitting this application, you confirm that all information provided is accurate and complete.</li>
              <li>Material misrepresentation may result in denial of coverage or policy cancellation.</li>
              <li>This application does not bind coverage. Coverage is subject to underwriting approval.</li>
              <li>A policy must be issued by the insurer before coverage is in effect.</li>
            </ul>
          </div>
        </v-alert>

        <v-alert
          type="success"
          variant="tonal"
          class="mt-4"
        >
          <v-alert-title>Ready to Submit</v-alert-title>
          <div class="mt-2">
            Click the "Submit Application" button below to submit your application for underwriting review. 
            You will receive confirmation once your application has been received.
          </div>
        </v-alert>
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const localFormData = ref({
  ...props.modelValue,
  declarations: props.modelValue.declarations || {
    applicant_name_position: '',
    recommend_risk: null
  }
})

// Watch for changes and emit
watch(localFormData, (newVal) => {
  emit('update:modelValue', newVal)
}, { deep: true })

// Validation rules
const rules = {
  required: (v) => !!v || 'This field is required'
}

// Formatting functions
const formatDate = (dateString) => {
  if (!dateString) return 'N/A'
  
  try {
    const date = new Date(dateString)
    return date.toLocaleDateString('en-CA', {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    })
  } catch (error) {
    return dateString
  }
}

const formatAddress = (addressObj) => {
  if (!addressObj) return 'N/A'
  
  const parts = [
    addressObj.mailing_address,
    addressObj.city,
    addressObj.province,
    addressObj.postal_code
  ].filter(Boolean)
  
  return parts.length > 0 ? parts.join(', ') : 'N/A'
}

const formatPremisesAddress = (locationObj) => {
  if (!locationObj) return 'N/A'
  
  const parts = [
    locationObj.physical_address,
    locationObj.city,
    locationObj.province,
    locationObj.postal_code
  ].filter(Boolean)
  
  return parts.length > 0 ? parts.join(', ') : 'N/A'
}

const formatCurrency = (value) => {
  if (!value || value === 0) return 'N/A'
  return `$${Number(value).toLocaleString()}`
}

const formatHazardName = (key) => {
  return key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())
}

const countFilledParties = (parties) => {
  if (!parties || !Array.isArray(parties)) return 0
  return parties.filter(p => p.name_address && p.name_address.trim()).length
}

const hasAnyHazardOperations = computed(() => {
  const hazards = localFormData.value.high_hazard?.operations
  if (!hazards) return false
  return Object.values(hazards).some(v => v === true)
})
</script>

<style scoped>
.v-expansion-panel-title {
  font-weight: 600;
}
</style>
