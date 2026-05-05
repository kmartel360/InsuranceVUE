<template>
  <Dialog
    v-model:visible="visible"
    :header="`Edit ${event?.transaction_type ?? ''} Event`"
    :style="{ width: '560px' }"
    modal
    :closable="!loading"
    @hide="onHide"
  >
    <div class="flex flex-col gap-4 pt-1">
      <Message severity="info" :closable="false" class="text-sm">
        Updating the policy number applies to <strong>all events</strong> on this policy.
        Transaction type and commission rate cannot be changed — commission recalculates automatically.
      </Message>

      <!-- Policy Number -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Policy Number *</label>
        <InputText v-model="form.policy_number" class="w-full" :disabled="loading" />
      </div>

      <!-- Start / Expiry -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Start Date *</label>
          <InputText v-model="form.start_date" type="date" class="w-full" :disabled="loading" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Expiry Date</label>
          <InputText v-model="form.expiry_date" type="date" class="w-full" :disabled="loading" />
        </div>
      </div>

      <!-- Premium / Statement Month -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Premium</label>
          <InputNumber
            v-model="form.premium"
            class="w-full"
            :disabled="loading"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            :allow-empty="true"
          />
          <small v-if="event?.transaction_type === 'XLC'" class="text-surface-400 mt-0.5">Use negative value for cancellation refunds</small>
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Statement Month</label>
          <InputText v-model="form.statement_month" type="month" class="w-full" :disabled="loading" />
        </div>
      </div>

      <!-- Transaction Date -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Transaction Date</label>
        <InputText v-model="form.transaction_date" type="date" class="w-full" :disabled="loading" />
      </div>

      <!-- Notes -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Notes</label>
        <Textarea v-model="form.notes" class="w-full" :rows="2" :disabled="loading" />
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" :disabled="loading" @click="visible = false" />
      <Button label="Save Changes" icon="pi pi-check" severity="primary" size="small" :loading="loading" @click="submit" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Textarea from 'primevue/textarea'
import Message from 'primevue/message'
import { api } from '@/services/api'
import type { PolicyEvent } from '@/services/clientsApi'

interface Props {
  modelValue: boolean
  event: PolicyEvent | null
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'success'): void
  (e: 'error', message: string): void
}

interface EventForm {
  policy_number: string
  start_date: string
  expiry_date: string
  premium: number | null
  statement_month: string
  transaction_date: string
  notes: string
}

const props = withDefaults(defineProps<Props>(), {
  event: null,
})

const emit = defineEmits<Emits>()

const loading = ref(false)

const form = ref<EventForm>({
  policy_number: '',
  start_date: '',
  expiry_date: '',
  premium: null,
  statement_month: '',
  transaction_date: '',
  notes: '',
})

const visible = ref(props.modelValue)

watch(() => props.modelValue, (v) => {
  visible.value = v
})

watch(visible, (v) => {
  emit('update:modelValue', v)
})

// Pre-fill form when dialog opens or event changes
watch(() => [props.modelValue, props.event] as const, ([open, ev]) => {
  if (open && ev) {
    form.value = {
      policy_number: ev.policy_number ?? '',
      start_date: ev.start_date ? ev.start_date.split('T')[0] : '',
      expiry_date: ev.expiry_date ? ev.expiry_date.split('T')[0] : '',
      premium: ev.premium != null ? Number(ev.premium) : null,
      statement_month: ev.statement_month ? ev.statement_month.substring(0, 7) : '',
      transaction_date: ev.transaction_date ? ev.transaction_date.split('T')[0] : '',
      notes: ev.notes ?? '',
    }
  }
}, { immediate: true })

function onHide() {
  emit('update:modelValue', false)
}

async function submit() {
  if (!props.event) return

  if (!form.value.policy_number.trim()) {
    emit('error', 'Policy number is required')
    return
  }
  if (!form.value.start_date) {
    emit('error', 'Start date is required')
    return
  }

  // Build payload with only non-empty fields
  const payload: Record<string, unknown> = {}
  if (form.value.policy_number) payload.policy_number = form.value.policy_number
  if (form.value.start_date) payload.start_date = form.value.start_date
  if (form.value.expiry_date) payload.expiry_date = form.value.expiry_date
  if (form.value.premium != null) payload.premium = form.value.premium
  if (form.value.statement_month) payload.statement_month = form.value.statement_month.slice(0, 7)
  if (form.value.transaction_date) payload.transaction_date = form.value.transaction_date
  // Always include notes so it can be cleared
  payload.notes = form.value.notes || null

  loading.value = true
  try {
    await api.put(`/policy-events/${props.event.id}`, payload)
    emit('success')
    visible.value = false
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
    const msg = resp?.error ?? resp?.message ?? 'Failed to update event'
    emit('error', msg)
  } finally {
    loading.value = false
  }
}
</script>
