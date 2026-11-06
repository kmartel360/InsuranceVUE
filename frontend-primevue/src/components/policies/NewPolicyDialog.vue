<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import Button from "primevue/button";
import Message from "primevue/message";
import type { Client } from "@/services/clientsApi";
import { commissionsApi, type LineOfBusiness } from "@/services/commissionsApi";

const props = defineProps<{ modelValue: boolean; client: Client }>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  "select-lob": [lineOfBusinessId: number];
}>();

const visible = ref(false);
const loading = ref(false);
const loadingLookups = ref(false);
const lineOfBusinessId = ref<number | null>(null);
const lineOfBusinessOptions = ref<LineOfBusiness[]>([]);
const error = ref("");

watch(
  () => props.modelValue,
  (open) => {
    visible.value = open;
    if (open) {
      lineOfBusinessId.value = null;
      error.value = "";
    }
  },
  { immediate: true },
);
watch(visible, (open) => emit("update:modelValue", open));

async function loadLinesOfBusiness() {
  loadingLookups.value = true;
  error.value = "";
  try {
    lineOfBusinessOptions.value = await commissionsApi.getLinesOfBusiness();
  } catch {
    error.value = "Could not load lines of business. Please retry.";
  } finally {
    loadingLookups.value = false;
  }
}

function continueToQuote() {
  if (lineOfBusinessId.value == null) {
    error.value = "Choose a line of business to continue.";
    return;
  }
  emit("select-lob", lineOfBusinessId.value);
  visible.value = false;
}

onMounted(loadLinesOfBusiness);
</script>

<template>
  <Dialog
    v-model:visible="visible"
    header="New Quote"
    :style="{ width: 'min(94vw, 460px)' }"
    modal
  >
    <div class="flex flex-col gap-3 pt-1">
      <p class="m-0 text-sm text-surface-600">
        For {{ props.client.name }}, choose the line of business to begin. Quote details are
        completed on the Policy Information page.
      </p>
      <div class="flex flex-col gap-1">
        <label for="new-quote-lob" class="text-xs font-semibold uppercase tracking-wider text-surface-500">
          Line of Business
        </label>
        <Select
          id="new-quote-lob"
          v-model="lineOfBusinessId"
          :options="lineOfBusinessOptions"
          option-label="name"
          option-value="id"
          placeholder="Select line of business"
          class="w-full"
          :loading="loadingLookups"
          :disabled="loadingLookups || loading"
          filter
        />
      </div>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" :disabled="loading" @click="visible = false" />
      <Button
        label="Continue"
        icon="pi pi-arrow-right"
        :loading="loading"
        :disabled="lineOfBusinessId == null || loadingLookups"
        @click="continueToQuote"
      />
    </template>
  </Dialog>
</template>