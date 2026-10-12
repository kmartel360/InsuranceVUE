<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { commercialWizardApi } from "@/services/commercialWizardApi";

const router = useRouter();

const stats = ref({ templates: 0, components: 0, sections: 0, application_types: 0 });
const loading = ref(true);

const loadStats = async () => {
  loading.value = true;
  try {
    const [templatesRes, componentsRes, sectionsRes, appTypesRes] = await Promise.all([
      commercialWizardApi.getTemplates({ per_page: 1 }),
      commercialWizardApi.getComponents({ per_page: 1 }),
      commercialWizardApi.getSections(),
      commercialWizardApi.getCoverageTemplates(),
    ]);
    stats.value = {
      templates: (templatesRes.data as { pagination?: { total?: number } }).pagination?.total ?? 0,
      components: (componentsRes.data as { components?: unknown[] }).components?.length ?? 0,
      sections: (sectionsRes.data.steps ?? []).length,
      application_types: (appTypesRes.data.application_types ?? []).length,
    };
  } catch (err) {
    console.error("Failed to load template management stats", err);
  } finally {
    loading.value = false;
  }
};

interface StatCard {
  label: string;
  value: keyof typeof stats.value;
  icon: string;
  color: string;
  bg: string;
}

const statCards: StatCard[] = [
  {
    label: "Templates",
    value: "templates",
    icon: "pi-file-word",
    color: "text-primary",
    bg: "bg-primary-50",
  },
  {
    label: "Components",
    value: "components",
    icon: "pi-puzzle",
    color: "text-emerald-600",
    bg: "bg-emerald-50",
  },
  {
    label: "Wizard Steps",
    value: "sections",
    icon: "pi-list-check",
    color: "text-amber-600",
    bg: "bg-amber-50",
  },
  {
    label: "Coverage Templates",
    value: "application_types",
    icon: "pi-grid",
    color: "text-sky-600",
    bg: "bg-sky-50",
  },
];

interface NavCard {
  title: string;
  subtitle: string;
  icon: string;
  bg: string;
  iconColor: string;
  to: string;
}

const navCards: NavCard[] = [
  {
    title: "Step Builder",
    subtitle: "Create & arrange form components for wizard steps",
    icon: "pi-pen-to-square",
    bg: "bg-violet-50 hover:bg-violet-100",
    iconColor: "text-violet-600",
    to: "/admin/step-builder",
  },
  {
    title: "Coverage Template Builder",
    subtitle: "Select steps & components for each coverage template",
    icon: "pi-sliders-h",
    bg: "bg-indigo-50 hover:bg-indigo-100",
    iconColor: "text-indigo-600",
    to: "/admin/application-builder",
  },
  {
    title: "Word Templates",
    subtitle: "Upload and manage .docx templates with placeholders",
    icon: "pi-file-word",
    bg: "bg-sky-50 hover:bg-sky-100",
    iconColor: "text-sky-600",
    to: "/admin/templates",
  },
  {
    title: "Document Templates",
    subtitle: "Field-mapped templates for automated document generation",
    icon: "pi-file-edit",
    bg: "bg-emerald-50 hover:bg-emerald-100",
    iconColor: "text-emerald-600",
    to: "/admin/document-templates",
  },
];

onMounted(loadStats);

// Deprecated hardcoded Commercial Coverage V2 section components, kept on disk
// (unused/unimported) purely as a field-layout reference for admins building the
// equivalent dynamic steps/components in Step Builder / Application Builder.
const legacyCoverageComponents = [
  { name: "LiabilityCoverageSection.vue", label: "Liability" },
  { name: "AutomobileLiabilitySection.vue", label: "Automobile Liability" },
  { name: "MultiPerilSection.vue", label: "Multi-Peril" },
  { name: "BusinessInterruptionSection.vue", label: "Business Interruption" },
  { name: "EquipmentBreakdownSection.vue", label: "Equipment Breakdown" },
  { name: "CrimeSection.vue", label: "Crime" },
  { name: "CyberSection.vue", label: "Cyber" },
  { name: "LegalSection.vue", label: "Legal" },
  { name: "CustomCoveragesSection.vue", label: "Additional / Custom Coverages" },
];
</script>

<template>
  <div class="space-y-6">
    <!-- Page header -->
    <div>
      <h2 class="text-2xl font-bold text-surface-900 m-0">Template Management</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Manage wizard steps, form components, and document templates
      </p>
    </div>

    <!-- Stats row -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div
        v-for="card in statCards"
        :key="card.label"
        class="bg-white rounded-xl border border-surface-200 p-4 shadow-sm"
      >
        <div class="flex items-center gap-3">
          <div :class="['w-10 h-10 rounded-lg flex items-center justify-center shrink-0', card.bg]">
            <i :class="['pi text-lg', card.icon, card.color]" />
          </div>
          <div>
            <p class="text-xs uppercase tracking-wide text-surface-400 m-0">{{ card.label }}</p>
            <p v-if="loading" class="m-0 mt-0.5">
              <Skeleton width="40px" height="24px" />
            </p>
            <p v-else :class="['text-2xl font-bold m-0 mt-0.5', card.color]">
              {{ stats[card.value] }}
            </p>
          </div>
        </div>
      </div>
    </div>

    <!-- Navigation cards -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <button
        v-for="nav in navCards"
        :key="nav.to"
        :class="[
          'flex items-center gap-4 p-5 rounded-xl border border-surface-200 text-left transition-colors cursor-pointer group',
          nav.bg,
        ]"
        @click="router.push(nav.to)"
      >
        <div
          :class="[
            'w-12 h-12 rounded-xl flex items-center justify-center shrink-0 bg-white shadow-sm',
          ]"
        >
          <i :class="['pi text-2xl', nav.icon, nav.iconColor]" />
        </div>
        <div class="min-w-0">
          <p class="text-sm font-semibold text-surface-900 m-0">{{ nav.title }}</p>
          <p class="text-xs text-surface-500 m-0 mt-0.5">{{ nav.subtitle }}</p>
        </div>
        <i
          class="pi pi-chevron-right text-surface-400 ml-auto shrink-0 group-hover:text-surface-700 transition-colors"
        />
      </button>
    </div>

    <!-- Legacy reference components -->
    <Card class="detail-card">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Legacy Commercial Coverage Layouts</span
        >
        <span class="text-xs text-surface-400 font-normal ml-2"
          >reference only &mdash; not used by any live page</span
        >
      </template>
      <template #content>
        <p class="text-sm text-surface-500 m-0 mb-3">
          Commercial Coverage V2 now renders every tab dynamically from
          Step Builder / Application Builder configuration. These original
          hardcoded Vue components remain on disk (unimported) purely as a
          field-layout reference when configuring the equivalent dynamic
          sections for a Coverage Template.
        </p>
        <div class="flex flex-col divide-y divide-surface-200 rounded-lg border border-surface-200">
          <div
            v-for="c in legacyCoverageComponents"
            :key="c.name"
            class="flex items-center justify-between gap-3 px-3 py-2"
          >
            <span class="text-sm text-surface-700">{{ c.label }}</span>
            <span class="text-xs text-surface-400"
              >modules/commercial-coverage-v2/components/{{ c.name }}</span
            >
          </div>
        </div>
      </template>
    </Card>
  </div>
</template>

