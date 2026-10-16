<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import AutoComplete from "primevue/autocomplete";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import ToggleSwitch from "primevue/toggleswitch";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Tag from "primevue/tag";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import {
  commercialWizardApi,
  type RawStep,
  type RawComponent,
  type FormComponent,
} from "@/services/commercialWizardApi";

const router = useRouter();
const toast = useToast();

// ─── State ─────────────────────────────────────────────────────────────────────

const loading = ref(true);
const steps = ref<HydratedStep[]>([]);
const gridSearch = ref("");

const stepDialog = ref(false);
const stepEditMode = ref(false);
const stepData = ref<Partial<RawStep>>({});

const deleteStepDialog = ref(false);
const stepToDelete = ref<HydratedStep | null>(null);

const duplicateDialog = ref(false);
const duplicating = ref(false);
const stepToDuplicate = ref<HydratedStep | null>(null);
const duplicateData = ref<Partial<RawStep>>({});

// ─── Types ─────────────────────────────────────────────────────────────────────

interface HydratedStep extends RawStep {
  children: (RawComponent & { field_schema?: FormComponent["field_schema"] })[];
}

// ─── Computed ──────────────────────────────────────────────────────────────────

const filteredSteps = computed(() => {
  if (!gridSearch.value) return steps.value;
  const q = gridSearch.value.toLowerCase();
  return steps.value.filter(
    (s) =>
      s.name.toLowerCase().includes(q) ||
      (s.description ?? "").toLowerCase().includes(q) ||
      (s.category ?? "").toLowerCase().includes(q),
  );
});

const groupedSteps = computed(() => {
  const groups: Record<string, HydratedStep[]> = {};
  for (const step of filteredSteps.value) {
    const key = step.category?.trim() || "Uncategorized";
    if (!groups[key]) groups[key] = [];
    groups[key].push(step);
  }
  return Object.entries(groups).sort(([a], [b]) => {
    if (a === "Uncategorized") return 1;
    if (b === "Uncategorized") return -1;
    return a.localeCompare(b);
  });
});

const allCategories = computed(() =>
  [...new Set(steps.value.map((s) => s.category).filter(Boolean) as string[])].sort(),
);

// ─── Data loading ──────────────────────────────────────────────────────────────

const loadData = async () => {
  loading.value = true;
  try {
    const stepsRes = await commercialWizardApi.getSections();
    const rawSteps = (stepsRes.data.steps ?? []).sort(
      (a, b) => a.order_priority - b.order_priority,
    );
    const hydrated: HydratedStep[] = await Promise.all(
      rawSteps.map(async (step) => {
        try {
          const childRes = await commercialWizardApi.getSectionComponents(step.id);
          return { ...step, children: childRes.data.components ?? [] };
        } catch {
          return { ...step, children: [] };
        }
      }),
    );
    steps.value = hydrated;
  } catch {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load components.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

// ─── Step management ──────────────────────────────────────────────────────────

const openStepDialog = (step?: HydratedStep) => {
  stepEditMode.value = !!step;
  if (step) {
    // eslint-disable-next-line @typescript-eslint/no-unused-vars
    const { children: _c, ...rest } = step;
    stepData.value = rest;
  } else {
    stepData.value = {
      name: "",
      description: "",
      category: "",
      code: "",
      order_priority: 0,
      is_specialty: false,
    };
  }
  stepDialog.value = true;
};

const autoGenerateStepCode = () => {
  if (!stepEditMode.value && stepData.value.name) {
    stepData.value.code = stepData.value.name
      .toLowerCase()
      .replace(/[^a-z0-9\s-]/g, "")
      .replace(/\s+/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_+|_+$/g, "");
  }
};

const saveStep = async () => {
  if (!stepData.value.name?.trim()) return;
  const payload = { ...stepData.value };
  try {
    if (stepEditMode.value) {
      await commercialWizardApi.updateSection(stepData.value.id!, payload);
      toast.add({ severity: "success", summary: "Saved", detail: "Step updated.", life: 2500 });
    } else {
      const sorted = [...steps.value].sort((a, b) => a.order_priority - b.order_priority);
      payload.order_priority =
        sorted.length >= 2
          ? sorted[sorted.length - 2].order_priority - 5
          : (sorted[sorted.length - 1]?.order_priority ?? 0) + 10;
      await commercialWizardApi.createSection(payload);
      toast.add({ severity: "success", summary: "Created", detail: "New step added.", life: 2500 });
    }
    stepDialog.value = false;
    await loadData();
  } catch (err: unknown) {
    const e = err as {
      response?: { data?: { errors?: unknown; message?: string } };
      message?: string;
    };
    const detail = e.response?.data?.errors
      ? JSON.stringify(e.response.data.errors)
      : (e.response?.data?.message ?? e.message ?? "Unknown error");
    console.error("[saveStep] 400 payload sent:", JSON.stringify(payload, null, 2));
    console.error("[saveStep] Server errors:", e.response?.data);
    toast.add({ severity: "error", summary: "Save failed", detail, life: 8000 });
  }
};

const openDuplicateDialog = (step: HydratedStep) => {
  stepToDuplicate.value = step;
  const baseName = `Copy of ${step.name}`;
  duplicateData.value = {
    name: baseName,
    description: step.description ?? "",
    category: step.category ?? "",
    order_priority: step.order_priority,
    code: baseName
      .toLowerCase()
      .replace(/[^a-z0-9\s-]/g, "")
      .replace(/\s+/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_+|_+$/g, ""),
  };
  duplicateDialog.value = true;
};

const autoGenerateDuplicateCode = () => {
  if (duplicateData.value.name) {
    duplicateData.value.code = duplicateData.value.name
      .toLowerCase()
      .replace(/[^a-z0-9\s-]/g, "")
      .replace(/\s+/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_+|_+$/g, "");
  }
};

const doDuplicate = async () => {
  if (!duplicateData.value.name?.trim() || !stepToDuplicate.value) return;
  duplicating.value = true;
  try {
    const { data: newStep } = await commercialWizardApi.createSection(duplicateData.value);
    const newId = (newStep as any).id as number;
    const children = stepToDuplicate.value.children;
    for (let i = 0; i < children.length; i++) {
      await commercialWizardApi.linkComponent(newId, children[i].id, {
        order_position: i + 1,
        conditional_logic: children[i].conditional_logic ?? null,
      });
    }
    toast.add({
      severity: "success",
      summary: "Duplicated",
      detail: `"${duplicateData.value.name}" created with ${children.length} component(s).`,
      life: 3000,
    });
    duplicateDialog.value = false;
    await loadData();
  } catch (err: unknown) {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Duplicate failed",
      detail: e.response?.data?.message ?? e.message ?? "Unknown error",
      life: 6000,
    });
  } finally {
    duplicating.value = false;
  }
};

const confirmDeleteStep = (step: HydratedStep) => {
  stepToDelete.value = step;
  deleteStepDialog.value = true;
};

const doDeleteStep = async () => {
  if (!stepToDelete.value) return;
  await commercialWizardApi.deleteSection(stepToDelete.value.id);
  deleteStepDialog.value = false;
  toast.add({ severity: "success", summary: "Deleted", detail: "Step deleted.", life: 2500 });
  await loadData();
};

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(loadData);
</script>

<template>
  <div class="h-full flex flex-col gap-4">
    <!-- ── Page header ──────────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-4 shrink-0">
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Step Builder</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Manage top-level wizard steps and the sections inside them
        </p>
      </div>
      <Button label="New Step" icon="pi pi-plus" size="small" @click="openStepDialog()" />
    </div>

    <!-- ── Search ──────────────────────────────────────────────────────────── -->
    <div class="relative shrink-0 max-w-sm">
      <i
        class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10"
      />
      <InputText
        v-model="gridSearch"
        placeholder="Search steps..."
        class="w-full pl-8!"
        size="small"
      />
    </div>

    <!-- ── Loading ─────────────────────────────────────────────────────────── -->
    <div v-if="loading" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
      <Skeleton v-for="n in 6" :key="n" height="120px" border-radius="12px" />
    </div>

    <!-- ── Empty state ─────────────────────────────────────────────────────── -->
    <div
      v-else-if="steps.length === 0"
      class="flex-1 flex flex-col items-center justify-center text-center py-16 text-surface-400 border-2 border-dashed border-surface-200 rounded-xl"
    >
      <i class="pi pi-layout text-5xl mb-4 opacity-40" />
      <p class="text-sm m-0 font-semibold">No steps created yet</p>
      <p class="text-xs m-0 mt-1">Create a step to get started</p>
      <Button
        label="New Step"
        icon="pi pi-plus"
        size="small"
        class="mt-4"
        @click="openStepDialog()"
      />
    </div>

    <!-- ── Step list grouped by category ───────────────────────────────────── -->
    <div v-else class="flex-1 overflow-y-auto">
      <div v-if="groupedSteps.length === 0" class="text-center py-10 text-surface-400">
        <i class="pi pi-search text-2xl block mb-2 opacity-40" />
        <p class="text-xs m-0">No steps match your search</p>
      </div>

      <template v-for="[group, groupSteps] in groupedSteps" :key="group">
        <p
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mt-4 mb-2 first:mt-0"
        >
          {{ group }}
        </p>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mb-2">
          <div
            v-for="step in groupSteps"
            :key="step.id"
            class="relative flex flex-col gap-2 bg-white border border-surface-200 rounded-xl p-4 cursor-pointer hover:border-primary-300 hover:shadow-md transition-all"
            @click="router.push({ name: 'admin-step-builder-step', params: { stepId: step.id } })"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ step.name }}</p>
                <p v-if="step.description" class="text-xs text-surface-500 m-0 mt-0.5 line-clamp-2">
                  {{ step.description }}
                </p>
              </div>
              <div class="flex items-center gap-0.5 shrink-0" @click.stop>
                <Button
                  icon="pi pi-copy"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Duplicate step'"
                  @click="openDuplicateDialog(step)"
                />
                <Button
                  icon="pi pi-pencil"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Edit step'"
                  @click="openStepDialog(step)"
                />
                <Button
                  icon="pi pi-trash"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Delete step'"
                  @click="confirmDeleteStep(step)"
                />
              </div>
            </div>
            <div class="flex items-center gap-2">
              <Tag
                :value="`${step.children.length} section${step.children.length !== 1 ? 's' : ''}`"
                severity="secondary"
              />
              <Tag v-if="step.is_specialty" value="Specialty" severity="info" />
              <i class="pi pi-arrow-right text-surface-300 text-xs ml-auto" />
            </div>
          </div>
        </div>
      </template>
    </div>

    <!-- ── Create/Edit Step Dialog ─────────────────────────────────────────── -->
    <Dialog
      v-model:visible="stepDialog"
      :header="stepEditMode ? 'Edit Step' : 'New Step'"
      :style="{ width: '460px' }"
      modal
      :draggable="false"
    >
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="stepData.name"
            placeholder="e.g. Business Information"
            class="w-full"
            @input="autoGenerateStepCode"
          />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Category</label
          >
          <AutoComplete
            v-model="stepData.category"
            :suggestions="
              allCategories.filter(
                (c) =>
                  !stepData.category ||
                  c.toLowerCase().includes((stepData.category as string).toLowerCase()),
              )
            "
            placeholder="e.g. Customer Information, Coverage, Location"
            class="w-full"
            :pt="{ root: { class: 'w-full' }, input: { class: 'w-full' } }"
          />
          <p class="text-xs text-surface-400 mt-1">Groups steps in the list for easier browsing</p>
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Description</label
          >
          <Textarea
            v-model="stepData.description"
            placeholder="Optional description"
            class="w-full"
            rows="3"
            auto-resize
          />
        </div>

        <div
          class="flex items-center justify-between gap-3 rounded-lg border border-surface-200 px-3 py-2.5"
        >
          <div>
            <p class="text-sm text-surface-700 m-0">Specialty step</p>
            <p class="text-xs text-surface-400 m-0 mt-0.5">
              Not part of any default template — attached per-policy from the Coverage page instead.
            </p>
          </div>
          <ToggleSwitch v-model="stepData.is_specialty" />
        </div>

        <div v-if="stepEditMode">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Code (read-only)</label
          >
          <InputText :model-value="stepData.code" class="w-full bg-surface-50" readonly />
        </div>
        <Message v-else severity="info" :closable="false" class="text-xs"
          >Code will be auto-generated from name.</Message
        >
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="stepDialog = false" />
        <Button label="Save" icon="pi pi-check" @click="saveStep" />
      </template>
    </Dialog>

    <!-- ── Duplicate Step Dialog ───────────────────────────────────────────── -->
    <Dialog
      v-model:visible="duplicateDialog"
      header="Duplicate Step"
      :style="{ width: '460px' }"
      modal
      :draggable="false"
    >
      <div class="space-y-4 pt-2">
        <Message severity="info" :closable="false" class="text-xs">
          The component layout from <strong>{{ stepToDuplicate?.name }}</strong> ({{
            stepToDuplicate?.children.length
          }}
          component{{ stepToDuplicate?.children.length !== 1 ? "s" : "" }}) will be copied. Confirm
          or update the details for the new step.
        </Message>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="duplicateData.name"
            class="w-full"
            @input="autoGenerateDuplicateCode"
          />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Category</label
          >
          <AutoComplete
            v-model="duplicateData.category"
            :suggestions="
              allCategories.filter(
                (c) =>
                  !duplicateData.category ||
                  c.toLowerCase().includes((duplicateData.category as string).toLowerCase()),
              )
            "
            placeholder="e.g. Customer Information, Coverage, Location"
            class="w-full"
            :pt="{ root: { class: 'w-full' }, input: { class: 'w-full' } }"
          />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Description</label
          >
          <Textarea v-model="duplicateData.description" class="w-full" rows="3" auto-resize />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Code</label
          >
          <InputText v-model="duplicateData.code" class="w-full" placeholder="auto" />
          <p class="text-xs text-surface-400 mt-1">
            Auto-generated from name — edit only if needed. Must be unique.
          </p>
        </div>
      </div>

      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          @click="duplicateDialog = false"
          :disabled="duplicating"
        />
        <Button
          label="Create Copy"
          icon="pi pi-copy"
          :loading="duplicating"
          :disabled="!duplicateData.name?.trim()"
          @click="doDuplicate"
        />
      </template>
    </Dialog>

    <!-- ── Delete Confirm ──────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="deleteStepDialog"
      header="Delete Step"
      :style="{ width: '400px' }"
      modal
      :draggable="false"
    >
      <p class="text-sm text-surface-700 m-0">
        Are you sure you want to delete <strong>{{ stepToDelete?.name }}</strong
        >? All section assignments will be removed but the sections themselves will remain in the
        library.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="deleteStepDialog = false" />
        <Button label="Delete" icon="pi pi-trash" severity="danger" @click="doDeleteStep" />
      </template>
    </Dialog>
  </div>
</template>
