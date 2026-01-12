<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import axios from 'axios'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const company = ref(null)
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

const loadCompany = async () => {
  loading.value = true
  try {
    const response = await axios.get(`/api/insurance-companies/${route.params.id}`)
    company.value = response.data
  } catch (error) {
    console.error('Error loading insurance company:', error)
  } finally {
    loading.value = false
  }
}

const editCompany = () => {
  editedCompany.value = { 
    ...company.value, 
    emails: company.value.emails || [] 
  }
  showEditDialog.value = true
}

const deleteCompany = () => {
  showDeleteDialog.value = true
}

const saveCompany = async () => {
  try {
    await axios.put(`/api/insurance-companies/${editedCompany.value.id}`, editedCompany.value)
    showEditDialog.value = false
    loadCompany()
  } catch (error) {
    console.error('Error saving insurance company:', error)
  }
}

const confirmDelete = async () => {
  try {
    await axios.delete(`/api/insurance-companies/${company.value.id}`)
    router.push('/insurance-companies')
  } catch (error) {
    console.error('Error deleting insurance company:', error)
  }
}

const addEmail = () => {
  editedCompany.value.emails.push({ type: 'general', email: '', primary: false })
}

const removeEmail = (index) => {
  editedCompany.value.emails.splice(index, 1)
}

const fullAddress = computed(() => {
  if (!company.value) return ''
  const parts = [
    company.value.address1,
    company.value.address2,
    company.value.city,
    company.value.province,
    company.value.postal_code,
  ].filter(Boolean)
  return parts.join(', ')
})

onMounted(() => {
  loadCompany()
})
</script>

<template>
  <div>
    <VCard v-if="loading">
      <VCardText class="text-center py-8">
        <VProgressCircular indeterminate color="primary" />
      </VCardText>
    </VCard>

    <VCard v-else-if="company">
      <VCardTitle class="d-flex align-center pe-2">
        <VBtn
          icon
          variant="text"
          @click="router.push('/insurance-companies')"
        >
          <VIcon icon="ri-arrow-left-line" />
        </VBtn>
        <VIcon icon="ri-building-4-line" class="ms-2" />
        <span class="ms-2">{{ company.name }}</span>
        <VSpacer />
        <VBtn
          color="error"
          variant="tonal"
          class="me-2"
          @click="deleteCompany"
        >
          <VIcon
            start
            icon="ri-delete-bin-line"
          />
          Delete
        </VBtn>
        <VBtn
          color="primary"
          @click="editCompany"
        >
          <VIcon
            start
            icon="ri-edit-line"
          />
          Edit
        </VBtn>
      </VCardTitle>

      <VDivider />

      <VCardText>
        <VRow>
          <!-- Contact Information -->
          <VCol cols="12" md="6">
            <h3 class="text-h6 mb-4">
              <VIcon icon="ri-contacts-line" size="20" class="me-2" />
              Contact Information
            </h3>
            
            <div class="mb-4">
              <div class="text-caption text-medium-emphasis mb-1">
                Phone
              </div>
              <div class="text-body-1">
                {{ company.phone || '—' }}
              </div>
            </div>

            <div class="mb-4">
              <div class="text-caption text-medium-emphasis mb-1">
                Email Addresses
              </div>
              <div v-if="company.emails && company.emails.length > 0">
                <div
                  v-for="(emailObj, idx) in company.emails"
                  :key="idx"
                  class="mb-2"
                >
                  <VChip
                    v-if="emailObj.primary"
                    size="x-small"
                    color="primary"
                    class="me-2"
                  >
                    Primary
                  </VChip>
                  <VChip
                    v-if="emailObj.type"
                    size="x-small"
                    variant="tonal"
                    class="me-2"
                  >
                    {{ emailObj.type }}
                  </VChip>
                  <a
                    :href="`mailto:${emailObj.email}`"
                    class="text-primary text-decoration-none"
                  >
                    {{ emailObj.email }}
                  </a>
                </div>
              </div>
              <div v-else class="text-body-1">
                —
              </div>
            </div>
          </VCol>

          <!-- Address -->
          <VCol cols="12" md="6">
            <h3 class="text-h6 mb-4">
              <VIcon icon="ri-map-pin-line" size="20" class="me-2" />
              Address
            </h3>
            
            <div v-if="fullAddress" class="text-body-1">
              <div v-if="company.address1">
                {{ company.address1 }}
              </div>
              <div v-if="company.address2">
                {{ company.address2 }}
              </div>
              <div v-if="company.city || company.province || company.postal_code">
                {{ company.city }}{{ company.city && company.province ? ', ' : '' }}{{ company.province }} {{ company.postal_code }}
              </div>
            </div>
            <div v-else class="text-body-1">
              —
            </div>
          </VCol>

          <!-- Metadata -->
          <VCol cols="12">
            <VDivider class="my-4" />
            <div class="text-caption text-medium-emphasis">
              Created: {{ company.created_at ? new Date(company.created_at).toLocaleDateString() : '—' }}
            </div>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <!-- Edit Dialog -->
    <VDialog
      v-model="showEditDialog"
      max-width="800"
    >
      <VCard>
        <VCardTitle>Edit Insurance Company</VCardTitle>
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
          Are you sure you want to delete "{{ company?.name }}"?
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
