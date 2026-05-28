<template>
  <Dialog
    v-model:visible="visible"
    :header="`Send Email — ${clientName}`"
    :style="{ width: '680px' }"
    modal
    @hide="reset"
  >
    <div class="flex flex-col gap-4">

      <!-- To -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">To</label>
        <InputText v-model="form.to" class="w-full" placeholder="recipient@example.com" />
      </div>

      <!-- Template picker -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Template <span class="text-surface-400 font-normal normal-case tracking-normal">(optional)</span>
        </label>
        <Select
          v-model="selectedTemplateKey"
          :options="templateOptions"
          option-label="label"
          option-value="value"
          placeholder="— Blank email —"
          show-clear
          class="w-full"
          :loading="loadingTemplates"
          @change="onTemplateChange"
        />
      </div>

      <!-- Subject -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Subject</label>
        <InputText v-model="form.subject" class="w-full" placeholder="Email subject" />
      </div>

      <!-- Body -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Body
          <span v-if="previewLoading" class="text-surface-400 font-normal normal-case tracking-normal ml-2">
            <i class="pi pi-spin pi-spinner text-xs" /> Loading preview…
          </span>
        </label>
        <Textarea
          v-model="form.body"
          rows="14"
          class="w-full font-mono text-sm"
          placeholder="Compose your message…"
          auto-resize
        />
      </div>

    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" severity="secondary" @click="visible = false" />
        <Button
          label="Send Email"
          icon="pi pi-send"
          :loading="sending"
          :disabled="!form.to || !form.subject || !form.body"
          @click="send"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'
import Select from 'primevue/select'
import Button from 'primevue/button'
import { emailTemplatesApi, type EmailTemplate } from '@/services/emailTemplatesApi'

const props = defineProps<{
  customerCode: string
  clientName: string
  clientEmail?: string | undefined
}>()

const visible = defineModel<boolean>('visible', { required: true })

const toast = useToast()

const form = ref({ to: '', subject: '', body: '' })
const sending = ref(false)

// Templates
const templates = ref<EmailTemplate[]>([])
const loadingTemplates = ref(false)
const selectedTemplateKey = ref<string | null>(null)
const previewLoading = ref(false)

const templateOptions = computed(() =>
  templates.value.map(t => ({ label: t.name, value: t.key }))
)

// Load templates once when dialog opens
watch(visible, async (open) => {
  if (!open) return
  // Pre-fill To
  form.value.to = props.clientEmail ?? ''
  // Load template list
  if (templates.value.length === 0) {
    loadingTemplates.value = true
    try {
      const res = await emailTemplatesApi.getAll({ per_page: 100 })
      templates.value = res.data.data
    } catch {
      // Non-fatal — user can still compose blank
    } finally {
      loadingTemplates.value = false
    }
  }
})

async function onTemplateChange() {
  if (!selectedTemplateKey.value) {
    // Cleared — reset body/subject
    form.value.subject = ''
    form.value.body = ''
    return
  }
  previewLoading.value = true
  try {
    const res = await emailTemplatesApi.preview(selectedTemplateKey.value, {
      customer_code: props.customerCode,
      use_sample_data: false,
    })
    form.value.subject = res.data.subject
    form.value.body = res.data.body
  } catch {
    // Fall back to raw template text
    const tpl = templates.value.find(t => t.key === selectedTemplateKey.value)
    if (tpl) {
      form.value.subject = tpl.subject
      form.value.body = tpl.body
    }
  } finally {
    previewLoading.value = false
  }
}

async function send() {
  sending.value = true
  try {
    await emailTemplatesApi.send({
      to_email: form.value.to.trim(),
      subject: form.value.subject.trim(),
      body: form.value.body.trim(),
      customer_code: props.customerCode,
    })
    toast.add({ severity: 'success', summary: 'Email Sent', detail: `Message delivered to ${form.value.to}`, life: 4000 })
    visible.value = false
  } catch (err: unknown) {
    const detail =
      (err as { response?: { data?: { error?: string; detail?: string } } })?.response?.data?.error
      ?? 'Could not send email. Check Gmail is configured.'
    toast.add({ severity: 'error', summary: 'Send Failed', detail, life: 6000 })
  } finally {
    sending.value = false
  }
}

function reset() {
  form.value = { to: '', subject: '', body: '' }
  selectedTemplateKey.value = null
}
</script>
