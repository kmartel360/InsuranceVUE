<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const loading = ref(false)
const companies = ref([])
const totalItems = ref(0)
const itemsPerPage = ref(10)

const headers = [
  { title: 'ID', key: 'id', sortable: true },
  { title: 'Name', key: 'name', sortable: true },
  { title: 'City', key: 'city', sortable: true },
  { title: 'Province', key: 'province', sortable: true },
  { title: 'Phone', key: 'phone', sortable: true },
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
    companies.value = response.data
    totalItems.value = response.data.length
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

onMounted(() => {
  loadCompanies()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center pe-2">
        <VIcon icon="mdi-domain" />
        <span class="ms-2">Insurance Companies</span>
        <VSpacer />
        <VBtn
          color="primary"
          @click="newCompany"
        >
          <VIcon
            start
            icon="mdi-plus"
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
        @update:items-per-page="itemsPerPage = $event"
      >
        <template #item.actions="{ item }">
          <VBtn
            size="small"
            variant="text"
            icon
            @click="editCompany(item)"
          >
            <VIcon icon="mdi-pencil" />
          </VBtn>
          <VBtn
            size="small"
            variant="text"
            icon
            color="error"
            @click="deleteCompany(item)"
          >
            <VIcon icon="mdi-delete" />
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
          <VTextField
            v-model="editedCompany.address1"
            label="Address Line 1"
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
