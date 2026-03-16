<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import type { ComputedRef } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import PhoneEmailEditor from '@/components/PhoneEmailEditor.vue'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.is_admin === true)

const router = useRouter()

const viewCompany = (company: InsuranceCompany): void => {
  router.push(`/insurance-companies/${company.id}`)
}

interface Phone {
  type: string
  number: string
}

interface Email {
  type: string
  email: string
}

interface InsuranceCompany {
  id?: number
  name: string
  address1?: string
  address2?: string
  city?: string
  province?: string
  postal_code?: string
  phone?: string
  phones?: Phone[]
  emails?: Email[]
  created_at?: string
}

const loading = ref<boolean>(false)
const companies = ref<InsuranceCompany[]>([])
const searchQuery = ref<string>('')
const expandedPanels = ref<number[]>([])
const errorMessage = ref<string>('')
const successMessage = ref<string>('')

// Dialogs
const showEditDialog = ref<boolean>(false)
const showDeleteDialog = ref<boolean>(false)
const editedCompany = ref<InsuranceCompany>({
  id: undefined,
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
const defaultCompany: InsuranceCompany = {
  id: undefined,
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
const companyToDelete = ref<InsuranceCompany | null>(null)

// Validation rules
const nameRules = [
  (v: string) => !!v || 'Company name is required',
  (v: string) => (v && v.length >= 1 && v.length <= 200) || 'Company name must be between 1 and 200 characters'
]

const provinceRules = [
  (v: string) => !v || v.length <= 2 || 'Province must be 2 characters or less'
]

// Filtered companies based on search
const filteredCompanies: ComputedRef<InsuranceCompany[]> = computed(() => {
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

const loadCompanies = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await axios.get('/api/insurance-companies?per_page=500')
    // Handle paginated response - extract the data array
    const data = response.data.data || response.data
    // Sort alphabetically by name
    companies.value = data.sort((a: InsuranceCompany, b: InsuranceCompany) => {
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

const editCompany = (company: InsuranceCompany): void => {
  editedCompany.value = { 
    ...company, 
    emails: company.emails || [],
    phones: company.phones || []
  }
  errorMessage.value = ''
  showEditDialog.value = true
}

const deleteCompany = (company: InsuranceCompany): void => {
  companyToDelete.value = company
  showDeleteDialog.value = true
}

const saveCompany = async (): Promise<void> => {
  errorMessage.value = ''
  
  // Validate company name
  if (!editedCompany.value.name || editedCompany.value.name.trim() === '') {
    errorMessage.value = 'Company name is required'
    return
  }
  
  if (editedCompany.value.name.length > 200) {
    errorMessage.value = 'Company name must be 200 characters or less'
    return
  }
  
  if (editedCompany.value.province && editedCompany.value.province.length > 2) {
    errorMessage.value = 'Province must be 2 characters or less'
    return
  }
  
  try {
    // Remove dump_only fields from payload (id, created_at)
    const { id, created_at, ...payload } = editedCompany.value
    
    if (id) {
      // Update existing
      await axios.put(`/api/insurance-companies/${id}`, payload)
      successMessage.value = 'Insurance company updated successfully'
    } else {
      // Create new
      await axios.post('/api/insurance-companies', payload)
      successMessage.value = 'Insurance company created successfully'
    }
    showEditDialog.value = false
    loadCompanies()
    
    // Clear success message after 3 seconds
    setTimeout(() => {
      successMessage.value = ''
    }, 3000)
  } catch (error: any) {
    console.error('Error saving insurance company:', error)
    
    if (error.response?.status === 409) {
      errorMessage.value = error.response.data.error || 'A company with this name already exists'
    } else if (error.response?.data) {
      // Handle validation errors from backend
      const errors = error.response.data
      if (typeof errors === 'object') {
        const errorMessages = Object.entries(errors)
          .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
          .join('; ')
        errorMessage.value = errorMessages || 'Validation failed'
      } else {
        errorMessage.value = 'Failed to save insurance company'
      }
    } else {
      errorMessage.value = 'Failed to save insurance company'
    }
  }
}

const confirmDelete = async (): Promise<void> => {
  errorMessage.value = ''
  
  try {
    await axios.delete(`/api/insurance-companies/${companyToDelete.value?.id || ''}`)
    showDeleteDialog.value = false
    successMessage.value = 'Insurance company deleted successfully'
    loadCompanies()
    
    // Clear success message after 3 seconds
    setTimeout(() => {
      successMessage.value = ''
    }, 3000)
  } catch (error: any) {
    console.error('Error deleting insurance company:', error)
    showDeleteDialog.value = false
    
    if (error.response?.status === 409) {
      // Foreign key constraint - company has related policies
      errorMessage.value = error.response.data.error || 'Cannot delete company with existing policies'
    } else if (error.response?.data?.error) {
      errorMessage.value = error.response.data.error
    } else {
      errorMessage.value = 'Failed to delete insurance company'
    }
  }
}

const newCompany = (): void => {
  editedCompany.value = { ...defaultCompany, emails: [], phones: [] }
  errorMessage.value = ''
  showEditDialog.value = true
}

const getFullAddress = (company: InsuranceCompany): string => {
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
        <VIcon icon="lucide:building" />
        <span class="ms-2">Insurance Companies</span>
        <VSpacer />
        <VBtn
          v-if="isAdmin"
          color="primary"
          @click="newCompany"
        >
          <VIcon
            start
            icon="lucide:plus"
          />
          New Company
        </VBtn>
      </VCardTitle>

      <VDivider />

      <VCardText>
        <VTextField
          v-model="searchQuery"
          placeholder="Search companies..."
          prepend-inner-icon="lucide:search"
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
                <div class="flex-grow-1" style="cursor: pointer" @click.stop="viewCompany(company)">
                  <div class="text-headline-small text-primary">{{ company.name }}</div>
                  <div class="text-body-small text-medium-emphasis">
                    {{ company.city }}{{ company.province ? ', ' + company.province : '' }}
                  </div>
                </div>
                <div class="d-flex gap-2 me-4">
                  <VBtn
                    size="small"
                    variant="text"
                    icon
                    color="primary"
                    @click.stop="viewCompany(company)"
                  >
                    <VIcon icon="lucide:eye" />
                    <VTooltip activator="parent">View Details</VTooltip>
                  </VBtn>
                  <VBtn
                    v-if="isAdmin"
                    size="small"
                    variant="text"
                    icon
                    @click.stop="editCompany(company)"
                  >
                    <VIcon icon="lucide:pencil" />
                    <VTooltip activator="parent">Quick Edit</VTooltip>
                  </VBtn>
                  <VBtn
                    v-if="isAdmin"
                    size="small"
                    variant="text"
                    icon
                    color="error"
                    @click.stop="deleteCompany(company)"
                  >
                    <VIcon icon="lucide:trash-2" />
                    <VTooltip activator="parent">Delete</VTooltip>
                  </VBtn>
                </div>
              </div>
            </VExpansionPanelTitle>

            <VExpansionPanelText>
              <VRow>
                <!-- Address -->
                <VCol cols="12" md="6">
                  <div class="text-label-large mb-2">
                    <VIcon icon="lucide:map-pin" size="small" class="me-1" />
                    Address
                  </div>
                  <div v-if="company.address1 || company.address2 || company.city" v-html="getFullAddress(company)" />
                  <div v-else class="text-medium-emphasis">No address</div>
                </VCol>

                <!-- Phone Numbers -->
                <VCol cols="12" md="6">
                  <div class="text-label-large mb-2">
                    <VIcon icon="lucide:phone" size="small" class="me-1" />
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
                  <div class="text-label-large mb-2">
                    <VIcon icon="lucide:mail" size="small" class="me-1" />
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
            v-model="editedCompany.name"
            label="Company Name"
            required
            :rules="nameRules"
            :error-messages="!editedCompany.name ? ['Company name is required'] : []"
          />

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
                :rules="provinceRules"
                maxlength="2"
              />
            </VCol>
            <VCol cols="12" md="3">
              <VTextField
                v-model="editedCompany.postal_code"
                label="Postal Code"
              />
            </VCol>
          </VRow>
          
          <!-- Phone and Email Management -->
          <div class="mt-4">
            <PhoneEmailEditor
              v-model:phones="editedCompany.phones"
              v-model:emails="editedCompany.emails"
            />
          </div>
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
