<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { docWizardApi, type DocWizardTemplate } from "@/services/docWizardApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const templateId = Number(route.params.templateId);
const template = ref<DocWizardTemplate | null>(null);
const loading = ref(false);
const generating = ref(false);

const currentStep = ref(0);
// Flat map of all field values keyed by field.key
const formData = ref<Record<string, unknown>>({});

const steps = computed(() => template.value?.wizard_config?.steps ?? []);
const totalSteps = computed(() => steps.value.length);
const isLastStep = computed(() => currentStep.value === totalSteps.value - 1);

const currentFields = computed(() => steps.value[currentStep.value]?.fields ?? []);
const currentStepTitle = computed(() => steps.value[currentStep.value]?.title ?? "");

// Per-step validation
const stepErrors = computed<Record<string, string>>(() => {
  const errs: Record<string, string> = {};
  for (const field of currentFields.value) {
    if (field.required) {
      const val = formData.value[field.key];
      if (val === undefined || val === null || val === "") {
        errs[field.key] = `${field.label || field.key} is required.`;
      }
    }
  }
  return errs;
});

const canAdvance = computed(() => Object.keys(stepErrors.value).length === 0);

function next() {
  if (!canAdvance.value) {
    toast.add({ severity: "warn", summary: "Required fields", detail: "Please fill all required fields before continuing.", life: 3000 });
    return;
  }
  currentStep.value++;
}

function prev() {
  if (currentStep.value > 0) currentStep.value--;
}

async function generate() {
  if (!canAdvance.value) {
    toast.add({ severity: "warn", summary: "Required fields", detail: "Please fill all required fields.", life: 3000 });
    return;
  }
  generating.value = true;
  try {
    const payload = { ...formData.value };
    // For each radio field, expand options into per-option boolean keys (e.g. {{type_new_venture}} → ✓/☐)
    for (const step of steps.value) {
      for (const field of step.fields ?? []) {
        if (field.type === "radio" && field.options?.length) {
          const selected = String(payload[field.key] ?? "");
          for (const opt of field.options) {
            const slug = opt.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
            payload[`${field.key}_${slug}`] = selected === opt ? "✓" : "☐";
          }
        }
      }
    }
    const blob = await docWizardApi.generate(templateId, payload);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${template.value?.name ?? "document"}_filled.docx`;
    a.click();
    URL.revokeObjectURL(url);
    toast.add({ severity: "success", summary: "Generated", detail: "Document downloaded.", life: 4000 });
  } catch {
    toast.add({ severity: "error", summary: "Generation failed", detail: "Could not generate document.", life: 5000 });
  } finally {
    generating.value = false;
  }
}

function getStringValue(key: string): string {
  const v = formData.value[key];
  return v == null ? "" : String(v);
}

function setStringValue(key: string, val: string) {
  formData.value[key] = val;
}

async function load() {
  loading.value = true;
  try {
    template.value = await docWizardApi.get(templateId);
    // Pre-populate defaults
    for (const step of template.value.wizard_config?.steps ?? []) {
      for (const field of step.fields) {
        if (!(field.key in formData.value)) {
          formData.value[field.key] = field.type === "checkbox" || field.type === "switch" ? false : "";
        }
      }
    }
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="p-6 max-w-3xl mx-auto">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text rounded size="small" severity="secondary" @click="router.push({ name: 'doc-wizard-templates' })" />
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">{{ template?.name ?? 'Loading…' }}</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">{{ template?.description ?? 'Fill in the fields below to generate your document.' }}</p>
      </div>
    </div>

    <div v-if="loading" class="flex justify-center py-16">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>

    <div v-else-if="!totalSteps" class="text-center py-16 text-surface-400">
      <i class="pi pi-info-circle text-3xl block mb-3 opacity-40" />
      <p class="m-0 text-sm font-medium text-surface-600">No wizard steps configured.</p>
      <p class="m-0 text-xs mt-1">Open the editor to add steps and fields.</p>
    </div>

    <template v-else>
      <!-- Progress -->
      <div class="mb-6">
        <div class="flex justify-between items-center mb-2">
          <span class="text-xs text-surface-500">Step {{ currentStep + 1 }} of {{ totalSteps }}</span>
          <span class="text-xs text-surface-500 font-semibold">{{ currentStepTitle }}</span>
        </div>
        <div class="h-1.5 rounded-full bg-surface-100 overflow-hidden">
          <div
            class="h-full bg-primary rounded-full transition-all duration-300"
            :style="{ width: `${((currentStep + 1) / totalSteps) * 100}%` }"
          />
        </div>
      </div>

      <!-- Step panel -->
      <div class="border border-surface-200 rounded-xl p-6 bg-white shadow-sm mb-6">
        <h3 class="text-base font-semibold text-surface-900 m-0 mb-5">{{ currentStepTitle }}</h3>

        <div class="flex flex-col gap-5">
          <div v-for="field in currentFields" :key="field.key" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              {{ field.label || field.key }}<span v-if="field.required" class="text-red-500 ml-0.5">*</span>
            </label>

            <!-- text / email / tel -->
            <InputText
              v-if="field.type === 'text'"
              :model-value="getStringValue(field.key)"
              @update:model-value="(v) => setStringValue(field.key, v ?? '')"
              class="w-full"
              :placeholder="field.placeholder ?? ''"
              :class="{ 'p-invalid': stepErrors[field.key] }"
            />

            <!-- number -->
            <InputNumber
              v-else-if="field.type === 'number'"
              v-model="(formData[field.key] as number)"
              class="w-full"
              :class="{ 'p-invalid': stepErrors[field.key] }"
            />

            <!-- currency -->
            <InputNumber
              v-else-if="field.type === 'currency'"
              v-model="(formData[field.key] as number)"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              class="w-full"
              :class="{ 'p-invalid': stepErrors[field.key] }"
            />

            <!-- textarea -->
            <Textarea
              v-else-if="field.type === 'textarea'"
              :model-value="getStringValue(field.key)"
              @update:model-value="(v) => setStringValue(field.key, v ?? '')"
              rows="3"
              class="w-full"
              :placeholder="field.placeholder || ''"
              :class="{ 'p-invalid': stepErrors[field.key] }"
            />

            <!-- date -->
            <DatePicker
              v-else-if="field.type === 'date'"
              v-model="(formData[field.key] as Date)"
              date-format="yy-mm-dd"
              class="w-full"
              :class="{ 'p-invalid': stepErrors[field.key] }"
            />

            <!-- select -->
            <Select
              v-else-if="field.type === 'select'"
              :model-value="getStringValue(field.key)"
              @update:model-value="(v) => setStringValue(field.key, v ?? '')"
              :options="field.options ?? []"
              class="w-full"
              placeholder="Select…"
              :class="{ 'p-invalid': stepErrors[field.key] }"
            />

            <!-- radio -->
            <div v-else-if="field.type === 'radio'" class="flex flex-wrap gap-4">
              <div v-for="opt in field.options ?? []" :key="opt" class="flex items-center gap-2">
                <RadioButton
                  :input-id="`${field.key}_${opt}`"
                  :name="field.key"
                  :value="opt"
                  v-model="(formData[field.key] as string)"
                />
                <label :for="`${field.key}_${opt}`" class="text-sm text-surface-700 cursor-pointer">{{ opt }}</label>
              </div>
            </div>

            <!-- checkbox -->
            <div v-else-if="field.type === 'checkbox'" class="flex items-center gap-2">
              <Checkbox v-model="(formData[field.key] as boolean)" :binary="true" :input-id="`chk_${field.key}`" />
              <label :for="`chk_${field.key}`" class="text-sm text-surface-700 cursor-pointer">{{ field.label }}</label>
            </div>

            <!-- switch -->
            <div v-else-if="field.type === 'switch'" class="flex items-center gap-2">
              <ToggleSwitch v-model="(formData[field.key] as boolean)" :input-id="`sw_${field.key}`" />
              <label :for="`sw_${field.key}`" class="text-sm text-surface-700 cursor-pointer">{{ field.label }}</label>
            </div>

            <small v-if="stepErrors[field.key]" class="text-red-500 text-xs">{{ stepErrors[field.key] }}</small>
            <small v-else-if="field.helper" class="text-surface-400 text-xs">{{ field.helper }}</small>
          </div>
        </div>
      </div>

      <!-- Navigation -->
      <div class="flex items-center justify-between">
        <Button label="Back" icon="pi pi-arrow-left" severity="secondary" outlined :disabled="currentStep === 0" @click="prev" />
        <Button
          v-if="!isLastStep"
          label="Next"
          icon="pi pi-arrow-right"
          icon-pos="right"
          @click="next"
        />
        <Button
          v-else
          label="Generate Document"
          icon="pi pi-file-export"
          :loading="generating"
          @click="generate"
        />
      </div>
    </template>
  </div>
</template>
