<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import { policyApi } from '@/services/api'
import type { Policy } from '@/types'
import type { AxiosError } from 'axios'
import ActivityFieldsSection from './ActivityFieldsSection.vue'

type PolicyAction = 'renewal' | 'policy_change' | 'cancel' | 'reinstate'

interface ActivityData {
  status: 'open' | 'closed'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  description: string
  follow_up_date: string | null
}

interface FormData {
  start_date: string
  premium: number | null
  commission_rate: number | null
  statement_month: string
  transaction_date: string
  expiry_date: string
  activity: ActivityData
}

interface Props {
  modelValue: boolean
  policy: Policy | null
  action?: PolicyAction
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'success', data: { action: PolicyAction, policy: Policy }): void
  (e: 'error', message: string): void
}

const props = withDefaults(defineProps<Props>(), {
  policy: null,
  action: 'renewal',
})

const emit = defineEmits<Emits>()

const loading: Ref<boolean> = ref(false)
const formData: Ref<FormData> = ref({
  start_date: '',
  premium: null,
  commission_rate: null,
  statement_month: '',
  transaction_date: '',
  expiry_date: '',
  // Activity tracking
  activity: {
    status: 'closed',
    priority: 'medium',
    description: '',
    follow_up_date: null,
  },
})

// Reset form when dialog opens/closes or policy changes
watch(() => [props.modelValue, props.policy, props.action], () => {
  if (props.modelValue && props.policy) {
    // Pre-fill with current policy data
    let startDate = new Date().toISOString().split('T')[0] || ''
    let expiryDate = ''
    
    // For renewals, start_date should be the old expiry_date
    if (props.action === 'renewal' && props.policy.expiry_date) {
      startDate = props.policy.expiry_date
      // New expiry is one year after the start date (old expiry)
      const newExpiry = new Date(props.policy.expiry_date)
      newExpiry.setFullYear(newExpiry.getFullYear() + 1)
      expiryDate = newExpiry.toISOString().split('T')[0] || ''
    }
    
    // For policy changes, don't set start_date (it's not used)
    if (props.action === 'policy_change') {
      startDate = ''
    }
    
    formData.value = {
      start_date: startDate,
      premium: props.action === 'renewal' ? (props.policy.latest_premium || props.policy.premium) : null,
      commission_rate: props.policy.commission_rate ? parseFloat(String(props.policy.commission_rate)) * 100 : null,
      statement_month: '',
      transaction_date: '',
      expiry_date: expiryDate,
      // Activity tracking
      activity: {
        status: 'closed',
        priority: 'medium',
        description: '',
        follow_up_date: null,
      },
    }
  }
}, { immediate: true })

const dialogTitle: ComputedRef<string> = computed(() => {
  const titles: Record<PolicyAction, string> = {
    renewal: 'Renew Policy',
    policy_change: 'Policy Change',
    cancel: 'Cancel Policy',
    reinstate: 'Reinstate Policy',
  }
  return titles[props.action] || 'Policy Action'
})

const actionColor: ComputedRef<string> = computed(() => {
  const colors: Record<PolicyAction, string> = {
    renewal: 'success',
    policy_change: 'warning',
    cancel: 'error',
    reinstate: 'info',
  }
  return colors[props.action] || 'primary'
})

const requiresPremium: ComputedRef<boolean> = computed(() => {
  // Show premium field for renewals, policy changes, and cancellations (XLC)
  return ['renewal', 'policy_change', 'cancel'].includes(props.action)
})

const closeDialog = (): void => {
  emit('update:modelValue', false)
}

const submitAction = async (): Promise<void> => {
  if (!props.policy) return

  loading.value = true
  try {
    const payload: Record<string, any> = {
      action: props.action,
    }

    // Add optional fields
    if (formData.value.start_date) {
      payload.start_date = formData.value.start_date
    }
    if (formData.value.premium) {
      payload.premium = parseFloat(String(formData.value.premium))
    }
    if (formData.value.commission_rate) {
      // Convert from percentage (12.5) to decimal (0.125) for backend
      payload.commission_rate = parseFloat(String(formData.value.commission_rate)) / 100
    }
    if (formData.value.statement_month) {
      // Convert YYYY-MM to YYYY-MM-18 for database storage
      payload.statement_month = formData.value.statement_month + '-18'
    }
    if (formData.value.transaction_date) {
      payload.transaction_date = formData.value.transaction_date
    }
    if (formData.value.expiry_date) {
      payload.expiry_date = formData.value.expiry_date
    }

    // Add activity tracking data
    if (formData.value.activity) {
      payload.activity = {
        status: formData.value.activity.status,
        priority: formData.value.activity.priority,
        description: formData.value.activity.description || '',
        follow_up_date: formData.value.activity.follow_up_date || null,
      }
    }

    await policyApi.performAction(props.policy.id, payload)
    
    emit('success', { action: props.action, policy: props.policy })
    closeDialog()
  } catch (error) {
    console.error('Error performing policy action:', error)
    const axiosError = error as AxiosError<{ error?: string }>
    emit('error', axiosError.response?.data?.error || 'Failed to perform action')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <VDialog
    :model-value="modelValue"
    max-width="600"
    @update:model-value="closeDialog"
  >
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon
          :icon="action === 'renewal' ? 'ri-refresh-line' : 
                 action === 'policy_change' ? 'ri-edit-line' :
                 action === 'cancel' ? 'ri-close-circle-line' :
                 'ri-arrow-go-back-line'"
          :color="actionColor"
          class="me-2"
        />
        {{ dialogTitle }}
      </VCardTitle>

      <VCardText v-if="policy">
        <VAlert
          :color="actionColor"
          variant="tonal"
          density="compact"
          class="mb-4"
        >
          <div class="text-body-2">
            <strong>Policy:</strong> {{ policy.policy_number }}<br>
            <strong>Current Premium:</strong> ${{ Number(policy.latest_premium || policy.premium || 0).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
          </div>
        </VAlert>

        <VForm @submit.prevent="submitAction">
          <VRow>
            <VCol cols="12" v-if="action !== 'policy_change'">
              <VTextField
                v-model="formData.start_date"
                label="Effective Date *"
                type="date"
                :rules="[v => !!v || 'Effective date is required']"
                required
              />
            </VCol>

            <VCol
              v-if="action === 'renewal'"
              cols="12"
            >
              <VTextField
                v-model="formData.expiry_date"
                label="New Expiry Date"
                type="date"
                hint="Leave empty to use existing expiry date + 1 year"
                persistent-hint
              />
            </VCol>

            <VCol
              v-if="requiresPremium"
              cols="12"
              md="6"
            >
              <VTextField
                v-model="formData.premium"
                :label="action === 'policy_change' ? 'Premium Change Amount *' : 
                        action === 'cancel' ? 'Refund/Return Premium' : 
                        'New Premium *'"
                type="number"
                step="0.01"
                prefix="$"
                :rules="action === 'cancel' ? [] : [v => (v !== null && v !== '') || 'Premium is required']"
                :hint="action === 'policy_change' ? 'Enter positive for increase, negative for decrease' : 
                       action === 'cancel' ? 'Enter negative value for refund (optional)' : ''"
                :persistent-hint="action === 'policy_change' || action === 'cancel'"
                :required="action !== 'cancel'"
              />
            </VCol>

            <VCol
              v-if="requiresPremium"
              cols="12"
              md="6"
            >
              <VTextField
                v-model="formData.commission_rate"
                label="Commission Rate"
                type="number"
                step="0.01"
                suffix="%"
                hint="Optional - will use policy default if empty"
                persistent-hint
              />
            </VCol>

            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.statement_month"
                :label="action === 'policy_change' ? 'Statement Month *' : 'Statement Month'"
                type="month"
                :hint="action === 'policy_change' ? 'Required for policy changes' : 'Format: YYYY-MM'"
                persistent-hint
                :rules="action === 'policy_change' ? [v => !!v || 'Statement month is required'] : []"
                :required="action === 'policy_change'"
              />
            </VCol>

            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.transaction_date"
                label="Transaction Date"
                type="date"
                hint="Optional - date transaction occurred"
                persistent-hint
              />
            </VCol>
          </VRow>
        </VForm>

        <!-- Activity Tracking Fields -->
        <ActivityFieldsSection v-model="formData.activity" />
      </VCardText>

      <VCardActions>
        <VSpacer />
        <VBtn
          variant="text"
          @click="closeDialog"
          :disabled="loading"
        >
          Cancel
        </VBtn>
        <VBtn
          :color="actionColor"
          :loading="loading"
          @click="submitAction"
        >
          {{ action === 'renewal' ? 'Renew Policy' :
             action === 'policy_change' ? 'Submit Change' :
             action === 'cancel' ? 'Cancel Policy' :
             'Reinstate Policy' }}
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>
