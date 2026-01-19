<template>
  <v-container>
    <v-row>
      <v-col cols="12">
        <h3 class="text-h5 mb-6">Review & Submit Application</h3>
        
        <v-alert
          type="success"
          variant="tonal"
          prominent
          class="mb-6"
        >
          <v-alert-title class="text-h6">Application Ready for Review</v-alert-title>
          <div class="mt-2">
            Please review all information below before submitting. You can go back to any step to make changes by clicking on the step in the navigation above.
          </div>
        </v-alert>

        <!-- Business Information Summary -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-primary text-white">
            <v-icon class="mr-2">mdi-office-building</v-icon>
            Step 1: Business Information
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Named Insured</div>
                <div class="text-body-1 font-weight-medium">
                  {{ formData.insured_info?.name || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Business Type</div>
                <div class="text-body-1">
                  {{ formData.insured_info?.business_type || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Phone</div>
                <div class="text-body-1">
                  {{ formData.insured_info?.phone || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Email</div>
                <div class="text-body-1">
                  {{ formData.insured_info?.email || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12">
                <div class="text-caption text-grey">Address</div>
                <div class="text-body-1">
                  {{ formatAddress(formData.insured_info) }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Years in Business</div>
                <div class="text-body-1">
                  {{ formData.insured_info?.years_in_business || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">WSIB #</div>
                <div class="text-body-1">
                  {{ formData.insured_info?.wsib_number || 'N/A' }}
                </div>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <!-- Policy Period -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-primary text-white">
            <v-icon class="mr-2">mdi-calendar-range</v-icon>
            Policy Period
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Effective Date</div>
                <div class="text-body-1 font-weight-medium">
                  {{ formatDate(formData.policy_info?.effective_date) }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Expiry Date</div>
                <div class="text-body-1 font-weight-medium">
                  {{ formatDate(formData.policy_info?.expiry_date) }}
                </div>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <!-- Operations Summary -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-primary text-white">
            <v-icon class="mr-2">mdi-hammer-wrench</v-icon>
            Step 2: Operations & History
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12">
                <div class="text-caption text-grey">Operations Description</div>
                <div class="text-body-1">
                  {{ formData.operations?.description || 'Not provided' }}
                </div>
              </v-col>
              <v-col cols="12" md="4" v-if="formData.operations?.percentage_new_work">
                <div class="text-caption text-grey">% New Work</div>
                <div class="text-body-1">{{ formData.operations.percentage_new_work }}%</div>
              </v-col>
              <v-col cols="12" md="4" v-if="formData.operations?.percentage_repair">
                <div class="text-caption text-grey">% Repair Work</div>
                <div class="text-body-1">{{ formData.operations.percentage_repair }}%</div>
              </v-col>
              <v-col cols="12" md="4" v-if="formData.operations?.percentage_subcontracted">
                <div class="text-caption text-grey">% Subcontracted</div>
                <div class="text-body-1">{{ formData.operations.percentage_subcontracted }}%</div>
              </v-col>
              <v-col cols="12" v-if="formData.operations?.revenue_breakdown?.length">
                <div class="text-caption text-grey mb-2">Revenue Breakdown</div>
                <v-chip
                  v-for="(rev, idx) in formData.operations.revenue_breakdown"
                  :key="idx"
                  size="small"
                  class="mr-2 mb-2"
                  color="primary"
                  variant="outlined"
                >
                  {{ rev.classification }}: ${{ Number(rev.amount).toLocaleString() }}
                </v-chip>
              </v-col>
              <v-col cols="12" v-if="formData.operations?.loss_history?.length">
                <div class="text-caption text-grey">Loss History</div>
                <div class="text-body-2">
                  {{ formData.operations.loss_history.length }} claim(s) reported
                </div>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <!-- Premises & Vehicles Summary -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-primary text-white">
            <v-icon class="mr-2">mdi-home-city</v-icon>
            Step 3: Premises & Vehicles
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12">
                <div class="text-caption text-grey">Business Location</div>
                <div class="text-body-1">
                  {{ formData.premises?.has_business_location === 'yes' ? 'Yes' : 'No fixed location' }}
                </div>
              </v-col>
              <v-col cols="12" v-if="formData.premises?.has_business_location === 'yes'">
                <div class="text-caption text-grey">Premises Address</div>
                <div class="text-body-1">
                  {{ formatAddress(formData.premises) }}
                </div>
              </v-col>
              <v-col cols="12" md="6" v-if="formData.premises?.ownership">
                <div class="text-caption text-grey">Ownership</div>
                <div class="text-body-1">{{ formData.premises.ownership }}</div>
              </v-col>
              <v-col cols="12" md="6" v-if="formData.premises?.building_value">
                <div class="text-caption text-grey">Building Value</div>
                <div class="text-body-1">${{ Number(formData.premises.building_value).toLocaleString() }}</div>
              </v-col>
              <v-col cols="12">
                <div class="text-caption text-grey">Vehicles</div>
                <div class="text-body-1">
                  {{ formData.vehicles?.length || 0 }} vehicle(s) listed
                </div>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <!-- Coverage Summary -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-primary text-white">
            <v-icon class="mr-2">mdi-shield-check</v-icon>
            Step 4: Coverage Details
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">General Aggregate</div>
                <div class="text-body-1 font-weight-medium">
                  {{ formData.coverage?.general_aggregate || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Per Occurrence</div>
                <div class="text-body-1 font-weight-medium">
                  {{ formData.coverage?.per_occurrence || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Deductible</div>
                <div class="text-body-1">
                  {{ formData.coverage?.deductible || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Additional Insureds</div>
                <div class="text-body-1">
                  {{ formData.coverage?.additional_insureds?.length || 0 }} listed
                </div>
              </v-col>
              <v-col cols="12" v-if="formData.coverage?.tenants_legal_liability_required">
                <v-chip size="small" color="info" class="mr-2">Tenant's Legal Liability</v-chip>
              </v-col>
              <v-col cols="12" v-if="formData.coverage?.non_owned_auto_required">
                <v-chip size="small" color="info" class="mr-2">Non-Owned Auto</v-chip>
              </v-col>
              <v-col cols="12" v-if="formData.coverage?.employers_liability_required">
                <v-chip size="small" color="info" class="mr-2">Employers Liability</v-chip>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <!-- Employees Summary -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-primary text-white">
            <v-icon class="mr-2">mdi-account-group</v-icon>
            Step 5: Employees & Payroll
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12" md="4">
                <div class="text-caption text-grey">Full-Time</div>
                <div class="text-h6">{{ formData.employees?.full_time || 0 }}</div>
              </v-col>
              <v-col cols="12" md="4">
                <div class="text-caption text-grey">Part-Time</div>
                <div class="text-h6">{{ formData.employees?.part_time || 0 }}</div>
              </v-col>
              <v-col cols="12" md="4">
                <div class="text-caption text-grey">Seasonal</div>
                <div class="text-h6">{{ formData.employees?.seasonal || 0 }}</div>
              </v-col>
              <v-col cols="12" v-if="formData.employees?.payroll_breakdown?.length">
                <div class="text-caption text-grey mb-2">Payroll Entries</div>
                <div class="text-body-2">
                  {{ formData.employees.payroll_breakdown.length }} classification(s) with total payroll: 
                  ${{ calculateTotalPayroll(formData.employees.payroll_breakdown).toLocaleString() }}
                </div>
              </v-col>
              <v-col cols="12" md="6" v-if="formData.employees?.wsib_account_number">
                <div class="text-caption text-grey">WSIB Account</div>
                <div class="text-body-1">{{ formData.employees.wsib_account_number }}</div>
              </v-col>
              <v-col cols="12" md="6" v-if="formData.employees?.has_safety_program">
                <v-chip size="small" color="success">Safety Program in Place</v-chip>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <!-- Additional Information Summary -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-primary text-white">
            <v-icon class="mr-2">mdi-file-document-multiple</v-icon>
            Step 6: Additional Information
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Certificate Holders</div>
                <div class="text-body-1">
                  {{ formData.certificate_holders?.length || 0 }} listed
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Mortgagees</div>
                <div class="text-body-1">
                  {{ formData.mortgagees?.length || 0 }} listed
                </div>
              </v-col>
              <v-col cols="12" v-if="formData.prior_insurance?.had_prior_coverage === 'yes'">
                <div class="text-caption text-grey">Prior Insurer</div>
                <div class="text-body-1">
                  {{ formData.prior_insurance.prior_insurer || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" v-if="formData.declarations?.applicant_name">
                <v-divider class="my-2" />
                <div class="text-caption text-grey">Signed By</div>
                <div class="text-body-1 font-weight-medium">
                  {{ formData.declarations.applicant_name }} - {{ formData.declarations.applicant_title }}
                </div>
                <div class="text-body-2 text-grey">
                  {{ formatDate(formData.declarations.signature_date) }}
                </div>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>

        <!-- Broker Information -->
        <v-card class="mb-4" elevation="2">
          <v-card-title class="bg-grey-lighten-4">
            <v-icon class="mr-2">mdi-account-tie</v-icon>
            Broker Information
          </v-card-title>
          <v-card-text>
            <v-row dense>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Broker</div>
                <div class="text-body-1">
                  {{ formData.broker_info?.name || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Contact Person</div>
                <div class="text-body-1">
                  {{ formData.broker_info?.contact_person || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Phone</div>
                <div class="text-body-1">
                  {{ formData.broker_info?.phone || 'N/A' }}
                </div>
              </v-col>
              <v-col cols="12" md="6">
                <div class="text-caption text-grey">Email</div>
                <div class="text-body-1">
                  {{ formData.broker_info?.email || 'N/A' }}
                </div>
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
  </v-container>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  formData: {
    type: Object,
    required: true
  },
  client: {
    type: Object,
    default: null
  }
})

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
    addressObj.mailing_address || addressObj.address,
    addressObj.city,
    addressObj.province,
    addressObj.postal_code
  ].filter(Boolean)
  
  return parts.length > 0 ? parts.join(', ') : 'N/A'
}

const calculateTotalPayroll = (breakdown) => {
  if (!breakdown || !Array.isArray(breakdown)) return 0
  return breakdown.reduce((sum, item) => sum + (Number(item.annual_payroll) || 0), 0)
}
</script>

<style scoped>
.v-card-title {
  font-weight: 600;
  font-size: 1.1rem;
}
</style>
