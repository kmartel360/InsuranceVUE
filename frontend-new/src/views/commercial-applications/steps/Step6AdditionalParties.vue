<template>
  <v-form ref="form">
    <v-row>
      <!-- ADDITIONAL PARTIES -->
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Additional Parties</h3>
      </v-col>

      <!-- LEASE AGREEMENTS -->
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="bg-primary-lighten-5">
            Lease Agreements
          </v-card-title>
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.additional_parties.is_tenant"
                  inline
                  hide-details
                >
                  <template v-slot:label>
                    <span class="text-body-1">Is the Insured a tenant?</span>
                  </template>
                  <v-radio label="Yes" value="Yes"></v-radio>
                  <v-radio label="No" value="No"></v-radio>
                </v-radio-group>
              </v-col>

              <v-col cols="12" v-if="localFormData.additional_parties.is_tenant === 'Yes'">
                <v-radio-group
                  v-model="localFormData.additional_parties.lease_reviewed"
                  inline
                  hide-details
                >
                  <template v-slot:label>
                    <span class="text-body-1">
                      If yes, has the Insured's lease agreement been reviewed to determine required coverage?
                    </span>
                  </template>
                  <v-radio label="Yes" value="Yes"></v-radio>
                  <v-radio label="No" value="No"></v-radio>
                </v-radio-group>
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- MORTGAGEES (3 Rows) -->
      <v-col cols="12">
        <v-card variant="outlined" class="mt-4">
          <v-card-title class="bg-primary-lighten-5">
            Mortgagees
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="mortgageeHeaders"
              :items="localFormData.additional_parties.mortgagees"
              class="elevation-0"
              density="comfortable"
              hide-default-footer
            >
              <template v-slot:item.name_address="{ item }">
                <v-textarea
                  v-model="item.name_address"
                  variant="plain"
                  density="compact"
                  hide-details
                  rows="2"
                  placeholder="Name & Mailing Address"
                />
              </template>
              <template v-slot:item.interest="{ item }">
                <v-text-field
                  v-model="item.interest"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="Specify Interest In This Policy"
                />
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- LOSS PAYEES (3 Rows) -->
      <v-col cols="12">
        <v-card variant="outlined" class="mt-4">
          <v-card-title class="bg-primary-lighten-5">
            Loss Payees
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="lossPayeeHeaders"
              :items="localFormData.additional_parties.loss_payees"
              class="elevation-0"
              density="comfortable"
              hide-default-footer
            >
              <template v-slot:item.name_address="{ item }">
                <v-textarea
                  v-model="item.name_address"
                  variant="plain"
                  density="compact"
                  hide-details
                  rows="2"
                  placeholder="Name & Mailing Address"
                />
              </template>
              <template v-slot:item.interest="{ item }">
                <v-text-field
                  v-model="item.interest"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="Specify Interest in This Policy"
                />
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- ADDITIONAL INSUREDS (LIABILITY) (3 Rows) -->
      <v-col cols="12">
        <v-card variant="outlined" class="mt-4">
          <v-card-title class="bg-primary-lighten-5">
            Additional Insureds (Liability)
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="additionalInsuredHeaders"
              :items="localFormData.additional_parties.additional_insureds"
              class="elevation-0"
              density="comfortable"
              hide-default-footer
            >
              <template v-slot:item.name_address="{ item }">
                <v-textarea
                  v-model="item.name_address"
                  variant="plain"
                  density="compact"
                  hide-details
                  rows="2"
                  placeholder="Additional Insured (Including Address)"
                />
              </template>
              <template v-slot:item.with_respect_to="{ item }">
                <v-text-field
                  v-model="item.with_respect_to"
                  variant="plain"
                  density="compact"
                  hide-details
                  placeholder="With Respect to:"
                />
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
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

// Table headers
const mortgageeHeaders = [
  { title: 'Name & Mailing Address', key: 'name_address', sortable: false, width: '60%' },
  { title: 'Specify Interest In This Policy', key: 'interest', sortable: false, width: '40%' }
]

const lossPayeeHeaders = [
  { title: 'Name & Mailing Address', key: 'name_address', sortable: false, width: '60%' },
  { title: 'Specify Interest in This Policy', key: 'interest', sortable: false, width: '40%' }
]

const additionalInsuredHeaders = [
  { title: 'Additional Insured (Including Address)', key: 'name_address', sortable: false, width: '60%' },
  { title: 'With Respect to:', key: 'with_respect_to', sortable: false, width: '40%' }
]

// Initialize local form data with 3 rows for each table
const localFormData = ref({
  additional_parties: {
    is_tenant: 'No',
    lease_reviewed: 'No',
    mortgagees: Array.from({ length: 3 }, () => ({ name_address: '', interest: '' })),
    loss_payees: Array.from({ length: 3 }, () => ({ name_address: '', interest: '' })),
    additional_insureds: Array.from({ length: 3 }, () => ({ name_address: '', with_respect_to: '' }))
  }
})

let isUpdatingFromParent = false

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  if (!newVal) return
  isUpdatingFromParent = true
  
  // Merge with defaults to ensure structure
  const additional_parties = newVal.additional_parties || {}
  
  localFormData.value = {
    additional_parties: {
      is_tenant: additional_parties.is_tenant || 'No',
      lease_reviewed: additional_parties.lease_reviewed || 'No',
      mortgagees: additional_parties.mortgagees?.length >= 3 
        ? additional_parties.mortgagees.slice(0, 3)
        : [
            ...(additional_parties.mortgagees || []),
            ...Array.from({ length: 3 - (additional_parties.mortgagees?.length || 0) }, () => ({ name_address: '', interest: '' }))
          ],
      loss_payees: additional_parties.loss_payees?.length >= 3 
        ? additional_parties.loss_payees.slice(0, 3)
        : [
            ...(additional_parties.loss_payees || []),
            ...Array.from({ length: 3 - (additional_parties.loss_payees?.length || 0) }, () => ({ name_address: '', interest: '' }))
          ],
      additional_insureds: additional_parties.additional_insureds?.length >= 3 
        ? additional_parties.additional_insureds.slice(0, 3)
        : [
            ...(additional_parties.additional_insureds || []),
            ...Array.from({ length: 3 - (additional_parties.additional_insureds?.length || 0) }, () => ({ name_address: '', with_respect_to: '' }))
          ]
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
</script>
