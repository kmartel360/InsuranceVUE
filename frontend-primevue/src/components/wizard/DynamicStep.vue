<template>
  <div>
    <div v-if="stepConfig.name" class="mb-4">
      <h3 class="text-xl font-semibold text-surface-900 m-0">{{ stepConfig.name }}</h3>
      <p v-if="stepConfig.description" class="text-sm text-surface-500 m-0 mt-1">
        {{ stepConfig.description }}
      </p>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex justify-center py-8">
      <ProgressSpinner style="width: 40px; height: 40px" />
    </div>

    <!-- Empty state -->
    <div
      v-else-if="sections.length === 0"
      class="text-center py-10 text-sm text-surface-400 border border-dashed border-surface-200 rounded-lg"
    >
      No forms configured for this step.
    </div>

    <!-- Sections -->
    <div v-else class="flex flex-col" :class="cardWrap ? 'gap-4' : 'gap-6'">
      <template v-for="(section, index) in sections" :key="section.id">
        <Divider v-if="!cardWrap && index > 0" class="mb-5" />

        <Card v-if="cardWrap" class="detail-card">
          <template v-if="section.name" #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">{{
              section.name
            }}</span>
          </template>
          <template #content>
            <p v-if="section.description" class="text-sm text-surface-500 m-0 mb-3">
              {{ section.description }}
            </p>

            <CoverageStep
              v-if="section.section_type === 'hardcoded_coverage'"
              :modelValue="modelValue"
              :enabled-coverages="enabledCoverages ?? null"
              @update:modelValue="$emit('update:modelValue', $event)"
            />
            <VueformSection
              v-else-if="section.section_type === 'vueform'"
              :field-schema="section.field_schema"
              :modelValue="modelValue"
              @update:modelValue="$emit('update:modelValue', $event)"
            />
            <DynamicForm
              v-else-if="
                ['form', 'form_group', 'textarea', 'checkbox_group'].includes(
                  section.section_type ?? '',
                )
              "
              :schema="section.field_schema"
              :modelValue="modelValue"
              @update:modelValue="$emit('update:modelValue', $event)"
            />
            <DynamicRepeater
              v-else-if="['repeater', 'table'].includes(section.section_type ?? '')"
              :schema="section.field_schema"
              :modelValue="(modelValue as any)[section.code] ?? []"
              @update:modelValue="
                (val) => $emit('update:modelValue', { ...modelValue, [section.code]: val })
              "
            />
            <PropertyLocationsSection
              v-else-if="section.section_type === 'property_locations'"
              :modelValue="locations ?? []"
              @update:modelValue="(val) => $emit('update:locations', val)"
            />
            <Message v-else severity="info" :closable="false">
              Unsupported section type: {{ section.section_type }}
            </Message>
          </template>
        </Card>

        <div v-else>
          <!-- Section heading -->
          <div v-if="section.name" class="mb-4">
            <h4 class="text-base font-semibold text-surface-800 m-0">{{ section.name }}</h4>
            <p v-if="section.description" class="text-sm text-surface-500 m-0 mt-0.5">
              {{ section.description }}
            </p>
          </div>

          <!-- Hardcoded Coverage Component -->
          <CoverageStep
            v-if="section.section_type === 'hardcoded_coverage'"
            :modelValue="modelValue"
            :enabled-coverages="enabledCoverages ?? null"
            @update:modelValue="$emit('update:modelValue', $event)"
          />

          <!-- Vueform Builder-designed form -->
          <VueformSection
            v-else-if="section.section_type === 'vueform'"
            :field-schema="section.field_schema"
            :modelValue="modelValue"
            @update:modelValue="$emit('update:modelValue', $event)"
          />

          <!-- Dynamic Form (form / form_group / textarea / checkbox_group) -->
          <DynamicForm
            v-else-if="
              ['form', 'form_group', 'textarea', 'checkbox_group'].includes(
                section.section_type ?? '',
              )
            "
            :schema="section.field_schema"
            :modelValue="modelValue"
            @update:modelValue="$emit('update:modelValue', $event)"
          />

          <!-- Repeater / Table -->
          <DynamicRepeater
            v-else-if="['repeater', 'table'].includes(section.section_type ?? '')"
            :schema="section.field_schema"
            :modelValue="(modelValue as any)[section.code] ?? []"
            @update:modelValue="
              (val) => $emit('update:modelValue', { ...modelValue, [section.code]: val })
            "
          />

          <!-- Property Locations (repeating PropertyLocationCard list) -->
          <PropertyLocationsSection
            v-else-if="section.section_type === 'property_locations'"
            :modelValue="locations ?? []"
            @update:modelValue="(val) => $emit('update:locations', val)"
          />

          <!-- Unsupported fallback -->
          <Message v-else severity="info" :closable="false">
            Unsupported section type: {{ section.section_type }}
          </Message>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted } from "vue";
import ProgressSpinner from "primevue/progressspinner";
import Divider from "primevue/divider";
import Message from "primevue/message";
import Card from "primevue/card";
import { commercialWizardApi, type FormComponent } from "@/services/commercialWizardApi";
import DynamicForm from "./DynamicForm.vue";
import DynamicRepeater from "./DynamicRepeater.vue";
import CoverageStep from "./CoverageStep.vue";
import VueformSection from "./VueformSection.vue";
import PropertyLocationsSection from "./PropertyLocationsSection.vue";

// ─── Props / emits ──────────────────────────────────────────────────────────

const props = defineProps<{
  modelValue: Record<string, any>;
  stepConfig: {
    id: number;
    name?: string;
    description?: string;
  };
  enabledCoverages?: string[] | null;
  /** When provided, only render components whose IDs appear in this list (in the given order). */
  onlyComponentIds?: number[] | undefined;
  /** Pre-fetched components for this step (from a batched full-config call) —
   * skips this component's own GET /components/<id>/components round-trip. */
  preloadedComponents?: FormComponent[] | undefined;
  /** Frame each section in a bordered Card (matching the detail-page look), instead
   * of the plain full-width wizard-step rendering. Off by default so existing wizard
   * builder/preview/runtime pages are unaffected. */
  cardWrap?: boolean;
  /** Backing array for a 'property_locations' section_type — the only section type
   * that doesn't write into `modelValue`'s flat field-key object (locations are a
   * separate relational table). Harmless no-op for all other section types. */
  locations?: Record<string, any>[] | undefined;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>];
  "update:locations": [value: Record<string, any>[]];
}>();

// ─── State ──────────────────────────────────────────────────────────────────

const sections = ref<FormComponent[]>([]);
const loading = ref(false);

// ─── Load sections ──────────────────────────────────────────────────────────

async function loadSections(): Promise<void> {
  if (!props.stepConfig.id) return;
  loading.value = true;
  try {
    // Pre-fetched by the parent (batched full-config call) — skip the round-trip.
    const rawComponents = props.preloadedComponents
      ? props.preloadedComponents
      : ((await commercialWizardApi.getSectionComponents(props.stepConfig.id)).data.components ??
        []);

    if (rawComponents.length === 0) {
      sections.value = [];
      return;
    }

    const processed = rawComponents.map((raw, idx) => {
      let schema = (raw as any).field_schema;
      if (typeof schema === "string") {
        try {
          schema = JSON.parse(schema);
        } catch {
          schema = { fields: [] };
        }
      }
      if (!schema || typeof schema !== "object") schema = { fields: [] };
      return {
        ...raw,
        field_schema: schema,
        _order: idx,
      } as unknown as FormComponent & { _order: number };
    });

    // If the caller restricts which components to show (and in what order), apply that filter.
    if (props.onlyComponentIds && props.onlyComponentIds.length > 0) {
      const idOrder = props.onlyComponentIds;
      sections.value = idOrder
        .map((id) => processed.find((c) => c.id === id))
        .filter((c): c is FormComponent & { _order: number } => c != null);
    } else {
      sections.value = processed.sort((a, b) => (a as any)._order - (b as any)._order);
    }
  } catch (err) {
    console.error("[DynamicStep] Failed to load sections:", err);
    sections.value = [];
  } finally {
    loading.value = false;
  }
}

watch(() => props.stepConfig.id, loadSections);
watch(() => props.preloadedComponents, loadSections);
onMounted(loadSections);
</script>

<style scoped>
.detail-card :deep(.p-card) {
  border: 1px solid var(--p-surface-200);
  box-shadow: none;
}
</style>
