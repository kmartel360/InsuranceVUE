<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import activitiesApi from '@/services/activitiesApi'
import { clientApi } from '@/services/api'

const props = defineProps({
  modelValue: {
    type: Boolean,
    required: true,
  },
  activity: {
    type: Object,
    default: null,
  },
  prefilledClientCode: {
    type: String,
    default: null,
  },
  prefilledPolicyId: {
    type: Number,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const dialogVisible = computed({
  get: () => props.modelValue,
  set: val => emit('update:modelValue', val),
})

const activityForm = ref(null)
const formData = ref({
  activity_type: 'manual',
  title: '',
  description: '',
  priority: 'medium',
  status: 'open',
  client_customer_code: '',
  related_policy_id: null,
  related_document_id: null,
  follow_up_date: null,
})
const loading = ref(false)
const clientSearch = ref('')
const clientOptions = ref([])
const loadingClients = ref(false)
const policyOptions = ref([])
const loadingPolicies = ref(false)

// Activity type options (only manual types)
const activityTypeOptions = [
  { value: 'manual', title: 'Manual Activity' },
  { value: 'follow_up', title: 'Follow Up' },
  { value: 'call', title: 'Phone Call' },
  { value: 'meeting', title: 'Meeting' },
  { value: 'note', title: 'Note' },
  { value: 'email_sent', title: 'Email Sent' },
]

const priorityOptions = [
  { value: 'low', title: 'Low', color: 'success' },
  { value: 'medium', title: 'Medium', color: 'info' },
  { value: 'high', title: 'High', color: 'warning' },
  { value: 'urgent', title: 'Urgent', color: 'error' },
]

const statusOptions = [
  { value: 'open', title: 'Open' },
  { value: 'closed', title: 'Closed' },
]

const rules = {
  required: value => !!value || 'This field is required',
  title: value => {
    if (!value) return 'Title is required'
    if (value.length < 3) return 'Title must be at least 3 characters'
    if (value.length > 200) return 'Title must be less than 200 characters'
    return true
  },
}

const isEditMode = computed(() => !!props.activity?.id)
const isSystemActivity = computed(() => props.activity?.source === 'system')
const dialogTitle = computed(() => {
  if (isEditMode.value) {
    return isSystemActivity.value ? 'View Activity' : 'Edit Activity'
  }
  return 'Create New Activity'
})

// Watch for client search and load clients
watch(clientSearch, async newValue => {
  if (newValue && newValue.length >= 2) {
    await loadClients(newValue)
  }
})

// Watch client selection to load their policies
watch(() => formData.value.client_customer_code, async newValue => {
  if (newValue) {
    await loadPoliciesForClient(newValue)
  } else {
    policyOptions.value = []
    formData.value.related_policy_id = null
  }
})

// Watch dialog visibility
watch(dialogVisible, async newVal => {
  if (newVal) {
    await nextTick()
    resetForm()
    if (props.activity) {
      // Edit mode - load activity data
      formData.value = {
        activity_type: props.activity.activity_type || 'manual',
        title: props.activity.title || '',
        description: props.activity.description || '',
        priority: props.activity.priority || 'medium',
        status: props.activity.status || 'open',
        client_customer_code: props.activity.client_customer_code || '',
        related_policy_id: props.activity.related_policy_id || null,
        related_document_id: props.activity.related_document_id || null,
        follow_up_date: props.activity.follow_up_date || null,
      }
      
      // Load client if exists
      if (formData.value.client_customer_code) {
        await loadClientByCode(formData.value.client_customer_code)
      }
    } else {
      // Create mode - use prefilled values
      if (props.prefilledClientCode) {
        formData.value.client_customer_code = props.prefilledClientCode
        await loadClientByCode(props.prefilledClientCode)
      }
      if (props.prefilledPolicyId) {
        formData.value.related_policy_id = props.prefilledPolicyId
      }
    }
  }
})

async function loadClients(search) {
  if (loadingClients.value) return
  
  loadingClients.value = true
  try {
    const response = await clientApi.getAll({
      search,
      page: 1,
      per_page: 10,
    })
    clientOptions.value = response.data.items.map(client => ({
      value: client.customer_code,
      title: `${client.customer_code} - ${client.name}`,
      client,
    }))
  } catch (error) {
    console.error('Error loading clients:', error)
  } finally {
    loadingClients.value = false
  }
}

async function loadClientByCode(customerCode) {
  try {
    const response = await clientApi.getOne(customerCode)
    const client = response.data
    clientOptions.value = [{
      value: client.customer_code,
      title: `${client.customer_code} - ${client.name}`,
      client,
    }]
    // Load policies for this client
    await loadPoliciesForClient(customerCode)
  } catch (error) {
    console.error('Error loading client:', error)
  }
}

async function loadPoliciesForClient(customerCode) {
  if (!customerCode) {
    policyOptions.value = []
    return
  }
  
  loadingPolicies.value = true
  try {
    const response = await clientApi.getOne(customerCode, { include: 'policies' })
    const policies = response.data.policies || []
    // Only show active policies
    policyOptions.value = policies
      .filter(p => p.is_active)
      .map(policy => ({
        value: policy.id,
        title: `${policy.policy_number} (${policy.line_of_business || 'N/A'})`,
        policy,
      }))
  } catch (error) {
    console.error('Error loading policies:', error)
    policyOptions.value = []
  } finally {
    loadingPolicies.value = false
  }
}

function resetForm() {
  if (activityForm.value) {
    activityForm.value.reset()
  }
  formData.value = {
    activity_type: 'manual',
    title: '',
    description: '',
    priority: 'medium',
    status: 'open',
    client_customer_code: '',
    related_policy_id: null,
    related_document_id: null,
    follow_up_date: null,
  }
  clientOptions.value = []
  clientSearch.value = ''
}

async function handleSave() {
  const { valid } = await activityForm.value.validate()
  if (!valid) return

  loading.value = true
  try {
    const payload = {
      ...formData.value,
      source: 'manual', // Always manual for user-created activities
    }

    let savedActivity
    if (isEditMode.value) {
      savedActivity = await activitiesApi.update(props.activity.id, payload)
    } else {
      savedActivity = await activitiesApi.create(payload)
    }

    emit('saved', savedActivity)
    dialogVisible.value = false
  } catch (error) {
    console.error('Error saving activity:', error)
  } finally {
    loading.value = false
  }
}

function handleCancel() {
  dialogVisible.value = false
}
</script>

<template>
  <VDialog
    v-model="dialogVisible"
    max-width="800"
    persistent
  >
    <VCard>
      <VCardTitle class="d-flex justify-space-between align-center">
        <div class="d-flex align-center gap-2">
          <VIcon icon="ri-file-list-3-line" />
          <span>{{ dialogTitle }}</span>
        </div>
        <VBtn
          icon="ri-close-line"
          variant="text"
          size="small"
          @click="handleCancel"
        />
      </VCardTitle>

      <VCardText>
        <VForm ref="activityForm">
          <VRow>
            <!-- Row 1: Client and Policy -->
            <VCol
              cols="12"
              md="6"
            >
              <VAutocomplete
                v-model="formData.client_customer_code"
                v-model:search="clientSearch"
                :items="clientOptions"
                label="Client"
                :loading="loadingClients"
                :disabled="isSystemActivity || !!prefilledClientCode"
                clearable
                hint="Type to search by customer code or name"
                persistent-hint
              />
            </VCol>

            <VCol
              cols="12"
              md="6"
            >
              <VSelect
                v-model="formData.related_policy_id"
                :items="policyOptions"
                label="Policy"
                :loading="loadingPolicies"
                :disabled="isSystemActivity || !!prefilledPolicyId || !formData.client_customer_code"
                clearable
                hint="Select an active policy"
                persistent-hint
              />
            </VCol>

            <!-- Row 2: Type and Priority -->
            <VCol
              cols="12"
              md="6"
            >
              <VSelect
                v-model="formData.activity_type"
                :items="activityTypeOptions"
                label="Activity Type"
                :rules="[rules.required]"
                :disabled="isSystemActivity"
              />
            </VCol>

            <VCol
              cols="12"
              md="6"
            >
              <VSelect
                v-model="formData.priority"
                :items="priorityOptions"
                label="Priority"
                :rules="[rules.required]"
                :disabled="isSystemActivity"
              >
                <template #selection="{ item }">
                  <VChip
                    :color="item.raw.color"
                    size="small"
                  >
                    {{ item.title }}
                  </VChip>
                </template>
                <template #item="{ item, props: itemProps }">
                  <VListItem v-bind="itemProps">
                    <template #prepend>
                      <VChip
                        :color="item.raw.color"
                        size="small"
                      >
                        {{ item.title }}
                      </VChip>
                    </template>
                  </VListItem>
                </template>
              </VSelect>
            </VCol>

            <!-- Row 3: Status and Follow-up Date -->
            <VCol
              cols="12"
              md="6"
            >
              <VSelect
                v-model="formData.status"
                :items="statusOptions"
                label="Status"
                :rules="[rules.required]"
              />
            </VCol>

            <VCol
              cols="12"
              md="6"
            >
              <VTextField
                v-model="formData.follow_up_date"
                label="Follow-up Date"
                type="date"
              />
            </VCol>

            <!-- Row 4: Title -->
            <VCol cols="12">
              <VTextField
                v-model="formData.title"
                label="Title"
                :rules="[rules.title]"
                :disabled="isSystemActivity"
                counter="200"
              />
            </VCol>

            <!-- Row 5: Description -->
            <VCol cols="12">
              <VTextarea
                v-model="formData.description"
                label="Description"
                rows="4"
                counter="1000"
              />
            </VCol>
          </VRow>
        </VForm>
      </VCardText>

      <VCardActions class="justify-end">
        <VBtn
          variant="text"
          @click="handleCancel"
        >
          Cancel
        </VBtn>
        <VBtn
          v-if="isEditMode"
          color="primary"
          :loading="loading"
          @click="handleSave"
        >
          Update
        </VBtn>
        <VBtn
          v-else
          color="primary"
          :loading="loading"
          @click="handleSave"
        >
          Create
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>
