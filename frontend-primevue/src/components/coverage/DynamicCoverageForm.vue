<template>
  <div>
    <!-- Loading -->
    <div v-if="loading" class="flex justify-center py-10">
      <ProgressSpinner style="width: 40px; height: 40px" />
    </div>

    <template v-else-if="schema">
      <!-- Optional insurance company selector -->
      <Card v-if="showInsurer" class="mb-4">
        <template #content>
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >
                Insurance Company
              </label>
              <AutoComplete
                v-model="selectedInsurer"
                :suggestions="insurerSuggestions"
                option-label="name"
                placeholder="Search insurer…"
                class="w-full"
                @complete="searchInsurers"
              />
            </div>
          </div>
        </template>
      </Card>

      <!-- ── TABS mode ──────────────────────────────────────────────────────── -->
      <template v-if="layoutMode === 'tabs'">
        <Tabs :value="activeTab" @update:value="activeTab = $event as number">
          <TabList>
            <Tab v-for="(section, idx) in schema.sections" :key="section.key" :value="idx">
              {{ section.label || `Section ${idx + 1}` }}
            </Tab>
          </TabList>
          <TabPanels>
            <TabPanel
              v-for="(section, idx) in schema.sections"
              :key="section.key"
              :value="idx"
              class="pt-4"
            >
              <DynamicCoverageSection
                :section="section"
                :section-data="getSectionData(section.key)"
                @update:section-data="onSectionUpdate(section.key, $event)"
              />
            </TabPanel>
          </TabPanels>
        </Tabs>
        <!-- Save bar -->
        <div class="flex justify-end gap-2 mt-4">
          <Button label="Reset" severity="secondary" :disabled="saving" @click="reset" />
          <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
        </div>
      </template>

      <!-- ── PAGES mode ─────────────────────────────────────────────────────── -->
      <template v-else-if="layoutMode === 'pages'">
        <!-- Step indicator -->
        <div class="flex items-center gap-1 mb-5 overflow-x-auto pb-1">
          <template v-for="(page, idx) in pages" :key="idx">
            <button
              type="button"
              :class="[
                'flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors whitespace-nowrap',
                currentPage === idx
                  ? 'bg-primary text-white'
                  : completedPages.has(idx)
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-surface-100 text-surface-400',
              ]"
              @click="goToPage(idx)"
            >
              <span
                :class="[
                  'w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold shrink-0',
                  currentPage === idx ? 'bg-white/20' : '',
                ]"
                >{{ idx + 1 }}</span
              >
              <span>{{ page.label }}</span>
              <i
                v-if="completedPages.has(idx) && currentPage !== idx"
                class="pi pi-check text-xs"
              />
            </button>
            <div v-if="idx < pages.length - 1" class="h-px flex-1 min-w-4 bg-surface-200" />
          </template>
        </div>

        <!-- Current page sections -->
        <div class="flex flex-col gap-3">
          <DynamicCoverageSection
            v-for="section in currentPageSections"
            :key="section.key"
            :section="section"
            :section-data="getSectionData(section.key)"
            @update:section-data="onSectionUpdate(section.key, $event)"
          />
        </div>

        <!-- Page navigation -->
        <div class="flex items-center justify-between mt-4">
          <Button
            label="Previous"
            icon="pi pi-arrow-left"
            severity="secondary"
            :disabled="currentPage === 0"
            @click="currentPage--"
          />
          <span class="text-xs text-surface-400"
            >Page {{ currentPage + 1 }} of {{ pages.length }}</span
          >
          <template v-if="currentPage < pages.length - 1">
            <Button label="Next" icon="pi pi-arrow-right" icon-pos="right" @click="advancePage" />
          </template>
          <template v-else>
            <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
          </template>
        </div>
      </template>

      <!-- ── SECTIONS mode (default) ────────────────────────────────────────── -->
      <template v-else>
        <div class="flex flex-col gap-3">
          <DynamicCoverageSection
            v-for="section in schema.sections"
            :key="section.key"
            :section="section"
            :section-data="getSectionData(section.key)"
            @update:section-data="onSectionUpdate(section.key, $event)"
          />
        </div>
        <!-- Save bar -->
        <div class="flex justify-end gap-2 mt-4">
          <Button label="Reset" severity="secondary" :disabled="saving" @click="reset" />
          <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
        </div>
      </template>
    </template>

    <div v-else class="text-sm text-surface-400 py-4">Coverage schema not found.</div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { getPolicyCoverage, upsertPolicyCoverage } from "@/services/coverageSchemaApi";
import type { CoverageSchemaRecord, CoverageSectionDef } from "@/services/coverageSchemaApi";
import DynamicCoverageSection from "./DynamicCoverageSection.vue";
import { api } from "@/services/api";

// ─── Props ────────────────────────────────────────────────────────────────────

const props = withDefaults(
  defineProps<{
    policyId: number;
    schemaSlug: string;
    /** Show insurance company selector at the top */
    showInsurer?: boolean;
  }>(),
  { showInsurer: false },
);

const emit = defineEmits<{
  saved: [formData: Record<string, unknown>];
}>();

const toast = useToast();

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(true);
const saving = ref(false);
const schema = ref<CoverageSchemaRecord | null>(null);
/** Flat map: section_key → { field_key: value } */
const formData = reactive<Record<string, Record<string, unknown>>>({});
const originalJson = ref("");

const selectedInsurer = ref<{ id: number; name: string } | null>(null);
const insurerSuggestions = ref<Array<{ id: number; name: string }>>([]);

// ─── Layout helpers ───────────────────────────────────────────────────────────

const layoutMode = computed(() => schema.value?.layout_mode ?? "sections");

// Tabs
const activeTab = ref(0);

// Pages — group sections by their `page` number (1-based); sections with no
// page number or page === 1 fall onto page 1.
interface PageGroup {
  label: string;
  sections: CoverageSectionDef[];
}

const pages = computed<PageGroup[]>(() => {
  if (!schema.value) return [];
  const map = new Map<number, CoverageSectionDef[]>();
  for (const section of schema.value.sections) {
    const p = section.page ?? 1;
    if (!map.has(p)) map.set(p, []);
    map.get(p)!.push(section);
  }
  // Sort by page number and build labels
  return [...map.entries()]
    .sort(([a], [b]) => a - b)
    .map(([pageNum, sections]) => ({
      label: `Page ${pageNum}`,
      sections,
    }));
});

const currentPage = ref(0);
const completedPages = ref(new Set<number>());

const currentPageSections = computed<CoverageSectionDef[]>(
  () => pages.value[currentPage.value]?.sections ?? [],
);

function goToPage(idx: number) {
  if (idx < currentPage.value || completedPages.value.has(idx - 1) || idx === 0) {
    currentPage.value = idx;
  }
}

function advancePage() {
  completedPages.value.add(currentPage.value);
  currentPage.value++;
}

// Reset pagination when schema changes
watch(schema, () => {
  currentPage.value = 0;
  completedPages.value = new Set();
  activeTab.value = 0;
});

// ─── Load ─────────────────────────────────────────────────────────────────────

async function load() {
  loading.value = true;
  try {
    const listRes = await api.get("/coverage-schemas", { params: { active_only: "false" } });
    const found = (listRes.data.data as CoverageSchemaRecord[]).find(
      (s) => s.slug === props.schemaSlug,
    );
    if (!found) throw new Error("Schema not found");
    schema.value = found;

    for (const sec of found.sections) {
      if (!formData[sec.key]) formData[sec.key] = {};
    }

    const existing = await getPolicyCoverage(props.policyId, props.schemaSlug);
    if (existing) {
      const saved = existing.form_data as Record<string, unknown>;
      for (const sec of found.sections) {
        const secSaved = saved[sec.key];
        if (secSaved && typeof secSaved === "object") {
          formData[sec.key] = { ...(secSaved as Record<string, unknown>) };
        }
      }
      if (existing.insurance_company_id) {
        selectedInsurer.value = { id: existing.insurance_company_id, name: "" };
      }
    }
    originalJson.value = JSON.stringify(formData);
  } catch (err: unknown) {
    const msg = (err as { message?: string })?.message ?? "Failed to load coverage data";
    if (msg !== "Schema not found") {
      toast.add({ severity: "error", summary: "Error", detail: msg, life: 5000 });
    }
  } finally {
    loading.value = false;
  }
}

onMounted(load);
watch(() => [props.policyId, props.schemaSlug], load);

// ─── Section helpers ──────────────────────────────────────────────────────────

function getSectionData(sectionKey: string): Record<string, unknown> {
  return formData[sectionKey] ?? {};
}

function onSectionUpdate(sectionKey: string, data: Record<string, unknown>) {
  formData[sectionKey] = data;
}

// ─── Insurer autocomplete ─────────────────────────────────────────────────────

async function searchInsurers(event: { query: string }) {
  try {
    const res = await api.get("/insurance-companies", {
      params: { search: event.query, per_page: 20 },
    });
    insurerSuggestions.value = (res.data.data ?? res.data).map(
      (c: { id: number; name: string }) => ({ id: c.id, name: c.name }),
    );
  } catch {
    insurerSuggestions.value = [];
  }
}

// ─── Save / Reset ─────────────────────────────────────────────────────────────

async function save() {
  saving.value = true;
  try {
    const nested: Record<string, unknown> = {};
    for (const key of Object.keys(formData)) {
      nested[key] = { ...formData[key] };
    }
    await upsertPolicyCoverage(props.policyId, props.schemaSlug, {
      form_data: nested,
      insurance_company_id: selectedInsurer.value?.id ?? null,
    });
    originalJson.value = JSON.stringify(formData);
    toast.add({ severity: "success", summary: "Saved", detail: "Coverage data saved", life: 3000 });
    emit("saved", nested);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to save coverage data",
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
}

function reset() {
  const original = JSON.parse(originalJson.value) as Record<string, Record<string, unknown>>;
  for (const key of Object.keys(formData)) {
    formData[key] = original[key] ?? {};
  }
}
</script>
