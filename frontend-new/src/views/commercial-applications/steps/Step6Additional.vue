<template>
  <v-form ref="form">
    <v-row>
      <!-- CURRENT OR MOST RECENT POLICY -->
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Insurance History</h3>
        <h4 class="text-h6 mb-4">Current or Most Recent Policy</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="bg-primary-lighten-5">
            Policy Details
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="policyHeaders"
              :items="localFormData.insurance_history.current_policies"
              class="elevation-0"
              density="comfortable"
            >
              <template v-slot:item.policy_type="{ item }">
                <v-text-field
                  v-model="item.policy_type"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="e.g., CGL, Property"
                />
              </template>
              <template v-slot:item.broker="{ item }">
                <v-text-field
                  v-model="item.broker"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.insurer="{ item }">
                <v-text-field
                  v-model="item.insurer"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.expiry_date="{ item }">
                <v-text-field
                  v-model="item.expiry_date"
                  variant="plain"
                  density="compact"
                  hide-details
                  type="date"
                />
              </template>
              <template v-slot:item.expiring_premium="{ item }">
                <v-text-field
                  v-model.number="item.expiring_premium"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.target_premium="{ item }">
                <v-text-field
                  v-model.number="item.target_premium"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.renewal_offered="{ item }">
                <v-select
                  v-model="item.renewal_offered"
                  :items="['Yes', 'No', 'N/A']"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.actions="{ index }">
                <v-btn
                  icon="mdi-delete"
                  size="small"
                  variant="text"
                  color="error"
                  @click="removeCurrentPolicy(index)"
                />
              </template>
              <template v-slot:bottom>
                <div class="pa-4">
                  <v-btn
                    variant="outlined"
                    color="primary"
                    @click="addCurrentPolicy"
                    prepend-icon="mdi-plus"
                  >
                    Add Row
                  </v-btn>
                </div>
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- LIST OTHER POLICIES HELD -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-4">List Other Policies Held by the Insured</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-data-table
              :headers="otherPoliciesHeaders"
              :items="localFormData.insurance_history.other_policies"
              class="elevation-0"
              density="comfortable"
            >
              <template v-slot:item.policy_type="{ item }">
                <v-text-field
                  v-model="item.policy_type"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="e.g., Auto, Umbrella"
                />
              </template>
              <template v-slot:item.broker="{ item }">
                <v-text-field
                  v-model="item.broker"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.insurer="{ item }">
                <v-text-field
                  v-model="item.insurer"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.expiry_date="{ item }">
                <v-text-field
                  v-model="item.expiry_date"
                  variant="plain"
                  density="compact"
                  hide-details
                  type="date"
                />
              </template>
              <template v-slot:item.marketing_status="{ item }">
                <v-text-field
                  v-model="item.marketing_status"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="e.g., Being quoted, Renewing"
                />
              </template>
              <template v-slot:item.actions="{ index }">
                <v-btn
                  icon="mdi-delete"
                  size="small"
                  variant="text"
                  color="error"
                  @click="removeOtherPolicy(index)"
                />
              </template>
              <template v-slot:bottom>
                <div class="pa-4">
                  <v-btn
                    variant="outlined"
                    color="primary"
                    @click="addOtherPolicy"
                    prepend-icon="mdi-plus"
                  >
                    Add Row
                  </v-btn>
                </div>
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- COMMERCIAL INSURANCE HISTORY -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-4">Commercial Insurance History</h4>
      </v-col>

      <v-col cols="12">
        <v-radio-group
          v-model="localFormData.insurance_history.insurance_cancelled_declined_refused"
          inline
        >
          <template #label>
            <span class="text-body-2 font-weight-medium">
              Has commercial insurance ever been cancelled, declined or refused to be renewed for you or any other named Insured?
            </span>
          </template>
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
      </v-col>

      <v-col cols="12" v-if="localFormData.insurance_history.insurance_cancelled_declined_refused === 'Yes'">
        <v-textarea
          v-model="localFormData.insurance_history.cancellation_details"
          label="If yes, provide details"
          variant="outlined"
          rows="3"
          placeholder="Explain the circumstances..."
        />
      </v-col>

      <!-- CLAIMS INFORMATION (5 YEARS) -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-4">Claims Information (5 Years)</h4>
        <p class="text-caption text-grey mb-2">
          List ALL claims including property and liability
        </p>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-data-table
              :headers="claimsHeaders"
              :items="localFormData.insurance_history.claims"
              class="elevation-0"
              density="comfortable"
            >
              <template v-slot:item.loss_date="{ item }">
                <v-text-field
                  v-model="item.loss_date"
                  variant="plain"
                  density="compact"
                  hide-details
                  type="date"
                />
              </template>
              <template v-slot:item.type="{ item }">
                <v-select
                  v-model="item.type"
                  :items="['Property', 'Liability', 'Auto', 'WC', 'Other']"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.description="{ item }">
                <v-text-field
                  v-model="item.description"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="Brief description"
                />
              </template>
              <template v-slot:item.amount_paid="{ item }">
                <v-text-field
                  v-model.number="item.amount_paid"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.status="{ item }">
                <v-select
                  v-model="item.status"
                  :items="['Open', 'Closed']"
                  variant="plain"
                  density="compact"
                  hide-details
                />
              </template>
              <template v-slot:item.reserve="{ item }">
                <v-text-field
                  v-model.number="item.reserve"
                  variant="plain"
                  density="compact"
                  hide-details
                  prefix="$"
                  type="number"
                  min="0"
                />
              </template>
              <template v-slot:item.actions="{ index }">
                <v-btn
                  icon="mdi-delete"
                  size="small"
                  variant="text"
                  color="error"
                  @click="removeClaim(index)"
                />
              </template>
              <template v-slot:bottom>
                <div class="pa-4">
                  <v-btn
                    variant="outlined"
                    color="primary"
                    @click="addClaim"
                    prepend-icon="mdi-plus"
                  >
                    Add Claim
                  </v-btn>
                </div>
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- LEASE AGREEMENTS -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-4">Lease Agreements</h4>
      </v-col>

      <v-col cols="12">
        <v-radio-group
          v-model="localFormData.insurance_history.is_tenant"
          inline
        >
          <template #label>
            <span class="text-body-2">Is the Insured a tenant of the insured location?</span>
          </template>
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
      </v-col>

      <v-col cols="12" v-if="localFormData.insurance_history.is_tenant === 'Yes'">
        <v-radio-group
          v-model="localFormData.insurance_history.lease_reviewed"
          inline
        >
          <template #label>
            <span class="text-body-2">Has the lease been reviewed with the broker?</span>
          </template>
          <v-radio label="Yes" value="Yes" />
          <v-radio label="No" value="No" />
        </v-radio-group>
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
  insurance_history: {
    current_policies: [],
    other_policies: [],
    insurance_cancelled_declined_refused: 'No',
    cancellation_details: '',
    claims: [],
    is_tenant: 'No',
    lease_reviewed: 'No'
  }
})

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  if (newVal?.insurance_history) {
    localFormData.value.insurance_history = {
      ...localFormData.value.insurance_history,
      ...newVal.insurance_history
    }
    // Initialize current_policies with 2 default rows if empty
    if (!localFormData.value.insurance_history.current_policies || localFormData.value.insurance_history.current_policies.length === 0) {
      localFormData.value.insurance_history.current_policies = [
        { policy_type: '', broker: '', insurer: '', expiry_date: '', expiring_premium: 0, target_premium: 0, renewal_offered: 'N/A' },
        { policy_type: '', broker: '', insurer: '', expiry_date: '', expiring_premium: 0, target_premium: 0, renewal_offered: 'N/A' }
      ]
    }
    // Initialize other_policies with 2 default rows if empty
    if (!localFormData.value.insurance_history.other_policies || localFormData.value.insurance_history.other_policies.length === 0) {
      localFormData.value.insurance_history.other_policies = [
        { policy_type: '', broker: '', insurer: '', expiry_date: '', marketing_status: '' },
        { policy_type: '', broker: '', insurer: '', expiry_date: '', marketing_status: '' }
      ]
    }
    // Initialize claims array if empty
    if (!localFormData.value.insurance_history.claims) {
      localFormData.value.insurance_history.claims = []
    }
  }
}, { immediate: true })

// Emit changes to parent
watch(localFormData, (newVal) => {
  emit('update:modelValue', newVal)
}, { deep: true })

const policyHeaders = [
  { title: 'Policy Type', key: 'policy_type', sortable: false },
  { title: 'Broker', key: 'broker', sortable: false },
  { title: 'Insurer', key: 'insurer', sortable: false },
  { title: 'Expiry Date', key: 'expiry_date', sortable: false },
  { title: 'Expiring Premium', key: 'expiring_premium', sortable: false },
  { title: 'Target Premium', key: 'target_premium', sortable: false },
  { title: 'Renewal Offered', key: 'renewal_offered', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, width: 100 }
]

const otherPoliciesHeaders = [
  { title: 'Policy Type', key: 'policy_type', sortable: false },
  { title: 'Broker', key: 'broker', sortable: false },
  { title: 'Insurer', key: 'insurer', sortable: false },
  { title: 'Expiry Date', key: 'expiry_date', sortable: false },
  { title: 'Marketing Status', key: 'marketing_status', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, width: 100 }
]

const claimsHeaders = [
  { title: 'Loss Date', key: 'loss_date', sortable: false },
  { title: 'Type', key: 'type', sortable: false },
  { title: 'Description', key: 'description', sortable: false },
  { title: 'Amount Paid', key: 'amount_paid', sortable: false },
  { title: 'Status', key: 'status', sortable: false },
  { title: 'Reserve', key: 'reserve', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, width: 100 }
]

function addCurrentPolicy() {
  localFormData.value.insurance_history.current_policies.push({
    policy_type: '',
    broker: '',
    insurer: '',
    expiry_date: '',
    expiring_premium: 0,
    target_premium: 0,
    renewal_offered: 'N/A'
  })
}

function removeCurrentPolicy(index) {
  if (localFormData.value.insurance_history.current_policies.length > 1) {
    localFormData.value.insurance_history.current_policies.splice(index, 1)
  }
}

function addOtherPolicy() {
  localFormData.value.insurance_history.other_policies.push({
    policy_type: '',
    broker: '',
    insurer: '',
    expiry_date: '',
    marketing_status: ''
  })
}

function removeOtherPolicy(index) {
  if (localFormData.value.insurance_history.other_policies.length > 1) {
    localFormData.value.insurance_history.other_policies.splice(index, 1)
  }
}

function addClaim() {
  localFormData.value.insurance_history.claims.push({
    loss_date: '',
    type: '',
    description: '',
    amount_paid: 0,
    status: 'Closed',
    reserve: 0
  })
}

function removeClaim(index) {
  localFormData.value.insurance_history.claims.splice(index, 1)
}

async function validate() {
  const { valid } = await form.value.validate()
  return valid
}

defineExpose({
  validate
})
</script>

<style scoped>
.bg-primary-lighten-5 {
  background-color: rgba(var(--v-theme-primary), 0.05);
}
</style>

