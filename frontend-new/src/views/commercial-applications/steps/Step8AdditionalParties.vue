<template>
  <v-container fluid>
    <v-row>
      <v-col cols="12">
        <div class="text-h5 mb-4">Additional Parties</div>
        <p class="text-body-2 text-medium-emphasis mb-6">
          Provide information about loss payees, additional insureds, and mortgagees.
        </p>
      </v-col>
    </v-row>

    <!-- Loss Payees Section -->
    <v-row>
      <v-col cols="12">
        <v-card variant="outlined" class="mb-6">
          <v-card-title class="bg-primary-lighten-5">
            <v-icon start>mdi-office-building</v-icon>
            Loss Payees
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="lossPayeeHeaders"
              :items="localFormData.loss_payees"
              class="elevation-0"
              density="comfortable"
            >
              <template v-slot:top>
                <v-toolbar flat>
                  <v-toolbar-title>Loss Payees</v-toolbar-title>
                  <v-spacer />
                  <v-btn
                    color="primary"
                    prepend-icon="mdi-plus"
                    @click="addLossPayee"
                  >
                    Add Loss Payee
                  </v-btn>
                </v-toolbar>
              </template>

              <template v-slot:item.actions="{ item, index }">
                <v-btn
                  icon="mdi-pencil"
                  size="small"
                  variant="text"
                  @click="editLossPayee(index)"
                />
                <v-btn
                  icon="mdi-delete"
                  size="small"
                  variant="text"
                  color="error"
                  @click="removeLossPayee(index)"
                />
              </template>

              <template v-slot:no-data>
                <div class="text-center py-4">
                  <v-icon size="48" color="grey-lighten-1">mdi-office-building-outline</v-icon>
                  <p class="text-body-2 text-medium-emphasis mt-2">No loss payees added yet</p>
                </div>
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>

    <!-- Mortgagees Section -->
    <v-row>
      <v-col cols="12">
        <v-card variant="outlined" class="mb-6">
          <v-card-title class="bg-primary-lighten-5">
            <v-icon start>mdi-bank</v-icon>
            Mortgagees
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="mortgageeHeaders"
              :items="localFormData.mortgagees"
              class="elevation-0"
              density="comfortable"
            >
              <template v-slot:top>
                <v-toolbar flat>
                  <v-toolbar-title>Mortgagees</v-toolbar-title>
                  <v-spacer />
                  <v-btn
                    color="primary"
                    prepend-icon="mdi-plus"
                    @click="addMortgagee"
                  >
                    Add Mortgagee
                  </v-btn>
                </v-toolbar>
              </template>

              <template v-slot:item.actions="{ item, index }">
                <v-btn
                  icon="mdi-pencil"
                  size="small"
                  variant="text"
                  @click="editMortgagee(index)"
                />
                <v-btn
                  icon="mdi-delete"
                  size="small"
                  variant="text"
                  color="error"
                  @click="removeMortgagee(index)"
                />
              </template>

              <template v-slot:no-data>
                <div class="text-center py-4">
                  <v-icon size="48" color="grey-lighten-1">mdi-bank-outline</v-icon>
                  <p class="text-body-2 text-medium-emphasis mt-2">No mortgagees added yet</p>
                </div>
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>

    <!-- Additional Insureds Section -->
    <v-row>
      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-title class="bg-primary-lighten-5">
            <v-icon start>mdi-account-multiple</v-icon>
            Additional Insureds (Liability)
          </v-card-title>
          <v-card-text>
            <v-data-table
              :headers="additionalInsuredHeaders"
              :items="localFormData.additional_insureds"
              class="elevation-0"
              density="comfortable"
            >
              <template v-slot:top>
                <v-toolbar flat>
                  <v-toolbar-title>Additional Insureds</v-toolbar-title>
                  <v-spacer />
                  <v-btn
                    color="primary"
                    prepend-icon="mdi-plus"
                    @click="addAdditionalInsured"
                  >
                    Add Additional Insured
                  </v-btn>
                </v-toolbar>
              </template>

              <template v-slot:item.actions="{ item, index }">
                <v-btn
                  icon="mdi-pencil"
                  size="small"
                  variant="text"
                  @click="editAdditionalInsured(index)"
                />
                <v-btn
                  icon="mdi-delete"
                  size="small"
                  variant="text"
                  color="error"
                  @click="removeAdditionalInsured(index)"
                />
              </template>

              <template v-slot:no-data>
                <div class="text-center py-4">
                  <v-icon size="48" color="grey-lighten-1">mdi-account-multiple-outline</v-icon>
                  <p class="text-body-2 text-medium-emphasis mt-2">No additional insureds added yet</p>
                </div>
              </template>
            </v-data-table>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>

    <!-- Loss Payee Dialog -->
    <v-dialog v-model="lossPayeeDialog" max-width="600px">
      <v-card>
        <v-card-title>
          <span class="text-h5">{{ editingLossPayeeIndex === -1 ? 'Add' : 'Edit' }} Loss Payee</span>
        </v-card-title>
        <v-card-text>
          <v-container>
            <v-row>
              <v-col cols="12">
                <v-text-field
                  v-model="currentLossPayee.name"
                  label="Name *"
                  variant="outlined"
                  density="comfortable"
                  :rules="[v => !!v || 'Name is required']"
                />
              </v-col>
              <v-col cols="12">
                <v-textarea
                  v-model="currentLossPayee.address"
                  label="Mailing Address *"
                  variant="outlined"
                  density="comfortable"
                  rows="3"
                  :rules="[v => !!v || 'Address is required']"
                />
              </v-col>
              <v-col cols="12">
                <v-text-field
                  v-model="currentLossPayee.interest"
                  label="Specify Interest in This Policy *"
                  variant="outlined"
                  density="comfortable"
                  placeholder="e.g., Equipment Lessor, Secured Party"
                  :rules="[v => !!v || 'Interest is required']"
                />
              </v-col>
            </v-row>
          </v-container>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="lossPayeeDialog = false">Cancel</v-btn>
          <v-btn color="primary" variant="flat" @click="saveLossPayee">Save</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Mortgagee Dialog -->
    <v-dialog v-model="mortgageeDialog" max-width="600px">
      <v-card>
        <v-card-title>
          <span class="text-h5">{{ editingMortgageeIndex === -1 ? 'Add' : 'Edit' }} Mortgagee</span>
        </v-card-title>
        <v-card-text>
          <v-container>
            <v-row>
              <v-col cols="12">
                <v-text-field
                  v-model="currentMortgagee.name"
                  label="Name *"
                  variant="outlined"
                  density="comfortable"
                  :rules="[v => !!v || 'Name is required']"
                />
              </v-col>
              <v-col cols="12">
                <v-textarea
                  v-model="currentMortgagee.address"
                  label="Mailing Address *"
                  variant="outlined"
                  density="comfortable"
                  rows="3"
                  :rules="[v => !!v || 'Address is required']"
                />
              </v-col>
              <v-col cols="12">
                <v-text-field
                  v-model="currentMortgagee.interest"
                  label="Specify Interest in This Policy *"
                  variant="outlined"
                  density="comfortable"
                  placeholder="e.g., First Mortgagee, Building Loan"
                  :rules="[v => !!v || 'Interest is required']"
                />
              </v-col>
            </v-row>
          </v-container>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="mortgageeDialog = false">Cancel</v-btn>
          <v-btn color="primary" variant="flat" @click="saveMortgagee">Save</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Additional Insured Dialog -->
    <v-dialog v-model="additionalInsuredDialog" max-width="600px">
      <v-card>
        <v-card-title>
          <span class="text-h5">{{ editingAdditionalInsuredIndex === -1 ? 'Add' : 'Edit' }} Additional Insured</span>
        </v-card-title>
        <v-card-text>
          <v-container>
            <v-row>
              <v-col cols="12">
                <v-text-field
                  v-model="currentAdditionalInsured.name"
                  label="Name *"
                  variant="outlined"
                  density="comfortable"
                  :rules="[v => !!v || 'Name is required']"
                />
              </v-col>
              <v-col cols="12">
                <v-textarea
                  v-model="currentAdditionalInsured.address"
                  label="Address *"
                  variant="outlined"
                  density="comfortable"
                  rows="3"
                  :rules="[v => !!v || 'Address is required']"
                />
              </v-col>
              <v-col cols="12">
                <v-text-field
                  v-model="currentAdditionalInsured.with_respect_to"
                  label="With Respect to *"
                  variant="outlined"
                  density="comfortable"
                  placeholder="e.g., Landlord, General Contractor, Project Owner"
                  :rules="[v => !!v || 'This field is required']"
                />
              </v-col>
            </v-row>
          </v-container>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="additionalInsuredDialog = false">Cancel</v-btn>
          <v-btn color="primary" variant="flat" @click="saveAdditionalInsured">Save</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </v-container>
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

// Table headers
const lossPayeeHeaders = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Address', key: 'address', sortable: false },
  { title: 'Interest', key: 'interest', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, align: 'center', width: '120' }
]

const mortgageeHeaders = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Address', key: 'address', sortable: false },
  { title: 'Interest', key: 'interest', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, align: 'center', width: '120' }
]

const additionalInsuredHeaders = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Address', key: 'address', sortable: false },
  { title: 'With Respect To', key: 'with_respect_to', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, align: 'center', width: '120' }
]

// Loss Payee state
const lossPayeeDialog = ref(false)
const editingLossPayeeIndex = ref(-1)
const currentLossPayee = ref({
  name: '',
  address: '',
  interest: ''
})

// Mortgagee state
const mortgageeDialog = ref(false)
const editingMortgageeIndex = ref(-1)
const currentMortgagee = ref({
  name: '',
  address: '',
  interest: ''
})

// Additional Insured state
const additionalInsuredDialog = ref(false)
const editingAdditionalInsuredIndex = ref(-1)
const currentAdditionalInsured = ref({
  name: '',
  address: '',
  with_respect_to: ''
})

// Local form data
const localFormData = ref({
  loss_payees: [],
  mortgagees: [],
  additional_insureds: []
})

let isUpdatingFromParent = false

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  if (!newVal) return
  isUpdatingFromParent = true
  localFormData.value = {
    loss_payees: newVal.loss_payees || [],
    mortgagees: newVal.mortgagees || [],
    additional_insureds: newVal.additional_insureds || []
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

// Loss Payee methods
const addLossPayee = () => {
  currentLossPayee.value = { name: '', address: '', interest: '' }
  editingLossPayeeIndex.value = -1
  lossPayeeDialog.value = true
}

const editLossPayee = (index) => {
  currentLossPayee.value = { ...localFormData.value.loss_payees[index] }
  editingLossPayeeIndex.value = index
  lossPayeeDialog.value = true
}

const saveLossPayee = () => {
  if (!currentLossPayee.value.name || !currentLossPayee.value.address || !currentLossPayee.value.interest) {
    return
  }

  if (editingLossPayeeIndex.value === -1) {
    localFormData.value.loss_payees.push({ ...currentLossPayee.value })
  } else {
    localFormData.value.loss_payees[editingLossPayeeIndex.value] = { ...currentLossPayee.value }
  }

  lossPayeeDialog.value = false
}

const removeLossPayee = (index) => {
  localFormData.value.loss_payees.splice(index, 1)
}

// Mortgagee methods
const addMortgagee = () => {
  currentMortgagee.value = { name: '', address: '', interest: '' }
  editingMortgageeIndex.value = -1
  mortgageeDialog.value = true
}

const editMortgagee = (index) => {
  currentMortgagee.value = { ...localFormData.value.mortgagees[index] }
  editingMortgageeIndex.value = index
  mortgageeDialog.value = true
}

const saveMortgagee = () => {
  if (!currentMortgagee.value.name || !currentMortgagee.value.address || !currentMortgagee.value.interest) {
    return
  }

  if (editingMortgageeIndex.value === -1) {
    localFormData.value.mortgagees.push({ ...currentMortgagee.value })
  } else {
    localFormData.value.mortgagees[editingMortgageeIndex.value] = { ...currentMortgagee.value }
  }

  mortgageeDialog.value = false
}

const removeMortgagee = (index) => {
  localFormData.value.mortgagees.splice(index, 1)
}

// Additional Insured methods
const addAdditionalInsured = () => {
  currentAdditionalInsured.value = { name: '', address: '', with_respect_to: '' }
  editingAdditionalInsuredIndex.value = -1
  additionalInsuredDialog.value = true
}

const editAdditionalInsured = (index) => {
  currentAdditionalInsured.value = { ...localFormData.value.additional_insureds[index] }
  editingAdditionalInsuredIndex.value = index
  additionalInsuredDialog.value = true
}

const saveAdditionalInsured = () => {
  if (!currentAdditionalInsured.value.name || !currentAdditionalInsured.value.address || !currentAdditionalInsured.value.with_respect_to) {
    return
  }

  if (editingAdditionalInsuredIndex.value === -1) {
    localFormData.value.additional_insureds.push({ ...currentAdditionalInsured.value })
  } else {
    localFormData.value.additional_insureds[editingAdditionalInsuredIndex.value] = { ...currentAdditionalInsured.value }
  }

  additionalInsuredDialog.value = false
}

const removeAdditionalInsured = (index) => {
  localFormData.value.additional_insureds.splice(index, 1)
}
</script>
