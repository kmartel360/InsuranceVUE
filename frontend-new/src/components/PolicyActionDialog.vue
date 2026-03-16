<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import { policyApi } from '@/services/api'
import commissionsApi from '@/services/commissionsApi'
import type { Policy } from '@/types'
import type { AxiosError } from 'axios'
import ActivityFieldsSection from './ActivityFieldsSection.vue'

type PolicyAction = 'renewal' | 'policy_change' | 'cancel' | 'reinstate' | 'non_renew' | 'lapse'

interface ActivityData {
  status: 'open' | 'closed'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  description: string
  follow_up_date: string | null
}

interface CommissionAgreement {
  id: number
  label?: string
  commission_rate: number
  end_date?: string | null
}

interface FormData {
  start_date: string
  premium: number | null
  commission_rate: number | null
  commission_agreement_id: number | null
  statement_month: string
  transaction_date: string
  expiry_date: string
  notes: string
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
const agreements = ref<CommissionAgreement[]>([])
const loadingAgreements = ref(false)

const agreementItems = computed(() =>
  agreements.value.map(a => ({
    title: a.label
      ? `${a.label} — ${(a.commission_rate * 100).toFixed(2)}%`
      : `${(a.commission_rate * 100).toFixed(2)}%${a.end_date ? ` (ends ${a.end_date})` : ''}`,
    value: a.id,
    rate: a.commission_rate,
  }))
)

const formData: Ref<FormData> = ref({
  start_date: '',
  premium: null,
  commission_rate: null,
  commission_agreement_id: null,
  statement_month: '',
  transaction_date: '',
  expiry_date: '',
  notes: '',
  // Activity tracking
  activity: {
    status: 'closed',
    priority: 'medium',
    description: '',
    follow_up_date: null,
  },
})

// Reset form when dialog opens/closes or policy changes
watch(() => [props.modelValue, props.policy, props.action], async () => {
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

    // For non-renewal / lapse, default effective date to policy expiry
    if (['non_renew', 'lapse'].includes(props.action) && props.policy.expiry_date) {
      startDate = props.policy.expiry_date
    }
    
    // For policy changes, don't set start_date (it's not used)
    if (props.action === 'policy_change') {
      startDate = ''
    }
    
    formData.value = {
      start_date: startDate,
      premium: props.action === 'renewal' ? (props.policy.latest_premium || props.policy.premium) : null,
      commission_rate: null,
      commission_agreement_id: props.policy.commission_agreement_id ?? null,
      statement_month: '',
      transaction_date: '',
      expiry_date: expiryDate,
      notes: '',
      // Activity tracking
      activity: {
        status: 'closed',
        priority: 'medium',
        description: '',
        follow_up_date: null,
      },
    }

    // Load agreements for actions where commission matters
    if (['policy_change', 'renewal'].includes(props.action)
        && props.policy.insurance_company_id
        && props.policy.line_of_business_id) {
      loadingAgreements.value = true
      try {
        agreements.value = await commissionsApi.getForPolicy(
          props.policy.insurance_company_id,
          props.policy.line_of_business_id
        )
        // Auto-fill rate from pre-selected agreement
        const preSelected = agreements.value.find(a => a.id === formData.value.commission_agreement_id)
        if (preSelected) {
          formData.value.commission_rate = parseFloat(String(preSelected.commission_rate)) * 100
        }
      } catch (e) {
        console.error('Failed to load agreements', e)
      } finally {
        loadingAgreements.value = false
      }
    } else {
      agreements.value = []
    }
  }
}, { immediate: true })

const dialogTitle: ComputedRef<string> = computed(() => {
  const titles: Record<PolicyAction, string> = {
    renewal: 'Renew Policy',
    policy_change: 'Policy Change',
    cancel: 'Cancel Policy',
    reinstate: 'Reinstate Policy',
    non_renew: 'Non-Renewal',
    lapse: 'Mark as Lapsed',
  }
  return titles[props.action] || 'Policy Action'
})

const actionColor: ComputedRef<string> = computed(() => {
  const colors: Record<PolicyAction, string> = {
    renewal: 'success',
    policy_change: 'warning',
    cancel: 'error',
    reinstate: 'info',
    non_renew: 'warning',
    lapse: 'secondary',
  }
  return colors[props.action] || 'primary'
})

const requiresPremium: ComputedRef<boolean> = computed(() => {
  // Non-renewal and lapse end a term with no new premium
  return ['renewal', 'policy_change', 'cancel'].includes(props.action)
})

const isEndOfTerm: ComputedRef<boolean> = computed(() => {
  return ['non_renew', 'lapse'].includes(props.action)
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
    if (formData.value.commission_agreement_id) {
      payload.commission_agreement_id = formData.value.commission_agreement_id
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
    if (formData.value.notes && formData.value.notes.trim()) {
      payload.notes = formData.value.notes.trim()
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
          :icon="action === 'renewal' ? 'lucide:refresh-cw' :
                 action === 'policy_change' ? 'lucide:pencil' :
                 action === 'cancel' ? 'lucide:x-circle' :
                 action === 'non_renew' ? 'lucide:ban' :
                 action === 'lapse' ? 'lucide:clock-x' :
                 'lucide:undo-2'"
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
          <div class="text-body-medium">
            <strong>Policy:</strong> {{ policy.policy_number }}<br>
            <strong>Current Premium:</strong> ${{ Number(policy.latest_premium || policy.premium || 0).toLocaleString('en-US', { minimumFractionDigits: 2 }) }}
          </div>
        </VAlert>

        <VForm @submit.prevent="submitAction">
          <VRow>
            <VCol cols="12" v-if="action !== 'policy_change'">
              <VTextField
                v-model="formData.start_date"
                :label="isEndOfTerm ? 'Expiry / Effective Date *' : 'Effective Date *'"
                type="date"
                :rules="[v => !!v || 'Effective date is required']"
                :hint="isEndOfTerm ? 'Date the policy expired or lapsed' : ''"
                :persistent-hint="isEndOfTerm"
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

            <!-- Notes / Reason (non-renewal + lapse) -->
            <VCol
              v-if="isEndOfTerm"
              cols="12"
            >
              <VTextarea
                v-model="formData.notes"
                label="Reason / Notes"
                rows="2"
                auto-grow
                hint="Optional — e.g. Non-payment, Client declined, Insurer withdrew"
                persistent-hint
              />
            </VCol>

            <!-- Commission Agreement (PCH + renewal only) -->
            <VCol
              v-if="['policy_change', 'renewal'].includes(action)"
              cols="12"
            >
              <VSelect
                v-model="formData.commission_agreement_id"
                :items="agreementItems"
                item-title="title"
                item-value="value"
                label="Commission Agreement *"
                :loading="loadingAgreements"
                :hint="agreementItems.length === 0 && !loadingAgreements ? 'No agreements found for this company/LOB' : 'Rate applied to this transaction'"
                persistent-hint
                @update:model-value="(id) => {
                  const a = agreementItems.find(x => x.value === id)
                  formData.commission_rate = a ? a.rate * 100 : null
                }"
              />
            </VCol>

            <VCol v-if="!isEndOfTerm" cols="12" md="6">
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

            <VCol v-if="!isEndOfTerm" cols="12" md="6">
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
             action === 'non_renew' ? 'Mark Non-Renewal' :
             action === 'lapse' ? 'Mark as Lapsed' :
             'Reinstate Policy' }}
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>
