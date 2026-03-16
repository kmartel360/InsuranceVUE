<script setup lang="ts">
import { ref, onMounted, watch, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useRouter } from 'vue-router'
import { clientApi } from '@/services/api'
import organizationsApi from '@/services/organizationsApi'
import { useAuthStore } from '@/stores/auth'
import type { Client } from '@/types'

interface ClientFilters {
  name: string
  phone: string
  active: boolean | null
}

interface PhoneContact {
  type: string
  number: string
}

interface EmailContact {
  type: string
  email: string
}

interface ClientForm {
  customer_code: string
  customer_type: 'personal' | 'commercial'
  name: string
  first_name: string
  last_name: string
  first_name_2: string
  last_name_2: string
  company_name: string
  contact: string
  phone: string
  email: string
  phones: PhoneContact[]
  emails: EmailContact[]
  address: string
  address1: string
  address2: string
  city: string
  province: string
  postal_code: string
  active: boolean
  brokerage_id: number | null
  branch_id: number | null
  writing_user_id: number | null
}

const router = useRouter()
const authStore = useAuthStore()

const loading = ref<boolean>(false)
const clients = ref<Client[]>([])
const totalItems = ref<number>(0)
const page = ref<number>(1)
const itemsPerPage = ref<number>(10)
const sortBy = ref<any>([{ key: 'name', order: 'asc' }])

const filters = ref<ClientFilters>({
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
const showCreateDialog = ref<boolean>(false)
const editingClient = ref<Client | null>(null)
const formValid = ref<boolean>(false)

// Broker assignment data
const brokerages = ref<any[]>([])
const branches = ref<any[]>([])
const branchUsers = ref<any[]>([])

const filteredBranches = computed(() =>
  clientForm.value.brokerage_id
    ? branches.value.filter((b: any) => b.brokerage_id === clientForm.value.brokerage_id)
    : branches.value
)

const loadBrokeragesAndBranches = async () => {
  try {
    const [bRes, brRes] = await Promise.all([
      organizationsApi.getBrokerages({ is_active: true }),
      organizationsApi.getBranches({ is_active: true }),
    ])
    brokerages.value = bRes.brokerages || []
    branches.value = brRes.branches || []
  } catch (e) {
    console.error('Failed to load brokerages/branches', e)
  }
}

const onBranchChange = async (branchId: number | null) => {
  branchUsers.value = []
  clientForm.value.writing_user_id = null
  if (!branchId) return
  try {
    const res = await organizationsApi.getBranch(branchId)
    branchUsers.value = (res.users || []).map((u: any) => ({
      ...u,
      display_name: u.full_name || u.username || u.email,
    }))
  } catch (e) {
    console.error('Failed to load branch users', e)
  }
}

const clientForm = ref<ClientForm>({
  customer_code: '',
  customer_type: 'personal',
  name: '',
  first_name: '',
  last_name: '',
  first_name_2: '',
  last_name_2: '',
  company_name: '',
  contact: '',
  phone: '',  // Legacy field
  email: '',  // Legacy field
  phones: [],  // JSON array: [{"type":"mobile","number":"555-1234"}, ...]
  emails: [],  // JSON array: [{"type":"personal","email":"addr@co"}, ...]
  address: '',
  address1: '',
  address2: '',
  city: '',
  province: 'ON',
  postal_code: '',
  active: true,
  brokerage_id: null,
  branch_id: null,
  writing_user_id: null,
})

// Temp fields for adding phones/emails
const newPhone = ref<PhoneContact>({ type: 'mobile', number: '' })
const newEmail = ref<EmailContact>({ type: 'personal', email: '' })

const phoneTypes: string[] = ['mobile', 'home', 'work', 'fax', 'other']
const emailTypes: string[] = ['personal', 'work', 'other']

const addPhone = (): void => {
  if (newPhone.value.number) {
    if (!clientForm.value.phones) {
      clientForm.value.phones = []
    }
    clientForm.value.phones.push({ ...newPhone.value })
    newPhone.value = { type: 'mobile', number: '' }
  }
}

const removePhone = (index: number): void => {
  clientForm.value.phones.splice(index, 1)
}

const addEmail = (): void => {
  if (newEmail.value.email) {
    if (!clientForm.value.emails) {
      clientForm.value.emails = []
    }
    clientForm.value.emails.push({ ...newEmail.value })
    newEmail.value = { type: 'personal', email: '' }
  }
}

const removeEmail = (index: number): void => {
  clientForm.value.emails.splice(index, 1)
}

const rules = {
  required: (v: any) => !!v || 'Required',
  customerCode: (v: string) => /^\d{6}$/.test(v) || 'Must be exactly 6 digits',
  email: (v: string) => !v || /.+@.+\..+/.test(v) || 'Invalid email',
}

const provinces: string[] = [
  'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'
]

// Computed property for auto-generated display name
const displayName: ComputedRef<string> = computed(() => {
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
const showDeleteDialog = ref<boolean>(false)
const deletingClient = ref<Client | null>(null)

const loadClients = async (): Promise<void> => {
  loading.value = true
  try {
    const params: Record<string, any> = {
      page: page.value,
      limit: itemsPerPage.value,
    }

    if (sortBy.value.length > 0 && sortBy.value[0]) {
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

    if (response.data && 'data' in response.data && 'pagination' in response.data) {
      clients.value = response.data.data
      totalItems.value = (response.data.pagination as any).total
    } else {
      clients.value = Array.isArray(response.data) ? response.data : []
      totalItems.value = clients.value.length
    }
  } catch (error: any) {
    console.error('Error loading clients:', error)
  } finally {
    loading.value = false
  }
}

const applyFilters = (): void => {
  page.value = 1
  loadClients()
}

const viewClient = (customerCode: string): void => {
  router.push(`/clients/${customerCode}`)
}

const editClient = async (client: Client): Promise<void> => {
  editingClient.value = client
  const branchId = (client as any).branch_id || null
  clientForm.value = { 
    customer_code: client.customer_code,
    customer_type: (client.customer_type as 'personal' | 'commercial') || 'personal',
    name: client.name || '',
    first_name: client.first_name || '',
    last_name: client.last_name || '',
    first_name_2: client.first_name_2 || '',
    last_name_2: client.last_name_2 || '',
    company_name: client.company_name || '',
    contact: client.contact || '',
    phone: client.phone || '',
    email: client.email || '',
    phones: client.phones ? JSON.parse(JSON.stringify(client.phones)) : [],
    emails: client.emails ? JSON.parse(JSON.stringify(client.emails)) : [],
    address: client.address || '',
    address1: client.address1 || '',
    address2: client.address2 || '',
    city: client.city || '',
    province: client.province || 'ON',
    postal_code: client.postal_code || '',
    active: client.active ?? true,
    brokerage_id: (client as any).brokerage_id || null,
    branch_id: branchId,
    writing_user_id: (client as any).writing_user_id || null,
  }
  // Pre-load users for the existing branch
  if (branchId) {
    try {
      const res = await organizationsApi.getBranch(branchId)
      branchUsers.value = (res.users || []).map((u: any) => ({
        ...u,
        display_name: u.full_name || u.username || u.email,
      }))
    } catch (e) { branchUsers.value = [] }
  }
  showCreateDialog.value = true
}

const generateCustomerCode = (): string => {
  // Generate a random 6-digit code
  return Math.floor(100000 + Math.random() * 900000).toString()
}

const openCreateDialog = async (): Promise<void> => {
  const cu = authStore.user
  // Reset form and generate new customer code
  editingClient.value = null
  branchUsers.value = []
  clientForm.value = {
    customer_code: generateCustomerCode(),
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
    phones: [],
    emails: [],
    address: '',
    address1: '',
    address2: '',
    city: '',
    province: 'ON',
    postal_code: '',
    active: true,
    brokerage_id: cu?.brokerage_id ?? null,
    branch_id: cu?.branch_id ?? null,
    writing_user_id: null,
  }
  // Pre-load branch users for the current user's branch, then default writing agent
  if (cu?.branch_id) {
    await onBranchChange(cu.branch_id)
    clientForm.value.writing_user_id = cu.id
  }
  newPhone.value = { type: 'mobile', number: '' }
  newEmail.value = { type: 'personal', email: '' }
  showCreateDialog.value = true
}

const closeDialog = (): void => {
  showCreateDialog.value = false
  editingClient.value = null
  branchUsers.value = []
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
    phones: [],
    emails: [],
    address: '',
    address1: '',
    address2: '',
    city: '',
    province: 'ON',
    postal_code: '',
    active: true,
    brokerage_id: null,
    branch_id: null,
    writing_user_id: null,
  }
  newPhone.value = { type: 'mobile', number: '' }
  newEmail.value = { type: 'personal', email: '' }
}

const saveClient = async (): Promise<void> => {
  if (!formValid.value)
    return

  try {
    if (editingClient.value) {
      // Build update payload
      const updateData: any = {
        ...clientForm.value,
        id: editingClient.value.id,  // Include ID for update
      }
      await clientApi.update(clientForm.value.customer_code, updateData)
      closeDialog()
      loadClients()
    }
    else {
      await clientApi.create(clientForm.value)
      const customerCode = clientForm.value.customer_code
      closeDialog()
      // Navigate to the new client's detail page
      router.push(`/clients/${customerCode}`)
    }
  } catch (error: any) {
    console.error('Error saving client:', error)
  }
}

const confirmDelete = (client: Client): void => {
  deletingClient.value = client
  showDeleteDialog.value = true
}

const deleteClient = async (): Promise<void> => {
  try {
    await clientApi.delete(deletingClient.value!.customer_code)
    showDeleteDialog.value = false
    loadClients()
  } catch (error: any) {
    console.error('Error deleting client:', error)
  }
}

onMounted(() => {
  loadClients()
  loadBrokeragesAndBranches()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center pe-2">
        <VIcon icon="lucide:users" class="me-2" />
        Clients
        <VSpacer />
        <VBtn
          color="primary"
          @click="openCreateDialog"
        >
          <VIcon start icon="lucide:plus" />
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
        @click:row="(_event: any, { item }: any) => viewClient(item.customer_code)"
        hover
      >
        <template #item.email="{ item }">
          <span v-if="item.emails && item.emails.length > 0">
            {{ item.emails[0]?.email }}
            <VChip v-if="item.emails.length > 1" size="x-small" class="ml-1">+{{ item.emails.length - 1 }}</VChip>
          </span>
          <span v-else-if="item.email" class="text-medium-emphasis">{{ item.email }}</span>
          <span v-else class="text-disabled">—</span>
        </template>

        <template #item.phone="{ item }">
          <span v-if="item.phones && item.phones.length > 0">
            {{ item.phones[0]?.number }}
            <VChip v-if="item.phones.length > 1" size="x-small" class="ml-1">+{{ item.phones.length - 1 }}</VChip>
          </span>
          <span v-else-if="item.phone" class="text-medium-emphasis">{{ item.phone }}</span>
          <span v-else class="text-disabled">—</span>
        </template>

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
              <VIcon icon="lucide:eye" />
            </VBtn>
            <VBtn
              icon
              size="small"
              variant="text"
              @click="editClient(item)"
            >
              <VIcon icon="lucide:pencil" />
            </VBtn>
            <VBtn
              icon
              size="small"
              color="error"
              variant="text"
              @click="confirmDelete(item)"
            >
              <VIcon icon="lucide:trash-2" />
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
                <div class="text-body-large font-weight-medium mb-2">Basic Information</div>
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
                <div class="text-body-large font-weight-medium mb-2 mt-2">Personal Details</div>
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
                <div class="text-body-large font-weight-medium mb-2 mt-2">Commercial Details</div>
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
                <div class="text-body-large font-weight-medium mb-2 mt-2">Contact Information</div>
              </VCol>
              
              <!-- Phones Section -->
              <VCol cols="12">
                <div class="text-body-medium font-weight-medium mb-2">Phone Numbers</div>
                
                <!-- Existing phones -->
                <div v-if="clientForm.phones && clientForm.phones.length > 0" class="mb-3">
                  <VChip
                    v-for="(phone, index) in clientForm.phones"
                    :key="index"
                    closable
                    @click:close="removePhone(index)"
                    class="ma-1"
                  >
                    <VIcon start :icon="`ri-phone-${phone.type === 'mobile' ? 'line' : phone.type === 'fax' ? 'line' : 'line'}`" size="18" />
                    {{ phone.type }}: {{ phone.number }}
                  </VChip>
                </div>
                
                <!-- Add new phone -->
                <VRow density="compact">
                  <VCol cols="12" md="4">
                    <VSelect
                      v-model="newPhone.type"
                      label="Type"
                      :items="phoneTypes"
                      density="compact"
                    />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VTextField
                      v-model="newPhone.number"
                      label="Phone Number"
                      density="compact"
                      @keyup.enter="addPhone"
                    />
                  </VCol>
                  <VCol cols="12" md="2">
                    <VBtn
                      color="primary"
                      variant="tonal"
                      size="small"
                      @click="addPhone"
                      :disabled="!newPhone.number"
                      block
                    >
                      <VIcon icon="lucide:plus" />
                      Add
                    </VBtn>
                  </VCol>
                </VRow>
              </VCol>

              <!-- Emails Section -->
              <VCol cols="12">
                <div class="text-body-medium font-weight-medium mb-2 mt-3">Email Addresses</div>
                
                <!-- Existing emails -->
                <div v-if="clientForm.emails && clientForm.emails.length > 0" class="mb-3">
                  <VChip
                    v-for="(email, index) in clientForm.emails"
                    :key="index"
                    closable
                    @click:close="removeEmail(index)"
                    class="ma-1"
                  >
                    <VIcon start icon="lucide:mail" size="18" />
                    {{ email.type }}: {{ email.email }}
                  </VChip>
                </div>
                
                <!-- Add new email -->
                <VRow density="compact">
                  <VCol cols="12" md="4">
                    <VSelect
                      v-model="newEmail.type"
                      label="Type"
                      :items="emailTypes"
                      density="compact"
                    />
                  </VCol>
                  <VCol cols="12" md="6">
                    <VTextField
                      v-model="newEmail.email"
                      label="Email Address"
                      type="email"
                      :rules="[rules.email]"
                      density="compact"
                      @keyup.enter="addEmail"
                    />
                  </VCol>
                  <VCol cols="12" md="2">
                    <VBtn
                      color="primary"
                      variant="tonal"
                      size="small"
                      @click="addEmail"
                      :disabled="!newEmail.email"
                      block
                    >
                      <VIcon icon="lucide:plus" />
                      Add
                    </VBtn>
                  </VCol>
                </VRow>
              </VCol>

              <!-- Address -->
              <VCol cols="12">
                <div class="text-body-large font-weight-medium mb-2 mt-2">Address</div>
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

              <!-- Broker Assignment -->
              <VCol cols="12">
                <div class="text-body-large font-weight-medium mb-2 mt-2">Broker Assignment</div>
              </VCol>
              <VCol cols="12" md="4">
                <VSelect
                  v-model="clientForm.brokerage_id"
                  label="Brokerage"
                  :items="brokerages"
                  item-title="name"
                  item-value="id"
                  clearable
                  @update:model-value="clientForm.branch_id = null; onBranchChange(null)"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VSelect
                  v-model="clientForm.branch_id"
                  label="Branch"
                  :items="filteredBranches"
                  item-title="name"
                  item-value="id"
                  clearable
                  :disabled="!clientForm.brokerage_id"
                  @update:model-value="onBranchChange($event)"
                />
              </VCol>
              <VCol cols="12" md="4">
                <VSelect
                  v-model="clientForm.writing_user_id"
                  label="Writing Agent"
                  :items="branchUsers"
                  item-title="display_name"
                  item-value="id"
                  clearable
                  :disabled="!clientForm.branch_id"
                  :hint="branchUsers.length === 0 && clientForm.branch_id ? 'No users in this branch' : ''"
                  persistent-hint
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
