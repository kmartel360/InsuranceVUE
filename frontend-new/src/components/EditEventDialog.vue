<script setup lang="ts">
import { ref, watch } from 'vue'
import type { Ref } from 'vue'
import { policyApi } from '@/services/api'
import type { AxiosError } from 'axios'

interface PolicyEvent {
  id: number
  policy_number?: string
  start_date?: string
  expiry_date?: string
  premium?: number
  statement_month?: string
  transaction_date?: string
  transaction_type?: string
}

interface Props {
  modelValue: boolean
  event: PolicyEvent | null
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'success'): void
  (e: 'error', message: string): void
}

interface FormData {
  policy_number: string
  start_date: string
  expiry_date: string
  premium: number | null
  statement_month: string
  transaction_date: string
}

const props = withDefaults(defineProps<Props>(), {
  event: null,
})

const emit = defineEmits<Emits>()

const loading: Ref<boolean> = ref(false)
const formData: Ref<FormData> = ref({
  policy_number: '',
  start_date: '',
  expiry_date: '',
  premium: null,
  statement_month: '',
  transaction_date: '',
})

// Reset form when dialog opens/closes or event changes
watch(() => [props.modelValue, props.event], () => {
  if (props.modelValue && props.event) {
    // Pre-fill with event data
    formData.value = {
      policy_number: props.event.policy_number || '',
      start_date: props.event.start_date ? (props.event.start_date.split('T')[0] || '') : '',
      expiry_date: props.event.expiry_date ? (props.event.expiry_date.split('T')[0] || '') : '',
      premium: props.event.premium || null,
      statement_month: props.event.statement_month ? (props.event.statement_month.substring(0, 7) || '') : '', // YYYY-MM
      transaction_date: props.event.transaction_date ? (props.event.transaction_date.split('T')[0] || '') : '',
    }
  }
}, { immediate: true })

const closeDialog = (): void => {
  emit('update:modelValue', false)
}

const validateForm = (): string | null => {
  if (!formData.value.policy_number) {
    return 'Policy number is required'
  }
  if (!formData.value.start_date) {
    return 'Start date is required'
  }
  // Allow negative premiums for XLC (cancellation) events
  if (formData.value.premium && props.event?.transaction_type !== 'XLC' && formData.value.premium <= 0) {
    return 'Premium must be greater than 0'
  }
  return null
}

const submitEvent = async (): Promise<void> => {
  const error = validateForm()
  if (error) {
    emit('error', error)
    return
  }

  loading.value = true
  try {
    // Prepare data, removing empty optional fields
    const payload: Partial<FormData> = { ...formData.value }
    
    // Remove empty fields
    Object.keys(payload).forEach((key) => {
      const payloadKey = key as keyof FormData
      if (payload[payloadKey] === '' || payload[payloadKey] === null) {
        delete payload[payloadKey]
      }
    })

    if (props.event) {
      await policyApi.updateEvent(props.event.id, payload)
    }
    
    emit('success')
    closeDialog()
  } catch (error) {
    console.error('Error updating event:', error)
    const axiosError = error as AxiosError<{ error?: string }>
    emit('error', axiosError.response?.data?.error || 'Failed to update event')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <VDialog
    :model-value="modelValue"
    max-width="600"
    persistent
    @update:model-value="closeDialog"
  >
    <VCard>
      <VCardTitle class="d-flex align-center">
        <VIcon
          icon="lucide:pencil"
          color="primary"
          class="me-2"
        />
        Edit {{ event?.transaction_type }} Event
      </VCardTitle>

      <VCardText v-if="event">
        <VAlert
          color="info"
          variant="tonal"
          density="compact"
          class="mb-4"
        >
          <strong>Policy Number Update:</strong> Updating the policy number here will update it for all events in this policy.
          Use this when an insurance company issues the final policy number after initially using a binder number.
        </VAlert>
        
        <VAlert
          color="warning"
          variant="tonal"
          density="compact"
          class="mb-4"
        >
          <strong>Note:</strong> Transaction type and commission rate cannot be edited. 
          Commission will be recalculated automatically.
        </VAlert>

        <VForm @submit.prevent="submitEvent">
          <VRow>
            <!-- Policy Number -->
            <VCol cols="12">
              <VTextField
                v-model="formData.policy_number"
                label="Policy Number *"
                :disabled="loading"
                required
                hint="This will update the policy number for all events in this policy"
                persistent-hint
              />
            </VCol>
            
            <!-- Start Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.start_date"
                label="Start Date *"
                type="date"
                :disabled="loading"
                required
              />
            </VCol>

            <!-- Expiry Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.expiry_date"
                label="Expiry Date"
                type="date"
                :disabled="loading"
              />
            </VCol>

            <!-- Premium -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.premium"
                label="Premium"
                type="number"
                step="0.01"
                prefix="$"
                :hint="event?.transaction_type === 'XLC' ? 'Use negative value for cancellation refunds' : ''"
                :persistent-hint="event?.transaction_type === 'XLC'"
                :disabled="loading"
              />
            </VCol>

            <!-- Statement Month -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.statement_month"
                label="Statement Month"
                type="month"
                hint="YYYY-MM"
                persistent-hint
                :disabled="loading"
              />
            </VCol>

            <!-- Transaction Date -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="formData.transaction_date"
                label="Transaction Date"
                type="date"
                hint="When the transaction occurred"
                persistent-hint
                :disabled="loading"
              />
            </VCol>
          </VRow>
        </VForm>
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
          color="primary"
          @click="submitEvent"
          :loading="loading"
        >
          Save Changes
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>