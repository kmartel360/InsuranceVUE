<template>
  <EmailComposerDialog
    v-model:visible="visible"
    :customer-code="customerCode"
    :client-name="clientName"
    :initial-to="clientEmail"
    :recipient-suggestions="recipientSuggestions"
    :policy-id="policyId"
    :default-category="defaultCategory"
    :initial-template-key="initialTemplateKey"
    :initial-subject="initialSubject"
    :initial-body="initialBody"
    :initial-document="document ?? null"
    :header-title="`Send Email — ${clientName}`"
    @sent="emit('sent', $event)"
  />
</template>

<script setup lang="ts">
import EmailComposerDialog, {
  type RecipientSuggestion,
} from "@/components/email/EmailComposerDialog.vue";
import type { EmailCategory } from "@/services/emailTemplatesApi";

defineProps<{
  customerCode: string;
  clientName: string;
  clientEmail?: string | undefined;
  document?: { id: number; filename: string } | null;
  policyId?: number | null;
  recipientSuggestions?: RecipientSuggestion[];
  defaultCategory?: EmailCategory | null;
  initialTemplateKey?: string | null;
  initialSubject?: string;
  initialBody?: string;
}>();

const emit = defineEmits<{
  sent: [
    payload: {
      deliveryMethod: string;
      emailLogId?: number | null | undefined;
      activityId?: number | null | undefined;
    },
  ];
}>();

const visible = defineModel<boolean>("visible", { required: true });
</script>
