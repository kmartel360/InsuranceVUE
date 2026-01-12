<script setup>
import { ref, inject, onMounted, watch, computed } from 'vue'
import { useRouter } from 'vue-router'
import { clientApi } from '@/services/api'

const router = useRouter()

const loading = ref(false)
const clients = ref([])
const totalItems = ref(0)
const page = ref(1)
const itemsPerPage = ref(10)
const sortBy = ref([{ key: 'name', order: 'asc' }])

const filters = ref({
  name: '',
  phone: '',
  active: null,
})

const headers = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Email', key: 'email', sortable: false },
  { title: 'Phone', key: 'phone', sortable: false },
  { title: 'Active', key: 'active', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

// Form state
const showCreateDialog = ref(false)
const editingClient = ref(null)
const formValid = ref(false)

const clientForm = ref({
  customer_code: '',
  customer_type: 'personal',
  name: '',
  first_name: '',
  last_name: '',
  first_name_2: '',
  last_name_2: '',
  company_name: '',
  contact: '',
  phone: '',
  email: '',
  address: '',
  address1: '',
  address2: '',
  city: '',
  province: 'ON',
  postal_code: '',
  active: true,
})

const rules = {
  required: v => !!v || 'Required',
  customerCode: v => /^\d{6}$/.test(v) || 'Must be exactly 6 digits',
  email: v => !v || /.+@.+\..+/.test(v) || 'Invalid email',
}

const provinces = [
  'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'
]

// Computed property for auto-generated display name
const displayName = computed(() => {
  if (clientForm.value.customer_type === 'commercial') {
    return clientForm.value.company_name || ''
  } else {
    // Personal client - format as "Lastname, Firstname & ..."
    const firstName1 = clientForm.value.first_name?.trim() || ''
    const lastName1 = clientForm.value.last_name?.trim() || ''
    const firstName2 = clientForm.value.first_name_2?.trim() || ''
    const lastName2 = clientForm.value.last_name_2?.trim() || ''
    
    if (!firstName1 && !lastName1 && !firstName2 && !lastName2) {
      return ''
    }
    
    // Build first person's name
    let name = ''
    if (lastName1 && firstName1) {
      name = `${lastName1}, ${firstName1}`
    } else if (lastName1) {
      name = lastName1
    } else if (firstName1) {
      name = firstName1
    }
    
    // Add second person if exists
    if (firstName2 || lastName2) {
      // Check if they have the same last name
      if (lastName2 && lastName2 === lastName1) {
        // Same last name: "Lastname, Firstname1 & Firstname2"
        if (firstName2) {
          name += ` & ${firstName2}`
        }
      } else {
        // Different last names: "Lastname1, Firstname1 & Lastname2, Firstname2"
        if (lastName2 && firstName2) {
          name += ` & ${lastName2}, ${firstName2}`
        } else if (lastName2) {
          name += ` & ${lastName2}`
        } else if (firstName2) {
          name += ` & ${firstName2}`
        }
      }
    }
    
    return name
  }
})

// Watch for changes in name-related fields and update the display name
watch(
  [() => clientForm.value.customer_type, 
   () => clientForm.value.company_name,
   () => clientForm.value.first_name,
   () => clientForm.value.last_name,
   () => clientForm.value.first_name_2,
   () => clientForm.value.last_name_2],
  () => {
    clientForm.value.name = displayName.value
  }
)

// Delete state
const showDeleteDialog = ref(false)
const deletingClient = ref(null)

const loadClients = async () => {
  loading.value = true
  try {
    const params = {
      page: page.value,
      limit: itemsPerPage.value,
    }

    if (sortBy.value.length > 0) {
      params.sort = sortBy.value[0].key
      params.order = sortBy.value[0].order
    }

    if (filters.value.name) {
      params['filter[name_icontains]'] = filters.value.name
    }
    if (filters.value.phone) {
      params['filter[phone_contains]'] = filters.value.phone
    }
    if (filters.value.active !== null) {
      params['filter[active_eq]'] = filters.value.active
    }

    const response = await clientApi.getAll(params)

    if (response.data.pagination) {
      clients.value = response.data.data
      totalItems.value = response.data.pagination.total
    } else {
      clients.value = response.data
      totalItems.value = response.data.length
    }
  } catch (error) {
    console.error('Error loading clients:', error)
  } finally {
    loading.value = false
  }
}

const applyFilters = () => {
  page.value = 1
  loadClients()
}

const viewClient = customerCode => {
  router.push(`/clients/${customerCode}`)
}

const editClient = client => {
  editingClient.value = client
  clientForm.value = { ...client }
  showCreateDialog.value = true
}

const closeDialog = () => {
  showCreateDialog.value = false
  editingClient.value = null
  clientForm.value = {
    customer_code: '',
    customer_type: 'personal',
    name: '',
    first_name: '',
    last_name: '',
    first_name_2: '',
    last_name_2: '',
    company_name: '',
    contact: '',
    phone: '',
    email: '',
    address: '',
    address1: '',
    address2: '',
    city: '',
    province: 'ON',
    postal_code: '',
    active: true,
  }
}

const saveClient = async () => {
  if (!formValid.value)
    return

  try {
    if (editingClient.value) {
      await clientApi.update(clientForm.value.customer_code, clientForm.value)
    }
    else {
      await clientApi.create(clientForm.value)
    }
    closeDialog()
    loadClients()
  } catch (error) {
    console.error('Error saving client:', error)
  }
}

const confirmDelete = client => {
  deletingClient.value = client
  showDeleteDialog.value = true
}

const deleteClient = async () => {
  try {
    await clientApi.delete(deletingClient.value.customer_code)
    showDeleteDialog.value = false
    loadClients()
  } catch (error) {
    console.error('Error deleting client:', error)
  }
}

onMounted(() => {
  loadClients()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center pe-2">
        <VIcon icon="ri-group-line" class="me-2" />
        Clients
        <VSpacer />
        <VBtn
          color="primary"
          @click="showCreateDialog = true"
        >
          <VIcon start icon="ri-add-line" />
          Add Client
        </VBtn>
      </VCardTitle>

      <VCardText>
        <VRow>
          <VCol cols="12" md="4">
            <VTextField
              v-model="filters.name"
              label="Name"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="4">
            <VTextField
              v-model="filters.phone"
              label="Phone"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
          <VCol cols="12" md="4">
            <VSelect
              v-model="filters.active"
              label="Active"
              :items="[{ title: 'Yes', value: true }, { title: 'No', value: false }]"
              clearable
              density="compact"
              @update:model-value="applyFilters"
            />
          </VCol>
        </VRow>
      </VCardText>

      <VDataTableServer
        v-model:items-per-page="itemsPerPage"
        v-model:page="page"
        v-model:sort-by="sortBy"
        :headers="headers"
        :items="clients"
        :items-length="totalItems"
        :loading="loading"
        @update:options="loadClients"
        @click:row="(event, { item }) => viewClient(item.customer_code)"
        hover
      >
        <template #item.active="{ item }">
          <VChip
            :color="item.active ? 'success' : 'error'"
            size="small"
          >
            {{ item.active ? 'Active' : 'Inactive' }}
          </VChip>
        </template>

        <template #item.actions="{ item }">
          <div @click.stop>
            <VBtn
              icon
              size="small"
              variant="text"
              @click="viewClient(item.customer_code)"
            >
              <VIcon icon="ri-eye-line" />
            </VBtn>
            <VBtn
              icon
              size="small"
              variant="text"
              @click="editClient(item)"
            >
              <VIcon icon="ri-edit-line" />
            </VBtn>
            <VBtn
              icon
              size="small"
              color="error"
              variant="text"
              @click="confirmDelete(item)"
            >
              <VIcon icon="ri-delete-bin-line" />
            </VBtn>
          </div>
        </template>
      </VDataTableServer>
    </VCard>

    <!-- Create/Edit Dialog -->
    <VDialog
      v-model="showCreateDialog"
      max-width="900"
      scrollable
    >
      <VCard>
        <VCardTitle>{{ editingClient ? 'Edit Client' : 'Create Client' }}</VCardTitle>
        <VCardText>
          <VForm v-model="formValid">
            <VRow>
              <!-- Basic Info -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2">Basic Information</div>
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model="clientForm.customer_code"
                  label="Customer Code *"
                  :rules="[rules.required, rules.customerCode]"
                  :disabled="!!editingClient"
                  hint="Exactly 6 digits"
                  persistent-hint
                />
              </VCol>
              <VCol cols="12" md="6">
                <VSelect
                  v-model="clientForm.customer_type"
                  label="Customer Type"
                  :items="[{title: 'Personal', value: 'personal'}, {title: 'Commercial', value: 'commercial'}]"
                />
              </VCol>
              <VCol cols="12">
                <VTextField
                  :model-value="displayName"
                  label="Display Name (Auto-generated)"
                  readonly
                  variant="filled"
                  hint="Automatically generated from company name or personal names"
                  persistent-hint
                  bg-color="grey-lighten-4"
                />
              </VCol>

              <!-- Personal Info -->
              <VCol cols="12" v-if="clientForm.customer_type === 'personal'">
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Personal Details</div>
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.first_name"
                  label="First Name"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.last_name"
                  label="Last Name"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.first_name_2"
                  label="Second Person First Name"
                  hint="For joint policies (e.g., spouse)"
                  persistent-hint
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'personal'">
                <VTextField
                  v-model="clientForm.last_name_2"
                  label="Second Person Last Name"
                />
              </VCol>

              <!-- Commercial Info -->
              <VCol cols="12" v-if="clientForm.customer_type === 'commercial'">
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Commercial Details</div>
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'commercial'">
                <VTextField
                  v-model="clientForm.company_name"
                  label="Company Name"
                />
              </VCol>
              <VCol cols="12" md="6" v-if="clientForm.customer_type === 'commercial'">
                <VTextField
                  v-model="clientForm.contact"
                  label="Contact Person"
                />
              </VCol>

              <!-- Contact Info -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Contact Information</div>
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model="clientForm.phone"
                  label="Phone"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model="clientForm.email"
                  label="Email"
                  :rules="[rules.email]"
                  type="email"
                />
              </VCol>

              <!-- Address -->
              <VCol cols="12">
                <div class="text-subtitle-1 font-weight-medium mb-2 mt-2">Address</div>
              </VCol>
              <VCol cols="12">
                <VTextField
                  v-model="clientForm.address1"
                  label="Address Line 1"
                />
              </VCol>
              <VCol cols="12">
                <VTextField
                  v-model="clientForm.address2"
                  label="Address Line 2"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model="clientForm.city"
                  label="City"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VSelect
                  v-model="clientForm.province"
                  label="Province"
                  :items="provinces"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VTextField
                  v-model="clientForm.postal_code"
                  label="Postal Code"
                />
              </VCol>

              <!-- Status -->
              <VCol cols="12">
                <VCheckbox
                  v-model="clientForm.active"
                  label="Active"
                />
              </VCol>
            </VRow>
          </VForm>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="closeDialog"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :disabled="!formValid"
            @click="saveClient"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation -->
    <VDialog
      v-model="showDeleteDialog"
      max-width="400"
    >
      <VCard>
        <VCardTitle>Confirm Delete</VCardTitle>
        <VCardText>
          Are you sure you want to delete client {{ deletingClient?.name }}?
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showDeleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            @click="deleteClient"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>
