<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Schedule of Coverage</h3>
        <p class="text-body-2 text-grey mb-4">
          Complete all applicable coverage sections. Leave blank if coverage is not required.
        </p>
      </v-col>

      <!-- SECTION 1: PROPERTY COVERAGE -->
      <v-col cols="12">
        <v-expansion-panels variant="accordion" class="mb-4">
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">1. Property Coverage</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- Coverage Options Checkboxes -->
                <v-col cols="12">
                  <h5 class="text-subtitle-1 mb-3">Coverage Options</h5>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.broad_form_all_risk"
                    label="Building, Equipment and Stock - Broad Form/All Risk"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.named_perils"
                    label="Building, Equipment and Stock - Named Perils/Fire & EC"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.actual_cash_value"
                    label="Actual Cash Value (Replacement Cost Less Depreciation)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.replacement_cost"
                    label="Replacement Cost (Excluding Stock)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.delete_same_site_clause"
                    label="Delete Same Site/Adjacent Site Clause (Building)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.sewer_backup"
                    label="Sewer Back-Up"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.flood"
                    label="Flood"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.earthquake"
                    label="Earthquake"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.blanket_coverage"
                    label="Blanket Coverage Required"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.stated_amount_waiver"
                    label="Stated Amount/Waiver of Co-Insurance"
                    density="compact"
                    hint="Deletes the co-insurance clause. Insured must insure to value and sign a Statement of Values every year."
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.bylaws"
                    label="By-Laws (Building)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.property.extension_endorsement"
                    label="Extension Endorsement – Include Broadest Extensions"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <!-- Building Coverage -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Building</h6>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.property.building_coverage"
                    label="Building"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.building_deductible"
                    label="Building Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.building_coinsurance"
                    label="Building Co-Insurance"
                    variant="outlined"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.building_limit"
                    label="Building Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <!-- Contents Coverage -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Contents</h6>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.property.contents_coverage"
                    label="Contents"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.contents_deductible"
                    label="Contents Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="9">
                  <p class="text-caption text-grey">Split of Content Limit:</p>
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.contents_total"
                    label="Total"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.equipment_limit"
                    label="Equipment"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.tenants_improvements_limit"
                    label="Tenants Improvements"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-text-field
                    v-model="localFormData.coverage.property.stock_acv_limit"
                    label="Stock ACV"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.property.customers_goods_limit"
                    label="Customer's Goods Bailies"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <!-- Commercial Condominium Unit Owners -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Commercial Condominium Unit Owners</h6>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.property.condo_coverage"
                    label="Commercial Condominium Unit Owners"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="9">
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.property.condo_a_deductible"
                    label="Coverage A – Contingent Condominium Unit - Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.property.condo_a_limit"
                    label="Coverage A – Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.property.condo_b_deductible"
                    label="Coverage B – Loss Assessments - Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.property.condo_b_limit"
                    label="Coverage B – Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.property.condo_c_deductible"
                    label="Coverage C – Betterments & Improvements - Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.property.condo_c_limit"
                    label="Coverage C – Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <!-- Electronic Data Processing Systems -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Electronic Data Processing Systems</h6>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.property.edp_coverage"
                    label="Electronic Data Processing Systems (Including Breakdown Coverage)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.edp_deductible"
                    label="EDP Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.edp_limit"
                    label="EDP Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.property.off_premises_laptops"
                    label="Coverage Required For Off Premises Laptops"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.property.number_of_laptops"
                    label="Number of Laptops"
                    variant="outlined"
                    density="compact"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.laptop_value"
                    label="Value of Laptop(s) – Included in above Equipment Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <!-- Sign Floater -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Sign Floater</h6>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.property.sign_floater"
                    label="Sign Floater"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.sign_floater_deductible"
                    label="Sign Floater Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.property.sign_floater_limit"
                    label="Sign Floater Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 2: MULTI-PERIL COVERAGE -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">2. Multi-Peril Coverage</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- Contractor's Equipment Floater -->
                <v-col cols="12">
                  <h5 class="text-subtitle-1 mb-3">Contractor's Equipment Floater (CEF)</h5>
                  <p class="text-caption text-grey mb-3">
                    Schedule Required if Binding. RC typically available on items 5 years old & newer.
                  </p>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.cef_coverage"
                    label="Contractor's Equipment Floater"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.cef_rc"
                    label="RC (Items 5 years old & newer)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.cef_deductible"
                    label="CEF Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.cef_limit"
                    label="CEF Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <!-- CEF Extensions -->
                <v-col cols="12">
                  <p class="text-caption mt-4 mb-2">CEF Extensions:</p>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.rented_borrowed_equipment"
                    label="Rented/Borrowed Equipment Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.rented_borrowed_equipment_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.rental_charge_reimbursement"
                    label="Rental Charge Re-Imbursement for Substitutes"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.rental_charge_reimbursement_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.contractors_loss_income"
                    label="Contractors Loss of Income"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.contractors_loss_income_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.permission_rent_loan"
                    label="Permission to Rent/Loan Insured's Equipment to Other Contractors"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <!-- Tool Floater -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Tool Floater</h6>
                  <p class="text-caption text-grey mb-3">
                    RC typically available on items 3 years old & newer. Some wordings subject to Locked Vehicle Warranty.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.tool_floater"
                    label="Tool Floater"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.tf_under_deductible"
                    label="Tools ≤ $1,000 - Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.tf_under_limit"
                    label="Tools ≤ $1,000 - Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.tf_over_deductible"
                    label="Tools > $1,000 - Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.tf_over_limit"
                    label="Tools > $1,000 - Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>

                <!-- Installation Floater -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Installation Floater</h6>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.multi_peril.installation_floater"
                    label="Installation Floater"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="9">
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.installation_project_deductible"
                    label="Project Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.installation_project_limit"
                    label="Any One Project Site"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.installation_transit_limit"
                    label="Transit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.multi_peril.installation_other_limit"
                    label="Any Other Location"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 3: BUSINESS INTERRUPTION -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">3. Business Interruption</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- ALS (Actual Loss Sustained) Section -->
                <v-col cols="12">
                  <h5 class="text-subtitle-1 mb-3">ALS (Actual Loss Sustained)</h5>
                  <p class="text-caption text-grey mb-3">
                    Covers Standing Charges (fixed expenses) and Lost Profit. Not subject to Limit or Co-Insurance. 
                    Available on preferred classes with stable annual sales.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_profits"
                    label="Profits - Actual Loss Sustained"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_12_months"
                    label="12 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_18_months"
                    label="18 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_24_months"
                    label="24 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_include_ordinary_payroll"
                    label="Include Ordinary Payroll"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_payroll_90_days"
                    label="90 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_payroll_180_days"
                    label="180 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="5">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_off_premises_utilities"
                    label="Off Premises Services/Utilities Interruption Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.als_off_premises_utilities_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12">
                  <p class="text-caption text-grey">Covers loss resulting from the necessary interruption of business caused by damage to off premises utilities. Limit is typically $25,000 or $50,000, however, higher limit can be requested.</p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_contingent_recipient"
                    label="Contingent Loss of Income - Recipient Properties"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.als_contingent_recipient_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12">
                  <p class="text-caption text-grey">Limit is typically $25,000 or $50,000, however, higher limit can be requested.</p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.als_contingent_contributing"
                    label="Contingent Loss of Income - Contributing Properties"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.als_contingent_contributing_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12">
                  <p class="text-caption text-grey">Limit is typically $25,000 or $50,000, however, higher limit can be requested.</p>
                </v-col>

                <!-- Profits - Specified Limit Section -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h5 class="text-subtitle-1 mb-3">Profits - Specified Limit</h5>
                  <p class="text-caption text-grey mb-3">
                    Covers Standing Charges and Lost Profit. Profits Worksheet required. 
                    Limit = Standing Charges + Net Profit. Subject to 100% Co-Insurance.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_profits"
                    label="Profits - Specified Limit"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_12_months"
                    label="12 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_18_months"
                    label="18 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_24_months"
                    label="24 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.specified_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_include_ordinary_payroll"
                    label="Include Ordinary Payroll"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_payroll_90_days"
                    label="90 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.specified_payroll_90_days_limit"
                    label="90 Days Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_payroll_180_days"
                    label="180 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.specified_payroll_180_days_limit"
                    label="180 Days Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="1">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_off_premises_utilities"
                    label="Off Premises Services/Utilities Interruption Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.specified_off_premises_utilities_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_contingent_contributing"
                    label="Contingent Loss of Income - Contributing Properties"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.specified_contingent_contributing_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_gross_rent"
                    label="Gross Rent or Rental Value"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.specified_gross_rent_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.business_interruption.specified_extra_expense"
                    label="Extra Expense - 100% Payable in 1st Month"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.coverage.business_interruption.specified_extra_expense_limit"
                    label="Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                </v-col>

                  <v-col cols="12" md="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.business_interruption.specified_off_premises_utilities"
                      label="Off Premises Utilities Interruption"
                      variant="outlined"
                      density="comfortable"
                      prefix="$"
                      type="number"
                      placeholder="25000 or 50000"
                    />
                  </v-col>

                  <v-col cols="12" md="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.business_interruption.specified_contingent_recipient"
                      label="Contingent - Recipient Properties"
                      variant="outlined"
                      density="comfortable"
                      prefix="$"
                      type="number"
                      placeholder="25000 or 50000"
                    />
                  </v-col>

                  <v-col cols="12" md="4">
                    <v-text-field
                      v-model.number="localFormData.coverage.business_interruption.specified_contingent_contributing"
                      label="Contingent - Contributing Properties"
                      variant="outlined"
                      density="comfortable"
                      prefix="$"
                      type="number"
                      placeholder="25000 or 50000"
                    />
                  </v-col>
               

                <!-- Additional BI Coverages -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Additional Business Interruption Coverages</h6>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.business_interruption.gross_rent_limit"
                    label="Gross Rent or Rental Value"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                    hint="100% Co-Insurance"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.business_interruption.extra_expense_limit"
                    label="Extra Expense (100% in 1st Month)"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                    hint="Can be in addition to or instead of Profits"
                    persistent-hint
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 4: EQUIPMENT BREAKDOWN -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">4. Equipment Breakdown (Boiler & Machinery)</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <v-col cols="12">
                  <p class="text-caption text-grey mb-3">
                    Covers damage by perils excluded under property wordings (explosion, overheating, cracking, 
                    electric arcing, power surge, mechanical breakdown). Includes pressure vessels, electrical equipment, 
                    electronic equipment, mechanical equipment, A/C, refrigeration, and production machinery.
                  </p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.equipment_breakdown.quote_broadest_coverage"
                    label="Equipment Breakdown - Quote Broadest Coverage"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.equipment_breakdown.include_production_machinery"
                    label="Include Production Machinery"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.equipment_breakdown.bi_follow_forms"
                    label="Business Interruption Follow Forms"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.equipment_breakdown.deductible"
                    label="Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.equipment_breakdown.limit"
                    label="Limit (Must match property limits)"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 5: CRIME COVERAGE -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">5. Crime Coverage (Comprehensive 3D)</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- Comprehensive 3D Header -->
                <v-col cols="12">
                  <h6 class="text-subtitle-2 mb-3">Comprehensive 3D</h6>
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.crime.comprehensive_3d"
                    label="Comprehensive 3D - Includes:"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="8">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.crime.form_a"
                    label="Form A - One limit applies per loss, regardless of number of employees involved"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.crime.form_b"
                    label="Form B - Limit is per Employee"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.crime.third_party_client_extension"
                    label="Third Party/Client Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <!-- Section 1: Employee Dishonesty -->
                <v-col cols="12">
                  <h6 class="text-subtitle-2 mb-3">Section #1 - Employee Dishonesty</h6>
                  <p class="text-caption text-grey mb-3">
                    Indemnity if employee(s) commit fraudulent or dishonest acts against the Insured.
                  </p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-select
                    v-model="localFormData.coverage.crime.employee_dishonesty_form"
                    label="Form Type"
                    variant="outlined"
                    density="comfortable"
                    :items="[
                      { title: 'Form A - Per Loss', value: 'A' },
                      { title: 'Form B - Per Employee', value: 'B' }
                    ]"
                    hint="Form A: one limit per loss. Form B: limit per employee"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_1_deductible"
                    label="Section #1 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_1_employee_dishonesty"
                    label="Section #1 Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.third_party_client_extension"
                    label="Third Party/Client Extension"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                    hint="Employee steals from client/customer"
                    persistent-hint
                  />
                </v-col>

                <!-- Section 2: Loss Inside -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Section #2 - Loss Inside the Premises</h6>
                  <p class="text-caption text-grey mb-3">
                    Money & securities from premises/banking. Other property by robbery or safe burglary.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_2_deductible"
                    label="Section #2 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_2_loss_inside"
                    label="Section #2 Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <!-- Section 3: Loss Outside -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Section #3 - Loss Outside the Premises</h6>
                  <p class="text-caption text-grey mb-3">
                    Money & securities outside premises or in custodian's home.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_3_deductible"
                    label="Section #3 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_3_loss_outside"
                    label="Section #3 Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <!-- Section 4: Money Orders -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Section #4 - Money Orders & Counterfeit Currency</h6>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_4_deductible"
                    label="Section #4 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_4_money_orders"
                    label="Section #4 Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <!-- Section 5: Forgery -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Section #5 - Depositor's Forgery</h6>
                  <p class="text-caption text-grey mb-3">
                    Loss through forgery or alteration of cheques, drafts, etc.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_5_deductible"
                    label="Section #5 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.section_5_depositors_forgery"
                    label="Section #5 Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <!-- Social Engineering Fraud -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Social Engineering Fraud</h6>
                  <p class="text-caption text-grey mb-3">
                    Covers loss from fraudulent manipulation exploiting human weakness. Select insurers only.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.social_engineering_deductible"
                    label="Social Engineering Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.crime.social_engineering_fraud"
                    label="Social Engineering Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 6: LIABILITY COVERAGE -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">6. Liability Coverage</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- Commercial General Liability -->
                <v-col cols="12">
                  <h5 class="text-subtitle-1 mb-3">Commercial General Liability (Occurrence Form)</h5>
                  <p class="text-caption text-grey mb-3">
                    Covers negligence causing bodily injury or property damage to third party. 
                    Covers premises, operations, products, and completed operations.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.cgl_occurrence_form"
                    label="Commercial General Liability (Occurrence Form)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.property_damage_only"
                    label="Property Damage Only"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.combined_pd_bi"
                    label="Combined Property Damage & Bodily Injury"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.cgl_deductible"
                    label="CGL Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.cgl_limit"
                    label="CGL Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <!-- Standard Extensions Info -->
                <v-col cols="12">
                  <v-card variant="outlined" color="info-lighten-5" class="mt-4">
                    <v-card-text>
                      <h6 class="text-subtitle-2 mb-2">Standard CGL Extensions (Typically Included)</h6>
                      <p class="text-caption text-grey">(Company wordings vary, however, typical standard/included extensions are as follows):</p>
                      <v-row dense class="mt-2">
                        <v-col cols="12" md="6">
                          <ul class="text-caption">
                            <li>15 Days Notice of Cancellation by Insurer</li>
                            <li>Personal Injury (ie libel, slander, false arrest of a third party)</li>
                            <li>Advertising Injury (ie copyright infringement, misappropriation of advertising ideas)</li>
                            <li>Medical Payments</li>
                            <li>Employees & Volunteers as Insureds Tenant's Legal Liability</li>
                            <li>Broad Form Property Damage</li>
                            <li>Broad Form Automobile (Covers attached machinery, unlicensed vehicles)</li>
                            <li>Occurrence Basis Property Damage Host Liquor Liability</li>
                          </ul>
                        </v-col>
                        <v-col cols="12" md="6">
                          <ul class="text-caption">
                            <li>Blanket Written Contractual</li>
                            <li>Non Owned Watercraft (Less than 8 Metres)</li>
                            <li>Contingent Employer's Liability</li>
                            <li>Cross Liability, Severability of Insureds</li>
                            <li>Owner and Contractor Protective</li>
                          </ul>
                        </v-col>
                      </v-row>
                    </v-card-text>
                  </v-card>
                </v-col>

                <!-- Tenant's Legal Liability -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Tenant's Legal Liability</h6>
                  <p class="text-caption text-grey mb-2">
                    Covers legal liability for damage to space the Insured is occupying as a tenant. 
                    Negligence of the Insured must be established. Limit must reflect the same value that 
                    it would cost to rebuild the space the Insured is occupying.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.tenants_legal_sq_footage"
                    label="Square Footage Occupied by Insured as Tenant"
                    variant="outlined"
                    density="compact"
                    type="number"
                    suffix="sq ft"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.liability.tenants_legal_deductible"
                    label="Tenant's Legal Liability Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.coverage.liability.tenants_legal_limit"
                    label="Tenant's Legal Liability Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>

                <!-- Non-Owned Automobile Section -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Non-Owned Automobile (SPF 6) - Must be specifically requested below</h6>
                </v-col>

                <!-- Extensions to Request -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Extensions that must be specifically requested:</h6>
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.notice_30_days"
                    label="30 Days Notice of Cancellation by Insurer"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.notice_60_days"
                    label="60 Days Notice of Cancellation by Insurer"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.hold_harmless_clause"
                    label="Hold Harmless Clause - In favour of"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="localFormData.coverage.liability.hold_harmless_in_favour_of"
                    label="Entity Name"
                    variant="outlined"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.waiver_of_subrogation"
                    label="Waiver of Subrogation - In favour of"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="localFormData.coverage.liability.waiver_subrogation_in_favour_of"
                    label="Entity Name"
                    variant="outlined"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.employers_bodily_injury"
                    label="Employers' Bodily Injury"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.voluntary_compensation"
                    label="Voluntary Compensation for Employees"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.employee_benefits_eo"
                    label="Employee Benefits E&O"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <!-- Crane/Hoist Operators Liability -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Crane/Hoist Operators Liability (Also referred to as Rigger's/Hook Liability)</h6>
                  <p class="text-caption text-grey mb-3">
                    Removes the CCC exclusion and protects a contractor for liability for damage to property of others, 
                    while such property is being moved/lifted with a crane, hoist, or other similar equipment.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.crane_hoist_liability"
                    label="Crane/Hoist Operators Liability"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_expected_jobs"
                    label="Number of Expected Jobs per Year"
                    variant="outlined"
                    density="compact"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_average_lift"
                    label="Average Amount of Lift $"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_maximum_lift"
                    label="Maximum Amount of Lift $"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_required_limit"
                    label="Required Limit $"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <!-- Additional Extensions -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.xcu_removal"
                    label="Removal of XCU Exclusion (Explosion, Collapse, Underground)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.rip_and_tear"
                    label="Rip & Tear"
                    density="compact"
                    hint="Covers labour costs to remove/replace building materials installed and deemed defective"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.broad_form_completed_ops"
                    label="Broad Form Completed Operations"
                    density="compact"
                    hint="Only the faulty portion of the Insured's work is excluded, not all of the work"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.limited_pollution"
                    label="Limited Pollution Liability/Sudden & Accidental"
                    density="compact"
                    hint="Covers unexpected/unintentional discharge detected and reported within 120 hours"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <!-- Non-Owned Automobile -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.non_owned_auto"
                    label="Non-Owned Automobile Liability (SPF 6)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.noa_deductible"
                    label="NOA Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.noa_limit"
                    label="NOA Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.sef94"
                    label="SEF #94 - All Perils - Damage to Hired Autos"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.sef94_deductible"
                    label="SEF94 Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.sef94_limit"
                    label="SEF94 Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.contractors_pollution"
                    label="Contractor's Pollution Liability (CPL) - Separate Application Required"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.cpl_deductible"
                    label="CPL Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.cpl_limit"
                    label="CPL Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.umbrella_liability"
                    label="Umbrella Liability - Separate Application Required"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.umbrella_sir"
                    label="Umbrella SIR"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.umbrella_limit"
                    label="Umbrella Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.employers_bodily_injury"
                    label="Employers' Bodily Injury"
                    density="compact"
                    hint="For employees not subject to WSIB"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.voluntary_compensation"
                    label="Voluntary Compensation for Employees"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.coverage.liability.employee_benefits_eo"
                    label="Employee Benefits E&O"
                    density="compact"
                  />
                </v-col>

                <!-- Crane/Hoist Operators Liability -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Crane/Hoist Operators Liability (Rigger's/Hook Liability)</h6>
                  <p class="text-caption text-grey mb-3">
                    Removes CCC exclusion. Protects contractor for damage while lifting property with crane/hoist.
                  </p>
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_expected_jobs"
                    label="Expected Jobs per Year"
                    variant="outlined"
                    density="comfortable"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_average_lift"
                    label="Average Amount of Lift"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_maximum_lift"
                    label="Maximum Amount of Lift"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.crane_required_limit"
                    label="Required Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <!-- Additional Extensions -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Additional Extensions</h6>
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.xcu_removal_deductible"
                    label="XCU Removal - Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                    hint="Explosion, Collapse, Underground"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.xcu_removal_limit"
                    label="XCU Removal - Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>


                <v-col cols="12">
                  <v-card variant="outlined" color="grey-lighten-4">
                    <v-card-text>
                      <p class="text-caption mb-2">Subject to:</p>
                      <ul class="text-caption">
                        <li>SEF #96 - Contractual Liability Extension</li>
                        <li>SEF #99 - Long Term Leased Vehicle Exclusion</li>
                        <li>OEF 98B - Reduction of Coverage for Lessees (NOA excess to renter's coverage)</li>
                      </ul>
                    </v-card-text>
                  </v-card>
                </v-col>

                <!-- Contractor's Pollution Liability -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Contractor's Pollution Liability (CPL)</h6>
                  <p class="text-caption text-grey mb-3">
                    Separate Application Required. Some markets offer Occurrence, others Claims Made & Reported.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.cpl_deductible"
                    label="CPL Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.cpl_limit"
                    label="CPL Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <!-- Umbrella Liability -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-subtitle-2 mb-3">Umbrella Liability</h6>
                  <p class="text-caption text-grey mb-3">
                    Separate Application Required. Excess limits + first dollar protection for some claims. 
                    Worldwide coverage. SIR applies only to first dollar coverages.
                  </p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.umbrella_sir"
                    label="SIR (Self Insured Retention)"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="8">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.umbrella_limit"
                    label="Umbrella Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12">
                  <p class="text-caption mb-2">Underlying Policies:</p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.umbrella_underlying_cgl"
                    label="CGL Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.umbrella_underlying_noa"
                    label="NOA Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.coverage.liability.umbrella_underlying_auto"
                    label="Owned Auto TPL Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    hint="Attach Schedule of Autos"
                    persistent-hint
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 7: CYBER/PRIVACY BREACH -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">7. Cyber/Privacy Breach</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <v-col cols="12">
                  <v-card variant="outlined" color="warning-lighten-5">
                    <v-card-text>
                      <h6 class="text-subtitle-2 mb-2">Digital Privacy Act (Bill S-4) & PIPEDA</h6>
                      <p class="text-caption">
                        Effective Nov 1/18, mandatory reporting of data breaches to affected individuals and 
                        Office of the Privacy Commissioner of Canada. Coverage for loss, theft, unauthorized access, 
                        or accidental release of personal information.
                      </p>
                      <p class="text-caption mt-2">
                        <strong>Examples:</strong> Stolen/lost devices, paper files, hacking, employee error.
                      </p>
                    </v-card-text>
                  </v-card>
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.coverage.cyber.quote_requested"
                    label="Quote Cyber/Privacy Breach Coverage - Available Options"
                    density="comfortable"
                    hint="Can be extension or standalone policy. Contact clquotes@all-risks.com"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" v-if="localFormData.coverage.cyber.quote_requested">
                  <v-textarea
                    v-model="localFormData.coverage.cyber.requirements"
                    label="Specific Requirements or Details"
                    variant="outlined"
                    rows="3"
                    placeholder="Describe any specific cyber/privacy coverage needs..."
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 8: LEGAL ADVICE & LEGAL EXPENSE -->
          <v-expansion-panel>
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-h6">8. Legal Advice & Legal Expense</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <v-col cols="12">
                  <p class="text-caption text-grey mb-3">
                    Can be included as extension or standalone policy. Contact clquotes@all-risks.com for details.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.legal.legal_advice"
                    label="Legal Advice"
                    density="comfortable"
                    hint="Free access to lawyer for business inquiries"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.coverage.legal.legal_expense"
                    label="Legal Expense"
                    density="comfortable"
                    hint="Coverage for legal expenses pursuing/defending claims"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" v-if="localFormData.coverage.legal.legal_advice || localFormData.coverage.legal.legal_expense">
                  <v-textarea
                    v-model="localFormData.coverage.legal.requirements"
                    label="Specific Requirements or Details"
                    variant="outlined"
                    rows="3"
                    placeholder="Describe any specific legal coverage needs..."
                  />
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>
        </v-expansion-panels>
      </v-col>

      <!-- Summary Alert -->
      <v-col cols="12">
        <v-alert
          type="info"
          variant="tonal"
          density="compact"
        >
          Coverage limits and options may vary based on underwriting guidelines. Final coverage subject to insurer approval.
        </v-alert>
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, watch } from 'vue'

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
    // Property Coverage
    property: {
      coverage_type: '',
      actual_cash_value: false,
      replacement_cost: false,
      delete_same_site_clause: false,
      sewer_backup_limit: 0,
      flood_limit: 0,
      earthquake_limit: 0,
      blanket_coverage: false,
      stated_amount_waiver: false,
      bylaws_limit: 0,
      building_deductible: 0,
      building_coinsurance: 90,
      building_limit: 0,
      contents_deductible: 0,
      contents_coinsurance: 90,
      contents_limit: 0,
      equipment_limit: 0,
      tenants_improvements_limit: 0,
      stock_acv_limit: 0,
      customers_goods_limit: 0,
      condo_a: 0,
      condo_b: 0,
      condo_c: 0,
      edp_limit: 0,
      off_premises_laptops: false,
      number_of_laptops: 0,
      laptop_value: 0,
      sign_floater_limit: 0
    },
    
    // Multi-Peril Coverage
    multi_peril: {
      cef_deductible: 0,
      cef_coinsurance: 90,
      cef_limit: 0,
      cef_rented: 0,
      cef_rental_charge: 0,
      cef_loss_of_income: 0,
      permission_to_rent_loan: false,
      tool_floater_under_1000: 0,
      tool_floater_over_1000: 0,
      installation_any_one_project: 0,
      installation_in_transit: 0,
      installation_any_other_location: 0
    },
    
    // Business Interruption
    business_interruption: {
      coverage_type: 'None',
      // ALS fields
      als_period_of_indemnity: '12 Months',
      als_ordinary_payroll: 'Not Included',
      als_off_premises_utilities: 0,
      als_contingent_recipient: 0,
      als_contingent_contributing: 0,
      // Specified Limit fields
      specified_limit: 0,
      specified_period_of_indemnity: '12 Months',
      specified_ordinary_payroll: 'Not Included',
      specified_off_premises_utilities: 0,
      specified_contingent_recipient: 0,
      specified_contingent_contributing: 0,
      // Additional
      gross_rent_limit: 0,
      extra_expense_limit: 0
    },
    
    // Equipment Breakdown
    equipment_breakdown: {
      deductible: 0,
      limit: 0,
      include_production_machinery: false,
      bi_follow_forms: false
    },
    
    // Crime Coverage
    crime: {
      employee_dishonesty_form: '',
      section_1_deductible: 0,
      section_1_employee_dishonesty: 0,
      third_party_client_extension: 0,
      section_2_deductible: 0,
      section_2_loss_inside: 0,
      section_3_deductible: 0,
      section_3_loss_outside: 0,
      section_4_deductible: 0,
      section_4_money_orders: 0,
      section_5_deductible: 0,
      section_5_depositors_forgery: 0,
      social_engineering_deductible: 0,
      social_engineering_fraud: 0
    },
    
    // Liability Coverage
    liability: {
      cgl_deductible_type: 'Property Damage Only',
      cgl_deductible_amount: 0,
      cgl_limit: 0,
      tenants_legal_sq_footage: 0,
      tenants_legal_liability: 0,
      notice_of_cancellation: '15 Days (Standard)',
      hold_harmless_in_favour_of: '',
      waiver_of_subrogation_in_favour_of: '',
      employers_bodily_injury: false,
      voluntary_compensation: false,
      employee_benefits_eo: false,
      crane_expected_jobs: 0,
      crane_average_lift: 0,
      crane_maximum_lift: 0,
      crane_required_limit: 0,
      xcu_removal_deductible: 0,
      xcu_removal_limit: 0,
      rip_and_tear: false,
      broad_form_completed_ops: false,
      limited_pollution: false,
      non_owned_auto_limit: 0,
      sef_94_limit: 0,
      cpl_deductible: 0,
      cpl_limit: 0,
      umbrella_sir: 0,
      umbrella_limit: 0,
      umbrella_underlying_cgl: 0,
      umbrella_underlying_noa: 0,
      umbrella_underlying_auto: 0
    },
    
    // Cyber
    cyber: {
      quote_requested: false,
      requirements: ''
    },
    
    // Legal
    legal: {
      legal_advice: false,
      legal_expense: false,
      requirements: ''
    }
  }
})

let isUpdatingFromParent = false

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  isUpdatingFromParent = true
  if (newVal?.coverage) {
    // Deep merge
    localFormData.value.coverage = {
      property: { ...localFormData.value.coverage.property, ...(newVal.coverage.property || {}) },
      multi_peril: { ...localFormData.value.coverage.multi_peril, ...(newVal.coverage.multi_peril || {}) },
      business_interruption: { ...localFormData.value.coverage.business_interruption, ...(newVal.coverage.business_interruption || {}) },
      equipment_breakdown: { ...localFormData.value.coverage.equipment_breakdown, ...(newVal.coverage.equipment_breakdown || {}) },
      crime: { ...localFormData.value.coverage.crime, ...(newVal.coverage.crime || {}) },
      liability: { ...localFormData.value.coverage.liability, ...(newVal.coverage.liability || {}) },
      cyber: { ...localFormData.value.coverage.cyber, ...(newVal.coverage.cyber || {}) },
      legal: { ...localFormData.value.coverage.legal, ...(newVal.coverage.legal || {}) }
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

<style scoped>
.v-expansion-panel-title {
  font-weight: 500;
}
</style>

