<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon icon="mdi-certificate" class="me-2" />
        Certificates & Documents
      </VCardTitle>

      <VCardText>
        <VRow>
          <!-- Generate New Certificate Section -->
          <VCol cols="12" md="6">
            <VCard variant="outlined">
              <VCardTitle class="text-h6">
                <VIcon icon="mdi-file-plus" class="me-2" />
                Generate New Certificate
              </VCardTitle>
              <VCardText>
                <VForm @submit.prevent="generateCertificate">
                  <VRow>
                    <VCol cols="12">
                      <VAutocomplete
                        v-model="selectedClient"
                        :items="clients"
                        item-title="display_name"
                        item-value="customer_code"
                        label="Select Client"
                        prepend-inner-icon="mdi-account"
                        :loading="loadingClients"
                        :custom-filter="customClientFilter"
                        clearable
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
                    </VCol>

                    <!-- Client Details Card -->
                    <VCol cols="12" v-if="selectedClientDetails">
                      <VCard variant="tonal">
                        <VCardText>
                          <div class="client-info">
                            <div>
                              <strong>Name:</strong>
                              {{
                                selectedClientDetails.display_name?.replace(
                                  selectedClientDetails.customer_code + " - ",
                                  "",
                                )
                              }}
                            </div>
                            <div v-if="selectedClientDetails.address1">
                              <strong>Address:</strong> {{ selectedClientDetails.address1 }}
                            </div>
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
                            <div v-if="selectedClientDetails.phone">
                              <strong>Phone:</strong> {{ selectedClientDetails.phone }}
                            </div>
                            <div v-if="selectedClientDetails.email">
                              <strong>Email:</strong> {{ selectedClientDetails.email }}
                            </div>
                          </div>
                        </VCardText>
                      </VCard>
                    </VCol>

                    <VCol cols="12">
                      <VSelect
                        v-model="selectedPolicy"
                        :items="policies"
                        item-title="policy_display"
                        item-value="id"
                        label="Select Policy"
                        prepend-inner-icon="mdi-file-document"
                        :disabled="!selectedClient"
                        :loading="loadingPolicies"
                        clearable
                      />
                    </VCol>

                    <!-- Policy Details Card -->
                    <VCol cols="12" v-if="selectedPolicyDetails">
                      <VCard variant="tonal">
                        <VCardText>
                          <div class="policy-info">
                            <div v-if="selectedPolicyDetails.insurance_company">
                              <strong>Insurance Company:</strong>
                              {{ selectedPolicyDetails.insurance_company }}
                            </div>
                            <div>
                              <strong>Policy Number:</strong>
                              {{ selectedPolicyDetails.policy_number }}
                            </div>
                            <div v-if="selectedPolicyDetails.start_date">
                              <strong>Start Date:</strong>
                              {{ formatDateOnly(selectedPolicyDetails.start_date) }}
                            </div>
                            <div v-if="selectedPolicyDetails.expiry_date">
                              <strong>Expiry Date:</strong>
                              {{ formatDateOnly(selectedPolicyDetails.expiry_date) }}
                            </div>
                            <div v-if="selectedPolicyDetails.line_of_business">
                              <strong>Line of Business:</strong>
                              {{ selectedPolicyDetails.line_of_business }}
                            </div>
                          </div>
                        </VCardText>
                      </VCard>
                    </VCol>

                    <VCol cols="12">
                      <VSelect
                        v-model="certificateType"
                        :items="certificateTypes"
                        item-title="label"
                        item-value="value"
                        label="Certificate Type"
                        prepend-inner-icon="mdi-file-certificate"
                        :disabled="!selectedPolicy"
                      />
                    </VCol>

                    <VCol cols="12">
                      <VBtn
                        type="submit"
                        color="primary"
                        block
                        :loading="generating"
                        :disabled="!canGenerate"
                      >
                        <VIcon icon="mdi-download" class="me-2" />
                        Generate & Download
                      </VBtn>
                    </VCol>
                  </VRow>
                </VForm>
              </VCardText>
            </VCard>
          </VCol>

          <!-- Certificate Details Section -->
          <VCol cols="12" md="6">
            <VCard variant="outlined">
              <VCardTitle class="text-h6">
                <VIcon icon="mdi-shield-check" class="me-2" />
                Certificate Details
              </VCardTitle>
              <VCardText>
                <VRow>
                  <!-- Auto/Liability specific fields -->
                  <template v-if="isAutoOrLiability">
                    <VCol cols="12">
                      <VTextField
                        v-model="autoFields.vehicle_insured"
                        label="Vehicle Insured"
                        prepend-inner-icon="mdi-car"
                      />
                    </VCol>
                    <VCol cols="12">
                      <VTextField
                        v-model="autoFields.vin"
                        label="VIN"
                        prepend-inner-icon="mdi-card-text"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model="autoFields.auto_liability"
                        label="Auto Liability"
                        prepend-inner-icon="mdi-shield-car"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model="autoFields.auto_collision"
                        label="Auto Collision"
                        prepend-inner-icon="mdi-car-brake-alert"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model="autoFields.auto_comprehensive"
                        label="Auto Comprehensive"
                        prepend-inner-icon="mdi-car-shield"
                      />
                    </VCol>
                    <VCol cols="12" md="6">
                      <VTextField
                        v-model="autoFields.other_coverages"
                        label="Other Coverages"
                        prepend-inner-icon="mdi-format-list-bulleted"
                      />
                    </VCol>
                  </template>

                  <!-- Home specific fields -->
                  <template v-if="isHome">
                    <VCol cols="12" md="4">
                      <VTextField
                        v-model="homeFields.home_value"
                        label="Home Value"
                        prepend-inner-icon="mdi-home-currency-usd"
                      />
                    </VCol>
                    <VCol cols="12" md="4">
                      <VTextField
                        v-model="homeFields.home_liability"
                        label="Home Liability"
                        prepend-inner-icon="mdi-shield-home"
                      />
                    </VCol>
                    <VCol cols="12" md="4">
                      <VTextField
                        v-model="homeFields.other_coverages"
                        label="Other Coverages"
                        prepend-inner-icon="mdi-format-list-bulleted"
                      />
                    </VCol>
                  </template>

                  <!-- Commercial specific fields -->
                  <template v-if="isCommercial">
                    <VCol cols="12">
                      <VTextarea
                        v-model="commercialFields.certificate_specific_operations"
                        label="Certificate Specific Operations"
                        prepend-inner-icon="mdi-text-box"
                        rows="3"
                      />
                    </VCol>
                  </template>
                </VRow>

                <!-- Commercial Coverages Display -->
                <VCard v-if="isCommercial && selectedPolicy" variant="tonal" class="mb-3">
                  <VCardTitle class="text-subtitle-1">Commercial Coverages</VCardTitle>
                  <VCardText>
                    <div v-if="loadingCoverage" class="text-center py-4">
                      <VProgressCircular indeterminate color="primary" size="24" />
                    </div>
                    <div v-else-if="formattedCoverages" class="coverage-display">
                      <div v-html="formattedCoverages"></div>
                    </div>
                    <div v-else class="text-medium-emphasis">
                      No coverages defined for this policy
                    </div>
                  </VCardText>
                </VCard>

                <!-- Certificate Holder for Commercial, Auto, Home -->
                <VCard
                  v-if="selectedPolicy && (isCommercial || isAutoOrLiability || isHome)"
                  variant="tonal"
                  class="mb-3"
                >
                  <VCardTitle class="text-subtitle-1">Certificate Details</VCardTitle>
                  <VCardText>
                    <VAutocomplete
                      v-model="selectedCertificateHolder"
                      :items="contacts"
                      item-title="full_name"
                      item-value="id"
                      label="Certificate Holder (Optional)"
                      prepend-inner-icon="mdi-account-tie"
                      :loading="loadingContacts"
                      clearable
                      density="compact"
                    />

                    <!-- Certificate Holder Contact Info -->
                    <VCard v-if="selectedCertificateHolderDetails" variant="outlined" class="mt-3">
                      <VCardText>
                        <div class="contact-info">
                          <strong>{{ selectedCertificateHolderDetails.name }}</strong>
                          <div v-if="selectedCertificateHolderDetails.address1">
                            {{ selectedCertificateHolderDetails.address1 }}
                          </div>
                          <div v-if="selectedCertificateHolderDetails.address2">
                            {{ selectedCertificateHolderDetails.address2 }}
                          </div>
                          <div
                            v-if="
                              selectedCertificateHolderDetails.city ||
                              selectedCertificateHolderDetails.province
                            "
                          >
                            {{ selectedCertificateHolderDetails.city
                            }}{{
                              selectedCertificateHolderDetails.city &&
                              selectedCertificateHolderDetails.province
                                ? ", "
                                : ""
                            }}{{ selectedCertificateHolderDetails.province }}
                            {{ selectedCertificateHolderDetails.postal_code }}
                          </div>
                        </div>
                      </VCardText>
                    </VCard>

                    <!-- Named Insured for Commercial -->
                    <template v-if="isCommercial">
                      <VCheckbox
                        v-model="commercialFields.same_as_certificate_holder"
                        label="Named Insured same as Certificate Holder"
                        density="compact"
                        class="mt-3"
                        @update:model-value="onNamedInsuredCheckboxChange"
                      />

                      <VAutocomplete
                        v-if="!commercialFields.same_as_certificate_holder"
                        v-model="commercialFields.named_insured"
                        :items="contacts"
                        item-title="full_name"
                        item-value="id"
                        label="Named Insured"
                        prepend-inner-icon="mdi-account-box"
                        :loading="loadingContacts"
                        clearable
                        density="compact"
                      />

                      <!-- Named Insured Contact Info -->
                      <VCard v-if="namedInsuredDetails" variant="outlined" class="mt-3">
                        <VCardText>
                          <div class="contact-info">
                            <strong>{{ namedInsuredDetails.name }}</strong>
                            <div v-if="namedInsuredDetails.address1">
                              {{ namedInsuredDetails.address1 }}
                            </div>
                            <div v-if="namedInsuredDetails.address2">
                              {{ namedInsuredDetails.address2 }}
                            </div>
                            <div v-if="namedInsuredDetails.city || namedInsuredDetails.province">
                              {{ namedInsuredDetails.city
                              }}{{
                                namedInsuredDetails.city && namedInsuredDetails.province
                                  ? ", "
                                  : ""
                              }}{{ namedInsuredDetails.province }}
                              {{ namedInsuredDetails.postal_code }}
                            </div>
                          </div>
                        </VCardText>
                      </VCard>
                    </template>
                  </VCardText>
                </VCard>

                <!-- Placeholder when no selections -->
                <div v-if="!selectedClient" class="text-center text-medium-emphasis py-8">
                  <VIcon icon="mdi-information-outline" size="48" class="mb-2" />
                  <div>Select a client to view details</div>
                </div>
              </VCardText>
            </VCard>
          </VCol>
        </VRow>

        <VRow>
          <!-- Recent Documents Section -->
          <VCol cols="12">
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

                <div
                  v-else-if="documents.length === 0"
                  class="text-center text-medium-emphasis py-8"
                >
                  <VIcon icon="mdi-file-document-outline" size="48" class="mb-2" />
                  <div>No documents found</div>
                </div>

                <VList v-else density="compact">
                  <VListItem v-for="doc in documents" :key="doc.id" class="px-2">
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
          </VCol>
        </VRow>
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

    <!-- Snackbar for notifications -->
    <VSnackbar v-model="snackbar" :color="snackbarColor" :timeout="3000">
      {{ snackbarText }}
    </VSnackbar>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue";
import { clientApi, policyApi, certificateApi, commercialCoverageApi } from "@/services/api";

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

const formattedCoverages = computed(() => {
  if (!commercialCoverage.value) return null;

  const parseAmount = (val) => {
    if (!val) return null;
    // Remove $ and commas, parse as number
    const str = String(val).replace(/[$,]/g, "");
    const num = parseFloat(str);
    return isNaN(num) ? null : num;
  };

  let html = '<div class="coverage-list">';

  // Liability Data
  if (commercialCoverage.value.liability_data) {
    html += '<div class="mb-3"><strong>Liability Coverages:</strong>';
    const liability = commercialCoverage.value.liability_data;
    html += '<ul class="mt-1">';

    const liabilityFields = [
      { key: "general_aggregate", label: "General Aggregate" },
      { key: "each_occurrence", label: "Each Occurrence" },
      {
        key: "products_and_completed_operations_aggregate",
        label: "Products/Completed Operations Aggregate",
      },
      { key: "personal_and_advertising_injury_liability", label: "Personal & Advertising Injury" },
      { key: "medical_payments", label: "Medical Payments" },
      { key: "tenants_legal_liability", label: "Tenants Legal Liability" },
      { key: "non_owned_automobiles", label: "Non-Owned Automobiles" },
      { key: "hired_automobiles", label: "Hired Automobiles" },
    ];

    liabilityFields.forEach(({ key, label }) => {
      const amt = parseAmount(liability[key]);
      if (amt) html += `<li>${label}: $${formatCurrency(amt)}</li>`;
    });

    html += "</ul></div>";
  }

  // Property Data
  if (commercialCoverage.value.property_data) {
    html += '<div class="mb-3"><strong>Property Coverages:</strong>';
    const property = commercialCoverage.value.property_data;
    html += '<ul class="mt-1">';

    const propertyFields = [
      { key: "building_limit", label: "Building Limit" },
      { key: "business_personal_property", label: "Business Personal Property" },
      { key: "building_deductible", label: "Building Deductible" },
      { key: "bpp_deductible", label: "BPP Deductible" },
    ];

    propertyFields.forEach(({ key, label }) => {
      const amt = parseAmount(property[key]);
      if (amt) html += `<li>${label}: $${formatCurrency(amt)}</li>`;
    });

    html += "</ul></div>";
  }

  // Additional Coverages (nested structure with deductibles, checkboxes, etc.)
  if (commercialCoverage.value.additional_coverages) {
    const additional = commercialCoverage.value.additional_coverages;

    // Checkboxes that are true
    if (additional.checkboxes) {
      const activeCheckboxes = Object.entries(additional.checkboxes)
        .filter(([key, value]) => value === true)
        .map(([key]) => formatCoverageKey(key.replace("chk_", "")));

      if (activeCheckboxes.length > 0) {
        html += '<div class="mb-3"><strong>Included Coverages:</strong>';
        html += '<ul class="mt-1">';
        activeCheckboxes.forEach((name) => {
          html += `<li>${name}</li>`;
        });
        html += "</ul></div>";
      }
    }

    // Deductibles
    if (additional.deductibles) {
      html += '<div class="mb-3"><strong>Deductibles:</strong>';
      html += '<ul class="mt-1">';
      Object.entries(additional.deductibles).forEach(([key, value]) => {
        if (value) {
          const label = formatCoverageKey(key.replace("_deductible", ""));
          html += `<li>${label}: ${value}</li>`;
        }
      });
      html += "</ul></div>";
    }
  }

  // Description of Operations
  if (commercialCoverage.value.description_of_operations) {
    html += `<div class="mb-3"><strong>Operations:</strong><br/><span class="text-medium-emphasis">${commercialCoverage.value.description_of_operations}</span></div>`;
  }

  html += "</div>";
  return html;
});

// Methods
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
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value);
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
    contacts.value = response.data.map((contact) => ({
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

    showSuccess("Certificate generated successfully");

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
