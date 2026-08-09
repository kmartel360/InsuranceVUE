<template>
  <div class="flex flex-col h-full">
    <!-- Header -->
    <div class="flex items-center justify-between px-4 py-3 border-b border-surface-200 bg-surface-0 shrink-0">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Form Builder</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Drag-and-drop form designer · saves automatically to localStorage</p>
      </div>
      <div class="flex gap-2">
        <Button label="Copy field_schema" icon="pi pi-copy" severity="secondary" size="small" @click="copyFieldSchema" />
        <Button label="Copy full object" icon="pi pi-copy" severity="secondary" size="small" @click="copyFull" />
        <Button label="Load" icon="pi pi-upload" severity="secondary" size="small" @click="showLoadDialog = true" />
        <Button label="Preview" icon="pi pi-eye" :severity="previewMode ? 'primary' : 'secondary'" size="small" @click="previewMode = !previewMode" />
        <Button label="Clear" icon="pi pi-trash" severity="danger" text size="small" @click="clearSchema" />
      </div>
    </div>

    <!-- Live preview panel -->
    <div v-if="previewMode" class="flex flex-1 overflow-hidden">
      <div class="w-1/2 overflow-auto border-r border-surface-200 p-4">
        <VueformBuilder v-model="builderObject" @save="handleSave" />
      </div>
      <div class="w-1/2 overflow-auto p-6 bg-surface-50">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-4 m-0">Live Preview</p>
        <Vueform v-if="previewSchema" :schema="previewSchema" v-model="previewData" />
        <p v-else class="text-sm text-surface-400">Add some fields to see the preview.</p>
        <div v-if="previewData && Object.keys(previewData).length" class="mt-6 p-3 bg-surface-100 rounded-lg">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2 m-0">Form Data</p>
          <pre class="text-xs text-surface-700 m-0 overflow-auto">{{ JSON.stringify(previewData, null, 2) }}</pre>
        </div>
      </div>
    </div>

    <!-- Full-width builder (no preview) -->
    <div v-else class="flex-1 overflow-hidden">
      <VueformBuilder ref="builder$" v-model="builderObject" @save="handleSave" />
    </div>

    <!-- Load dialog -->
    <Dialog v-model:visible="showLoadDialog" header="Load Builder Object" :style="{ width: '640px' }" modal>
      <div class="flex flex-col gap-3">
        <p class="text-sm text-surface-500 m-0">Paste a full builder object <code class="text-xs bg-surface-100 px-1 rounded">{ schema, form, theme }</code> or just a <code class="text-xs bg-surface-100 px-1 rounded">field_schema</code> value.</p>
        <Textarea v-model="loadJson" rows="14" class="w-full font-mono text-xs" placeholder='{ "schema": { "name": { "type": "text", "label": "Name" } } }' />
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
import { ref, computed } from "vue";
import { useToast } from "primevue/usetoast";

const toast = useToast();

// The full builder object: { schema, form, theme, export, builder }
const builderObject = ref<Record<string, any>>({});
const previewData = ref<Record<string, any>>({});
const previewMode = ref(false);
const showLoadDialog = ref(false);
const loadJson = ref("");
const loadError = ref("");

// The schema portion only — used for rendering with <Vueform>
const previewSchema = computed(() => builderObject.value?.schema ?? null);

// What you store in FormComponent.field_schema when section_type = 'vueform'
const fieldSchemaValue = computed(() => ({
  schema: builderObject.value?.schema ?? {},
  form: builderObject.value?.form ?? {},
}));

function handleSave(obj: Record<string, any>) {
  builderObject.value = obj;
}

function copyFieldSchema() {
  navigator.clipboard.writeText(JSON.stringify(fieldSchemaValue.value, null, 2)).then(() => {
    toast.add({ severity: "success", summary: "Copied", detail: "field_schema value copied — paste into a FormComponent with section_type: vueform", life: 3000 });
  });
}

function copyFull() {
  navigator.clipboard.writeText(JSON.stringify(builderObject.value, null, 2)).then(() => {
    toast.add({ severity: "success", summary: "Copied", detail: "Full builder object copied (use this to reload the builder later)", life: 3000 });
  });
}

function clearSchema() {
  builderObject.value = {};
  previewData.value = {};
  toast.add({ severity: "info", summary: "Cleared", life: 2000 });
}

function doLoad() {
  loadError.value = "";
  try {
    const parsed = JSON.parse(loadJson.value);
    // Accept either a full builder object or just a field_schema { schema, form }
    builderObject.value = parsed.schema && !parsed.form ? { schema: parsed.schema, form: parsed.form ?? {} } : parsed;
    showLoadDialog.value = false;
    loadJson.value = "";
    toast.add({ severity: "success", summary: "Loaded", life: 2000 });
  } catch {
    loadError.value = "Invalid JSON — please check your input.";
  }
}
</script>
