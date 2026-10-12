<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { commercialApplicationsApi } from "@/services/commercialApplicationsApi";
import { commercialWizardApi, type SectionConfigStep, type FormComponent } from "@/services/commercialWizardApi";
import { commappSignoffsApi, type CommAppSignOff } from "@/services/commappSignoffsApi";
import { formatDate } from "@/utils/formatters";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const clientCode = route.params.clientCode as string;
const applicationId = Number(route.params.id);

interface Application {
  id: number;
  status: string;
  application_type_id: number;
  application_type: string;
  form_data: Record<string, any>;
  generated_document_id: number | null;
  created_at: string;
  updated_at: string;
}

const app = ref<Application | null>(null);
const wizardSteps = ref<SectionConfigStep[]>([]);
// Map step_id → components loaded for that step
const stepComponents = ref<Map<number, FormComponent[]>>(new Map());
const allSignoffs = ref<CommAppSignOff[]>([]);
const loading = ref(false);
const generating = ref(false);
const deleting = ref(false);

const formData = computed(() => app.value?.form_data ?? {});

const selectedSignoffs = computed(() =>
  (formData.value.selected_signoffs ?? [] as number[]).map(
    (id: number) => allSignoffs.value.find((s) => s.id === id),
  ).filter(Boolean) as CommAppSignOff[],
);

const statusSeverity = computed(() => {
  const map: Record<string, "secondary" | "info" | "success"> = { draft: "secondary", completed: "success", submitted: "info" };
  return map[app.value?.status ?? "draft"] ?? "secondary";
});

function fieldLabel(field: { label?: string; key?: string; name?: string }): string {
  return field.label || field.key || field.name || "—";
}

function displayValue(val: unknown): string {
  if (val === null || val === undefined || val === "") return "—";
  if (typeof val === "boolean") return val ? "Yes" : "No";
  if (Array.isArray(val)) return val.length ? val.join(", ") : "—";
  return String(val);
}

// Build a flat list of { label, value } for a step's visible fields
function stepFieldRows(step: SectionConfigStep): { label: string; value: string }[] {
  const rows: { label: string; value: string }[] = [];
  const components = step.components
    .map((id) => (stepComponents.value.get(step.step_id) ?? []).find((c) => c.id === id))
    .filter(Boolean) as FormComponent[];

  for (const comp of components) {
    const fields = comp.field_schema?.fields ?? comp.field_schema?.columns ?? [];
    for (const field of fields) {
      const key = (field as any).key || (field as any).name;
      if (!key) continue;
      rows.push({ label: fieldLabel(field as any), value: displayValue(formData.value[key]) });
    }
  }
  return rows;
}

async function load() {
  loading.value = true;
  try {
    const [{ data: appData }, signoffsResult] = await Promise.all([
      commercialApplicationsApi.get(applicationId),
      commappSignoffsApi.list(true),
    ]);
    app.value = appData as any;
    allSignoffs.value = signoffsResult.data;

    if (!appData.application_type_id) return;

    const { data: appType } = await commercialWizardApi.getCoverageTemplate(appData.application_type_id);
    wizardSteps.value = appType.section_config?.steps ?? [];

    // Load components for each step in parallel
    await Promise.all(
      wizardSteps.value.map(async (step) => {
        try {
          const { data } = await commercialWizardApi.getSectionComponents(step.step_id);
          stepComponents.value.set(step.step_id, (data.components ?? []) as FormComponent[]);
        } catch {
          stepComponents.value.set(step.step_id, []);
        }
      }),
    );
  } finally {
    loading.value = false;
  }
}

async function generate() {
  if (!app.value) return;
  generating.value = true;
  try {
    await commercialApplicationsApi.generate(applicationId);
    toast.add({ severity: "success", summary: "Generated", detail: "Document generated successfully.", life: 4000 });
    await load();
  } catch (e: any) {
    toast.add({ severity: "error", summary: "Generation failed", detail: e?.response?.data?.error ?? "Unknown error", life: 6000 });
  } finally {
    generating.value = false;
  }
}

async function downloadDoc() {
  if (!app.value?.generated_document_id) return;
  try {
    const response = await commercialApplicationsApi.download(applicationId);
    const blob = response.data;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `application_${applicationId}.docx`;
    a.click();
    URL.revokeObjectURL(url);
  } catch {
    toast.add({ severity: "error", summary: "Download failed", life: 3000 });
  }
}

function confirmDelete() {
  confirm.require({
    message: "Delete this application? This cannot be undone.",
    header: "Delete Application",
    icon: "pi pi-trash",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Delete", severity: "danger" },
    accept: async () => {
      deleting.value = true;
      try {
        await commercialApplicationsApi.del(applicationId);
        router.push(`/accounts/${clientCode}`);
      } catch {
        toast.add({ severity: "error", summary: "Delete failed", life: 3000 });
      } finally {
        deleting.value = false;
      }
    },
  });
}

onMounted(load);
</script>

<template>
  <div class="p-6 max-w-4xl mx-auto">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text rounded size="small" severity="secondary" @click="router.push(`/accounts/${clientCode}`)" />
      <div class="flex-1">
        <h2 class="text-2xl font-bold text-surface-900 m-0">{{ app?.application_type ?? 'Application Summary' }}</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Submitted {{ app ? formatDate(app.updated_at) : '' }}</p>
      </div>
      <Tag v-if="app" :value="app.status.toUpperCase()" :severity="statusSeverity" />
    </div>

    <div v-if="loading" class="flex justify-center py-16">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>

    <template v-else-if="app">
      <div class="space-y-5">
        <!-- Actions card -->
        <div class="border border-surface-200 rounded-xl p-4 flex items-center gap-3 flex-wrap bg-surface-50">
          <Button
            label="Edit Application"
            icon="pi pi-pencil"
            severity="secondary"
            outlined
            size="small"
            @click="router.push({ name: 'commercial-application-wizard', params: { clientCode, id: String(applicationId) } })"
          />
          <Button
            v-if="!app.generated_document_id"
            label="Generate Document"
            icon="pi pi-file-export"
            size="small"
            :loading="generating"
            @click="generate"
          />
          <template v-else>
            <Button
              label="Re-generate"
              icon="pi pi-refresh"
              severity="secondary"
              outlined
              size="small"
              :loading="generating"
              @click="generate"
            />
            <Button
              label="Download"
              icon="pi pi-download"
              size="small"
              @click="downloadDoc"
            />
          </template>
          <div class="flex-1" />
          <Button
            icon="pi pi-trash"
            label="Delete"
            severity="danger"
            text
            size="small"
            :loading="deleting"
            @click="confirmDelete"
          />
        </div>

        <!-- Sign-offs card -->
        <div class="border border-surface-200 rounded-xl overflow-hidden">
          <div class="px-4 py-3 bg-surface-50 border-b border-surface-200">
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Sign-offs & Restrictions</span>
            <span class="text-xs text-surface-400 font-normal ml-2">{{ selectedSignoffs.length }} selected</span>
          </div>
          <div class="p-4">
            <div v-if="!selectedSignoffs.length" class="text-sm text-surface-400">None selected.</div>
            <div v-else class="flex flex-col gap-2">
              <div v-for="s in selectedSignoffs" :key="s.id" class="flex items-center gap-2">
                <i class="pi pi-check-circle text-success text-sm shrink-0" />
                <div>
                  <span class="text-sm font-semibold text-surface-900">{{ s.name }}</span>
                  <Tag :value="s.category" severity="secondary" class="text-xs ml-2" />
                  <p v-if="s.description" class="text-xs text-surface-500 m-0 mt-0.5">{{ s.description }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Wizard step accordion -->
        <Accordion :multiple="true" :value="wizardSteps.map((_, i) => String(i))">
          <AccordionPanel v-for="(step, idx) in wizardSteps" :key="step.step_id" :value="String(idx)">
            <AccordionHeader>
              <span class="text-sm font-semibold text-surface-700">{{ step.name }}</span>
            </AccordionHeader>
            <AccordionContent>
              <div v-if="!stepFieldRows(step).length" class="text-sm text-surface-400 py-2">No fields.</div>
              <div v-else class="grid grid-cols-2 gap-x-6 gap-y-2 py-2">
                <div v-for="row in stepFieldRows(step)" :key="row.label" class="flex flex-col gap-0.5">
                  <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">{{ row.label }}</span>
                  <span class="text-sm text-surface-900">{{ row.value }}</span>
                </div>
              </div>
            </AccordionContent>
          </AccordionPanel>
        </Accordion>
      </div>
    </template>
  </div>
</template>
