<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const router = useRouter()
const loading = ref(false)
const companies = ref([])
const totalItems = ref(0)
const itemsPerPage = ref(10)

const headers = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'City', key: 'city', sortable: true },
  { title: 'Province', key: 'province', sortable: true },
  { title: 'Phone', key: 'phone', sortable: true },
  { title: 'Emails', key: 'emails', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false },
]

// Dialogs
const showEditDialog = ref(false)
const showDeleteDialog = ref(false)
const editedCompany = ref({
  id: null,
  name: '',
  address1: '',
  address2: '',
  city: '',
  province: '',
  postal_code: '',
  phone: '',
  emails: [],
})
const defaultCompany = {
  id: null,
  name: '',
  address1: '',
  address2: '',
  city: '',
  province: '',
  postal_code: '',
  phone: '',
  emails: [],
}
const companyToDelete = ref(null)

const loadCompanies = async () => {
  loading.value = true
  try {
    const response = await axios.get('/api/insurance-companies')
    // Sort alphabetically by name
    companies.value = response.data.sort((a, b) => {
      const nameA = (a.name || '').toLowerCase()
      const nameB = (b.name || '').toLowerCase()
      return nameA.localeCompare(nameB)
    })
    totalItems.value = companies.value.length
  } catch (error) {
    console.error('Error loading insurance companies:', error)
  } finally {
    loading.value = false
  }
}

const editCompany = (company) => {
  editedCompany.value = { ...company, emails: company.emails || [] }
  showEditDialog.value = true
}

const deleteCompany = (company) => {
  companyToDelete.value = company
  showDeleteDialog.value = true
}

const saveCompany = async () => {
  try {
    if (editedCompany.value.id) {
      // Update existing
      await axios.put(`/api/insurance-companies/${editedCompany.value.id}`, editedCompany.value)
    } else {
      // Create new
      await axios.post('/api/insurance-companies', editedCompany.value)
    }
    showEditDialog.value = false
    loadCompanies()
  } catch (error) {
    console.error('Error saving insurance company:', error)
  }
}

const confirmDelete = async () => {
  try {
    await axios.delete(`/api/insurance-companies/${companyToDelete.value.id}`)
    showDeleteDialog.value = false
    loadCompanies()
  } catch (error) {
    console.error('Error deleting insurance company:', error)
  }
}

const newCompany = () => {
  editedCompany.value = { ...defaultCompany }
  showEditDialog.value = true
}

const getEmailsDisplay = (emails) => {
  if (!emails || emails.length === 0) return '—'
  return emails.map(e => e.email).join(', ')
}

const viewCompany = (company) => {
  router.push(`/insurance-companies/${company.id}`)
}

const addEmail = () => {
  editedCompany.value.emails.push({ type: 'general', email: '', primary: false })
}

const removeEmail = (index) => {
  editedCompany.value.emails.splice(index, 1)
}

onMounted(() => {
  loadCompanies()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center pe-2">
        <VIcon icon="ri-building-4-line" />
        <span class="ms-2">Insurance Companies</span>
        <VSpacer />
        <VBtn
          color="primary"
          @click="newCompany"
        >
          <VIcon
            start
            icon="ri-add-line"
          />
          New Company
        </VBtn>
      </VCardTitle>

      <VDivider />

      <VDataTable
        :headers="headers"
        :items="companies"
        :loading="loading"
        :items-per-page="itemsPerPage"
        :sort-by="[{ key: 'name', order: 'asc' }]"
        @update:items-per-page="itemsPerPage = $event"
      >
        <template #item.name="{ item }">
          <a
            href="javascript:void(0)"
            class="text-primary text-decoration-none font-weight-medium"
            @click="viewCompany(item)"
          >
            {{ item.name }}
          </a>
        </template>
        
        <template #item.emails="{ item }">
          {{ getEmailsDisplay(item.emails) }}
        </template>

        <template #item.actions="{ item }">
          <VBtn
            size="small"
            variant="text"
            icon
            @click="editCompany(item)"
          >
            <VIcon icon="ri-edit-line" />
          </VBtn>
          <VBtn
            size="small"
            variant="text"
            icon
            color="error"
            @click="deleteCompany(item)"
          >
            <VIcon icon="ri-delete-bin-line" />
          </VBtn>
        </template>
      </VDataTable>
    </VCard>

    <!-- Edit Dialog -->
    <VDialog
      v-model="showEditDialog"
      max-width="700"
    >
      <VCard>
        <VCardTitle>{{ editedCompany.id ? 'Edit Insurance Company' : 'New Insurance Company' }}</VCardTitle>
        <VCardText>
          <VTextField
            v-model="editedCompany.name"
            label="Company Name"
            required
          />
          <VTextField
            v-model="editedCompany.phone"
            label="Phone"
          />
          
          <!-- Email Management -->
          <div class="mt-4 mb-2">
            <div class="d-flex align-center mb-2">
              <span class="text-subtitle-2">Email Addresses</span>
              <VSpacer />
              <VBtn
                size="small"
                variant="tonal"
                color="primary"
                @click="addEmail"
              >
                <VIcon start icon="ri-add-line" />
                Add Email
              </VBtn>
            </div>
            
            <VCard
              v-for="(emailObj, idx) in editedCompany.emails"
              :key="idx"
              variant="outlined"
              class="mb-2 pa-3"
            >
              <VRow>
                <VCol cols="12" sm="5">
                  <VTextField
                    v-model="emailObj.email"
                    label="Email"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" sm="3">
                  <VTextField
                    v-model="emailObj.type"
                    label="Type"
                    placeholder="e.g. billing"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" sm="3">
                  <VCheckbox
                    v-model="emailObj.primary"
                    label="Primary"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" sm="1" class="d-flex align-center">
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    color="error"
                    @click="removeEmail(idx)"
                  >
                    <VIcon icon="ri-delete-bin-line" />
                  </VBtn>
                </VCol>
              </VRow>
            </VCard>
          </div>

          <VTextField
            v-model="editedCompany.address1"
            label="Address Line 1"
            class="mt-4"
          />
          <VTextField
            v-model="editedCompany.address2"
            label="Address Line 2"
          />
          <VRow>
            <VCol cols="12" md="6">
              <VTextField
                v-model="editedCompany.city"
                label="City"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VTextField
                v-model="editedCompany.province"
                label="Province"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VTextField
                v-model="editedCompany.postal_code"
                label="Postal Code"
              />
            </VCol>
          </VRow>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showEditDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            @click="saveCompany"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Dialog -->
    <VDialog
      v-model="showDeleteDialog"
      max-width="400"
    >
      <VCard>
        <VCardTitle>Confirm Delete</VCardTitle>
        <VCardText>
          Are you sure you want to delete "{{ companyToDelete?.name }}"?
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
            @click="confirmDelete"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>
