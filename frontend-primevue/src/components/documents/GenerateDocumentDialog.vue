<template>
  <Dialog
    v-model:visible="visible"
    :header="step === 1 ? 'Generate Document' : (selectedTemplate?.name ?? 'Generate Document')"
    :style="{ width: '700px', maxWidth: '96vw' }"
    :pt="{ content: { class: '!p-0' } }"
    modal
    @hide="reset"
  >
    <!-- ── Step 1: Category filter + Template selection ────────────── -->
    <div v-if="step === 1" class="p-5">
      <!-- Category dropdown -->
      <div class="mb-4">
        <Select
          v-model="selectedCategory"
          :options="categoryOptions"
          option-label="label"
          option-value="value"
          placeholder="All categories"
          class="w-full"
          size="small"
          show-clear
        />
      </div>

      <div v-if="loadingTemplates" class="flex justify-center py-10">
        <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
      </div>

      <div
        v-else-if="filteredTemplates.length === 0"
        class="text-center py-10 text-surface-400 text-sm"
      >
        <i class="pi pi-file text-3xl mb-3 block opacity-40" />
        {{ selectedCategory ? "No templates in this category." : "No templates available." }}
      </div>

      <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-[420px] overflow-y-auto pr-1">
        <button
          v-for="t in filteredTemplates"
          :key="t.id"
          class="text-left p-3 rounded-lg border transition-all w-full"
          :class="
            selectedTemplate?.id === t.id
              ? 'border-primary bg-primary/[0.06] ring-1 ring-primary/30'
              : 'border-surface-200 bg-white hover:border-primary/50 hover:bg-surface-50'
          "
          @click="selectTemplate(t)"
        >
          <div class="flex items-start justify-between gap-2">
            <p class="text-sm font-semibold text-surface-900 m-0 mb-1 leading-snug">{{ t.name }}</p>
            <i
              v-if="selectedTemplate?.id === t.id"
              class="pi pi-check-circle text-primary shrink-0 mt-0.5"
            />
          </div>
          <p v-if="t.description" class="text-xs text-surface-500 m-0 mb-2 line-clamp-2">
            {{ t.description }}
          </p>
          <div class="flex flex-wrap gap-1">
            <span
              v-if="t.requires_policy"
              class="text-[10px] bg-blue-50 text-blue-600 rounded px-1.5 py-0.5 font-medium"
              >Policy required</span
            >
            <span
              v-if="t.show_certificate_holder"
              class="text-[10px] bg-surface-100 text-surface-600 rounded px-1.5 py-0.5 font-medium"
              >Cert holder</span
            >
            <span
              v-if="t.show_named_insured"
              class="text-[10px] bg-surface-100 text-surface-600 rounded px-1.5 py-0.5 font-medium"
              >Named insured</span
            >
          </div>
        </button>
      </div>
    </div>

    <!-- ── Step 2: Configure ────────────────────────────────────────── -->
    <div v-else-if="step === 2" class="p-5 space-y-5">
      <!-- Selected template info banner -->
      <div
        class="flex items-center justify-between bg-surface-50 border border-surface-200 rounded-lg px-3 py-2.5"
      >
        <div>
          <p class="text-xs text-surface-500 m-0">Template</p>
          <p class="text-sm font-semibold text-surface-900 m-0">{{ selectedTemplate?.name }}</p>
        </div>
        <Button label="Change" size="small" severity="secondary" text @click="step = 1" />
      </div>

      <!-- Policy selection (required or optional) -->
      <div v-if="policies.length">
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Policy
          <span v-if="selectedTemplate?.requires_policy" class="text-red-500">*</span>
          <span v-else class="text-surface-400 font-normal normal-case tracking-normal ml-1"
            >(optional)</span
          >
        </label>
        <Select
          v-model="selectedPolicyId"
          :options="policyOptions"
          option-label="label"
          option-value="value"
          :placeholder="
            selectedTemplate?.requires_policy
              ? 'Select a policy...'
              : 'Assign to a policy (optional)...'
          "
          class="w-full"
          size="small"
          show-clear
        >
          <template #option="{ option }">
            <div class="flex flex-col gap-0.5 py-0.5">
              <span class="text-sm font-semibold text-surface-900">{{ option.label }}</span>
              <span class="text-xs text-surface-500">
                {{ option.start_date ? formatDate(option.start_date) : "—" }}
                &nbsp;→&nbsp;
                {{ option.expiry_date ? formatDate(option.expiry_date) : "—" }}
              </span>
            </div>
          </template>
          <template #value="{ value }">
            <template v-if="value !== null && value !== undefined">
              <span v-for="opt in policyOptions" :key="opt.value">
                <template v-if="opt.value === value">
                  {{ opt.label }}
                  <span class="text-surface-500 font-normal">
                    &nbsp;({{ opt.start_date ? formatDate(opt.start_date) : "—" }} →
                    {{ opt.expiry_date ? formatDate(opt.expiry_date) : "—" }})
                  </span>
                </template>
              </span>
            </template>
            <template v-else>
              <span class="text-surface-400">{{
                selectedTemplate?.requires_policy
                  ? "Select a policy..."
                  : "Assign to a policy (optional)..."
              }}</span>
            </template>
          </template>
        </Select>
      </div>

      <!-- Certificate Holder -->
      <div v-if="selectedTemplate?.show_certificate_holder">
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Certificate Holder
        </label>
        <ContactSelector v-model="certHolder" placeholder="Search certificate holder..." />
      </div>

      <!-- Named Insured -->
      <div v-if="selectedTemplate?.show_named_insured">
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Named Insured
        </label>
        <ContactSelector v-model="namedInsured" placeholder="Search named insured..." />
      </div>

      <!-- Vehicle Picker (auto binder / selected-vehicle templates) -->
      <div v-if="needsVehiclePicker">
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Select Vehicle{{ vehicleSlotCount > 1 ? "s" : "" }}
          <span class="text-red-500">*</span>
          <span
            v-if="vehicleSlotCount > 1"
            class="text-surface-400 font-normal normal-case tracking-normal ml-1"
          >
            (up to {{ vehicleSlotCount }}; order determines slot #)
          </span>
        </label>

        <div v-if="!selectedPolicyId" class="text-sm text-surface-400 italic">
          Select a policy above to see vehicles.
        </div>

        <div v-else-if="loadingVehicles" class="flex items-center gap-2 text-sm text-surface-500">
          <i class="pi pi-spin pi-spinner" /> Loading vehicles...
        </div>

        <div v-else-if="policyVehicles.length === 0" class="text-sm text-surface-400 italic">
          No vehicles found for this policy. Check the auto coverage page.
        </div>

        <div v-else class="space-y-1.5">
          <button
            v-for="(v, idx) in policyVehicles"
            :key="v.id ?? idx"
            type="button"
            class="w-full flex items-center gap-3 px-3 py-2 rounded-lg border transition-all text-left"
            :class="
              selectedVehicleOrder.includes(idx)
                ? 'border-primary bg-primary/[0.06] ring-1 ring-primary/30'
                : selectedVehicleOrder.length >= vehicleSlotCount
                  ? 'border-surface-200 bg-surface-50 opacity-50 cursor-not-allowed'
                  : 'border-surface-200 bg-white hover:border-primary/50 hover:bg-surface-50'
            "
            :disabled="
              selectedVehicleOrder.length >= vehicleSlotCount && !selectedVehicleOrder.includes(idx)
            "
            @click="toggleVehicle(idx)"
          >
            <!-- Slot badge -->
            <span
              v-if="selectedVehicleOrder.includes(idx)"
              class="shrink-0 w-6 h-6 rounded-full bg-primary text-white text-[11px] font-bold flex items-center justify-center"
            >
              {{ selectedVehicleOrder.indexOf(idx) + 1 }}
            </span>
            <span
              v-else
              class="shrink-0 w-6 h-6 rounded-full border-2 border-surface-300 flex items-center justify-center"
            />
            <!-- Vehicle info -->
            <div class="min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0">
                {{ [v.year, v.make, v.model].filter(Boolean).join(" ") || "Unknown vehicle" }}
              </p>
              <p class="text-xs text-surface-500 m-0">
                {{ v.vin || "No VIN" }}
                <span v-if="v.ownership" class="ml-2 capitalize">· {{ v.ownership }}</span>
              </p>
            </div>
            <i v-if="selectedVehicleOrder.includes(idx)" class="pi pi-check text-primary ml-auto" />
          </button>
          <p v-if="selectedVehicleOrder.length > 0" class="text-xs text-surface-400 m-0 pt-1">
            Selected:
            {{ selectedVehicleOrder.map((i) => vehicleLabel(policyVehicles[i])).join("  ·  ") }}
          </p>
        </div>
      </div>

      <!-- Custom fields (resolved after fetching template detail) -->
      <div v-if="loadingDetail" class="flex items-center gap-2 text-sm text-surface-500">
        <i class="pi pi-spin pi-spinner" /> Loading template fields...
      </div>
      <template v-else-if="customFields.length > 0">
        <div v-for="field in customFields" :key="field.name">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            {{ field.label || formatFieldLabel(field.name) }}
          </label>
          <!-- Checkbox -->
          <div v-if="field.field_type === 'checkbox'" class="flex items-center gap-2 h-8">
            <Checkbox
              v-model="customValues[field.name]"
              :binary="true"
              :input-id="`cf-${field.name}`"
            />
            <label :for="`cf-${field.name}`" class="text-sm text-surface-700 cursor-pointer"
              >Yes</label
            >
          </div>
          <!-- Radio -->
          <div v-else-if="field.field_type === 'radio'" class="flex flex-wrap gap-3 pt-1">
            <div v-for="opt in field.options ?? []" :key="opt" class="flex items-center gap-1.5">
              <RadioButton
                :inputId="`cf-${field.name}-${opt}`"
                v-model="customValues[field.name]"
                :value="opt"
              />
              <label
                :for="`cf-${field.name}-${opt}`"
                class="text-sm text-surface-700 cursor-pointer"
                >{{ opt }}</label
              >
            </div>
            <span v-if="!field.options?.length" class="text-xs text-surface-400 italic"
              >No options defined for this field.</span
            >
          </div>
          <!-- Date -->
          <InputText
            v-else-if="field.field_type === 'date'"
            v-model="customValues[field.name] as string"
            type="date"
            class="w-full"
            size="small"
          />
          <!-- Text (default) -->
          <InputText
            v-else
            v-model="customValues[field.name] as string"
            class="w-full"
            size="small"
          />
        </div>
      </template>

      <!-- Activity Note -->
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Note
          <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
            >(optional)</span
          >
        </label>
        <Textarea
          v-model="activityNote"
          rows="2"
          class="w-full"
          size="small"
          placeholder="Add a note for this generated document..."
          auto-resize
        />
      </div>

      <!-- Error -->
      <p v-if="errorMessage" class="text-xs text-red-500 m-0 flex items-center gap-1">
        <i class="pi pi-exclamation-circle" />
        {{ errorMessage }}
      </p>
    </div>

    <!-- ── Footer ───────────────────────────────────────────────────── -->
    <template #footer>
      <!-- Post-generation: Done or Send Email -->
      <div v-if="generatedDoc" class="flex items-center justify-between gap-3 w-full min-w-0">
        <div class="flex items-center gap-2 text-sm text-surface-700 min-w-0">
          <i class="pi pi-check-circle text-emerald-600 shrink-0" />
          <span class="font-semibold truncate" :title="generatedDoc.filename">{{
            generatedDoc.filename
          }}</span>
          <span class="shrink-0">is ready.</span>
        </div>
        <div class="flex gap-2 shrink-0">
          <Button label="Done" severity="secondary" size="small" text @click="visible = false" />
          <Button
            label="Send Email"
            icon="pi pi-envelope"
            size="small"
            @click="
              emit('send-email', generatedDoc!);
              visible = false;
            "
          />
        </div>
      </div>

      <!-- Normal flow footer -->
      <div v-else class="flex items-center justify-between w-full">
        <!-- Back arrow (step 2 only) -->
        <Button
          v-if="step === 2"
          label="Back"
          icon="pi pi-arrow-left"
          severity="secondary"
          size="small"
          text
          @click="step = 1"
        />
        <span v-else />

        <div class="flex gap-2">
          <Button label="Cancel" severity="secondary" size="small" text @click="visible = false" />
          <!-- Step 1: Continue -->
          <Button
            v-if="step === 1"
            label="Continue"
            icon="pi pi-arrow-right"
            icon-pos="right"
            size="small"
            :disabled="!selectedTemplate"
            @click="goToStep2"
          />
          <!-- Step 2: Generate -->
          <Button
            v-else
            label="Generate Document"
            icon="pi pi-file-export"
            size="small"
            :loading="generating"
            :disabled="!canGenerate || generating"
            @click="generate"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import {
  templateApi,
  isAccountDocumentTemplate,
  type DocumentTemplate,
  type CustomFieldDef,
} from "@/services/templateApi";
import type { Policy } from "@/services/clientsApi";
import type { AdditionalInterest } from "@/services/contactsApi";
import { autoCoverageApi, type OntarioVehicle } from "@/services/coverageApi";
import { fmtDate as formatDate } from "@/utils/datetime";
import ContactSelector from "@/components/contacts/ContactSelector.vue";

// ─── Props / Emits ────────────────────────────────────────────────────────────

interface Props {
  clientCode: string;
  policies?: Policy[];
  preselectedPolicyId?: number | null;
}

const props = withDefaults(defineProps<Props>(), {
  policies: () => [],
});

const emit = defineEmits<{
  (e: "generated"): void;
  (e: "send-email", doc: { id: number; filename: string }): void;
}>();

const visible = defineModel<boolean>({ default: false });

// ─── State ────────────────────────────────────────────────────────────────────

const toast = useToast();
const step = ref<1 | 2>(1);

// Step 1
const selectedCategory = ref<string | null>(null);
const templates = ref<DocumentTemplate[]>([]);
const loadingTemplates = ref(false);
const selectedTemplate = ref<DocumentTemplate | null>(null);

// Step 2
const loadingDetail = ref(false);
const customFields = ref<CustomFieldDef[]>([]);
const customValues = ref<Record<string, string | boolean>>({});
const selectedPolicyId = ref<number | null>(null);
const certHolder = ref<AdditionalInterest | null>(null);
const namedInsured = ref<AdditionalInterest | null>(null);
const activityNote = ref("");
const generating = ref(false);
const errorMessage = ref("");

// Vehicle picker state
const needsVehiclePicker = ref(false);
const vehicleSlotCount = ref(0); // max N in auto_vehicle_selected_N
const policyVehicles = ref<OntarioVehicle[]>([]);
const loadingVehicles = ref(false);
// Ordered selection: selectedVehicleOrder[i] = index into policyVehicles
const selectedVehicleOrder = ref<number[]>([]);

// Post-generation state
const generatedDoc = ref<{ id: number; filename: string } | null>(null);

// ─── Computed ─────────────────────────────────────────────────────────────────

const categoryOptions = computed(() => {
  const cats = [...new Set(templates.value.map((t) => t.category ?? "Other"))].sort();
  return cats.map((c) => ({ label: c, value: c }));
});

const filteredTemplates = computed(() => {
  return templates.value.filter(
    (t) =>
      (props.policies.length > 0 || isAccountDocumentTemplate(t)) &&
      (!selectedCategory.value || (t.category ?? "Other") === selectedCategory.value),
  );
});

const policyOptions = computed(() => {
  const keyword = selectedTemplate.value?.policy_type?.toLowerCase() ?? null;
  return [...props.policies]
    .filter((p) => !keyword || (p.line_of_business?.toLowerCase().includes(keyword) ?? false))
    .sort((a, b) => {
      // Newest first by start_date
      if (!a.start_date && !b.start_date) return 0;
      if (!a.start_date) return 1;
      if (!b.start_date) return -1;
      return a.start_date < b.start_date ? 1 : a.start_date > b.start_date ? -1 : 0;
    })
    .map((p) => ({
      value: p.id,
      label: `${p.policy_number}${p.insurance_company ? " — " + p.insurance_company : ""}${
        p.line_of_business ? " · " + p.line_of_business : ""
      }`,
      start_date: p.start_date,
      expiry_date: p.expiry_date,
    }));
});

const canGenerate = computed(() => {
  if (!selectedTemplate.value) return false;
  if (selectedTemplate.value.requires_policy && !selectedPolicyId.value) return false;
  // If this template needs vehicle selection, at least one must be chosen
  if (needsVehiclePicker.value && selectedVehicleOrder.value.length === 0) return false;
  return true;
});

// ─── Lifecycle ────────────────────────────────────────────────────────────────

watch(visible, (open) => {
  if (open && templates.value.length === 0) loadTemplates();
});

// ─── Methods ─────────────────────────────────────────────────────────────────

async function loadTemplates() {
  loadingTemplates.value = true;
  try {
    templates.value = await templateApi.list({ is_active: true });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load templates.",
      life: 4000,
    });
  } finally {
    loadingTemplates.value = false;
  }
}

function selectTemplate(t: DocumentTemplate) {
  selectedTemplate.value = t;
}

// When policy changes, reload vehicles if this template needs a picker
watch(selectedPolicyId, (pid) => {
  selectedVehicleOrder.value = [];
  if (needsVehiclePicker.value && pid) {
    loadPolicyVehicles(pid);
  } else {
    policyVehicles.value = [];
  }
});

async function loadPolicyVehicles(policyId: number) {
  loadingVehicles.value = true;
  try {
    const res = await autoCoverageApi.getByPolicy(policyId);
    policyVehicles.value = res.data?.vehicles ?? [];
  } catch {
    policyVehicles.value = [];
  } finally {
    loadingVehicles.value = false;
  }
}

function vehicleLabel(v: OntarioVehicle): string {
  return [v.year, v.make, v.model].filter(Boolean).join(" ") + (v.vin ? ` — ${v.vin}` : "");
}

function toggleVehicle(idx: number) {
  const pos = selectedVehicleOrder.value.indexOf(idx);
  if (pos === -1) {
    if (selectedVehicleOrder.value.length < vehicleSlotCount.value) {
      selectedVehicleOrder.value.push(idx);
    }
  } else {
    selectedVehicleOrder.value.splice(pos, 1);
  }
}

async function goToStep2() {
  if (!selectedTemplate.value) return;
  step.value = 2;
  errorMessage.value = "";
  selectedPolicyId.value = props.preselectedPolicyId ?? null;
  certHolder.value = null;
  namedInsured.value = null;
  customValues.value = {};
  activityNote.value = "";
  needsVehiclePicker.value = false;
  vehicleSlotCount.value = 0;
  policyVehicles.value = [];
  selectedVehicleOrder.value = [];

  // Fetch full template to get custom_fields and detect vehicle-selected mappings
  loadingDetail.value = true;
  try {
    const detail = await templateApi.get(selectedTemplate.value.id);
    if (!props.policies.length && !isAccountDocumentTemplate(detail)) {
      selectedTemplate.value = null;
      errorMessage.value =
        "This template uses policy fields. Generate policy documents from the policy or quote workspace.";
      return;
    }
    customFields.value = detail.field_mappings?.custom_fields ?? [];
    // Pre-fill default values
    for (const f of customFields.value) {
      if (f.default_value !== null && f.default_value !== undefined) {
        customValues.value[f.name] = f.default_value as string | boolean;
      } else {
        if (f.field_type === "checkbox") {
          customValues.value[f.name] = false;
        } else {
          customValues.value[f.name] = ""; // text, date, radio all start as empty string
        }
      }
    }
    // Detect how many auto_vehicle_selected_N slots are used
    const dbFields = detail.field_mappings?.database_fields ?? [];
    const selectedSlots = dbFields
      .map((f) => f.source_table)
      .filter((t) => t?.startsWith("auto_vehicle_selected_"))
      .map((t) => parseInt(t.split("_").at(-1) ?? "0", 10));
    if (selectedSlots.length > 0) {
      needsVehiclePicker.value = true;
      vehicleSlotCount.value = Math.max(...selectedSlots);
      // If a policy was pre-selected, kick off vehicle load now
      if (selectedPolicyId.value) {
        loadPolicyVehicles(selectedPolicyId.value);
      }
    }
  } catch {
    // Non-fatal: proceed without custom fields
    customFields.value = [];
  } finally {
    loadingDetail.value = false;
  }
}

async function generate() {
  if (!selectedTemplate.value || !canGenerate.value) return;
  errorMessage.value = "";
  generating.value = true;
  try {
    const generatePayload: import("@/services/templateApi").GeneratePayload = {
      client_code: props.clientCode,
      policy_id: selectedPolicyId.value ?? null,
      custom_values: customValues.value,
      certificate_holder: certHolder.value ? { id: certHolder.value.id } : null,
      named_insured: namedInsured.value ? { id: namedInsured.value.id } : null,
      ...(activityNote.value.trim()
        ? {
            activity_params: {
              description: activityNote.value.trim(),
              status: "closed",
              priority: "low",
            },
          }
        : {}),
      ...(selectedVehicleOrder.value.length > 0
        ? { selected_vehicle_indices: selectedVehicleOrder.value }
        : {}),
    };
    const doc = await templateApi.generate(selectedTemplate.value.id, generatePayload);

    generatedDoc.value = { id: doc.id, filename: doc.filename };
    emit("generated");
    // Don't auto-close — show Send Email option in footer
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error;
    errorMessage.value = msg ?? "Document generation failed. Please try again.";
  } finally {
    generating.value = false;
  }
}

function formatFieldLabel(name: string): string {
  return name.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function reset() {
  step.value = 1;
  selectedCategory.value = null;
  selectedTemplate.value = null;
  customFields.value = [];
  customValues.value = {};
  selectedPolicyId.value = null;
  certHolder.value = null;
  namedInsured.value = null;
  activityNote.value = "";
  errorMessage.value = "";
  generating.value = false;
  generatedDoc.value = null;
  needsVehiclePicker.value = false;
  vehicleSlotCount.value = 0;
  policyVehicles.value = [];
  selectedVehicleOrder.value = [];
}
</script>
