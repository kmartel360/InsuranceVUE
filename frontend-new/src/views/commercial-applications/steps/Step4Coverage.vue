<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Schedule of Coverage</h3>
      </v-col>

      <!-- PROPERTY -->
      <v-col cols="12">
        <h4 class="text-h6 mb-3">Property Coverage</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.property.building_limit"
                  label="Building"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.property.equipment_limit"
                  label="Equipment"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.property.stock_limit"
                  label="Stock"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.property.deductible"
                  label="Deductible"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.property.co_insurance"
                  label="Co-Insurance %"
                  variant="outlined"
                  density="compact"
                  suffix="%"
                  type="number"
                  min="0"
                  max="100"
                />
              </v-col>
              <v-col cols="12" md="8">
                <h5 class="text-subtitle-2 mb-2">Commercial Condo Unit Owners</h5>
                <v-row dense>
                  <v-col cols="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.property.condo_a"
                      label="Condo A"
                      variant="outlined"
                      density="compact"
                      prefix="$"
                      type="number"
                      min="0"
                    />
                  </v-col>
                  <v-col cols="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.property.condo_b"
                      label="Condo B"
                      variant="outlined"
                      density="compact"
                      prefix="$"
                      type="number"
                      min="0"
                    />
                  </v-col>
                  <v-col cols="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.property.condo_c"
                      label="Condo C"
                      variant="outlined"
                      density="compact"
                      prefix="$"
                      type="number"
                      min="0"
                    />
                  </v-col>
                </v-row>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- MULTI-PERIL -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Multi-Peril Coverage</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <h5 class="text-subtitle-1 mb-2">Contractor's Equipment Floater</h5>
                <v-alert type="info" density="compact" variant="tonal" class="mb-3">
                  Schedule of tools/equipment is required
                </v-alert>
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.cef_replacement_cost"
                  label="Replacement Cost"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.cef_rented"
                  label="Rented Equipment"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.cef_rental_charge"
                  label="Rental Charge"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.cef_loss_of_income"
                  label="Loss of Income"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Tool Floater</h5>
                <v-alert type="warning" density="compact" variant="tonal" class="mb-3">
                  Locked Vehicle Warranty must be added
                </v-alert>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.tool_floater_limit"
                  label="Tool Floater Limit"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Installation Floater</h5>
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.installation_any_one_project"
                  label="Any One Project"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.installation_in_transit"
                  label="In Transit"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.multi_peril.installation_any_other_location"
                  label="Any Other Location"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- BUSINESS INTERRUPTION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Business Interruption</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <h5 class="text-subtitle-1 mb-2">Profits - Actual Loss Sustained</h5>
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.business_interruption.profits_als"
                  label="Coverage Amount"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="8">
                <v-row dense>
                  <v-col cols="12">
                    <span class="text-caption">Include Ordinary Payroll</span>
                  </v-col>
                  <v-col cols="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.business_interruption.payroll_90_days"
                      label="90 Days"
                      variant="outlined"
                      density="compact"
                      prefix="$"
                      type="number"
                      min="0"
                    />
                  </v-col>
                  <v-col cols="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.business_interruption.payroll_180_days"
                      label="180 Days"
                      variant="outlined"
                      density="compact"
                      prefix="$"
                      type="number"
                      min="0"
                    />
                  </v-col>
                  <v-col cols="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.business_interruption.payroll_365_days"
                      label="365 Days"
                      variant="outlined"
                      density="compact"
                      prefix="$"
                      type="number"
                      min="0"
                    />
                  </v-col>
                </v-row>
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Off Premises Utilities</h5>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.business_interruption.off_premises_utilities"
                  label="Coverage Amount"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Contingent Recipient/Contributing Properties</h5>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.business_interruption.contingent_properties"
                  label="Coverage Amount"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Profits - Specified Limit</h5>
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.business_interruption.profits_sl_90"
                  label="90 Days"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.business_interruption.profits_sl_180"
                  label="180 Days"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.business_interruption.profits_sl_365"
                  label="365 Days"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- EQUIPMENT BREAKDOWN -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Equipment Breakdown</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-alert type="info" density="compact" variant="tonal">
              Quote Broadest Coverage Available
            </v-alert>
            <v-checkbox
              v-model="localFormData.coverage.equipment_breakdown.quote_requested"
              label="Request Equipment Breakdown Quote"
              density="compact"
              class="mt-3"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- CRIME COVERAGE -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Crime Coverage (Comprehensive 3D)</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.crime.section_1_employee_dishonesty_a"
                  label="Section 1: Employee Dishonesty Form A"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.crime.section_1_employee_dishonesty_b"
                  label="Section 1: Employee Dishonesty Form B"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.crime.section_2_loss_inside"
                  label="Section 2: Loss Inside Premises"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.crime.section_3_loss_outside"
                  label="Section 3: Loss Outside Premises"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.crime.section_4_money_orders"
                  label="Section 4: Money Orders & Counterfeit"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.crime.section_5_depositors_forgery"
                  label="Section 5: Depositor's Forgery"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.crime.social_engineering_fraud"
                  label="Social Engineering Fraud"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- CYBER/PRIVACY BREACH -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Cyber/Privacy Breach</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-alert type="info" density="compact" variant="tonal">
              Coverage for data breaches, cyber attacks, and privacy violations
            </v-alert>
            <v-checkbox
              v-model="localFormData.coverage.cyber.quote_requested"
              label="Request Cyber/Privacy Breach Quote"
              density="compact"
              class="mt-3"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- LEGAL ADVICE & LEGAL EXPENSE -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Legal Advice & Legal Expense</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-alert type="info" density="compact" variant="tonal">
              Coverage for legal consultation and defense costs
            </v-alert>
            <v-checkbox
              v-model="localFormData.coverage.legal.quote_requested"
              label="Request Legal Advice & Expense Quote"
              density="compact"
              class="mt-3"
            />
          </v-card-text>
        </v-card>
      </v-col>

      <!-- LIABILITY COVERAGE -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Liability Coverage</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <h5 class="text-subtitle-1 mb-2">Commercial General Liability (CGL) - Occurrence Form</h5>
              </v-col>
              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.coverage.liability.cgl_deductible_type"
                  label="Deductible Type"
                  variant="outlined"
                  density="compact"
                  :items="['PD Only', 'Combined']"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.cgl_deductible_amount"
                  label="Deductible Amount"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.products_completed_ops_aggregate"
                  label="Products/Completed Ops Aggregate"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.coverage.liability.broad_form_completed_ops"
                  label="Broad Form Completed Operations"
                  density="compact"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.tenants_legal_liability"
                  label="Tenant's Legal Liability"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Non-Owned Auto (SPF 6)</h5>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.non_owned_auto_limit"
                  label="Coverage Limit"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">SEF #94 - Damage to Hired Autos</h5>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.sef_94_limit"
                  label="Coverage Limit"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Contractor's Pollution Liability (CPL)</h5>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.cpl_limit"
                  label="Coverage Limit"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-1 mb-2">Umbrella Liability</h5>
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.umbrella_limit"
                  label="Umbrella Limit"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.coverage.liability.umbrella_sir"
                  label="Self-Insured Retention (SIR)"
                  variant="outlined"
                  density="compact"
                  prefix="$"
                  type="number"
                  min="0"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>
      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.coverage.non_owned_auto_required"
          label="Non-Owned Automobile Liability"
          variant="outlined"
          density="comfortable"
        />
      </v-col>
      <v-col cols="12" md="6">
        <v-checkbox
          v-model="localFormData.coverage.employers_liability_required"
          label="Employers Liability Limit"
          variant="outlined"
          density="comfortable"
          :items="employersLiabilityLimits"
        />
      </v-col>

      <!-- Cross Liability -->
      <v-col cols="12">
        <v-checkbox
          v-model="localFormData.coverage.cross_liability"
          label="Cross Liability and Severability of Interest"
          density="comfortable"
        />
      </v-col>

      <!-- Waiver of Subrogation -->
      <v-col cols="12">
        <v-checkbox
          v-model="localFormData.coverage.waiver_of_subrogation"
          label="Waiver of Subrogation"
          density="comfortable"
        />
      </v-col>

      <!-- Additional Insureds -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Additional Insureds</h3>
        <p class="text-caption text-grey mb-4">
          List all parties to be added as Additional Insureds
        </p>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <div v-if="localFormData.coverage.additional_insureds.length === 0" class="text-center py-4 text-grey">
              No additional insureds. Click "Add Additional Insured" to add one.
            </div>
            <v-row v-for="(insured, index) in localFormData.coverage.additional_insureds" :key="index" class="mb-4 pa-2 border rounded">
              <v-col cols="12" class="d-flex justify-space-between align-center pb-0">
                <h4 class="text-subtitle-2">Additional Insured #{{ index + 1 }}</h4>
                <v-btn
                  icon
                  size="x-small"
                  variant="text"
                  color="error"
                  @click="removeAdditionalInsured(index)"
                >
                  <v-icon>mdi-close</v-icon>
                </v-btn>
              </v-col>
              <v-col cols="12" md="8">
                <v-text-field
                  v-model="insured.name"
                  label="Name *"
                  variant="outlined"
                  density="compact"
                  placeholder="Company/Individual name"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-select
                  v-model="insured.relationship"
                  label="Relationship"
                  variant="outlined"
                  density="compact"
                  :items="relationshipTypes"
                />
              </v-col>
              <v-col cols="12">
                <v-textarea
                  v-model="insured.address"
                  label="Address"
                  variant="outlined"
                  density="compact"
                  rows="2"
                />
              </v-col>
            </v-row>
            <v-btn
              variant="outlined"
              color="primary"
              size="small"
              @click="addAdditionalInsured"
              class="mt-2"
            >
              <v-icon start>mdi-plus</v-icon>
              Add Additional Insured
            </v-btn>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- Special Requirements -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h3 class="text-h6 mb-4">Special Requirements & Remarks</h3>
      </v-col>

      <v-col cols="12">
        <v-textarea
          v-model="localFormData.coverage.special_requirements"
          label="Special Coverage Requirements"
          variant="outlined"
          rows="3"
          placeholder="Any special endorsements, exclusions, or coverage requirements..."
        />
      </v-col>

      <v-col cols="12">
        <v-alert
          type="info"
          variant="tonal"
          density="compact"
        >
          Coverage limits and options may vary based on underwriting guidelines. Final coverage will be subject to insurer approval.
        </v-alert>
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const form = ref(null)

const localFormData = ref({
  coverage: {
    property: {
      building_limit: 0,
      equipment_limit: 0,
      stock_limit: 0,
      deductible: 0,
      co_insurance: 90,
      condo_a: 0,
      condo_b: 0,
      condo_c: 0
    },
    multi_peril: {
      cef_replacement_cost: 0,
      cef_rented: 0,
      cef_rental_charge: 0,
      cef_loss_of_income: 0,
      tool_floater_limit: 0,
      installation_any_one_project: 0,
      installation_in_transit: 0,
      installation_any_other_location: 0
    },
    business_interruption: {
      profits_als: 0,
      payroll_90_days: 0,
      payroll_180_days: 0,
      payroll_365_days: 0,
      off_premises_utilities: 0,
      contingent_properties: 0,
      profits_sl_90: 0,
      profits_sl_180: 0,
      profits_sl_365: 0
    },
    equipment_breakdown: {
      quote_requested: false
    },
    crime: {
      section_1_employee_dishonesty_a: 0,
      section_1_employee_dishonesty_b: 0,
      section_2_loss_inside: 0,
      section_3_loss_outside: 0,
      section_4_money_orders: 0,
      section_5_depositors_forgery: 0,
      social_engineering_fraud: 0
    },
    cyber: {
      quote_requested: false
    },
    legal: {
      quote_requested: false
    },
    liability: {
      cgl_deductible_type: 'PD Only',
      cgl_deductible_amount: 0,
      products_completed_ops_aggregate: 0,
      broad_form_completed_ops: false,
      tenants_legal_liability: 0,
      non_owned_auto_limit: 0,
      sef_94_limit: 0,
      cpl_limit: 0,
      umbrella_limit: 0,
      umbrella_sir: 0
    }
  }
})

let isUpdatingFromParent = false

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  isUpdatingFromParent = true
  if (newVal?.coverage) {
    localFormData.value.coverage = {
      ...localFormData.value.coverage,
      ...newVal.coverage,
      property: {
        ...localFormData.value.coverage.property,
        ...(newVal.coverage.property || {})
      },
      multi_peril: {
        ...localFormData.value.coverage.multi_peril,
        ...(newVal.coverage.multi_peril || {})
      },
      business_interruption: {
        ...localFormData.value.coverage.business_interruption,
        ...(newVal.coverage.business_interruption || {})
      },
      equipment_breakdown: {
        ...localFormData.value.coverage.equipment_breakdown,
        ...(newVal.coverage.equipment_breakdown || {})
      },
      crime: {
        ...localFormData.value.coverage.crime,
        ...(newVal.coverage.crime || {})
      },
      cyber: {
        ...localFormData.value.coverage.cyber,
        ...(newVal.coverage.cyber || {})
      },
      legal: {
        ...localFormData.value.coverage.legal,
        ...(newVal.coverage.legal || {})
      },
      liability: {
        ...localFormData.value.coverage.liability,
        ...(newVal.coverage.liability || {})
      }
    }
  }
  setTimeout(() => {
    isUpdatingFromParent = false
  }, 0)
}, { immediate: true })

// Emit changes to parent
watch(localFormData, (newVal) => {
  if (!isUpdatingFromParent) {
    emit('update:modelValue', newVal)
  }
}, { deep: true })

async function validate() {
  const { valid } = await form.value.validate()
  return valid
}

defineExpose({
  validate
})
</script>

