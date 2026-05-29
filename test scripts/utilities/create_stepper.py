#!/usr/bin/env python3
"""
Script to create the new stepper-based certificates.vue file
"""

template_content = '''<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div class="d-flex align-center">
          <VIcon icon="mdi-certificate" class="me-2" />
          Certificate Generator
        </div>
        <VBtn
          v-if="currentStep > 1 && currentStep < 5"
          variant="text"
          @click="resetWizard"
        >
          <VIcon icon="mdi-restart" class="me-1" />
          Start Over
        </VBtn>
      </VCardTitle>

      <VCardText>
        <!-- Stepper Header -->
        <VStepper
          v-model="currentStep"
          :items="['1', '2', '3', '4']"
          alt-labels
          hide-actions
          class="mb-6"
        >
          <template #item.1>
            <div class="text-center">
              <VIcon 
                :icon="currentStep > 1 ? 'mdi-check-circle' : 'mdi-account'"
                :color="currentStep > 1 ? 'success' : 'primary'"
                size="32"
              />
              <div class="text-caption mt-1">Select Client</div>
            </div>
          </template>
          <template #item.2>
            <div class="text-center">
              <VIcon 
                :icon="currentStep > 2 ? 'mdi-check-circle' : 'mdi-file-document'"
                :color="currentStep > 2 ? 'success' : currentStep === 2 ? 'primary' : 'grey'"
                size="32"
              />
              <div class="text-caption mt-1">Select Policy</div>
            </div>
          </template>
          <template #item.3>
            <div class="text-center">
              <VIcon 
                :icon="currentStep > 3 ? 'mdi-check-circle' : 'mdi-file-certificate'"
                :color="currentStep > 3 ? 'success' : currentStep === 3 ? 'primary' : 'grey'"
                size="32"
              />
              <div class="text-caption mt-1">Certificate Details</div>
            </div>
          </template>
          <template #item.4>
            <div class="text-center">
              <VIcon 
                icon="mdi-check-all"
                :color="currentStep === 4 ? 'primary' : 'grey'"
                size="32"
              />
              <div class="text-caption mt-1">Review & Generate</div>
            </div>
          </template>
        </VStepper>

        <!-- Step Content -->
        <VWindow v-model="currentStep">
'''

# Write to file
output_path = r'D:\Insurance Client Management\frontend-new\src\views\pages\certificates.vue'

# Read the backup file to get the script section
backup_path = r'D:\Insurance Client Management\frontend-new\src\views\pages\certificates.vue.backup'

with open(backup_path, 'r', encoding='utf-8') as f:
    backup_content = f.read()
    
# Extract the script section from backup
script_start = backup_content.find('<script setup>')
if script_start == -1:
    print("Error: Could not find <script setup> in backup file")
    exit(1)

script_section = backup_content[script_start:]

# Build the complete new file with stepper template + original script
new_content = template_content + '''
          <!-- Step 1: Select Client -->
          <VWindowItem :value="1">
            <VCard flat>
              <VCardText class="text-center py-8">
                <VIcon icon="mdi-account-search" size="64" color="primary" class="mb-4" />
                <h3 class="text-h5 mb-2">Select a Client</h3>
                <p class="text-body-1 text-medium-emphasis mb-6">
                  Choose the client for whom you want to generate a certificate
                </p>

                <VRow justify="center">
                  <VCol cols="12" md="8" lg="6">
                    <VAutocomplete
                      v-model="selectedClient"
                      :items="clients"
                      item-title="display_name"
                      item-value="customer_code"
                      label="Search and Select Client"
                      prepend-inner-icon="mdi-magnify"
                      :loading="loadingClients"
                      :custom-filter="customClientFilter"
                      clearable
                      variant="outlined"
                      @update:model-value="onClientChange"
                    >
                      <template #no-data>
                        <VListItem>
                          <VListItemTitle>
                            {{ clients.length === 0 ? 'No clients found' : 'Start typing to search...' }}
                          </VListItemTitle>
                        </VListItem>
                      </template>
                    </VAutocomplete>

                    <!-- Client Details Preview -->
                    <VCard v-if="selectedClientDetails" variant="tonal" class="mt-4">
                      <VCardTitle class="text-subtitle-1">
                        <VIcon icon="mdi-account-details" class="me-2" />
                        Client Information
                      </VCardTitle>
                      <VCardText>
                        <VRow dense>
                          <VCol cols="12">
                            <strong>{{ selectedClientDetails.display_name?.replace(selectedClientDetails.customer_code + ' - ', '') }}</strong>
                          </VCol>
                          <VCol cols="12" v-if="selectedClientDetails.address1">
                            <div class="text-caption text-medium-emphasis">Address</div>
                            <div>{{ selectedClientDetails.address1 }}</div>
                            <div v-if="selectedClientDetails.address2">{{ selectedClientDetails.address2 }}</div>
                            <div v-if="selectedClientDetails.city || selectedClientDetails.province">
                              {{ selectedClientDetails.city }}{{ selectedClientDetails.city && selectedClientDetails.province ? ', ' : '' }}{{ selectedClientDetails.province }} {{ selectedClientDetails.postal_code }}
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
                  <VIcon icon="mdi-arrow-right" class="ms-2" />
                </VBtn>
              </VCardActions>
            </VCard>
          </VWindowItem>

          <!-- Step 2: Select Policy -->
          <VWindowItem :value="2">
            <VCard flat>
              <VCardText class="text-center py-8">
                <VIcon icon="mdi-file-document-multiple" size="64" color="primary" class="mb-4" />
                <h3 class="text-h5 mb-2">Select a Policy</h3>
                <p class="text-body-1 text-medium-emphasis mb-6">
                  Choose the policy for the certificate
                </p>

                <VRow justify="center">
                  <VCol cols="12" md="8" lg="6">
                    <VSelect
                      v-model="selectedPolicy"
                      :items="policies"
                      item-title="policy_display"
                      item-value="id"
                      label="Select Policy"
                      prepend-inner-icon="mdi-file-document"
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
                        <VIcon icon="mdi-information" class="me-2" />
                        Policy Information
                      </VCardTitle>
                      <VCardText>
                        <VRow dense>
                          <VCol cols="12" sm="6">
                            <div class="text-caption text-medium-emphasis">Policy Number</div>
                            <div class="font-weight-medium">{{ selectedPolicyDetails.policy_number }}</div>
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
                            <div>{{ formatDateOnly(selectedPolicyDetails.start_date) }} - {{ formatDateOnly(selectedPolicyDetails.expiry_date) }}</div>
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
                      prepend-inner-icon="mdi-file-certificate"
                      variant="outlined"
                      class="mt-4"
                    />
                  </VCol>
                </VRow>
              </VCardText>
              <VCardActions class="justify-center pb-6">
                <VBtn
                  variant="outlined"
                  size="large"
                  @click="currentStep = 1"
                >
                  <VIcon icon="mdi-arrow-left" class="me-2" />
                  Back
                </VBtn>
                <VBtn
                  color="primary"
                  size="large"
                  :disabled="!selectedPolicy || !certificateType"
                  @click="currentStep = 3"
                >
                  Continue to Details
                  <VIcon icon="mdi-arrow-right" class="ms-2" />
                </VBtn>
              </VCardActions>
            </VCard>
          </VWindowItem>

          <!-- Step 3: Certificate Details -->
          <VWindowItem :value="3">
            <VCard flat>
              <VCardText class="py-8">
                <div class="text-center mb-6">
                  <VIcon icon="mdi-form-textbox" size="64" color="primary" class="mb-4" />
                  <h3 class="text-h5 mb-2">Certificate Details</h3>
                  <p class="text-body-1 text-medium-emphasis">
                    Add specific details for your {{ certificateTypes.find(t => t.value === certificateType)?.label }}
                  </p>
                </div>

                <VRow justify="center">
                  <VCol cols="12" md="10" lg="8">
                    <!-- Certificate Holder (for all types) -->
                    <VCard variant="outlined" class="mb-4">
                      <VCardTitle class="text-subtitle-1 bg-grey-lighten-4">
                        <VIcon icon="mdi-account-tie" class="me-2" />
                        Certificate Holder
                        <VChip size="small" class="ms-2" color="info" variant="outlined">Optional</VChip>
                      </VCardTitle>
                      <VCardText>
                        <VAutocomplete
                          v-model="selectedCertificateHolder"
                          :items="contacts"
                          item-title="full_name"
                          item-value="id"
                          label="Select Certificate Holder"
                          prepend-inner-icon="mdi-account-tie"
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
                              <span v-if="selectedCertificateHolderDetails.address2"><br>{{ selectedCertificateHolderDetails.address2 }}</span>
                              <br v-if="selectedCertificateHolderDetails.city || selectedCertificateHolderDetails.province">
                              {{ selectedCertificateHolderDetails.city }}{{ selectedCertificateHolderDetails.city && selectedCertificateHolderDetails.province ? ', ' : '' }}{{ selectedCertificateHolderDetails.province }} {{ selectedCertificateHolderDetails.postal_code }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCardText>
                    </VCard>

                    <!-- Commercial-specific fields -->
                    <VCard v-if="isCommercial" variant="outlined" class="mb-4">
                      <VCardTitle class="text-subtitle-1 bg-grey-lighten-4">
                        <VIcon icon="mdi-office-building" class="me-2" />
                        Commercial Certificate Details
                      </VCardTitle>
                      <VCardText>
                        <VTextarea
                          v-model="commercialFields.certificate_specific_operations"
                          label="Certificate Specific Operations"
                          prepend-inner-icon="mdi-text-box"
                          rows="3"
                          variant="outlined"
                          class="mb-4"
                        />

                        <!-- Commercial Coverages Display -->
                        <VAlert v-if="loadingCoverage" type="info" variant="tonal">
                          <VProgressCircular indeterminate size="20" class="me-2" />
                          Loading coverage details...
                        </VAlert>
                        <VCard v-else-if="formattedCoverages" variant="tonal">
                          <VCardTitle class="text-subtitle-2">Policy Coverages</VCardTitle>
                          <VCardText>
                            <div v-html="formattedCoverages"></div>
                          </VCardText>
                        </VCard>

                        <!-- Named Insured -->
                        <VDivider class="my-4" />
                        <div class="text-subtitle-2 mb-3">
                          <VIcon icon="mdi-account-box" class="me-2" />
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
                          prepend-inner-icon="mdi-account-box"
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
                              <span v-if="namedInsuredDetails.address2"><br>{{ namedInsuredDetails.address2 }}</span>
                              <br v-if="namedInsuredDetails.city || namedInsuredDetails.province">
                              {{ namedInsuredDetails.city }}{{ namedInsuredDetails.city && namedInsuredDetails.province ? ', ' : '' }}{{ namedInsuredDetails.province }} {{ namedInsuredDetails.postal_code }}
                            </div>
                          </VCardText>
                        </VCard>
                      </VCardText>
                    </VCard>

                    <!-- Auto/Liability-specific fields -->
                    <VCard v-if="isAutoOrLiability" variant="outlined" class="mb-4">
                      <VCardTitle class="text-subtitle-1 bg-grey-lighten-4">
                        <VIcon icon="mdi-car" class="me-2" />
                        {{ certificateType === 'auto_binder' ? 'Auto' : 'Liability' }} Details
                      </VCardTitle>
                      <VCardText>
                        <VRow>
                          <VCol cols="12" md="6">
                            <VTextField
                              v-model="autoFields.vehicle_insured"
                              label="Vehicle Insured"
                              prepend-inner-icon="mdi-car"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="6">
                            <VTextField
                              v-model="autoFields.vin"
                              label="VIN"
                              prepend-inner-icon="mdi-card-text"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="autoFields.auto_liability"
                              label="Auto Liability"
                              prepend-inner-icon="mdi-shield-car"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="autoFields.auto_collision"
                              label="Auto Collision"
                              prepend-inner-icon="mdi-car-brake-alert"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="autoFields.auto_comprehensive"
                              label="Auto Comprehensive"
                              prepend-inner-icon="mdi-car-shield"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12">
                            <VTextField
                              v-model="autoFields.other_coverages"
                              label="Other Coverages"
                              prepend-inner-icon="mdi-format-list-bulleted"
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
                        <VIcon icon="mdi-home" class="me-2" />
                        Home Binder Details
                      </VCardTitle>
                      <VCardText>
                        <VRow>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="homeFields.home_value"
                              label="Home Value"
                              prepend-inner-icon="mdi-home-currency-usd"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="homeFields.home_liability"
                              label="Home Liability"
                              prepend-inner-icon="mdi-shield-home"
                              variant="outlined"
                              density="compact"
                            />
                          </VCol>
                          <VCol cols="12" md="4">
                            <VTextField
                              v-model="homeFields.other_coverages"
                              label="Other Coverages"
                              prepend-inner-icon="mdi-format-list-bulleted"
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
                <VBtn
                  variant="outlined"
                  size="large"
                  @click="currentStep = 2"
                >
                  <VIcon icon="mdi-arrow-left" class="me-2" />
                  Back
                </VBtn>
                <VBtn
                  color="primary"
                  size="large"
                  @click="currentStep = 4"
                >
                  Review & Generate
                  <VIcon icon="mdi-arrow-right" class="ms-2" />
                </VBtn>
              </VCardActions>
            </VCard>
          </VWindowItem>

          <!-- Step 4: Review & Generate -->
          <VWindowItem :value="4">
            <VCard flat>
              <VCardText class="py-8">
                <div class="text-center mb-6">
                  <VIcon icon="mdi-check-circle-outline" size="64" color="success" class="mb-4" />
                  <h3 class="text-h5 mb-2">Review & Generate</h3>
                  <p class="text-body-1 text-medium-emphasis">
                    Review your selections before generating the certificate
                  </p>
                </div>

                <VRow justify="center">
                  <VCol cols="12" md="10" lg="8">
                    <!-- Summary Cards -->
                    <VCard variant="outlined" class="mb-3">
                      <VCardTitle class="text-subtitle-1 bg-primary-lighten-5">
                        <VIcon icon="mdi-account" class="me-2" />
                        Client
                      </VCardTitle>
                      <VCardText>
                        <div class="font-weight-medium">{{ selectedClientDetails?.display_name?.replace(selectedClientDetails.customer_code + ' - ', '') }}</div>
                        <div class="text-caption text-medium-emphasis">{{ selectedClientDetails?.customer_code }}</div>
                      </VCardText>
                    </VCard>

                    <VCard variant="outlined" class="mb-3">
                      <VCardTitle class="text-subtitle-1 bg-primary-lighten-5">
                        <VIcon icon="mdi-file-document" class="me-2" />
                        Policy
                      </VCardTitle>
                      <VCardText>
                        <VRow dense>
                          <VCol cols="6">
                            <div class="text-caption text-medium-emphasis">Policy Number</div>
                            <div class="font-weight-medium">{{ selectedPolicyDetails?.policy_number }}</div>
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
                        <VIcon icon="mdi-file-certificate" class="me-2" />
                        Certificate Type
                      </VCardTitle>
                      <VCardText>
                        <div class="font-weight-medium">{{ certificateTypes.find(t => t.value === certificateType)?.label }}</div>
                      </VCardText>
                    </VCard>

                    <VCard v-if="selectedCertificateHolder" variant="outlined" class="mb-3">
                      <VCardTitle class="text-subtitle-1 bg-primary-lighten-5">
                        <VIcon icon="mdi-account-tie" class="me-2" />
                        Certificate Holder
                      </VCardTitle>
                      <VCardText>
                        <div class="font-weight-medium">{{ selectedCertificateHolderDetails?.name }}</div>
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
                  <VIcon icon="mdi-arrow-left" class="me-2" />
                  Back
                </VBtn>
                <VBtn
                  color="success"
                  size="large"
                  :loading="generating"
                  @click="generateCertificate"
                >
                  <VIcon icon="mdi-download" class="me-2" />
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
              <VIcon icon="mdi-history" class="me-2" />
              Recent Documents
            </div>
            <VBtn
              v-if="selectedClient"
              size="small"
              variant="text"
              color="primary"
              @click="loadDocuments"
            >
              <VIcon icon="mdi-refresh" />
            </VBtn>
          </VCardTitle>
          <VCardText>
            <div v-if="!selectedClient" class="text-center text-medium-emphasis py-8">
              <VIcon icon="mdi-information-outline" size="48" class="mb-2" />
              <div>Select a client to view their documents</div>
            </div>

            <div v-else-if="loadingDocuments" class="text-center py-8">
              <VProgressCircular indeterminate color="primary" />
            </div>

            <div v-else-if="documents.length === 0" class="text-center text-medium-emphasis py-8">
              <VIcon icon="mdi-file-document-outline" size="48" class="mb-2" />
              <div>No documents found</div>
            </div>

            <VList v-else density="compact">
              <VListItem
                v-for="doc in documents"
                :key="doc.id"
                class="px-2"
              >
                <template #prepend>
                  <VIcon icon="mdi-file-document" class="me-2" />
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
                    <VIcon icon="mdi-download" />
                  </VBtn>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    @click="downloadDocumentPDF(doc)"
                    title="Download PDF"
                  >
                    <VIcon icon="mdi-file-pdf-box" />
                  </VBtn>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    color="error"
                    @click="confirmDelete(doc)"
                    title="Delete"
                  >
                    <VIcon icon="mdi-delete" />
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
          <VBtn color="error" variant="text" @click="deleteDocument" :loading="deleting">Delete</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Success Dialog -->
    <VDialog v-model="successDialog" max-width="500">
      <VCard>
        <VCardTitle class="text-center">
          <VIcon icon="mdi-check-circle" color="success" size="64" class="mb-2" />
          <div class="text-h5">Certificate Generated!</div>
        </VCardTitle>
        <VCardText class="text-center">
          <p class="mb-4">Your certificate has been generated and downloaded successfully.</p>
          <VBtn
            color="primary"
            @click="resetWizard"
          >
            Generate Another Certificate
          </VBtn>
          <VBtn
            variant="text"
            @click="successDialog = false"
            class="ms-2"
          >
            Close
          </VBtn>
        </VCardText>
      </VCard>
    </VDialog>

    <!-- Snackbar for notifications -->
    <VSnackbar v-model="snackbar" :color="snackbarColor" :timeout="3000">
      {{ snackbarText }}
    </VSnackbar>
  </div>
</template>

''' + script_section.replace('<script setup>', '<script setup>\n// Stepper\nconst currentStep = ref(1)\nconst successDialog = ref(false)\n\n')

# Add resetWizard method before onMounted
methods_insert = '''
const resetWizard = () => {
  currentStep.value = 1
  selectedClient.value = null
  selectedClientDetails.value = null
  selectedPolicy.value = null
  selectedPolicyDetails.value = null
  policies.value = []
  certificateType.value = 'commercial_certificate'
  selectedCertificateHolder.value = null
  clearCertificateFields()
  successDialog.value = false
}

'''

# Insert before "const loadClients"
new_content = new_content.replace('const loadClients', methods_insert + 'const loadClients')

# Update generateCertificate to show success dialog
new_content = new_content.replace(
    "showSuccess('Certificate generated successfully')",
    "successDialog.value = true"
)

# Write the new file
with open(output_path, 'w', encoding='utf-8') as f:
    f.write(new_content)

print(f"✅ Created new stepper-based certificates.vue")
print(f"📁 Backup saved as certificates.vue.backup")
