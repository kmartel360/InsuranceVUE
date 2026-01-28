<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const router = useRouter()
const loading = ref(false)
const companies = ref([])
const searchQuery = ref('')
const expandedPanels = ref([])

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
  phones: [],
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
  phones: [],
  emails: [],
}
const companyToDelete = ref(null)

// Filtered companies based on search
const filteredCompanies = computed(() => {
  if (!searchQuery.value) return companies.value
  
  const query = searchQuery.value.toLowerCase()
  return companies.value.filter(company => {
    return (
      company.name?.toLowerCase().includes(query) ||
      company.city?.toLowerCase().includes(query) ||
      company.province?.toLowerCase().includes(query)
    )
  })
})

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
  } catch (error) {
    console.error('Error loading insurance companies:', error)
  } finally {
    loading.value = false
  }
}

const editCompany = (company) => {
  editedCompany.value = { 
    ...company, 
    emails: company.emails || [],
    phones: company.phones || []
  }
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
  editedCompany.value = { ...defaultCompany, emails: [], phones: [] }
  showEditDialog.value = true
}

const addEmail = () => {
  editedCompany.value.emails.push({ type: 'general', email: '' })
}

const removeEmail = (index) => {
  editedCompany.value.emails.splice(index, 1)
}

const addPhone = () => {
  editedCompany.value.phones.push({ type: 'office', number: '' })
}

const removePhone = (index) => {
  editedCompany.value.phones.splice(index, 1)
}

const getFullAddress = (company) => {
  const parts = []
  if (company.address1) parts.push(company.address1)
  if (company.address2) parts.push(company.address2)
  
  const cityLine = []
  if (company.city) cityLine.push(company.city)
  if (company.province) cityLine.push(company.province)
  if (company.postal_code) cityLine.push(company.postal_code)
  if (cityLine.length > 0) parts.push(cityLine.join(', '))
  
  return parts.join('<br>')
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

      <VCardText>
        <VTextField
          v-model="searchQuery"
          placeholder="Search companies..."
          prepend-inner-icon="ri-search-line"
          clearable
          density="compact"
          class="mb-4"
        />

        <VProgressLinear
          v-if="loading"
          indeterminate
          color="primary"
          class="mb-4"
        />

        <VExpansionPanels
          v-model="expandedPanels"
          multiple
        >
          <VExpansionPanel
            v-for="company in filteredCompanies"
            :key="company.id"
            :value="company.id"
          >
            <VExpansionPanelTitle>
              <div class="d-flex align-center w-100">
                <div class="flex-grow-1">
                  <div class="text-h6">{{ company.name }}</div>
                  <div class="text-caption text-medium-emphasis">
                    {{ company.city }}{{ company.province ? ', ' + company.province : '' }}
                  </div>
                </div>
                <div class="d-flex gap-2 me-4">
                  <VBtn
                    size="small"
                    variant="text"
                    icon
                    @click.stop="editCompany(company)"
                  >
                    <VIcon icon="ri-edit-line" />
                  </VBtn>
                  <VBtn
                    size="small"
                    variant="text"
                    icon
                    color="error"
                    @click.stop="deleteCompany(company)"
                  >
                    <VIcon icon="ri-delete-bin-line" />
                  </VBtn>
                </div>
              </div>
            </VExpansionPanelTitle>

            <VExpansionPanelText>
              <VRow>
                <!-- Address -->
                <VCol cols="12" md="6">
                  <div class="text-subtitle-2 mb-2">
                    <VIcon icon="ri-map-pin-line" size="small" class="me-1" />
                    Address
                  </div>
                  <div v-if="company.address1 || company.address2 || company.city" v-html="getFullAddress(company)" />
                  <div v-else class="text-medium-emphasis">No address</div>
                </VCol>

                <!-- Phone Numbers -->
                <VCol cols="12" md="6">
                  <div class="text-subtitle-2 mb-2">
                    <VIcon icon="ri-phone-line" size="small" class="me-1" />
                    Phone Numbers
                  </div>
                  <div v-if="company.phones && company.phones.length > 0">
                    <div v-for="(phone, idx) in company.phones" :key="idx" class="mb-1">
                      <VChip size="small" class="me-2">{{ phone.type || 'phone' }}</VChip>
                      <a :href="`tel:${phone.number}`">{{ phone.number }}</a>
                    </div>
                  </div>
                  <div v-else-if="company.phone" class="mb-1">
                    <VChip size="small" class="me-2">legacy</VChip>
                    <a :href="`tel:${company.phone}`">{{ company.phone }}</a>
                  </div>
                  <div v-else class="text-medium-emphasis">No phone numbers</div>
                </VCol>

                <!-- Email Addresses -->
                <VCol cols="12" md="6">
                  <div class="text-subtitle-2 mb-2">
                    <VIcon icon="ri-mail-line" size="small" class="me-1" />
                    Email Addresses
                  </div>
                  <div v-if="company.emails && company.emails.length > 0">
                    <div v-for="(email, idx) in company.emails" :key="idx" class="mb-1">
                      <VChip size="small" class="me-2">{{ email.type || 'email' }}</VChip>
                      <a :href="`mailto:${email.email}`">{{ email.email }}</a>
                    </div>
                  </div>
                  <div v-else class="text-medium-emphasis">No email addresses</div>
                </VCol>
              </VRow>
            </VExpansionPanelText>
          </VExpansionPanel>
        </VExpansionPanels>

        <div v-if="!loading && filteredCompanies.length === 0" class="text-center py-8 text-medium-emphasis">
          {{ searchQuery ? 'No companies found' : 'No insurance companies yet' }}
        </div>
      </VCardText>
    </VCard>

    <!-- Edit Dialog -->
    <VDialog
      v-model="showEditDialog"
      max-width="800"
    >
      <VCard>
        <VCardTitle>{{ editedCompany.id ? 'Edit Insurance Company' : 'New Insurance Company' }}</VCardTitle>
        <VCardText>
          <VTextField
            v-model="editedCompany.name"
            label="Company Name"
            required
          />
          
          <!-- Phone Numbers Management -->
          <div class="mt-4 mb-2">
            <div class="d-flex align-center mb-2">
              <span class="text-subtitle-2">Phone Numbers</span>
              <VSpacer />
              <VBtn
                size="small"
                variant="tonal"
                color="primary"
                @click="addPhone"
              >
                <VIcon start icon="ri-add-line" />
                Add Phone
              </VBtn>
            </div>
            
            <VCard
              v-for="(phoneObj, idx) in editedCompany.phones"
              :key="idx"
              variant="outlined"
              class="mb-2 pa-3"
            >
              <VRow>
                <VCol cols="12" sm="6">
                  <VTextField
                    v-model="phoneObj.number"
                    label="Phone Number"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" sm="5">
                  <VTextField
                    v-model="phoneObj.type"
                    label="Type"
                    placeholder="e.g. office, fax"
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
                    @click="removePhone(idx)"
                  >
                    <VIcon icon="ri-delete-bin-line" />
                  </VBtn>
                </VCol>
              </VRow>
            </VCard>

            <!-- Legacy phone field (if exists) -->
            <VTextField
              v-if="editedCompany.phone && !editedCompany.id"
              v-model="editedCompany.phone"
              label="Phone (Legacy)"
              class="mt-2"
              disabled
              hint="This is the old single phone field"
            />
          </div>
          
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
                <VCol cols="12" sm="6">
                  <VTextField
                    v-model="emailObj.email"
                    label="Email"
                    density="compact"
                    hide-details
                  />
                </VCol>
                <VCol cols="12" sm="5">
                  <VTextField
                    v-model="emailObj.type"
                    label="Type"
                    placeholder="e.g. billing, claims"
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
