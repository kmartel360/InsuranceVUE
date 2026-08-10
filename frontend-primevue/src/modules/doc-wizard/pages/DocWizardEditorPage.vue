<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { docWizardApi, type DocWizardTemplate, type DocWizardConfig, type DocWizardField } from "@/services/docWizardApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const templateId = Number(route.params.templateId);
const template = ref<DocWizardTemplate | null>(null);
const loading = ref(false);
const saving = ref(false);

// Local copy of wizard_config for editing
const config = ref<DocWizardConfig>({ steps: [] });

const FIELD_TYPES = [
  { label: "Text", value: "text" },
  { label: "Number", value: "number" },
  { label: "Currency", value: "currency" },
  { label: "Textarea", value: "textarea" },
  { label: "Date", value: "date" },
  { label: "Select (dropdown)", value: "select" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Switch (yes/no)", value: "switch" },
  { label: "Radio buttons", value: "radio" },
] as { label: string; value: string }[];

// Track which step index is expanded
const expandedStep = ref<number>(0);

// Placeholder usage: which keys are already assigned to a field
const assignedKeys = computed(() => {
  const keys = new Set<string>();
  for (const step of config.value.steps) {
    for (const f of step.fields) {
      if (f.key) keys.add(f.key);
    }
  }
  return keys;
});

const unusedPlaceholders = computed(() =>
  (template.value?.placeholders ?? []).filter((p) => !assignedKeys.value.has(p)),
);

async function load() {
  loading.value = true;
  try {
    template.value = await docWizardApi.get(templateId);
    config.value = JSON.parse(JSON.stringify(template.value.wizard_config ?? { steps: [] }));
    if (config.value.steps.length > 0) expandedStep.value = 0;
  } finally {
    loading.value = false;
  }
}

function addStep() {
  config.value.steps.push({ title: `Step ${config.value.steps.length + 1}`, fields: [] });
  expandedStep.value = config.value.steps.length - 1;
}

function removeStep(idx: number) {
  config.value.steps.splice(idx, 1);
  if (expandedStep.value >= config.value.steps.length) {
    expandedStep.value = Math.max(0, config.value.steps.length - 1);
  }
}

function moveStep(idx: number, dir: -1 | 1) {
  const arr = config.value.steps;
  const target = idx + dir;
  if (target < 0 || target >= arr.length) return;
  [arr[idx], arr[target]] = [arr[target], arr[idx]];
  expandedStep.value = target;
}

function addField(stepIdx: number) {
  config.value.steps[stepIdx].fields.push({
    key: "",
    label: "",
    type: "text",
    required: false,
    placeholder: "",
    helper: "",
    options: [],
  });
}

function removeField(stepIdx: number, fieldIdx: number) {
  config.value.steps[stepIdx].fields.splice(fieldIdx, 1);
}

function moveField(stepIdx: number, fieldIdx: number, dir: -1 | 1) {
  const arr = config.value.steps[stepIdx].fields;
  const target = fieldIdx + dir;
  if (target < 0 || target >= arr.length) return;
  [arr[fieldIdx], arr[target]] = [arr[target], arr[fieldIdx]];
}

function autoFillLabel(field: DocWizardField) {
  if (!field.label && field.key) {
    field.label = field.key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }
}

function getOptionsString(field: DocWizardField): string {
  return (field.options ?? []).join(", ");
}

function setOptionsString(field: DocWizardField, value: string) {
  field.options = value.split(",").map((s) => s.trim()).filter(Boolean);
}

async function save() {
  saving.value = true;
  try {
    await docWizardApi.update(templateId, { wizard_config: config.value });
    toast.add({ severity: "success", summary: "Saved", detail: "Wizard configuration saved.", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Save failed", life: 3000 });
  } finally {
    saving.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="p-6 max-w-5xl mx-auto">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text rounded size="small" severity="secondary" @click="router.push({ name: 'doc-wizard-templates' })" />
      <div class="flex-1">
        <h2 class="text-xl font-semibold text-surface-900 m-0">{{ template?.name ?? 'Loading…' }}</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Configure wizard steps and fields. Field keys must match <code class="bg-surface-100 px-1 rounded text-xs">&#123;&#123;placeholder&#125;&#125;</code> names in the docx.</p>
      </div>
      <Button
        icon="pi pi-play"
        label="Run Wizard"
        severity="success"
        outlined
        size="small"
        @click="router.push({ name: 'doc-wizard-runner', params: { templateId } })"
      />
      <Button label="Save Config" icon="pi pi-check" :loading="saving" @click="save" />
    </div>

    <div v-if="loading" class="flex justify-center py-16">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>

    <div v-else class="grid grid-cols-3 gap-6">
      <!-- Left: placeholders panel -->
      <div class="col-span-1">
        <div class="border border-surface-200 rounded-xl p-4">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">
            Placeholders in docx
            <span class="ml-1 text-surface-400 font-normal normal-case">({{ template?.placeholders.length ?? 0 }} total)</span>
          </p>
          <div v-if="!template?.placeholders.length" class="text-sm text-surface-400 text-center py-4">None detected</div>
          <div v-else class="flex flex-col gap-1">
            <div
              v-for="p in template?.placeholders"
              :key="p"
              class="flex items-center gap-2 rounded px-2 py-1"
              :class="assignedKeys.has(p) ? 'bg-emerald-50' : 'bg-surface-50'"
            >
              <i class="pi text-xs shrink-0" :class="assignedKeys.has(p) ? 'pi-check text-emerald-600' : 'pi-circle text-surface-300'" />
              <code class="text-xs text-surface-700 font-mono">{{ p }}</code>
            </div>
          </div>
          <Divider v-if="unusedPlaceholders.length" class="my-3" />
          <p v-if="unusedPlaceholders.length" class="text-xs text-orange-600 m-0">
            {{ unusedPlaceholders.length }} placeholder{{ unusedPlaceholders.length !== 1 ? 's' : '' }} not yet assigned to a field.
          </p>
        </div>
      </div>

      <!-- Right: step editor -->
      <div class="col-span-2 flex flex-col gap-4">
        <div v-if="!config.steps.length" class="text-center py-10 text-surface-400 border border-dashed border-surface-200 rounded-xl">
          <i class="pi pi-list text-3xl block mb-2 opacity-40" />
          <p class="m-0 text-sm">No steps yet. Add one to start configuring the wizard.</p>
        </div>

        <div v-for="(step, sIdx) in config.steps" :key="sIdx" class="border border-surface-200 rounded-xl overflow-hidden">
          <!-- Step header -->
          <div
            class="flex items-center gap-3 px-4 py-3 bg-surface-50 cursor-pointer select-none"
            @click="expandedStep = expandedStep === sIdx ? -1 : sIdx"
          >
            <i class="pi pi-chevron-down text-xs text-surface-400 transition-transform" :class="{ 'rotate-180': expandedStep !== sIdx }" />
            <InputText v-model="step.title" class="flex-1 text-sm font-semibold" @click.stop placeholder="Step title…" />
            <div class="flex items-center gap-0.5" @click.stop>
              <Button icon="pi pi-arrow-up" text rounded size="small" severity="secondary" :disabled="sIdx === 0" @click="moveStep(sIdx, -1)" />
              <Button icon="pi pi-arrow-down" text rounded size="small" severity="secondary" :disabled="sIdx === config.steps.length - 1" @click="moveStep(sIdx, 1)" />
              <Button icon="pi pi-trash" text rounded size="small" severity="danger" @click="removeStep(sIdx)" />
            </div>
          </div>

          <!-- Step fields -->
          <div v-if="expandedStep === sIdx" class="p-4 flex flex-col gap-3">
            <div v-if="!step.fields.length" class="text-sm text-surface-400 text-center py-4">
              No fields yet. Add one below.
            </div>

            <div
              v-for="(field, fIdx) in step.fields"
              :key="fIdx"
              class="border border-surface-100 rounded-lg p-3 bg-white"
            >
              <div class="grid grid-cols-12 gap-3 items-start">
                <!-- Key -->
                <div class="col-span-4 flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Placeholder Key *</label>
                  <Select
                    v-model="field.key"
                    :options="template?.placeholders ?? []"
                    editable
                    class="w-full"
                    placeholder="Select or type…"
                    @change="autoFillLabel(field)"
                  />
                </div>
                <!-- Label -->
                <div class="col-span-4 flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Field Label *</label>
                  <InputText v-model="field.label" class="w-full" placeholder="Display label" />
                </div>
                <!-- Type -->
                <div class="col-span-3 flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
                  <Select v-model="field.type" :options="FIELD_TYPES" option-label="label" option-value="value" class="w-full" />
                </div>
                <!-- Actions -->
                <div class="col-span-1 flex flex-col items-end gap-1 pt-5">
                  <Button icon="pi pi-arrow-up" text rounded size="small" severity="secondary" :disabled="fIdx === 0" @click="moveField(sIdx, fIdx, -1)" />
                  <Button icon="pi pi-arrow-down" text rounded size="small" severity="secondary" :disabled="fIdx === step.fields.length - 1" @click="moveField(sIdx, fIdx, 1)" />
                  <Button icon="pi pi-trash" text rounded size="small" severity="danger" @click="removeField(sIdx, fIdx)" />
                </div>

                <!-- Options (for select/radio) -->
                <div v-if="field.type === 'select' || field.type === 'radio'" class="col-span-8 flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Options (comma-separated)</label>
                  <InputText
                    :model-value="getOptionsString(field)"
                    class="w-full"
                    placeholder="Option A, Option B, Option C"
                    @update:model-value="(v) => setOptionsString(field, v ?? '')"
                  />
                </div>

                <!-- Helper -->
                <div class="col-span-8 flex flex-col gap-1">
                  <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Helper Text</label>
                  <InputText v-model="field.helper" class="w-full" placeholder="Optional hint shown below the field" />
                </div>

                <!-- Required -->
                <div class="col-span-4 flex items-center gap-2 pt-5">
                  <Checkbox v-model="field.required" :binary="true" input-id="`req-${sIdx}-${fIdx}`" />
                  <label :for="`req-${sIdx}-${fIdx}`" class="text-sm text-surface-700 cursor-pointer">Required</label>
                </div>
              </div>
            </div>

            <Button label="Add Field" icon="pi pi-plus" severity="secondary" outlined size="small" class="w-full" @click="addField(sIdx)" />
          </div>
        </div>

        <Button label="Add Step" icon="pi pi-plus" severity="secondary" outlined @click="addStep" />
      </div>
    </div>
  </div>
</template>
