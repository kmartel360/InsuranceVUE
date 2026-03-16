<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-headline-medium mb-4">Schedule of Coverage</h3>
        <p class="text-body-medium text-grey mb-4">
          Complete all applicable coverage sections. Leave blank if coverage is not required.
        </p>
      </v-col>

      <!-- SECTION 1: PROPERTY COVERAGE -->
      <v-col cols="12">
        <v-expansion-panels variant="accordion" class="mb-4">
          <v-expansion-panel v-if="isCoverageEnabled('property')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">1. Property Coverage</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-2">
                <!-- Coverage Options Checkboxes -->
                <v-col cols="12">
                  <h5 class="text-body-large mb-2 font-weight-bold">Coverage Options</h5>
                </v-col>

                <!-- Primary Coverage Type -->
                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.broad_form_all_risk"
                    label="Building, Equipment and Stock - Broad Form/All Risk"
                    density="compact"
                    color="primary"
                    hide-details
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.named_perils"
                    density="compact"
                    color="primary"
                  >
                    <template #label>
                      <div>
                        <div>Building, Equipment and Stock - Named Perils/Fire & EC</div>
                        <div class="text-body-small text-grey">(major exclusions in this form are burglary/theft and water damage)</div>
                      </div>
                    </template>
                  </v-checkbox>
                </v-col>

                <!-- Basis of Loss Settlement -->
                <v-col cols="12" class="mt-3">
                  <div class="text-label-large font-weight-medium mb-2">Basis of Loss Settlement:</div>
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.actual_cash_value"
                    label="Actual Cash Value (Replacement Cost Less Depreciation)"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.replacement_cost"
                    label="Replacement Cost (Excluding Stock)"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.delete_same_site_clause"
                    label="Delete Same Site/Adjacent Site Clause (Building)"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.sewer_backup"
                    label="Sewer Back-Up"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.flood"
                    label="Flood"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.earthquake"
                    label="Earthquake"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.blanket_coverage"
                    label="Blanket Coverage Required"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.stated_amount_waiver"
                    density="compact"
                    color="primary"
                    class="ml-6"
                  >
                    <template #label>
                      <div>
                        <div>Stated Amount/Waiver of Co-Insurance</div>
                        <div class="text-body-small text-grey">Deletes the co-insurance clause. Insured must insure to value and sign a Statement of Values every year.</div>
                      </div>
                    </template>
                  </v-checkbox>
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.bylaws"
                    label="By-Laws (Building)"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.extension_endorsement"
                    label="Extension Endorsement – Include Broadest Extensions"
                    density="compact"
                    color="primary"
                    hide-details
                    class="ml-6"
                  />
                </v-col>

                <!-- Building Coverage -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3 font-weight-bold">Building</h6>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                      <v-checkbox
                        v-model="localFormData.building_coverage"
                        label="Building"
                        density="compact"
                        color="primary"
                        hide-details
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.building_deductible"
                        label="Deductible"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.building_coinsurance"
                        label="Co-Insurance"
                        variant="outlined"
                        density="compact"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.building_limit"
                        label="Coverage Limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12" md="6">
                  <div class="text-body-small ml-6" style="font-size: 0.625rem;">
                    A Building Valuation must be completed by the Broker to support the requested building limit. Limit must include the cost for Debris Removal. If the Insured has a By-Laws exposure, limit must be further increased.
                  </div>
                </v-col>

                <!-- Contents Coverage -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3 font-weight-bold">Contents</h6>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                      <v-checkbox
                        v-model="localFormData.contents_coverage"
                        label="Contents"
                        density="compact"
                        color="primary"
                        hide-details
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.contents_deductible"
                        label="Deductible"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.contents_total"
                        label="Total Coverage Limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12" md="6">
                  <div class="text-body-small ml-6" style="font-size: 0.625rem;">
                    This is on premises coverage. For off premises coverage, request a Floater below.
                  </div>
                </v-col>

                <v-col cols="12" class="mt-2">
                  <div class="text-label-large font-weight-medium mb-2">Split of Contents Limit:</div>
                </v-col>

                <v-col cols="12">
                  <v-row class="ml-6 align-center">
                    <v-col cols="12" md="6" class="d-flex align-center">
                      <span class="text-body-medium mr-3" style="min-width: 180px;">Equipment</span>
                      <v-text-field
                        v-model="localFormData.equipment_limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12">
                  <v-row class="ml-6 align-center">
                    <v-col cols="12" md="6" class="d-flex align-center">
                      <span class="text-body-medium mr-3" style="min-width: 180px;">Tenant's Improvements</span>
                      <v-text-field
                        v-model="localFormData.tenants_improvements_limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12">
                  <v-row class="ml-6 align-center">
                    <v-col cols="12" md="6" class="d-flex align-center">
                      <span class="text-body-medium mr-3" style="min-width: 180px;">Stock (ACV)</span>
                      <v-text-field
                        v-model="localFormData.stock_acv_limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12">
                  <v-row class="ml-6 align-center">
                    <v-col cols="12" md="6" class="d-flex align-center">
                      <span class="text-body-medium mr-3" style="min-width: 180px;">Customers' Goods/Bailees</span>
                      <v-text-field
                        v-model="localFormData.customers_goods_limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                    <v-col cols="12" md="2">
                    </v-col>
                  </v-row>
                </v-col>

                <!-- Commercial Condominium Unit Owners -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3 font-weight-bold">Commercial Condominium Unit Owners</h6>
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.condo_coverage"
                    label="Commercial Condominium Unit Owners"
                    density="compact"
                    color="primary"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="8">
                </v-col>

                <!-- Coverage A -->
                <v-col cols="12">
                  <div class="text-body-medium font-weight-medium mt-2">Coverage A – Contingent Condominium Unit</div>
                </v-col>

                <v-col cols="12" md="6">
                  <div class="text-body-small ml-6" style="font-size: 0.625rem;">
                    Coverage for the original unit itself (ie the walls, originally installed floors, fixtures, plumbing, etc.) should be protected by the Condo Corporation's policy. The Condo Corporation's policy is primary. This Contingent Condo Unit extension covers loss or damage to the Insured's individual unit (excluding Betterments & Improvements), but only to the extent that it is not so insured by the Condo Corporation (ie the Condo Corporation has no insurance, the insurance is inadequate or ineffective)
                  </div>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.condo_a_deductible"
                        label="Deductible"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.condo_a_limit"
                        label="Limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>

                <!-- Coverage B -->
                <v-col cols="12">
                  <div class="text-body-medium font-weight-medium mt-2">Coverage B – Loss Assessments</div>
                </v-col>

                <v-col cols="12" md="6">
                  <div class="text-body-small ml-6" style="font-size: 0.625rem;">
                    Covers assessments levied against unit owners by the Condo Corporation (ie if there is a direct loss to common elements and the Condo Corp policy is inadequate). Minimum limit $25,000 per Unit.
                  </div>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.condo_b_deductible"
                        label="Deductible"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.condo_b_limit"
                        label="Limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>

                <!-- Coverage C -->
                <v-col cols="12">
                  <div class="text-body-medium font-weight-medium mt-2">Coverage C – Betterments & Improvements</div>
                </v-col>

                <v-col cols="12" md="6">
                  <div class="text-body-small ml-6" style="font-size: 0.625rem;">
                    Covers betterment & improvements (made or acquired by the Insured) to the unit, (beyond the Condo Corp's definition of a standard unit) – ie - upgraded flooring, paneling, built-in furnishings, custom counters, blinds, lighting fixtures, upgraded cupboards, outbuildings. NB: Reference should be made to the Standard Unit By-Law to confirm the definition of a standard unit…ie…floor coverings may be fully the Insured's responsibility, etc.
                  </div>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.condo_c_deductible"
                        label="Deductible"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.condo_c_limit"
                        label="Limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12">
                  <v-alert type="warning" variant="tonal" density="compact" class="text-body-small" style="font-size: 0.625rem;">
                    NB: CONTENTS (EQUIPMENT & STOCK/MOVEABLE PROPERTY) ARE TO BE INSURED UNDER THE BUILDING, EQUIPMENT, STOCK WORDING ABOVE.
                  </v-alert>
                </v-col>

                <!-- Electronic Data Processing Systems -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3 font-weight-bold">Electronic Data Processing Systems</h6>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                      <v-checkbox
                        v-model="localFormData.edp_coverage"
                        label="Electronic Data Processing Systems (Including Breakdown Coverage)"
                        density="compact"
                        color="primary"
                        hide-details
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.edp_deductible"
                        label="Deductible"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.edp_limit"
                        label="Coverage Limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                      <v-checkbox
                        v-model="localFormData.off_premises_laptops"
                        label="Coverage Required For Off Premises Laptops"
                        density="compact"
                        color="primary"
                        hide-details
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model.number="localFormData.number_of_laptops"
                        label="Number of Laptops"
                        variant="outlined"
                        density="compact"
                        type="number"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.laptop_value"
                        label="Value of Laptop(s)"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hint="Included in above Equipment Limit"
                        persistent-hint
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>

                <v-col cols="12" md="6">
                  <div class="text-body-small ml-6" style="font-size: 0.625rem;">
                    Check wordings…some provide off premises coverage, some do not. If wording does not provide off premises cover, then apply for Miscellaneous Property Floater.
                  </div>
                </v-col>

                <!-- Sign Floater -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3 font-weight-bold">Sign Floater</h6>
                </v-col>

                <v-col cols="12">
                  <v-row class="align-center">
                    <v-col cols="12" md="6">
                      <v-checkbox
                        v-model="localFormData.sign_floater"
                        label="Sign Floater"
                        density="compact"
                        color="primary"
                        hide-details
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.sign_floater_deductible"
                        label="Deductible"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>

                    <v-col cols="12" md="2">
                    </v-col>

                    <v-col cols="12" md="2">
                      <v-text-field
                        v-model="localFormData.sign_floater_limit"
                        label="Coverage Limit"
                        variant="outlined"
                        density="compact"
                        prefix="$"
                        hide-details
                        class="text-end"
                        
                      />
                    </v-col>
                  </v-row>
                </v-col>
              </v-row>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- SECTION 2: MULTI-PERIL COVERAGE -->
          <v-expansion-panel v-if="isCoverageEnabled('multi_peril')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">2. Multi-Peril Coverage</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- Contractor's Equipment Floater -->
                <v-col cols="12">
                  <h5 class="text-body-large mb-3">Contractor's Equipment Floater (CEF)</h5>
                  <p class="text-body-small text-grey mb-3">
                    Schedule Required if Binding. RC typically available on items 5 years old & newer.
                  </p>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.cef_coverage"
                    label="Contractor's Equipment Floater"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.cef_rc"
                    label="RC (Items 5 years old & newer)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.cef_deductible"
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
                    v-model.number="localFormData.cef_limit"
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
                  <p class="text-body-small mt-4 mb-2">CEF Extensions:</p>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.rented_borrowed_equipment"
                    label="Rented/Borrowed Equipment Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.rented_borrowed_equipment_limit"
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
                    v-model="localFormData.rental_charge_reimbursement"
                    label="Rental Charge Re-Imbursement for Substitutes"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.rental_charge_reimbursement_limit"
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
                    v-model="localFormData.contractors_loss_income"
                    label="Contractors Loss of Income"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.contractors_loss_income_limit"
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
                    v-model="localFormData.permission_rent_loan"
                    label="Permission to Rent/Loan Insured's Equipment to Other Contractors"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <!-- Tool Floater -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3">Tool Floater</h6>
                  <p class="text-body-small text-grey mb-3">
                    RC typically available on items 3 years old & newer. Some wordings subject to Locked Vehicle Warranty.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.tool_floater"
                    label="Tool Floater"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.tf_under_deductible"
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
                    v-model.number="localFormData.tf_under_limit"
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
                    v-model.number="localFormData.tf_over_deductible"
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
                    v-model.number="localFormData.tf_over_limit"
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
                  <h6 class="text-label-large mb-3">Installation Floater</h6>
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.installation_floater"
                    label="Installation Floater"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="9">
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.installation_project_deductible"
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
                    v-model.number="localFormData.installation_project_limit"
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
                    v-model.number="localFormData.installation_transit_limit"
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
                    v-model.number="localFormData.installation_other_limit"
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
          <v-expansion-panel v-if="isCoverageEnabled('business_interruption')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">3. Business Interruption</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- ALS (Actual Loss Sustained) Section -->
                <v-col cols="12">
                  <h5 class="text-body-large mb-3">ALS (Actual Loss Sustained)</h5>
                  <p class="text-body-small text-grey mb-3">
                    Covers Standing Charges (fixed expenses) and Lost Profit. Not subject to Limit or Co-Insurance. 
                    Available on preferred classes with stable annual sales.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.als_profits"
                    label="Profits - Actual Loss Sustained"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.als_12_months"
                    label="12 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.als_18_months"
                    label="18 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.als_24_months"
                    label="24 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.als_include_ordinary_payroll"
                    label="Include Ordinary Payroll"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.als_payroll_90_days"
                    label="90 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.als_payroll_180_days"
                    label="180 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="5">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.als_off_premises_utilities"
                    label="Off Premises Services/Utilities Interruption Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.als_off_premises_utilities_limit"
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
                  <p class="text-body-small text-grey">Covers loss resulting from the necessary interruption of business caused by damage to off premises utilities. Limit is typically $25,000 or $50,000, however, higher limit can be requested.</p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.als_contingent_recipient"
                    label="Contingent Loss of Income - Recipient Properties"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.als_contingent_recipient_limit"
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
                  <p class="text-body-small text-grey">Limit is typically $25,000 or $50,000, however, higher limit can be requested.</p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.als_contingent_contributing"
                    label="Contingent Loss of Income - Contributing Properties"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.als_contingent_contributing_limit"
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
                  <p class="text-body-small text-grey">Limit is typically $25,000 or $50,000, however, higher limit can be requested.</p>
                </v-col>

                <!-- Profits - Specified Limit Section -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h5 class="text-body-large mb-3">Profits - Specified Limit</h5>
                  <p class="text-body-small text-grey mb-3">
                    Covers Standing Charges and Lost Profit. Profits Worksheet required. 
                    Limit = Standing Charges + Net Profit. Subject to 100% Co-Insurance.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.specified_profits"
                    label="Profits - Specified Limit"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.specified_12_months"
                    label="12 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.specified_18_months"
                    label="18 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.specified_24_months"
                    label="24 Months"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.specified_limit"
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
                    v-model="localFormData.specified_include_ordinary_payroll"
                    label="Include Ordinary Payroll"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.specified_payroll_90_days"
                    label="90 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-text-field
                    v-model="localFormData.specified_payroll_90_days_limit"
                    label="90 Days Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-checkbox
                    v-model="localFormData.specified_payroll_180_days"
                    label="180 Days"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="2">
                  <v-text-field
                    v-model="localFormData.specified_payroll_180_days_limit"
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
                    v-model="localFormData.specified_off_premises_utilities"
                    label="Off Premises Services/Utilities Interruption Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.specified_off_premises_utilities_limit"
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
                    v-model="localFormData.specified_contingent_contributing"
                    label="Contingent Loss of Income - Contributing Properties"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.specified_contingent_contributing_limit"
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
                    v-model="localFormData.specified_gross_rent"
                    label="Gross Rent or Rental Value"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.specified_gross_rent_limit"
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
                    v-model="localFormData.specified_extra_expense"
                    label="Extra Expense - 100% Payable in 1st Month"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model="localFormData.specified_extra_expense_limit"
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
                      v-model.number="localFormData.specified_off_premises_utilities"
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
                      v-model.number="localFormData.specified_contingent_recipient"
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
                      v-model.number="localFormData.specified_contingent_contributing"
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
                  <h6 class="text-label-large mb-3">Additional Business Interruption Coverages</h6>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.gross_rent_limit"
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
                    v-model.number="localFormData.extra_expense_limit"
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
          <v-expansion-panel v-if="isCoverageEnabled('equipment_breakdown')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">4. Equipment Breakdown (Boiler & Machinery)</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <v-col cols="12">
                  <p class="text-body-small text-grey mb-3">
                    Covers damage by perils excluded under property wordings (explosion, overheating, cracking, 
                    electric arcing, power surge, mechanical breakdown). Includes pressure vessels, electrical equipment, 
                    electronic equipment, mechanical equipment, A/C, refrigeration, and production machinery.
                  </p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.equipment_breakdown_quote_broadest_coverage"
                    label="Equipment Breakdown - Quote Broadest Coverage"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.equipment_breakdown_include_production_machinery"
                    label="Include Production Machinery"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.equipment_breakdown_bi_follow_forms"
                    label="Business Interruption Follow Forms"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.equipment_breakdown_deductible"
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
                    v-model.number="localFormData.equipment_breakdown_limit"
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
          <v-expansion-panel v-if="isCoverageEnabled('crime')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">5. Crime Coverage (Comprehensive 3D)</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- Comprehensive 3D Header -->
                <v-col cols="12">
                  <h6 class="text-label-large mb-3">Comprehensive 3D</h6>
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.crime_comprehensive_3d"
                    label="Comprehensive 3D - Includes:"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="8">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.crime_form_a"
                    label="Form A - One limit applies per loss, regardless of number of employees involved"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.crime_form_b"
                    label="Form B - Limit is per Employee"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.crime_third_party_client_extension"
                    label="Third Party/Client Extension"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <!-- Section 1: Employee Dishonesty -->
                <v-col cols="12">
                  <h6 class="text-label-large mb-3">Section #1 - Employee Dishonesty</h6>
                  <p class="text-body-small text-grey mb-3">
                    Indemnity if employee(s) commit fraudulent or dishonest acts against the Insured.
                  </p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-select
                    v-model="localFormData.crime_employee_dishonesty_form"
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
                    v-model.number="localFormData.crime_section_1_deductible"
                    label="Section #1 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.crime_section_1_employee_dishonesty"
                    label="Section #1 Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_third_party_client_extension"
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
                  <h6 class="text-label-large mb-3">Section #2 - Loss Inside the Premises</h6>
                  <p class="text-body-small text-grey mb-3">
                    Money & securities from premises/banking. Other property by robbery or safe burglary.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_2_deductible"
                    label="Section #2 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_2_loss_inside"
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
                  <h6 class="text-label-large mb-3">Section #3 - Loss Outside the Premises</h6>
                  <p class="text-body-small text-grey mb-3">
                    Money & securities outside premises or in custodian's home.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_3_deductible"
                    label="Section #3 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_3_loss_outside"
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
                  <h6 class="text-label-large mb-3">Section #4 - Money Orders & Counterfeit Currency</h6>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_4_deductible"
                    label="Section #4 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_4_money_orders"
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
                  <h6 class="text-label-large mb-3">Section #5 - Depositor's Forgery</h6>
                  <p class="text-body-small text-grey mb-3">
                    Loss through forgery or alteration of cheques, drafts, etc.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_5_deductible"
                    label="Section #5 Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_section_5_depositors_forgery"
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
                  <h6 class="text-label-large mb-3">Social Engineering Fraud</h6>
                  <p class="text-body-small text-grey mb-3">
                    Covers loss from fraudulent manipulation exploiting human weakness. Select insurers only.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_social_engineering_deductible"
                    label="Social Engineering Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.crime_social_engineering_fraud"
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
          <v-expansion-panel v-if="isCoverageEnabled('liability')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">6. Liability Coverage</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <!-- Commercial General Liability -->
                <v-col cols="12">
                  <h5 class="text-body-large mb-3">Commercial General Liability (Occurrence Form)</h5>
                  <p class="text-body-small text-grey mb-3">
                    Covers negligence causing bodily injury or property damage to third party. 
                    Covers premises, operations, products, and completed operations.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.cgl_occurrence_form"
                    label="Commercial General Liability (Occurrence Form)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.property_damage_only"
                    label="Property Damage Only"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-checkbox
                    v-model="localFormData.combined_pd_bi"
                    label="Combined Property Damage & Bodily Injury"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.cgl_deductible"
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
                    v-model.number="localFormData.cgl_limit"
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
                      <h6 class="text-label-large mb-2">Standard CGL Extensions (Typically Included)</h6>
                      <p class="text-body-small text-grey">(Company wordings vary, however, typical standard/included extensions are as follows):</p>
                      <v-row density="compact" class="mt-2">
                        <v-col cols="12" md="6">
                          <ul class="text-body-small">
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
                          <ul class="text-body-small">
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
                  <h6 class="text-label-large mb-3">Tenant's Legal Liability</h6>
                  <p class="text-body-small text-grey mb-2">
                    Covers legal liability for damage to space the Insured is occupying as a tenant. 
                    Negligence of the Insured must be established. Limit must reflect the same value that 
                    it would cost to rebuild the space the Insured is occupying.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.tenants_legal_sq_footage"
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
                    v-model="localFormData.tenants_legal_deductible"
                    label="Tenant's Legal Liability Deductible"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.tenants_legal_limit"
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
                  <h6 class="text-label-large mb-3">Non-Owned Automobile (SPF 6) - Must be specifically requested below</h6>
                </v-col>

                <!-- Extensions to Request -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3">Extensions that must be specifically requested:</h6>
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.notice_30_days"
                    label="30 Days Notice of Cancellation by Insurer"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.notice_60_days"
                    label="60 Days Notice of Cancellation by Insurer"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.hold_harmless_clause"
                    label="Hold Harmless Clause - In favour of"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="localFormData.hold_harmless_in_favour_of"
                    label="Entity Name"
                    variant="outlined"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.waiver_of_subrogation"
                    label="Waiver of Subrogation - In favour of"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="localFormData.waiver_subrogation_in_favour_of"
                    label="Entity Name"
                    variant="outlined"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.employers_bodily_injury"
                    label="Employers' Bodily Injury"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.voluntary_compensation"
                    label="Voluntary Compensation for Employees"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.employee_benefits_eo"
                    label="Employee Benefits E&O"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <!-- Crane/Hoist Operators Liability -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3">Crane/Hoist Operators Liability (Also referred to as Rigger's/Hook Liability)</h6>
                  <p class="text-body-small text-grey mb-3">
                    Removes the CCC exclusion and protects a contractor for liability for damage to property of others, 
                    while such property is being moved/lifted with a crane, hoist, or other similar equipment.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.crane_hoist_liability"
                    label="Crane/Hoist Operators Liability"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.crane_expected_jobs"
                    label="Number of Expected Jobs per Year"
                    variant="outlined"
                    density="compact"
                    type="number"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.crane_average_lift"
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
                    v-model.number="localFormData.crane_maximum_lift"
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
                    v-model.number="localFormData.crane_required_limit"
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
                    v-model="localFormData.xcu_removal"
                    label="Removal of XCU Exclusion (Explosion, Collapse, Underground)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.rip_and_tear"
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
                    v-model="localFormData.broad_form_completed_ops"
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
                    v-model="localFormData.limited_pollution"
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
                    v-model="localFormData.non_owned_auto"
                    label="Non-Owned Automobile Liability (SPF 6)"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.noa_deductible"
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
                    v-model.number="localFormData.noa_limit"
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
                    v-model="localFormData.sef94"
                    label="SEF #94 - All Perils - Damage to Hired Autos"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.sef94_deductible"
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
                    v-model.number="localFormData.sef94_limit"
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
                    v-model="localFormData.contractors_pollution"
                    label="Contractor's Pollution Liability (CPL) - Separate Application Required"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.cpl_deductible"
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
                    v-model.number="localFormData.cpl_limit"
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
                    v-model="localFormData.umbrella_liability"
                    label="Umbrella Liability - Separate Application Required"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.umbrella_sir"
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
                    v-model.number="localFormData.umbrella_limit"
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
                    v-model="localFormData.employers_bodily_injury"
                    label="Employers' Bodily Injury"
                    density="compact"
                    hint="For employees not subject to WSIB"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.voluntary_compensation"
                    label="Voluntary Compensation for Employees"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.employee_benefits_eo"
                    label="Employee Benefits E&O"
                    density="compact"
                  />
                </v-col>

                <!-- Crane/Hoist Operators Liability -->
                <v-col cols="12">
                  <v-divider class="my-4" />
                  <h6 class="text-label-large mb-3">Crane/Hoist Operators Liability (Rigger's/Hook Liability)</h6>
                  <p class="text-body-small text-grey mb-3">
                    Removes CCC exclusion. Protects contractor for damage while lifting property with crane/hoist.
                  </p>
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.crane_expected_jobs"
                    label="Expected Jobs per Year"
                    variant="outlined"
                    density="comfortable"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.crane_average_lift"
                    label="Average Amount of Lift"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.crane_maximum_lift"
                    label="Maximum Amount of Lift"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="3">
                  <v-text-field
                    v-model.number="localFormData.crane_required_limit"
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
                  <h6 class="text-label-large mb-3">Additional Extensions</h6>
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.xcu_removal_deductible"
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
                    v-model.number="localFormData.xcu_removal_limit"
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
                      <p class="text-body-small mb-2">Subject to:</p>
                      <ul class="text-body-small">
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
                  <h6 class="text-label-large mb-3">Contractor's Pollution Liability (CPL)</h6>
                  <p class="text-body-small text-grey mb-3">
                    Separate Application Required. Some markets offer Occurrence, others Claims Made & Reported.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.cpl_deductible"
                    label="CPL Deductible"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="localFormData.cpl_limit"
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
                  <h6 class="text-label-large mb-3">Umbrella Liability</h6>
                  <p class="text-body-small text-grey mb-3">
                    Separate Application Required. Excess limits + first dollar protection for some claims. 
                    Worldwide coverage. SIR applies only to first dollar coverages.
                  </p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.umbrella_sir"
                    label="SIR (Self Insured Retention)"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="8">
                  <v-text-field
                    v-model.number="localFormData.umbrella_limit"
                    label="Umbrella Limit"
                    variant="outlined"
                    density="comfortable"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12">
                  <p class="text-body-small mb-2">Underlying Policies:</p>
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.umbrella_underlying_cgl"
                    label="CGL Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.umbrella_underlying_noa"
                    label="NOA Limit"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.umbrella_underlying_auto"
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
          <v-expansion-panel v-if="isCoverageEnabled('cyber')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">7. Cyber/Privacy Breach</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <v-col cols="12">
                  <v-card variant="outlined" color="warning-lighten-5">
                    <v-card-text>
                      <h6 class="text-label-large mb-2">Digital Privacy Act (Bill S-4) & PIPEDA</h6>
                      <p class="text-body-small">
                        Effective Nov 1/18, mandatory reporting of data breaches to affected individuals and 
                        Office of the Privacy Commissioner of Canada. Coverage for loss, theft, unauthorized access, 
                        or accidental release of personal information.
                      </p>
                      <p class="text-body-small mt-2">
                        <strong>Examples:</strong> Stolen/lost devices, paper files, hacking, employee error.
                      </p>
                    </v-card-text>
                  </v-card>
                </v-col>

                <v-col cols="12">
                  <v-checkbox
                    v-model="localFormData.cyber_quote_requested"
                    label="Quote Cyber/Privacy Breach Coverage - Available Options"
                    density="comfortable"
                    hint="Can be extension or standalone policy. Contact clquotes@all-risks.com"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" v-if="localFormData.cyber_quote_requested">
                  <v-textarea
                    v-model="localFormData.cyber_requirements"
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
          <v-expansion-panel v-if="isCoverageEnabled('legal')">
            <v-expansion-panel-title class="bg-primary text-white">
              <h4 class="text-headline-small">8. Legal Advice & Legal Expense</h4>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-4">
                <v-col cols="12">
                  <p class="text-body-small text-grey mb-3">
                    Can be included as extension or standalone policy. Contact clquotes@all-risks.com for details.
                  </p>
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.legal_legal_advice"
                    label="Legal Advice"
                    density="comfortable"
                    hint="Free access to lawyer for business inquiries"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-checkbox
                    v-model="localFormData.legal_legal_expense"
                    label="Legal Expense"
                    density="comfortable"
                    hint="Coverage for legal expenses pursuing/defending claims"
                    persistent-hint
                  />
                </v-col>

                <v-col cols="12" v-if="localFormData.legal_legal_advice || localFormData.legal_legal_expense">
                  <v-textarea
                    v-model="localFormData.legal_requirements"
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

<script setup lang="ts">

import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  },
  enabledCoverages: {
    type: Array,
    default: null  // null means no configuration (show all for backward compatibility)
  }
})

const emit = defineEmits(['update:modelValue'])

const form = ref(null)

// Log what we receive
console.log('Step7Coverage received enabledCoverages:', props.enabledCoverages)

// Helper to check if a coverage section is enabled
const isCoverageEnabled = (code: string) => {
  // If null (no configuration provided), show all sections (backward compatibility)
  if (props.enabledCoverages === null || props.enabledCoverages === undefined) {
    console.log(`Coverage ${code}: showing (no config)`)
    return true
  }
  
  // Convert to plain array to handle Vue Proxy
  const coverages = Array.isArray(props.enabledCoverages) 
    ? [...props.enabledCoverages] 
    : []
  
  // If empty array, hide all
  if (coverages.length === 0) {
    console.log(`Coverage ${code}: hiding (empty config)`)
    return false
  }
  
  // Check if code is in the array
  const enabled = coverages.includes(code)
  console.log(`Coverage ${code}: ${enabled ? 'showing' : 'hiding'} - available:`, coverages)
  return enabled
}

// Flat structure matching Word document placeholders exactly
const localFormData = ref<Record<string, any>>({
  // Property Coverage - Options
  broad_form_all_risk: false,
  named_perils: false,
  actual_cash_value: false,
  replacement_cost: false,
  delete_same_site_clause: false,
  sewer_backup: false,
  flood: false,
  earthquake: false,
  blanket_coverage: false,
  stated_amount_waiver: false,
  bylaws: false,
  extension_endorsement: false,
  
  // Property Coverage - Building
  building_coverage: false,
  building_deductible: '',
  building_coinsurance: '',
  building_limit: '',
  
  // Property Coverage - Contents
  contents_coverage: false,
  contents_deductible: '',
  equipment_limit: '',
  tenants_improvements_limit: '',
  stock_acv_limit: '',
  customers_goods_limit: '',
  contents_total: '',
  
  // Property Coverage - Condo
  condo_coverage: false,
  condo_a_deductible: '',
  condo_a_limit: '',
  condo_b_deductible: '',
  condo_b_limit: '',
  condo_c_deductible: '',
  condo_c_limit: '',
  
  // Property Coverage - EDP
  edp_coverage: false,
  edp_deductible: '',
  edp_limit: '',
  off_premises_laptops: false,
  number_of_laptops: '',
  laptop_value: '',
  
  // Property Coverage - Sign Floater
  sign_floater: false,
  sign_floater_deductible: '',
  sign_floater_limit: '',
  
  // Multi-Peril - CEF
  cef_coverage: false,
  cef_rc: false,
  cef_deductible: '',
  cef_limit: '',
  rented_borrowed_equipment: false,
  rented_borrowed_equipment_limit: '',
  rental_charge_reimbursement: false,
  rental_charge_reimbursement_limit: '',
  contractors_loss_income: false,
  contractors_loss_income_limit: '',
  permission_rent_loan: false,
  
  // Multi-Peril - Tool Floater
  tool_floater: false,
  tf_under_deductible: '',
  tf_under_limit: '',
  tf_over_deductible: '',
  tf_over_limit: '',
  
  // Multi-Peril - Installation Floater
  installation_floater: false,
  installation_project_deductible: '',
  installation_project_limit: '',
  installation_transit_limit: '',
  installation_other_limit: '',
  
  // Business Interruption - ALS
  als_profits: false,
  als_12_months: false,
  als_18_months: false,
  als_24_months: false,
  als_include_ordinary_payroll: false,
  als_payroll_90_days: false,
  als_payroll_180_days: false,
  als_off_premises_utilities: false,
  als_off_premises_utilities_limit: '',
  als_contingent_recipient: false,
  als_contingent_recipient_limit: '',
  als_contingent_contributing: false,
  als_contingent_contributing_limit: '',
  
  // Business Interruption - Specified
  specified_profits: false,
  specified_12_months: false,
  specified_18_months: false,
  specified_24_months: false,
  specified_limit: '',
  specified_include_ordinary_payroll: false,
  specified_payroll_90_days: false,
  specified_payroll_90_days_limit: '',
  specified_payroll_180_days: false,
  specified_payroll_180_days_limit: '',
  specified_off_premises_utilities: false,
  specified_off_premises_utilities_limit: '',
  specified_contingent_contributing: false,
  specified_contingent_contributing_limit: '',
  specified_gross_rent: false,
  specified_gross_rent_limit: '',
  specified_extra_expense: false,
  specified_extra_expense_limit: '',
  
  // Equipment Breakdown
  equipment_breakdown_quote_broadest: false,
  equipment_breakdown_production_machinery: false,
  equipment_breakdown_bi_follow_forms: false,
  equipment_breakdown_deductible: '',
  equipment_breakdown_limit: '',
  
  // Crime Coverage
  crime_comprehensive_3d: false,
  crime_form_a: false,
  crime_form_b: false,
  crime_third_party_client: false,
  crime_section1_deductible: '',
  crime_section1_limit: '',
  crime_section2_deductible: '',
  crime_section2_limit: '',
  crime_section3_deductible: '',
  crime_section3_limit: '',
  crime_section4_deductible: '',
  crime_section4_limit: '',
  crime_section5_deductible: '',
  crime_section5_limit: '',
  social_engineering_deductible: '',
  social_engineering_limit: '',
  
  // Liability Coverage - CGL
  cgl_occurrence_form: false,
  property_damage_only: false,
  combined_pd_bi: false,
  cgl_deductible: '',
  cgl_limit: '',
  tenants_legal_sq_footage: '',
  tenants_legal_deductible: '',
  tenants_legal_limit: '',
  notice_30_days: false,
  notice_60_days: false,
  hold_harmless_clause: false,
  hold_harmless_in_favour_of: '',
  waiver_of_subrogation: false,
  waiver_subrogation_in_favour_of: '',
  employers_bodily_injury: false,
  voluntary_compensation: false,
  employee_benefits_eo: false,
  crane_hoist_liability: false,
  crane_expected_jobs: '',
  crane_average_lift: '',
  crane_maximum_lift: '',
  crane_required_limit: '',
  xcu_removal: false,
  rip_and_tear: false,
  broad_form_completed_ops: false,
  limited_pollution: false,
  
  // Liability - Additional
  non_owned_auto: false,
  noa_deductible: '',
  noa_limit: '',
  sef94: false,
  sef94_deductible: '',
  sef94_limit: '',
  contractors_pollution: false,
  cpl_deductible: '',
  cpl_limit: '',
  umbrella_liability: false,
  umbrella_sir: '',
  umbrella_limit: '',
  
  // Cyber
  cyber_quote_requested: false,
  cyber_requirements: '',
  
  // Legal
  legal_advice: false,
  legal_expense: false,
  legal_requirements: ''
})

let isUpdatingFromParent = false

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  isUpdatingFromParent = true
  if (newVal) {
    // Merge flat data directly
    Object.assign(localFormData.value, newVal)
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
  const { valid } = await (form.value as any).validate()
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





