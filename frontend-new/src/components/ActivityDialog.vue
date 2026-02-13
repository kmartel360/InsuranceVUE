<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import activitiesApi from '@/services/activitiesApi'
import { clientApi } from '@/services/api'
import type { ClientActivity, Client, Policy } from '@/types'

interface Props {
  modelValue: boolean
  activity?: ClientActivity | null
  prefilledClientCode?: string | null
  prefilledPolicyId?: number | null
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'saved', activity: ClientActivity): void
}

interface ActivityFormData {
  activity_type: string
  title: string
  description: string
  priority: string
  status: string
  client_customer_code: string
  related_policy_id: number | null
  related_document_id: number | null
  follow_up_date: string | null
}

interface SelectOption {
  value: string
  title: string
  color?: string
}

interface ClientOption {
  value: string
  title: string
  client: Client
}

interface PolicyOption {
  value: number
  title: string
  policy: Policy
}

interface ValidationRule {
  (value: any): boolean | string
}

interface ValidationRules {
  required: ValidationRule
  title: ValidationRule
}

const props = withDefaults(defineProps<Props>(), {
  activity: null,
  prefilledClientCode: null,
  prefilledPolicyId: null,
})

const emit = defineEmits<Emits>()

// VForm type for Vuetify form methods
interface VForm {
  validate: () => Promise<{ valid: boolean }>
  reset: () => void
}

const dialogVisible: ComputedRef<boolean> = computed({
  get: () => props.modelValue,
  set: (val: boolean) => emit('update:modelValue', val),
})

const activityForm: Ref<VForm | null> = ref(null)
const formData: Ref<ActivityFormData> = ref({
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
const loading: Ref<boolean> = ref(false)
const clientSearch: Ref<string> = ref('')
const clientOptions: Ref<ClientOption[]> = ref([])
const loadingClients: Ref<boolean> = ref(false)
const policyOptions: Ref<PolicyOption[]> = ref([])
const loadingPolicies: Ref<boolean> = ref(false)

// Activity type options (only manual types)
const activityTypeOptions: SelectOption[] = [
  { value: 'manual', title: 'Manual Activity' },
  { value: 'follow_up', title: 'Follow Up' },
  { value: 'call', title: 'Phone Call' },
  { value: 'meeting', title: 'Meeting' },
  { value: 'note', title: 'Note' },
  { value: 'email_sent', title: 'Email Sent' },
]

const priorityOptions: (SelectOption & { color: string })[] = [
  { value: 'low', title: 'Low', color: 'success' },
  { value: 'medium', title: 'Medium', color: 'info' },
  { value: 'high', title: 'High', color: 'warning' },
  { value: 'urgent', title: 'Urgent', color: 'error' },
]

const statusOptions: SelectOption[] = [
  { value: 'open', title: 'Open' },
  { value: 'closed', title: 'Closed' },
]

const rules: ValidationRules = {
  required: (value: any): boolean | string => !!value || 'This field is required',
  title: (value: any): boolean | string => {
    if (!value) return 'Title is required'
    if (value.length < 3) return 'Title must be at least 3 characters'
    if (value.length > 200) return 'Title must be less than 200 characters'
    return true
  },
}

const isEditMode: ComputedRef<boolean> = computed(() => !!props.activity?.id)
const isSystemActivity: ComputedRef<boolean> = computed(() => props.activity?.source === 'system')
const dialogTitle: ComputedRef<string> = computed(() => {
  if (isEditMode.value) {
    return isSystemActivity.value ? 'View Activity' : 'Edit Activity'
  }
  return 'Create New Activity'
})

// Watch for client search and load clients
watch(clientSearch, async (newValue: string) => {
  if (newValue && newValue.length >= 2) {
    await loadClients(newValue)
  }
})

// Watch client selection to load their policies
watch(() => formData.value.client_customer_code, async (newValue: string) => {
  if (newValue) {
    await loadPoliciesForClient(newValue)
  } else {
    policyOptions.value = []
    formData.value.related_policy_id = null
  }
})

// Watch dialog visibility
watch(dialogVisible, async (newVal: boolean) => {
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
        related_policy_id: props.activity.related_policy_id ?? null,
        related_document_id: props.activity.related_document_id ?? null,
        follow_up_date: props.activity.follow_up_date ?? null,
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

async function loadClients(search: string): Promise<void> {
  if (loadingClients.value) return
  
  loadingClients.value = true
  try {
    const response = await clientApi.getAll({
      search,
      page: 1,
      limit: 10,
    })
    clientOptions.value = response.data.data.map((client: Client): ClientOption => ({
      value: client.customer_code,
      title: `${client.customer_code} - ${client.first_name} ${client.last_name}`,
      client,
    }))
  } catch (error) {
    console.error('Error loading clients:', error)
  } finally {
    loadingClients.value = false
  }
}

async function loadClientByCode(customerCode: string): Promise<void> {
  try {
    const response = await clientApi.getOne(customerCode)
    const client: Client = response.data
    clientOptions.value = [{
      value: client.customer_code,
      title: `${client.customer_code} - ${client.first_name} ${client.last_name}`,
      client,
    }]
    // Load policies for this client
    await loadPoliciesForClient(customerCode)
  } catch (error) {
    console.error('Error loading client:', error)
  }
}

async function loadPoliciesForClient(customerCode: string): Promise<void> {
  if (!customerCode) {
    policyOptions.value = []
    return
  }
  
  loadingPolicies.value = true
  try {
    const response = await clientApi.getOne(customerCode, { include: 'policies' })
    const policies: Policy[] = response.data.policies || []
    // Only show active policies
    policyOptions.value = policies
      .filter((p: Policy) => p.status === 'active')
      .map((policy: Policy): PolicyOption => ({
        value: policy.id,
        title: `${policy.policy_number} (${policy.policy_type || 'N/A'})`,
        policy,
      }))
  } catch (error) {
    console.error('Error loading policies:', error)
    policyOptions.value = []
  } finally {
    loadingPolicies.value = false
  }
}

function resetForm(): void {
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

async function handleSave(): Promise<void> {
  if (!activityForm.value) return
  
  const { valid } = await activityForm.value.validate()
  if (!valid) return

  loading.value = true
  try {
    let savedActivity: ClientActivity
    if (isEditMode.value) {
      const payload = {
        title: formData.value.title,
        description: formData.value.description,
        status: formData.value.status as 'open' | 'closed',
        priority: formData.value.priority as 'low' | 'medium' | 'high' | 'urgent',
        follow_up_date: formData.value.follow_up_date || undefined,
        related_policy_id: formData.value.related_policy_id || undefined,
        related_document_id: formData.value.related_document_id || undefined,
      }
      const response = await activitiesApi.update(props.activity!.id, payload)
      savedActivity = response.data
    } else {
      const payload = {
        activity_type: formData.value.activity_type,
        title: formData.value.title,
        client_customer_code: formData.value.client_customer_code,
        description: formData.value.description,
        status: formData.value.status as 'open' | 'closed',
        priority: formData.value.priority as 'low' | 'medium' | 'high' | 'urgent',
        follow_up_date: formData.value.follow_up_date || undefined,
        related_policy_id: formData.value.related_policy_id || undefined,
        related_document_id: formData.value.related_document_id || undefined,
      }
      const response = await activitiesApi.create(payload)
      savedActivity = response.data
    }

    emit('saved', savedActivity)
    emit('update:modelValue', false)
  } catch (error) {
    console.error('Error saving activity:', error)
  } finally {
    loading.value = false
  }
}

function handleCancel(): void {
  emit('update:modelValue', false)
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
