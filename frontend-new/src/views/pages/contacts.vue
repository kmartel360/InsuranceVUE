<script setup lang="ts">
import { ref, onMounted } from 'vue'
import axios from 'axios'

interface Contact {
  id?: number
  name: string
  address1?: string
  address2?: string
  city?: string
  province?: string
  postal_code?: string
  created_at?: string
}

const loading = ref<boolean>(false)
const contacts = ref<Contact[]>([])
const totalItems = ref<number>(0)
const itemsPerPage = ref<number>(10)
const errorMessage = ref<string>('')
const successMessage = ref<string>('')

const headers = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'City', key: 'city', sortable: true },
  { title: 'Province', key: 'province', sortable: true },
  { title: 'Postal Code', key: 'postal_code', sortable: true },
  { title: 'Actions', key: 'actions', sortable: false },
]

// Dialogs
const showEditDialog = ref<boolean>(false)
const showDeleteDialog = ref<boolean>(false)
const editedContact = ref<Contact>({
  id: undefined,
  name: '',
  address1: '',
  address2: '',
  city: '',
  province: '',
  postal_code: '',
})
const defaultContact: Contact = {
  name: '',
  address1: '',
  address2: '',
  city: '',
  province: '',
  postal_code: '',
}
const contactToDelete = ref<Contact | null>(null)

// Validation rules
const nameRules = [
  (v: string) => !!v || 'Name is required',
  (v: string) => (v && v.length >= 1 && v.length <= 256) || 'Name must be between 1 and 256 characters'
]

const provinceRules = [
  (v: string) => !v || v.length <= 2 || 'Province must be 2 characters or less'
]

const loadContacts = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await axios.get('/api/contacts')
    // Handle both array and paginated response formats
    if (Array.isArray(response.data)) {
      contacts.value = response.data.sort((a: Contact, b: Contact) => {
        const nameA = (a.name || '').toLowerCase()
        const nameB = (b.name || '').toLowerCase()
        return nameA.localeCompare(nameB)
      })
      totalItems.value = contacts.value.length
    } else if (response.data.data) {
      contacts.value = response.data.data.sort((a: Contact, b: Contact) => {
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

const editContact = (contact: Contact): void => {
  editedContact.value = { ...contact }
  errorMessage.value = ''
  showEditDialog.value = true
}

const deleteContact = (contact: Contact): void => {
  contactToDelete.value = contact
  showDeleteDialog.value = true
}

const saveContact = async (): Promise<void> => {
  errorMessage.value = ''
  
  // Validate name
  if (!editedContact.value.name || editedContact.value.name.trim() === '') {
    errorMessage.value = 'Name is required'
    return
  }
  
  if (editedContact.value.name.length > 256) {
    errorMessage.value = 'Name must be 256 characters or less'
    return
  }
  
  if (editedContact.value.province && editedContact.value.province.length > 2) {
    errorMessage.value = 'Province must be 2 characters or less'
    return
  }
  
  try {
    // Remove dump_only fields from payload (id, created_at)
    const { id, created_at, ...payload } = editedContact.value
    
    if (id) {
      // Update existing
      await axios.put(`/api/contacts/${id}`, payload)
      successMessage.value = 'Contact updated successfully'
    } else {
      // Create new
      await axios.post('/api/contacts', payload)
      successMessage.value = 'Contact created successfully'
    }
    showEditDialog.value = false
    loadContacts()
    
    // Clear success message after 3 seconds
    setTimeout(() => {
      successMessage.value = ''
    }, 3000)
  } catch (error: any) {
    console.error('Error saving contact:', error)
    
    if (error.response?.data) {
      const errors = error.response.data
      if (typeof errors === 'object') {
        const errorMessages = Object.entries(errors)
          .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
          .join('; ')
        errorMessage.value = errorMessages || 'Validation failed'
      } else {
        errorMessage.value = 'Failed to save contact'
      }
    } else {
      errorMessage.value = 'Failed to save contact'
    }
  }
}

const confirmDelete = async (): Promise<void> => {
  errorMessage.value = ''
  
  try {
    await axios.delete(`/api/contacts/${contactToDelete.value?.id || ''}`)
    showDeleteDialog.value = false
    successMessage.value = 'Contact deleted successfully'
    loadContacts()
    
    // Clear success message after 3 seconds
    setTimeout(() => {
      successMessage.value = ''
    }, 3000)
  } catch (error: any) {
    console.error('Error deleting contact:', error)
    showDeleteDialog.value = false
    errorMessage.value = error.response?.data?.error || 'Failed to delete contact'
  }
}

const newContact = (): void => {
  editedContact.value = { ...defaultContact }
  errorMessage.value = ''
  showEditDialog.value = true
}

onMounted(() => {
  loadContacts()
})
</script>

<template>
  <div>
    <!-- Error Alert -->
    <VAlert
      v-if="errorMessage"
      type="error"
      closable
      class="mb-4"
      @click:close="errorMessage = ''"
    >
      {{ errorMessage }}
    </VAlert>
    
    <!-- Success Alert -->
    <VAlert
      v-if="successMessage"
      type="success"
      closable
      class="mb-4"
      @click:close="successMessage = ''"
    >
      {{ successMessage }}
    </VAlert>
    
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
          <!-- Inline error message -->
          <VAlert
            v-if="errorMessage"
            type="error"
            density="compact"
            class="mb-4"
          >
            {{ errorMessage }}
          </VAlert>
          
          <VTextField
            v-model="editedContact.name"
            label="Name"
            required
            :rules="nameRules"
            :error-messages="!editedContact.name ? ['Name is required'] : []"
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
                :rules="provinceRules"
                maxlength="2"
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
