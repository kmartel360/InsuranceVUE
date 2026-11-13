<script setup lang="ts">
import { ref, watch } from "vue";
import Button from "primevue/button";
import type { RewriteGeneratedDocument } from "@/services/policyRewriteDocumentsApi";
import type { RewriteDocumentContext } from "../services/documentGeneration";
import RewriteGenerateDocumentDialog from "./RewriteGenerateDocumentDialog.vue";
import RewriteLiabilitySlipsDialog from "./RewriteLiabilitySlipsDialog.vue";

const props = defineProps<{
  customerCode: string;
  quoteId: number;
  context: RewriteDocumentContext | null;
  compact?: boolean;
  liabilitySlips?: boolean;
  initialSourceKey?: string;
  disabled?: boolean;
}>();
const emit = defineEmits<{ generated: [document: RewriteGeneratedDocument] }>();
const showDocument = ref(false);
const showSlips = ref(false);

watch(
  () => [props.customerCode, props.quoteId],
  () => {
    showDocument.value = false;
    showSlips.value = false;
  },
);
</script>

<template>
  <div class="inline-flex flex-wrap items-center gap-1">
    <Button
      v-if="liabilitySlips"
      :label="compact ? undefined : 'Liability slips'"
      icon="pi pi-id-card"
      aria-label="Liability slips"
      title="Liability slips"
      severity="secondary"
      :disabled="disabled"
      :text="compact"
      :rounded="compact"
      :outlined="!compact"
      :size="compact ? 'small' : undefined"
      @click.stop="showSlips = true"
    />
    <Button
      :label="compact ? undefined : 'Generate document'"
      icon="pi pi-file-plus"
      aria-label="Generate document"
      :title="context ? 'Generate document' : 'The saved document source is unavailable'"
      severity="secondary"
      :disabled="disabled || !context"
      :text="compact"
      :rounded="compact"
      :outlined="!compact"
      :size="compact ? 'small' : undefined"
      @click.stop="showDocument = true"
    />
    <RewriteGenerateDocumentDialog
      v-if="context && showDocument"
      v-model="showDocument"
      v-bind="context"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :initial-source-key="initialSourceKey"
      preview-on-success
      @generated="emit('generated', $event)"
    />
    <RewriteLiabilitySlipsDialog
      v-if="showSlips"
      v-model="showSlips"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :initial-source-key="initialSourceKey"
      @generated="emit('generated', $event)"
    />
  </div>
</template>
