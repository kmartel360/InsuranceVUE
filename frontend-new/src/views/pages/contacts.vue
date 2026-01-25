<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'

const loading = ref(false)
const contacts = ref([])
const totalItems = ref(0)
const itemsPerPage = ref(10)
const currentPage = ref(1)

const headers = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'City', key: 'city', sortable: true },
  { title: 'Province', key: 'province', sortable: true },
  { title: 'Postal Code', key: 'postal_code', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

// Dialogs
const showEditDialog = ref(false)
const showDeleteDialog = ref(false)
const editedContact = ref({
  id: null,
  name: '',
  address1: '',
  address2: '',
  city: '',
  province: '',
  postal_code: '',
})
const defaultContact = {
  name: '',
  address1: '',
  address2: '',
  city: '',
  province: '',
  postal_code: '',
}
const contactToDelete = ref(null)

const loadContacts = async () => {
  loading.value = true
  try {
    const response = await axios.get('/api/contacts')
    // Handle both array and paginated response formats
    if (Array.isArray(response.data)) {
      contacts.value = response.data.sort((a, b) => {
        const nameA = (a.name || '').toLowerCase()
        const nameB = (b.name || '').toLowerCase()
        return nameA.localeCompare(nameB)
      })
      totalItems.value = contacts.value.length
    } else if (response.data.data) {
      contacts.value = response.data.data.sort((a, b) => {
        const nameA = (a.name || '').toLowerCase()
        const nameB = (b.name || '').toLowerCase()
        return nameA.localeCompare(nameB)
      })
      totalItems.value = response.data.total || contacts.value.length
    }
  } catch (error) {
    console.error('Error loading contacts:', error)
  } finally {
    loading.value = false
  }
}

const editContact = (contact) => {
  editedContact.value = { ...contact }
  showEditDialog.value = true
}

const deleteContact = (contact) => {
  contactToDelete.value = contact
  showDeleteDialog.value = true
}

const saveContact = async () => {
  try {
    if (editedContact.value.id) {
      // Update existing
      await axios.put(`/api/contacts/${editedContact.value.id}`, editedContact.value)
    } else {
      // Create new - remove id field since it's auto-generated
      const { id, ...contactData } = editedContact.value
      await axios.post('/api/contacts', contactData)
    }
    showEditDialog.value = false
    loadContacts()
  } catch (error) {
    console.error('Error saving contact:', error)
  }
}

const confirmDelete = async () => {
  try {
    await axios.delete(`/api/contacts/${contactToDelete.value.id}`)
    showDeleteDialog.value = false
    loadContacts()
  } catch (error) {
    console.error('Error deleting contact:', error)
  }
}

const newContact = () => {
  editedContact.value = { ...defaultContact }
  showEditDialog.value = true
}

onMounted(() => {
  loadContacts()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center pe-2">
        <VIcon icon="ri-contacts-line" />
        <span class="ms-2">Contacts</span>
        <VSpacer />
        <VBtn
          color="primary"
          @click="newContact"
        >
          <VIcon
            start
            icon="ri-add-line"
          />
          New Contact
        </VBtn>
      </VCardTitle>

      <VDivider />

      <VDataTable
        :headers="headers"
        :items="contacts"
        :loading="loading"
        :items-per-page="itemsPerPage"
        :sort-by="[{ key: 'name', order: 'asc' }]"
        @update:items-per-page="itemsPerPage = $event"
      >
        <template #item.actions="{ item }">
          <VBtn
            size="small"
            variant="text"
            icon
            @click="editContact(item)"
          >
            <VIcon icon="ri-edit-line" />
          </VBtn>
          <VBtn
            size="small"
            variant="text"
            icon
            color="error"
            @click="deleteContact(item)"
          >
            <VIcon icon="ri-delete-bin-line" />
          </VBtn>
        </template>
      </VDataTable>
    </VCard>

    <!-- Edit Dialog -->
    <VDialog
      v-model="showEditDialog"
      max-width="600"
    >
      <VCard>
        <VCardTitle>{{ editedContact.id ? 'Edit Contact' : 'New Contact' }}</VCardTitle>
        <VCardText>
          <VTextField
            v-model="editedContact.name"
            label="Name"
            required
          />
          <VTextField
            v-model="editedContact.address1"
            label="Address Line 1"
          />
          <VTextField
            v-model="editedContact.address2"
            label="Address Line 2"
          />
          <VRow>
            <VCol cols="12" md="6">
              <VTextField
                v-model="editedContact.city"
                label="City"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VTextField
                v-model="editedContact.province"
                label="Province"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VTextField
                v-model="editedContact.postal_code"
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
            @click="saveContact"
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
          Are you sure you want to delete contact "{{ contactToDelete?.name }}"?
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
