<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div class="d-flex align-center">
          <VIcon icon="ri-award-line" class="me-2" />
          Certificate Generator
        </div>
        <VBtn
          v-if="currentStep > 1"
          variant="tonal"
          color="error"
          size="small"
          @click="resetWizard"
        >
          <VIcon icon="ri-restart-line" class="me-1" />
          Start Over
        </VBtn>
      </VCardTitle>

      <VCardText>
        <!-- Stepper Header -->
        <VStepperIcon v-model="currentStep" alt-labels hide-actions class="mb-4">
          <VStepperStepIcon
            :complete="currentStep > 1"
            :icon="currentStep > 1 ? 'ri-checkbox-circle-line' : 'ri-user-line'"
            :step="1"
          >
            Select Client
          </VStepperStepIcon>

          <VDivider />

          <VStepperStepIcon
            :complete="currentStep > 2"
            :icon="currentStep > 2 ? 'ri-checkbox-circle-line' : 'ri-file-text-line'"
            :step="2"
          >
            Select Policy
          </VStepperStepIcon>

          <VDivider />

          <VStepperStepIcon
            :complete="currentStep > 3"
            :icon="currentStep > 3 ? 'ri-checkbox-circle-line' : 'ri-file-shield-line'"
            :step="3"
          >
            Certificate Details
          </VStepperStepIcon>

          <VDivider />

          <VStepperStepIcon :complete="false" icon="ri-checkbox-multiple-line" :step="4">
            Review & Generate
          </VStepperStepIcon>
        </VStepperIcon>

        <!-- Context Cards -->
        <VRow v-if="selectedClient" class="mb-6">
          <!-- Client Card -->
          <VCol cols="12" md="4">
            <VCard variant="tonal" color="primary" class="pa-3">
              <div class="d-flex align-center gap-2">
                <VIcon icon="ri-user-line" size="24" />
                <div>
                  <div class="text-caption text-medium-emphasis">Client</div>
                  <div class="text-body-2 font-weight-medium">
                    {{
                      selectedClientDetails?.display_name?.replace(
                        selectedClientDetails.customer_code + " - ",
                        "",
                      )
                    }}
                  </div>
                </div>
              </div>
            </VCard>
          </VCol>

          <!-- Policy Card -->
          <VCol v-if="selectedPolicy" cols="12" md="4">
            <VCard variant="tonal" color="success" class="pa-3">
              <div class="d-flex align-center gap-2">
                <VIcon icon="ri-file-text-line" size="24" />
                <div>
                  <div class="text-caption text-medium-emphasis">Policy</div>
                  <div class="text-body-2 font-weight-medium">
                    {{ selectedPolicyDetails?.policy_number }}
                  </div>
                </div>
              </div>
            </VCard>
          </VCol>

          <!-- Certificate Type Card -->
          <VCol v-if="currentStep >= 3 && certificateType" cols="12" md="4">
            <VCard variant="tonal" color="info" class="pa-3">
              <div class="d-flex align-center gap-2">
                <VIcon icon="ri-file-shield-line" size="24" />
                <div>
                  <div class="text-caption text-medium-emphasis">Certificate Type</div>
                  <div class="text-body-2 font-weight-medium">
                    {{ certificateTypes.find((t) => t.value === certificateType)?.label }}
                  </div>
                </div>
              </div>
            </VCard>
          </VCol>
        </VRow>

        <!-- Step Content -->
        <VWindow v-model="currentStep">
          <!-- Step 1: Select Client -->
          <VWindowItem :value="1">
            <VCard flat>
              <VCardText class="py-8">
                <VRow justify="center">
                  <VCol cols="12" md="8" lg="6">
                    <VAutocomplete
                      v-model="selectedClient"
                      :items="clients"
                      item-title="display_name"
                      item-value="customer_code"
                      label="Search and Select Client"
                      prepend-inner-icon="ri-search-line"
                      :loading="loadingClients"
                      :custom-filter="customClientFilter"
                      clearable
                      variant="outlined"
                      @update:model-value="onClientChange"
                    >
                      <template #no-data>
                        <VListItem>
                          <VListItemTitle>
                            {{
                              clients.length === 0
                                ? "No clients found"
                                : "Start typing to search..."
                            }}
                          </VListItemTitle>
                        </VListItem>
                      </template>
                    </VAutocomplete>

                    <!-- Client Details Preview -->
                    <VCard v-if="selectedClientDetails" variant="tonal" class="mt-4">
                      <VCardTitle class="text-subtitle-1">
                        <VIcon icon="ri-user-line" class="me-2" />
                        Client Information
                      </VCardTitle>
                      <VCardText>
                        <VRow dense>
                          <VCol cols="12">
                            <strong>{{
                              selectedClientDetails.display_name?.replace(
                                selectedClientDetails.customer_code + " - ",
                                "",
                              )
                            }}</strong>
                          </VCol>
                          <VCol cols="12" v-if="selectedClientDetails.address1">
                            <div class="text-caption text-medium-emphasis">Address</div>
                            <div>{{ selectedClientDetails.address1 }}</div>
                            <div v-if="selectedClientDetails.address2">
                              {{ selectedClientDetails.address2 }}
                            </div>
                            <div
                              v-if="selectedClientDetails.city || selectedClientDetails.province"
                            >
                              {{ selectedClientDetails.city
                              }}{{
                                selectedClientDetails.city && selectedClientDetails.province
                                  ? ", "
                                  : ""
                              }}{{ selectedClientDetails.province }}
                              {{ selectedClientDetails.postal_code }}
                            </div>
                          </VCol>
                          <VCol cols="6" v-if="selectedClientDetails.phone">
                            <div class="text-caption text-medium-emphasis">Phone</div>
                            <div>{{ selectedClientDetails.phone }}</div>
                          </VCol>
                          <VCol cols="6" v-if="selectedClientDetails.email">
                            <div class="text-caption text-medium-emphasis">Email</div>
                            <div>{{ selectedClientDetails.email }}</div>
                          </VCol>
                        </VRow>
                      </VCardText>
                    </VCard>
                  </VCol>
                </VRow>
              </VCardText>
              <VCardActions class="justify-center pb-6">
                <VBtn
                  color="primary"
                  size="large"
                  :disabled="!selectedClient"
                  @click="currentStep = 2"
                >
                  Continue to Policy Selection
                  <VIcon icon="ri-arrow-right-line" class="ms-2" />
                </VBtn>
              </VCardActions>
            </VCard>
          </VWindowItem>

          <!-- Step 2: Select Policy -->
          <VWindowItem :value="2">
            <VCard flat>
              <VCardText class="py-8">
                <VRow justify="center">
                  <VCol cols="12" md="8" lg="6">
                    <VSelect
                      v-model="selectedPolicy"
                      :items="policies"
                      item-title="policy_display"
                      item-value="id"
                      label="Select Policy"
                      prepend-inner-icon="ri-file-text-line"
                      :loading="loadingPolicies"
                      clearable
                      variant="outlined"
                    >
                      <template #no-data>
                        <VListItem>
                          <VListItemTitle>No policies found for this client</VListItemTitle>
                        </VListItem>
                      </template>
                    </VSelect>

                    <!-- Policy Details Preview -->
                    <VCard v-if="selectedPolicyDetails" variant="tonal" class="mt-4">
                      <VCardTitle class="text-subtitle-1">
                        <VIcon icon="ri-information-line" class="me-2" />
                        Policy Information
                      </VCardTitle>
                      <VCardText>
                        <VRow dense>
                          <VCol cols="12" sm="6">
                            <div class="text-caption text-medium-emphasis">Policy Number</div>
                            <div class="font-weight-medium">
                              {{ selectedPolicyDetails.policy_number }}
                            </div>
                          </VCol>
                          <VCol cols="12" sm="6" v-if="selectedPolicyDetails.insurance_company">
                            <div class="text-caption text-medium-emphasis">Insurance Company</div>
                            <div>{{ selectedPolicyDetails.insurance_company }}</div>
                          </VCol>
                          <VCol cols="12" sm="6" v-if="selectedPolicyDetails.line_of_business">
                            <div class="text-caption text-medium-emphasis">Line of Business</div>
                            <div>{{ selectedPolicyDetails.line_of_business }}</div>
                          </VCol>
                          <VCol cols="12" sm="6" v-if="selectedPolicyDetails.start_date">
                            <div class="text-caption text-medium-emphasis">Coverage Period</div>
                            <div>
                              {{ formatDateOnly(selectedPolicyDetails.start_date) }} -
                              {{ formatDateOnly(selectedPolicyDetails.expiry_date) }}
                            </div>
                          </VCol>
                        </VRow>
                      </VCardText>
                    </VCard>

                    <!-- Certificate Type Selection -->
                    <VSelect
                      v-if="selectedPolicy"
                      v-model="certificateType"
                      :items="certificateTypes"
                      item-title="label"
                      item-value="value"
                      label="Certificate Type"
                      prepend-inner-icon="ri-file-shield-line"
                      variant="outlined"
                      class="mt-4"
                    />
                  </VCol>
                </VRow>
              </VCardText>
              <VCardActions class="justify-center pb-6">
                <VBtn variant="outlined" size="large" @click="currentStep = 1">
                  <VIcon icon="ri-arrow-left-line" class="me-2" />
                  Back
                </VBtn>
                <VBtn
                  color="primary"
                  size="large"
                  :disabled="!selectedPolicy || !certificateType"
                  @click="currentStep = 3"
                >
                  Continue to Details
                  <VIcon icon="ri-arrow-right-line" class="ms-2" />
                </VBtn>
              </VCardActions>
            </VCard>
          </VWindowItem>

          <!-- Step 3: Certificate Details -->
          <VWindowItem :value="3">
            <VCard flat>
              <VCardText class="py-8">
                <VRow justify="center">
                  <VCol cols="12" md="10" lg="8">
                    <!-- Certificate Holder (for all types) -->
                    <VCard variant="outlined" class="mb-4">
                      <VCardTitle class="text-subtitle-1 bg-grey-lighten-4">
                        <VIcon icon="ri-briefcase-line" class="me-2" />
                        Certificate Holder
                        <VChip size="small" class="ms-2" color="info" variant="outlined"
                          >Optional</VChip
                        >
                      </VCardTitle>
                      <VCardText>
                        <VAutocomplete
                          v-model="selectedCertificateHolder"
                          :items="contacts"
                          item-title="full_name"
                          item-value="id"
                          label="Select Certificate Holder"
                          prepend-inner-icon="ri-briefcase-line"
                          :loading="loadingContacts"
                          clearable
                          variant="outlined"
                          density="compact"
                        />

                        <VCard v-if="selectedCertificateHolderDetails" variant="tonal" class="mt-3">
                          <VCardText>
                            <strong>{{ selectedCertificateHolderDetails.name }}</strong>
                            <div v-if="selectedCertificateHolderDetails.address1" class="text-sm">
                              {{ selectedCertificateHolderDetails.address1 }}
                              <span v-if="selectedCertificateHolderDetails.address2"
                                ><br />{{ selectedCertificateHolderDetails.address2 }}</span
                              >
                              <br
                                v-if="
                                  selectedCertificateHolderDetails.city ||
                                  selectedCertificateHolderDetails.province
                                "
                              />
                              {{ selectedCertificateHolderDetails.city
                              }}{{
                                selectedCertificateHolderDetails.city &&
                                selectedCertificateHolderDetails.province
                                  ? ", "
                                  : ""
                              }}{{ selectedCertificateHolderDetails.province }}
                              {{ selectedCertificateHolderDetails.postal_code }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCardText>
                    </VCard>

                    <!-- Commercial-specific fields -->
                    <VCard v-if="isCommercial" variant="outlined" class="mb-4">
                      <VCardTitle class="text-subtitle-1 bg-grey-lighten-4">
                        <VIcon icon="ri-building-line" class="me-2" />
                        Commercial Certificate Details
                      </VCardTitle>
                      <VCardText>
                        <VTextarea
                          v-model="commercialFields.certificate_specific_operations"
                          label="Certificate Specific Operations"
                          prepend-inner-icon="ri-file-text-line"
                          rows="3"
                          variant="outlined"
                          class="mb-4"
                        />

                        <!-- Commercial Coverages Display -->
                        <VAlert v-if="loadingCoverage" type="info" variant="tonal" class="mb-4">
                          <VProgressCircular indeterminate size="20" class="me-2" />
                          Loading coverage details...
                        </VAlert>

                        <!-- No Coverage Found -->
                        <VAlert
                          v-if="!loadingCoverage && !commercialCoverage"
                          type="warning"
                          variant="tonal"
                          class="mb-4"
                        >
                          <div class="d-flex align-center justify-space-between">
                            <div>
                              <VIcon icon="ri-alert-line" class="me-2" />
                              No commercial coverage found for this policy. Please add coverage
                              details in the Policies section before generating a certificate.
                            </div>
                            <VBtn
                              color="primary"
                              variant="elevated"
                              size="small"
                              :to="`/policies?client=${selectedClient}`"
                            >
                              Go to Policies
                            </VBtn>
                          </div>
                        </VAlert>

                        <!-- Description of Operations -->
                        <VCard
                          v-if="commercialCoverage?.description_of_operations"
                          variant="outlined"
                          class="mb-4"
                        >
                          <VCardTitle class="text-subtitle-2 bg-grey-lighten-4">
                            <VIcon icon="ri-information-line" class="me-2" size="20" />
                            Description of Operations
                          </VCardTitle>
                          <VCardText class="text-body-2">
                            {{ commercialCoverage.description_of_operations }}
                          </VCardText>
                        </VCard>

                        <!-- Liability Coverage -->
                        <VCard
                          v-if="commercialCoverage?.liability_data"
                          variant="outlined"
                          class="mb-4"
                        >
                          <VCardTitle class="text-subtitle-2 bg-primary-lighten">
                            <VIcon icon="ri-shield-line" class="me-2" size="20" />
                            Liability Coverage
                          </VCardTitle>
                          <VCardText>
                            <!-- Claims Made/Occurrence -->
                            <div
                              v-if="
                                commercialCoverage.additional_coverages?.checkboxes
                                  ?.chk_claims_made ||
                                commercialCoverage.additional_coverages?.checkboxes?.chk_occurrence
                              "
                              class="d-flex justify-space-between align-center py-2 px-2 mb-2 bg-grey-lighten-5 rounded"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_claims_made
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="primary"
                                  size="20"
                                />
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_occurrence
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="primary"
                                  size="20"
                                />
                                <span>{{
                                  commercialCoverage.additional_coverages?.checkboxes
                                    ?.chk_claims_made
                                    ? "Claims Made"
                                    : "Occurrence"
                                }}</span>
                              </div>
                            </div>

                            <!-- General Aggregate -->
                            <div
                              v-if="commercialCoverage.liability_data.general_aggregate"
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon icon="ri-checkbox-circle-fill" color="success" size="20" />
                                <span>General Aggregate</span>
                              </div>
                              <span class="font-weight-medium"
                                >${{
                                  formatCurrency(
                                    commercialCoverage.liability_data.general_aggregate,
                                  )
                                }}</span
                              >
                            </div>

                            <!-- Each Occurrence -->
                            <div
                              v-if="commercialCoverage.liability_data.each_occurrence"
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon icon="ri-checkbox-circle-fill" color="success" size="20" />
                                <span>Each Occurrence</span>
                              </div>
                              <span class="font-weight-medium"
                                >${{
                                  formatCurrency(commercialCoverage.liability_data.each_occurrence)
                                }}</span
                              >
                            </div>

                            <!-- Products & Completed Operations -->
                            <div
                              v-if="
                                commercialCoverage.liability_data
                                  .products_and_completed_operations_aggregate
                              "
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_products_and_completed_operations_aggregate
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="success"
                                  size="20"
                                />
                                <span>Products & Completed Operations</span>
                              </div>
                              <span class="font-weight-medium"
                                >${{
                                  formatCurrency(
                                    commercialCoverage.liability_data
                                      .products_and_completed_operations_aggregate,
                                  )
                                }}</span
                              >
                            </div>

                            <!-- Personal & Advertising Injury -->
                            <div
                              v-if="
                                commercialCoverage.liability_data
                                  .personal_and_advertising_injury_liability
                              "
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_personal_and_advertising_injury_liability
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="success"
                                  size="20"
                                />
                                <span>Personal & Advertising Injury</span>
                              </div>
                              <span class="font-weight-medium"
                                >${{
                                  formatCurrency(
                                    commercialCoverage.liability_data
                                      .personal_and_advertising_injury_liability,
                                  )
                                }}</span
                              >
                            </div>

                            <!-- Additional Options -->
                            <div
                              v-if="
                                commercialCoverage.additional_coverages?.checkboxes
                                  ?.chk_employers_liability
                              "
                              class="d-flex align-center gap-2 py-2 border-b"
                            >
                              <VIcon icon="ri-checkbox-circle-fill" color="success" size="20" />
                              <span>Employers Liability</span>
                            </div>
                            <div
                              v-if="
                                commercialCoverage.additional_coverages?.checkboxes
                                  ?.chk_cross_liability
                              "
                              class="d-flex align-center gap-2 py-2 border-b"
                            >
                              <VIcon icon="ri-checkbox-circle-fill" color="success" size="20" />
                              <span>Cross Liability</span>
                            </div>
                            <div
                              v-if="
                                commercialCoverage.additional_coverages?.checkboxes
                                  ?.chk_waiver_of_subrogation
                              "
                              class="d-flex align-center gap-2 py-2 border-b"
                            >
                              <VIcon icon="ri-checkbox-circle-fill" color="success" size="20" />
                              <span>Waiver of Subrogation</span>
                            </div>

                            <!-- Medical Payments -->
                            <div
                              v-if="commercialCoverage.liability_data.medical_payments"
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_medical_payments
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="success"
                                  size="20"
                                />
                                <span>Medical Payments</span>
                              </div>
                              <span class="font-weight-medium"
                                >${{
                                  formatCurrency(commercialCoverage.liability_data.medical_payments)
                                }}</span
                              >
                            </div>

                            <!-- Tenants Legal Liability -->
                            <div
                              v-if="commercialCoverage.liability_data.tenants_legal_liability"
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_tenants_legal_liability
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="success"
                                  size="20"
                                />
                                <span>Tenants Legal Liability</span>
                              </div>
                              <div class="d-flex align-center gap-3">
                                <span
                                  v-if="
                                    commercialCoverage.additional_coverages?.deductibles
                                      ?.tenants_legal_liability_deductible
                                  "
                                  class="text-caption text-medium-emphasis"
                                  >Ded:
                                  {{
                                    commercialCoverage.additional_coverages.deductibles
                                      .tenants_legal_liability_deductible
                                  }}</span
                                >
                                <span class="font-weight-medium"
                                  >${{
                                    formatCurrency(
                                      commercialCoverage.liability_data.tenants_legal_liability,
                                    )
                                  }}</span
                                >
                              </div>
                            </div>

                            <!-- Non-Owned Automobiles -->
                            <div
                              v-if="commercialCoverage.liability_data.non_owned_automobiles"
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_non_owned_automobiles
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="success"
                                  size="20"
                                />
                                <span>Non-Owned Automobiles</span>
                              </div>
                              <div class="d-flex align-center gap-3">
                                <span
                                  v-if="
                                    commercialCoverage.additional_coverages?.deductibles
                                      ?.non_owned_automobiles_deductible
                                  "
                                  class="text-caption text-medium-emphasis"
                                  >Ded:
                                  {{
                                    commercialCoverage.additional_coverages.deductibles
                                      .non_owned_automobiles_deductible
                                  }}</span
                                >
                                <span class="font-weight-medium"
                                  >${{
                                    formatCurrency(
                                      commercialCoverage.liability_data.non_owned_automobiles,
                                    )
                                  }}</span
                                >
                              </div>
                            </div>

                            <!-- Hired Automobiles -->
                            <div
                              v-if="commercialCoverage.liability_data.hired_automobiles"
                              class="d-flex justify-space-between align-center py-2"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon
                                  v-if="
                                    commercialCoverage.additional_coverages?.checkboxes
                                      ?.chk_hired_automobiles
                                  "
                                  icon="ri-checkbox-circle-fill"
                                  color="success"
                                  size="20"
                                />
                                <span>Hired Automobiles</span>
                              </div>
                              <div class="d-flex align-center gap-3">
                                <span
                                  v-if="
                                    commercialCoverage.additional_coverages?.deductibles
                                      ?.hired_automobiles_deductible
                                  "
                                  class="text-caption text-medium-emphasis"
                                  >Ded:
                                  {{
                                    commercialCoverage.additional_coverages.deductibles
                                      .hired_automobiles_deductible
                                  }}</span
                                >
                                <span class="font-weight-medium"
                                  >${{
                                    formatCurrency(
                                      commercialCoverage.liability_data.hired_automobiles,
                                    )
                                  }}</span
                                >
                              </div>
                            </div>
                          </VCardText>
                        </VCard>

                        <!-- Property Coverage -->
                        <VCard
                          v-if="commercialCoverage?.property_data"
                          variant="outlined"
                          class="mb-4"
                        >
                          <VCardTitle class="text-subtitle-2 bg-success-lighten">
                            <VIcon icon="ri-building-line" class="me-2" size="20" />
                            Property Coverage
                          </VCardTitle>
                          <VCardText>
                            <!-- Building Limit -->
                            <div
                              v-if="commercialCoverage.property_data.building_limit"
                              class="d-flex justify-space-between align-center py-2 border-b"
                            >
                              <span>Building Limit</span>
                              <div class="d-flex align-center gap-3">
                                <span
                                  v-if="commercialCoverage.property_data.building_deductible"
                                  class="text-caption text-medium-emphasis"
                                  >Ded: ${{
                                    formatCurrency(
                                      commercialCoverage.property_data.building_deductible,
                                    )
                                  }}</span
                                >
                                <span class="font-weight-medium"
                                  >${{
                                    formatCurrency(commercialCoverage.property_data.building_limit)
                                  }}</span
                                >
                              </div>
                            </div>

                            <!-- Business Personal Property -->
                            <div
                              v-if="commercialCoverage.property_data.business_personal_property"
                              class="d-flex justify-space-between align-center py-2"
                            >
                              <span>Business Personal Property</span>
                              <div class="d-flex align-center gap-3">
                                <span
                                  v-if="commercialCoverage.property_data.bpp_deductible"
                                  class="text-caption text-medium-emphasis"
                                  >Ded: ${{
                                    formatCurrency(commercialCoverage.property_data.bpp_deductible)
                                  }}</span
                                >
                                <span class="font-weight-medium"
                                  >${{
                                    formatCurrency(
                                      commercialCoverage.property_data.business_personal_property,
                                    )
                                  }}</span
                                >
                              </div>
                            </div>
                          </VCardText>
                        </VCard>

                        <!-- Additional Coverages -->
                        <VCard
                          v-if="
                            commercialCoverage?.additional_coverages?.checkboxes
                              ?.chk_excess_liability
                          "
                          variant="outlined"
                          class="mb-4"
                        >
                          <VCardTitle class="text-subtitle-2 bg-error-lighten">
                            <VIcon icon="ri-shield-star-line" class="me-2" size="20" />
                            Excess Liability
                          </VCardTitle>
                          <VCardText>
                            <div
                              v-if="
                                commercialCoverage.additional_coverages.excess_liability?.amount
                              "
                              class="d-flex justify-space-between align-center py-2"
                            >
                              <div class="d-flex align-center gap-2">
                                <VIcon icon="ri-checkbox-circle-fill" color="success" size="20" />
                                <span>Excess Liability Amount</span>
                              </div>
                              <span class="font-weight-medium">{{
                                commercialCoverage.additional_coverages.excess_liability.amount
                              }}</span>
                            </div>
                            <div
                              v-if="
                                commercialCoverage.additional_coverages.excess_liability
                                  ?.insurance_company
                              "
                              class="text-caption text-medium-emphasis mt-2"
                            >
                              Insurance Company:
                              {{
                                commercialCoverage.additional_coverages.excess_liability
                                  .insurance_company
                              }}
                            </div>
                          </VCardText>
                        </VCard>

                        <!-- Named Insured -->
                        <VDivider class="my-4" />
                        <div class="text-subtitle-2 mb-3">
                          <VIcon icon="ri-account-box-line" class="me-2" />
                          Named Insured
                        </div>
                        <VCheckbox
                          v-model="commercialFields.same_as_certificate_holder"
                          label="Same as Certificate Holder"
                          density="compact"
                          @update:model-value="onNamedInsuredCheckboxChange"
                        />

                        <VAutocomplete
                          v-if="!commercialFields.same_as_certificate_holder"
                          v-model="commercialFields.named_insured"
                          :items="contacts"
                          item-title="full_name"
                          item-value="id"
                          label="Select Named Insured"
                          prepend-inner-icon="ri-account-box-line"
                          :loading="loadingContacts"
                          clearable
                          variant="outlined"
                          density="compact"
                        />

                        <VCard v-if="namedInsuredDetails" variant="tonal" class="mt-3">
                          <VCardText>
                            <strong>{{ namedInsuredDetails.name }}</strong>
                            <div v-if="namedInsuredDetails.address1" class="text-sm">
                              {{ namedInsuredDetails.address1 }}
                              <span v-if="namedInsuredDetails.address2"
                                ><br />{{ namedInsuredDetails.address2 }}</span
                              >
                              <br v-if="namedInsuredDetails.city || namedInsuredDetails.province" />
                              {{ namedInsuredDetails.city
                              }}{{
                                namedInsuredDetails.city && namedInsuredDetails.province
                                  ? ", "
                                  : ""
                              }}{{ namedInsuredDetails.province }}
                              {{ namedInsuredDetails.postal_code }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCardText>
                    </VCard>

                    <!-- Auto/Liability-specific fields -->
                    <VCard v-if="isAutoOrLiability" variant="outlined" class="mb-4">
                      <VCardTitle class="text-subtitle-1 bg-grey-lighten-4">
                        <VIcon icon="ri-car-line" class="me-2" />
                        {{ certificateType === "auto_binder" ? "Auto" : "Liability" }} Details
                      </VCardTitle>
                      <VCardText>
                        <VRow>
                          <VCol cols="12" md="6">
                            <VTextField
                              v-model="autoFields.vehicle_insured"
                              label="Vehicle Insured"
                              prepend-inner-icon="ri-car-line"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="6">
                            <VTextField
                              v-model="autoFields.vin"
                              label="VIN"
                              prepend-inner-icon="ri-file-text-line"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="autoFields.auto_liability"
                              label="Auto Liability"
                              prepend-inner-icon="ri-shield-line"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="autoFields.auto_collision"
                              label="Auto Collision"
                              prepend-inner-icon="ri-alarm-warning-line"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="autoFields.auto_comprehensive"
                              label="Auto Comprehensive"
                              prepend-inner-icon="ri-shield-check-line"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12">
                            <VTextField
                              v-model="autoFields.other_coverages"
                              label="Other Coverages"
                              prepend-inner-icon="ri-list-check"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                        </VRow>
                      </VCardText>
                    </VCard>

                    <!-- Home-specific fields -->
                    <VCard v-if="isHome" variant="outlined" class="mb-4">
                      <VCardTitle class="text-subtitle-1 bg-grey-lighten-4">
                        <VIcon icon="ri-home-line" class="me-2" />
                        Home Binder Details
                      </VCardTitle>
                      <VCardText>
                        <VRow>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="homeFields.home_value"
                              label="Home Value"
                              prepend-inner-icon="ri-home-line"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="homeFields.home_liability"
                              label="Home Liability"
                              prepend-inner-icon="ri-shield-line"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="homeFields.other_coverages"
                              label="Other Coverages"
                              prepend-inner-icon="ri-list-check"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                        </VRow>
                      </VCardText>
                    </VCard>
                  </VCol>
                </VRow>
              </VCardText>
              <VCardActions class="justify-center pb-6">
                <VBtn variant="outlined" size="large" @click="currentStep = 2">
                  <VIcon icon="ri-arrow-left-line" class="me-2" />
                  Back
                </VBtn>
                <VBtn color="primary" size="large" @click="currentStep = 4">
                  Review & Generate
                  <VIcon icon="ri-arrow-right-line" class="ms-2" />
                </VBtn>
              </VCardActions>
            </VCard>
          </VWindowItem>

          <!-- Step 4: Review & Generate -->
          <VWindowItem :value="4">
            <VCard flat>
              <VCardText class="py-8">
                <VRow justify="center">
                  <VCol cols="12" md="10" lg="8">
                    <!-- Summary Cards -->
                    <VCard variant="outlined" class="mb-3">
                      <VCardTitle class="text-subtitle-1 bg-primary-lighten-5">
                        <VIcon icon="ri-user-line" class="me-2" />
                        Client
                      </VCardTitle>
                      <VCardText>
                        <div class="font-weight-medium">
                          {{
                            selectedClientDetails?.display_name?.replace(
                              selectedClientDetails.customer_code + " - ",
                              "",
                            )
                          }}
                        </div>
                        <div class="text-caption text-medium-emphasis">
                          {{ selectedClientDetails?.customer_code }}
                        </div>
                      </VCardText>
                    </VCard>

                    <VCard variant="outlined" class="mb-3">
                      <VCardTitle class="text-subtitle-1 bg-primary-lighten-5">
                        <VIcon icon="ri-file-text-line" class="me-2" />
                        Policy
                      </VCardTitle>
                      <VCardText>
                        <VRow dense>
                          <VCol cols="6">
                            <div class="text-caption text-medium-emphasis">Policy Number</div>
                            <div class="font-weight-medium">
                              {{ selectedPolicyDetails?.policy_number }}
                            </div>
                          </VCol>
                          <VCol cols="6">
                            <div class="text-caption text-medium-emphasis">Line of Business</div>
                            <div>{{ selectedPolicyDetails?.line_of_business }}</div>
                          </VCol>
                        </VRow>
                      </VCardText>
                    </VCard>

                    <VCard variant="outlined" class="mb-3">
                      <VCardTitle class="text-subtitle-1 bg-primary-lighten-5">
                        <VIcon icon="ri-file-shield-line" class="me-2" />
                        Certificate Type
                      </VCardTitle>
                      <VCardText>
                        <div class="font-weight-medium">
                          {{ certificateTypes.find((t) => t.value === certificateType)?.label }}
                        </div>
                      </VCardText>
                    </VCard>

                    <VCard v-if="selectedCertificateHolder" variant="outlined" class="mb-3">
                      <VCardTitle class="text-subtitle-1 bg-primary-lighten-5">
                        <VIcon icon="ri-briefcase-line" class="me-2" />
                        Certificate Holder
                      </VCardTitle>
                      <VCardText>
                        <div class="font-weight-medium">
                          {{ selectedCertificateHolderDetails?.name }}
                        </div>
                      </VCardText>
                    </VCard>
                  </VCol>
                </VRow>
              </VCardText>
              <VCardActions class="justify-center pb-6">
                <VBtn
                  variant="outlined"
                  size="large"
                  @click="currentStep = 3"
                  :disabled="generating"
                >
                  <VIcon icon="ri-arrow-left-line" class="me-2" />
                  Back
                </VBtn>
                <VBtn
                  color="success"
                  size="large"
                  :loading="generating"
                  @click="generateCertificate"
                >
                  <VIcon icon="ri-download-line" class="me-2" />
                  Generate & Download
                </VBtn>
              </VCardActions>
            </VCard>
          </VWindowItem>
        </VWindow>

        <!-- Recent Documents Section (Always visible at bottom) -->
        <VDivider class="my-8" />

        <VCard variant="outlined">
          <VCardTitle class="text-h6 d-flex justify-space-between align-center">
            <div>
              <VIcon icon="ri-history-line" class="me-2" />
              Recent Documents
            </div>
            <VBtn
              v-if="selectedClient"
              size="small"
              variant="text"
              color="primary"
              @click="loadDocuments"
            >
              <VIcon icon="ri-refresh-line" />
            </VBtn>
          </VCardTitle>
          <VCardText>
            <div v-if="!selectedClient" class="text-center text-medium-emphasis py-8">
              <VIcon icon="ri-information-line" size="48" class="mb-2" />
              <div>Select a client to view their documents</div>
            </div>

            <div v-else-if="loadingDocuments" class="text-center py-8">
              <VProgressCircular indeterminate color="primary" />
            </div>

            <div v-else-if="documents.length === 0" class="text-center text-medium-emphasis py-8">
              <VIcon icon="ri-file-line" size="48" class="mb-2" />
              <div>No documents found</div>
            </div>

            <VList v-else density="compact">
              <VListItem v-for="doc in documents" :key="doc.id" class="px-2">
                <template #prepend>
                  <VIcon icon="ri-file-line" class="me-2" />
                </template>

                <VListItemTitle>{{ doc.original_filename || doc.filename }}</VListItemTitle>
                <VListItemSubtitle>
                  {{ formatDate(doc.created_at) }}
                  <span v-if="doc.certificate_holder_name" class="ms-2">
                    • {{ doc.certificate_holder_name }}
                  </span>
                </VListItemSubtitle>

                <template #append>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    @click="downloadDocument(doc)"
                    title="Download DOCX"
                  >
                    <VIcon icon="ri-download-line" />
                  </VBtn>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    @click="downloadDocumentPDF(doc)"
                    title="Download PDF"
                  >
                    <VIcon icon="ri-file-pdf-line" />
                  </VBtn>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    color="error"
                    @click="confirmDelete(doc)"
                    title="Delete"
                  >
                    <VIcon icon="ri-delete-bin-line" />
                  </VBtn>
                </template>
              </VListItem>
            </VList>
          </VCardText>
        </VCard>
      </VCardText>
    </VCard>

    <!-- Delete Confirmation Dialog -->
    <VDialog v-model="deleteDialog" max-width="400">
      <VCard>
        <VCardTitle>Confirm Delete</VCardTitle>
        <VCardText>
          Are you sure you want to delete this document? This action cannot be undone.
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="deleteDialog = false">Cancel</VBtn>
          <VBtn color="error" variant="text" @click="deleteDocument" :loading="deleting"
            >Delete</VBtn
          >
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Success Dialog -->
    <VDialog v-model="successDialog" max-width="500">
      <VCard>
        <VCardTitle class="text-center">
          <VIcon icon="ri-checkbox-circle-line" color="success" size="64" class="mb-2" />
          <div class="text-h5">Certificate Generated!</div>
        </VCardTitle>
        <VCardText class="text-center">
          <p class="mb-4">Your certificate has been generated and downloaded successfully.</p>
          <VBtn color="primary" @click="resetWizard"> Generate Another Certificate </VBtn>
          <VBtn variant="text" @click="successDialog = false" class="ms-2"> Close </VBtn>
        </VCardText>
      </VCard>
    </VDialog>

    <!-- Snackbar for notifications -->
    <VSnackbar v-model="snackbar" :color="snackbarColor" :timeout="3000">
      {{ snackbarText }}
    </VSnackbar>
  </div>
</template>

<script setup>
// Stepper
const currentStep = ref(1);
const successDialog = ref(false);

import { ref, computed, onMounted, watch } from "vue";
import { clientApi, policyApi, certificateApi, commercialCoverageApi } from "@/services/api";
import VStepperIcon from "@/components/VStepperIcon.vue";
import VStepperStepIcon from "@/components/VStepperStepIcon.vue";

// State
const clients = ref([]);
const selectedClient = ref(null);
const selectedClientDetails = ref(null);
const policies = ref([]);
const selectedPolicy = ref(null);
const selectedPolicyDetails = ref(null);
const certificateType = ref("commercial_certificate");
const contacts = ref([]);
const selectedCertificateHolder = ref(null);
const documents = ref([]);

// Certificate-specific fields
const autoFields = ref({
  vehicle_insured: "",
  vin: "",
  auto_liability: "",
  auto_collision: "",
  auto_comprehensive: "",
  other_coverages: "",
});

const homeFields = ref({
  home_value: "",
  home_liability: "",
  other_coverages: "",
});

const commercialFields = ref({
  certificate_specific_operations: "",
  named_insured: null,
  same_as_certificate_holder: false,
});

const commercialCoverage = ref(null);
const loadingCoverage = ref(false);

const deleteDialog = ref(false);
const documentToDelete = ref(null);

// Loading states
const loadingClients = ref(false);
const loadingPolicies = ref(false);
const loadingContacts = ref(false);
const loadingDocuments = ref(false);
const generating = ref(false);
const deleting = ref(false);

// Snackbar
const snackbar = ref(false);
const snackbarText = ref("");
const snackbarColor = ref("success");

// Certificate types
const certificateTypes = [
  { label: "Commercial Certificate", value: "commercial_certificate" },
  { label: "Auto Binder", value: "auto_binder" },
  { label: "Home Binder", value: "home_binder" },
  { label: "Liability Slip", value: "liability_slip" },
];

// Computed
const canGenerate = computed(() => {
  return selectedClient.value && selectedPolicy.value && certificateType.value;
});

const showCertificateHolder = computed(() => {
  return (
    certificateType.value === "commercial_certificate" || certificateType.value === "home_binder"
  );
});

const isAutoOrLiability = computed(() => {
  return certificateType.value === "auto_binder" || certificateType.value === "liability_slip";
});

const isHome = computed(() => {
  return certificateType.value === "home_binder";
});

const isCommercial = computed(() => {
  return certificateType.value === "commercial_certificate";
});

const selectedCertificateHolderDetails = computed(() => {
  if (!selectedCertificateHolder.value) return null;
  return contacts.value.find((c) => c.id === selectedCertificateHolder.value) || null;
});

const namedInsuredDetails = computed(() => {
  if (commercialFields.value.same_as_certificate_holder) {
    return selectedCertificateHolderDetails.value;
  }
  if (!commercialFields.value.named_insured) return null;
  return contacts.value.find((c) => c.id === commercialFields.value.named_insured) || null;
});

const stepperItems = computed(() => [
  {
    value: 1,
    title: "Select Client",
    icon: currentStep.value > 1 ? "ri-checkbox-circle-line" : "ri-user-line",
    complete: currentStep.value > 1,
    color: currentStep.value > 1 ? "success" : "primary",
  },
  {
    value: 2,
    title: "Select Policy",
    icon: currentStep.value > 2 ? "ri-checkbox-circle-line" : "ri-file-text-line",
    complete: currentStep.value > 2,
    color: currentStep.value > 2 ? "success" : currentStep.value === 2 ? "primary" : "grey",
  },
  {
    value: 3,
    title: "Certificate Details",
    icon: currentStep.value > 3 ? "ri-checkbox-circle-line" : "ri-file-shield-line",
    complete: currentStep.value > 3,
    color: currentStep.value > 3 ? "success" : currentStep.value === 3 ? "primary" : "grey",
  },
  {
    value: 4,
    title: "Review & Generate",
    icon: "ri-checkbox-multiple-line",
    complete: false,
    color: currentStep.value === 4 ? "primary" : "grey",
  },
]);

// Removed formattedCoverages computed - now using direct data binding in template

// Methods

const resetWizard = () => {
  currentStep.value = 1;
  selectedClient.value = null;
  selectedClientDetails.value = null;
  selectedPolicy.value = null;
  selectedPolicyDetails.value = null;
  policies.value = [];
  certificateType.value = "commercial_certificate";
  selectedCertificateHolder.value = null;
  clearCertificateFields();
  successDialog.value = false;
};

const loadClients = async () => {
  try {
    loadingClients.value = true;
    const response = await clientApi.getAll({ per_page: 1000 });

    console.log("Client API Response:", response.data);

    // Handle different response structures
    let clientData = [];
    if (response.data.data && Array.isArray(response.data.data)) {
      // Response has data property with array
      clientData = response.data.data;
    } else if (Array.isArray(response.data)) {
      // Direct array response
      clientData = response.data;
    } else if (response.data.clients && Array.isArray(response.data.clients)) {
      // Clients in a nested property
      clientData = response.data.clients;
    }

    console.log("Client Data:", clientData);
    console.log("Client Data Length:", clientData?.length);

    if (!Array.isArray(clientData)) {
      console.error("Client data is not an array:", clientData);
      clients.value = [];
      return;
    }

    clients.value = clientData.map((client) => {
      // Create display name with fallback to company name
      const personalName = `${client.first_name || ""} ${client.last_name || ""}`.trim();
      const displayName = personalName || client.company_name || "Unknown";

      return {
        ...client,
        display_name: `${client.customer_code} - ${displayName}`,
        // Search string includes all searchable fields
        search_string:
          `${client.customer_code} ${client.first_name || ""} ${client.last_name || ""} ${client.company_name || ""}`.toLowerCase(),
      };
    });

    console.log("Mapped Clients:", clients.value.length);
  } catch (error) {
    showError("Failed to load clients");
    console.error("Error loading clients:", error);
  } finally {
    loadingClients.value = false;
  }
};

// Custom filter function for client search
const customClientFilter = (itemTitle, queryText, item) => {
  const query = queryText.toLowerCase();
  return item.raw.search_string.includes(query);
};

// Helper function to format currency
const formatCurrency = (value) => {
  if (!value) return "0";
  // Parse the value - remove $ and commas if present
  const str = String(value).replace(/[$,]/g, "");
  const num = parseFloat(str);
  if (isNaN(num)) return "0";
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(num);
};

// Helper function to format coverage keys
const formatCoverageKey = (key) => {
  return key.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase());
};

const onClientChange = async (customerCode) => {
  selectedPolicy.value = null;
  selectedPolicyDetails.value = null;
  policies.value = [];
  documents.value = [];

  if (customerCode) {
    // Find client details from loaded clients
    selectedClientDetails.value =
      clients.value.find((c) => c.customer_code === customerCode) || null;

    await Promise.all([loadPolicies(customerCode), loadDocuments(), loadContacts()]);
  } else {
    selectedClientDetails.value = null;
  }
};

const loadPolicies = async (customerCode) => {
  try {
    loadingPolicies.value = true;
    const response = await clientApi.getOne(customerCode, {
      include: "policies",
    });

    const clientPolicies = response.data.policies || [];
    console.log("Raw policies from API:", clientPolicies);

    // Show all policies
    policies.value = clientPolicies.map((policy) => {
      console.log(
        "Policy:",
        policy.id,
        "Number:",
        policy.policy_number,
        "Active:",
        policy.is_active,
      );
      return {
        ...policy,
        policy_display: `${policy.policy_number || "N/A"} - ${policy.line_of_business || "Unknown"}`,
      };
    });

    console.log(`Loaded ${policies.value.length} policies for client ${customerCode}`);
  } catch (error) {
    showError("Failed to load policies");
    console.error("Error loading policies:", error);
  } finally {
    loadingPolicies.value = false;
  }
};

// Watch for policy selection changes
watch(selectedPolicy, (newPolicyId) => {
  if (newPolicyId) {
    // Find full policy details
    selectedPolicyDetails.value = policies.value.find((p) => p.id === newPolicyId) || null;

    // Load commercial coverage if commercial certificate
    if (certificateType.value === "commercial_certificate") {
      loadCommercialCoverage(newPolicyId);
    }
  } else {
    selectedPolicyDetails.value = null;
    commercialCoverage.value = null;
  }
});

const loadContacts = async () => {
  try {
    loadingContacts.value = true;
    const response = await certificateApi.getContacts();
    // Handle both old format (array) and new format (object with data array)
    const contactsData = Array.isArray(response.data) ? response.data : response.data.data || [];
    contacts.value = contactsData.map((contact) => ({
      ...contact,
      full_name: contact.name || "Unknown",
    }));
  } catch (error) {
    console.error("Error loading contacts:", error);
  } finally {
    loadingContacts.value = false;
  }
};

const loadDocuments = async () => {
  if (!selectedClient.value) return;

  try {
    loadingDocuments.value = true;
    const response = await certificateApi.getClientDocuments(selectedClient.value);
    documents.value = Array.isArray(response.data) ? response.data : [];
  } catch (error) {
    // Don't show error for documents - just log it
    console.warn("Could not load documents:", error);
    documents.value = [];
  } finally {
    loadingDocuments.value = false;
  }
};

const generateCertificate = async () => {
  try {
    generating.value = true;

    const payload = {};

    // Add certificate holder for all certificate types (if selected)
    if (selectedCertificateHolder.value) {
      payload.certificate_holder = { id: selectedCertificateHolder.value };
    }

    // Add auto/liability specific fields
    if (isAutoOrLiability.value) {
      Object.assign(payload, {
        vehicle_insured: autoFields.value.vehicle_insured || undefined,
        vin: autoFields.value.vin || undefined,
        auto_liability: autoFields.value.auto_liability || undefined,
        auto_collision: autoFields.value.auto_collision || undefined,
        auto_comprehensive: autoFields.value.auto_comprehensive || undefined,
        other_coverages: autoFields.value.other_coverages || undefined,
      });
    }

    // Add home specific fields
    if (isHome.value) {
      Object.assign(payload, {
        home_value: homeFields.value.home_value || undefined,
        home_liability: homeFields.value.home_liability || undefined,
        other_coverages: homeFields.value.other_coverages || undefined,
      });
    }

    // Add commercial specific fields
    if (isCommercial.value) {
      if (commercialFields.value.certificate_specific_operations) {
        payload.certificate_specific_operations =
          commercialFields.value.certificate_specific_operations;
      }
      // Handle named insured - if checkbox is checked, use certificate holder
      if (commercialFields.value.same_as_certificate_holder && selectedCertificateHolder.value) {
        payload.named_insured = { id: selectedCertificateHolder.value };
      } else if (commercialFields.value.named_insured) {
        payload.named_insured = { id: commercialFields.value.named_insured };
      }
    }

    // Remove undefined values
    Object.keys(payload).forEach((key) => {
      if (payload[key] === undefined) {
        delete payload[key];
      }
    });

    const response = await certificateApi.generate(
      selectedPolicy.value,
      certificateType.value,
      payload,
    );

    // Download the file
    if (response.data.download_url) {
      window.open(response.data.download_url, "_blank");
    }

    successDialog.value = true;

    // Reload documents
    await loadDocuments();

    // Clear form fields after successful generation
    clearCertificateFields();
  } catch (error) {
    showError("Failed to generate certificate");
    console.error("Error generating certificate:", error);
  } finally {
    generating.value = false;
  }
};

const clearCertificateFields = () => {
  autoFields.value = {
    vehicle_insured: "",
    vin: "",
    auto_liability: "",
    auto_collision: "",
    auto_comprehensive: "",
    other_coverages: "",
  };

  homeFields.value = {
    home_value: "",
    home_liability: "",
    other_coverages: "",
  };

  commercialFields.value = {
    certificate_specific_operations: "",
    named_insured: null,
    same_as_certificate_holder: false,
  };

  selectedCertificateHolder.value = null;
};

const downloadDocument = (doc) => {
  window.open(`/api/clients/${selectedClient.value}/documents/${doc.id}`, "_blank");
};

const downloadDocumentPDF = async (doc) => {
  try {
    const response = await certificateApi.downloadPDF(selectedClient.value, doc.id);
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", (doc.original_filename || doc.filename).replace(".docx", ".pdf"));
    document.body.appendChild(link);
    link.click();
    link.remove();
  } catch (error) {
    showError("Failed to download PDF");
    console.error("Error downloading PDF:", error);
  }
};

const confirmDelete = (doc) => {
  documentToDelete.value = { ...doc, customerCode: selectedClient.value };
  deleteDialog.value = true;
};

const deleteDocument = async () => {
  try {
    deleting.value = true;
    await certificateApi.deleteDocument(
      documentToDelete.value.customerCode,
      documentToDelete.value.id,
    );

    showSuccess("Document deleted successfully");
    deleteDialog.value = false;

    // Reload documents
    await loadDocuments();
  } catch (error) {
    showError("Failed to delete document");
    console.error("Error deleting document:", error);
  } finally {
    deleting.value = false;
  }
};

// Load commercial coverage for policy
const loadCommercialCoverage = async (policyId) => {
  if (!policyId) {
    commercialCoverage.value = null;
    return;
  }

  try {
    loadingCoverage.value = true;
    const response = await commercialCoverageApi.getByPolicy(policyId);
    commercialCoverage.value = response.data;
    console.log("Loaded commercial coverage:", commercialCoverage.value);
  } catch (error) {
    console.warn("No commercial coverage found for policy:", error);
    commercialCoverage.value = null;
  } finally {
    loadingCoverage.value = false;
  }
};

// Handle named insured checkbox change
const onNamedInsuredCheckboxChange = (checked) => {
  if (checked) {
    commercialFields.value.named_insured = selectedCertificateHolder.value;
  } else {
    commercialFields.value.named_insured = null;
  }
};

const formatDate = (dateString) => {
  if (!dateString) return "N/A";
  const date = new Date(dateString);
  return date.toLocaleDateString() + " " + date.toLocaleTimeString();
};

const formatDateOnly = (dateString) => {
  if (!dateString) return "N/A";
  const date = new Date(dateString);
  return date.toLocaleDateString();
};

const showSuccess = (message) => {
  snackbarText.value = message;
  snackbarColor.value = "success";
  snackbar.value = true;
};

const showError = (message) => {
  snackbarText.value = message;
  snackbarColor.value = "error";
  snackbar.value = true;
};

// Watch for certificate type changes to clear fields
watch(certificateType, () => {
  clearCertificateFields();
  // Also reload coverage if policy is selected and switching to commercial
  if (certificateType.value === "commercial_certificate" && selectedPolicy.value) {
    loadCommercialCoverage(selectedPolicy.value);
  } else {
    commercialCoverage.value = null;
  }
});

// Lifecycle
onMounted(() => {
  loadClients();
});
</script>

<style scoped>
.v-list-item {
  border-bottom: 1px solid rgba(var(--v-border-color), 0.12);
}

.v-list-item:last-child {
  border-bottom: none;
}

.client-info > div,
.policy-info > div {
  padding: 4px 0;
  font-size: 14px;
}

.coverage-display {
  font-size: 14px;
}

.coverage-display ul {
  list-style-type: none;
  padding-left: 0;
  margin: 0;
}

.coverage-display li {
  padding: 4px 0;
  border-bottom: 1px solid rgba(var(--v-border-color), 0.06);
}

.coverage-display li:last-child {
  border-bottom: none;
}

.contact-info {
  padding: 4px;
  font-size: 14px;
}

.contact-info div {
  margin: 2px 0;
}
</style>
