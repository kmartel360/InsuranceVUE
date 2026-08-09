<template>
  <div class="flex flex-col h-full">
    <!-- Header bar with save/load actions -->
    <div class="flex items-center justify-between px-4 py-3 border-b border-surface-200 bg-surface-0 shrink-0">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Form Builder</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Drag-and-drop form designer powered by Vueform Builder</p>
      </div>
      <div class="flex gap-2">
        <Button label="Copy Schema" icon="pi pi-copy" severity="secondary" size="small" @click="copySchema" />
        <Button label="Load Schema" icon="pi pi-upload" severity="secondary" size="small" @click="showLoadDialog = true" />
        <Button label="Clear" icon="pi pi-trash" severity="danger" text size="small" @click="clearSchema" />
      </div>
    </div>

    <!-- Builder fills remaining height -->
    <div class="flex-1 overflow-hidden">
      <VueformBuilder v-model="schema" />
    </div>

    <!-- Load Schema Dialog -->
    <Dialog v-model:visible="showLoadDialog" header="Load Schema JSON" :style="{ width: '600px' }" modal>
      <div class="flex flex-col gap-3">
        <p class="text-sm text-surface-500 m-0">Paste a Vueform JSON schema below to load it into the builder.</p>
        <Textarea v-model="loadJson" rows="12" class="w-full font-mono text-xs" placeholder='{ "schema": { ... } }' />
        <p v-if="loadError" class="text-sm text-red-500 m-0">{{ loadError }}</p>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" @click="showLoadDialog = false" />
        <Button label="Load" icon="pi pi-check" @click="doLoad" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { useToast } from "primevue/usetoast";

const toast = useToast();

const schema = ref({});
const showLoadDialog = ref(false);
const loadJson = ref("");
const loadError = ref("");

function copySchema() {
  const text = JSON.stringify(schema.value, null, 2);
  navigator.clipboard.writeText(text).then(() => {
    toast.add({ severity: "success", summary: "Copied", detail: "Schema copied to clipboard", life: 2000 });
  });
}

function clearSchema() {
  schema.value = {};
  toast.add({ severity: "info", summary: "Cleared", detail: "Schema cleared", life: 2000 });
}

function doLoad() {
  loadError.value = "";
  try {
    const parsed = JSON.parse(loadJson.value);
    schema.value = parsed;
    showLoadDialog.value = false;
    loadJson.value = "";
    toast.add({ severity: "success", summary: "Loaded", detail: "Schema loaded into builder", life: 2000 });
  } catch {
    loadError.value = "Invalid JSON — please check your input.";
  }
}
</script>
