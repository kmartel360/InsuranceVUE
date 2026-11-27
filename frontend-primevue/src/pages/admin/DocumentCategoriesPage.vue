<template>
  <div class="space-y-4">
    <!-- ── Page header ───────────────────────────────────────────────── -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Document Categories
        </h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Manage categories for organising client and business documents
        </p>
      </div>
      <Button label="Add Category" icon="pi pi-plus" size="small" @click="openCreateDialog" />
    </header>

    <!-- ── Toolbar ───────────────────────────────────────────────────── -->
    <section class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5">
      <div class="flex flex-wrap items-center gap-4">
        <div class="flex items-center gap-2">
          <ToggleSwitch v-model="showInactive" input-id="show-inactive" @change="applyFilter" />
          <label for="show-inactive" class="cursor-pointer select-none text-xs font-medium text-surface-700">
            Show inactive categories
          </label>
        </div>
        <div class="flex items-center gap-1.5 text-xs text-surface-500">
          <i class="pi pi-arrows-v text-[11px]" />
          <span>Drag rows to reorder</span>
        </div>
      </div>
      <span class="text-xs font-medium tabular-nums text-surface-500">
        {{ filteredCategories.length }}
        {{ filteredCategories.length === 1 ? "category" : "categories" }}
      </span>
    </section>

    <!-- ── Category table ────────────────────────────────────────────── -->
    <section class="im-panel overflow-hidden">
      <!-- Loading -->
      <div v-if="loading" class="flex justify-center py-12">
        <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
      </div>

      <!-- Saving-reorder indicator -->
      <div
        v-if="reordering"
        class="flex items-center gap-2 border-b border-surface-200 bg-surface-50 px-4 py-2 text-xs text-surface-600"
      >
        <i class="pi pi-spin pi-spinner text-xs text-surface-500" />
        <span>Saving new order…</span>
      </div>

      <DataTable
        v-if="!loading"
        :value="filteredCategories"
        data-key="id"
        size="small"
        striped-rows
        reorderable-rows
        @row-reorder="onRowReorder"
      >
        <template #empty>
          <div class="flex flex-col items-center gap-2 py-12 text-surface-400">
            <i class="pi pi-folder-open text-4xl opacity-40" />
            <span class="text-sm">No categories found</span>
          </div>
        </template>

        <!-- Drag handle -->
        <Column row-reorder style="width: 3rem" />

        <!-- Sort order badge -->
        <Column header="#" style="width: 56px">
          <template #body="{ data: cat }">
            <span
              class="inline-flex h-6 w-6 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-xs font-semibold tabular-nums text-surface-600"
            >
              {{ cat.sort_order }}
            </span>
          </template>
        </Column>

        <!-- Name & description -->
        <Column header="Name" style="min-width: 200px">
          <template #body="{ data: cat }">
            <span
              class="text-sm font-semibold text-surface-900"
              :class="{ 'opacity-40': !cat.is_active }"
              >{{ cat.name }}</span
            >
            <p
              v-if="cat.description"
              class="m-0 mt-0.5 line-clamp-1 text-xs text-surface-500"
              :class="{ 'opacity-40': !cat.is_active }"
            >
              {{ cat.description }}
            </p>
          </template>
        </Column>

        <!-- Type -->
        <Column header="Type" style="width: 130px">
          <template #body="{ data: cat }">
            <Tag
              :value="categoryTypeLabel(cat.category_type)"
              :severity="categoryTypeSeverity(cat.category_type)"
              class="text-xs"
            />
          </template>
        </Column>

        <!-- Requires policy -->
        <Column header="Req. Policy" style="width: 110px" body-class="text-center">
          <template #body="{ data: cat }">
            <i
              :class="
                cat.requires_policy
                  ? 'pi pi-check text-emerald-600'
                  : 'pi pi-minus text-surface-300'
              "
              class="text-sm"
            />
          </template>
        </Column>

        <!-- Document count -->
        <Column header="Docs" style="width: 80px" body-class="text-right">
          <template #body="{ data: cat }">
            <span
              class="text-sm tabular-nums text-surface-700"
              :class="
                cat.document_count > 0 ? 'font-semibold text-surface-900' : 'text-surface-300'
              "
            >
              {{ cat.document_count }}
            </span>
          </template>
        </Column>

        <!-- Active status -->
        <Column header="Status" style="width: 90px">
          <template #body="{ data: cat }">
            <Tag
              :value="cat.is_active ? 'Active' : 'Inactive'"
              :severity="cat.is_active ? 'success' : 'secondary'"
              class="text-xs"
            />
          </template>
        </Column>

        <!-- Actions -->
        <Column header="" style="width: 110px" body-class="text-right">
          <template #body="{ data: cat }">
            <div class="flex items-center justify-end gap-0.5">
              <Button
                icon="pi pi-pencil"
                text
                size="small"
                severity="secondary"
                v-tooltip.top="'Edit'"
                @click="openEditDialog(cat)"
              />
              <Button
                :icon="cat.is_active ? 'pi pi-eye-slash' : 'pi pi-eye'"
                text
                size="small"
                :severity="cat.is_active ? 'warn' : 'success'"
                v-tooltip.top="cat.is_active ? 'Deactivate' : 'Activate'"
                @click="handleToggleActive(cat)"
              />
              <Button
                icon="pi pi-trash"
                text
                size="small"
                severity="danger"
                :disabled="cat.document_count > 0"
                v-tooltip.top="
                  cat.document_count > 0 ? 'Cannot delete — has documents' : 'Delete'
                "
                @click="confirmDelete(cat)"
              />
            </div>
          </template>
        </Column>
      </DataTable>
    </section>

    <!-- ── Create / Edit dialog ──────────────────────────────────────── -->
    <Dialog
      v-model:visible="showFormDialog"
      :header="editingCategory ? 'Edit Category' : 'Add Category'"
      :style="{ width: '520px' }"
      :modal="true"
    >
      <div class="space-y-4 pt-1">
        <!-- Name -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Name <span class="text-red-600">*</span>
          </label>
          <InputText
            v-model="form.name"
            placeholder="e.g. MVR, LICENSE, AUTO NB"
            class="w-full"
            size="small"
            :invalid="!!nameError"
            @blur="validateName"
          />
          <p v-if="nameError" class="m-0 mt-1 text-xs text-red-600">{{ nameError }}</p>
          <p v-else class="m-0 mt-1 text-xs text-surface-400">
            Uppercase letters, numbers, spaces, hyphens, and underscores only
          </p>
        </div>

        <!-- Description -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Description
          </label>
          <Textarea
            v-model="form.description"
            placeholder="Brief description of this category…"
            class="w-full"
            rows="3"
            auto-resize
          />
        </div>

        <!-- Type -->
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Category Type <span class="text-red-600">*</span>
          </label>
          <Select
            v-model="form.category_type"
            :options="categoryTypeOptions"
            option-label="label"
            option-value="value"
            class="w-full"
            size="small"
          />
          <p class="m-0 mt-1 text-xs text-surface-400">Determines where this category appears</p>
        </div>

        <!-- Requires policy + Active flags -->
        <div class="grid grid-cols-2 gap-4">
          <div class="flex items-center gap-2.5">
            <Checkbox v-model="form.requires_policy" :binary="true" input-id="req-policy" />
            <div>
              <label for="req-policy" class="cursor-pointer text-sm text-surface-700">
                Requires Policy
              </label>
              <p class="m-0 text-xs text-surface-400">Policy selection mandatory on upload</p>
            </div>
          </div>

          <div class="flex items-center gap-2.5">
            <ToggleSwitch v-model="form.is_active" input-id="form-is-active" />
            <label for="form-is-active" class="cursor-pointer text-sm text-surface-700">
              Active
            </label>
          </div>
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" size="small" text @click="closeFormDialog" />
        <Button
          :label="editingCategory ? 'Save Changes' : 'Create'"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          :disabled="!isFormValid"
          @click="saveCategory"
        />
      </template>
    </Dialog>

    <!-- ── Delete confirmation dialog ───────────────────────────────── -->
    <Dialog
      v-model:visible="showDeleteDialog"
      header="Delete Category"
      :style="{ width: '400px' }"
      :modal="true"
    >
      <div class="space-y-3 pt-1">
        <p class="m-0 text-sm text-surface-700">
          Are you sure you want to delete
          <strong class="text-surface-900">{{ categoryToDelete?.name }}</strong
          >?
        </p>

        <div
          v-if="(categoryToDelete?.document_count ?? 0) > 0"
          class="flex items-start gap-2 rounded-[2px] border border-red-200 border-l-[3px] border-l-red-600 bg-red-50 px-3 py-2"
        >
          <i class="pi pi-exclamation-triangle mt-0.5 shrink-0 text-red-600" />
          <p class="m-0 text-xs text-red-700">
            This category has {{ categoryToDelete!.document_count }} document(s) and cannot be
            deleted. Deactivate it instead.
          </p>
        </div>
        <p v-else class="m-0 text-xs text-surface-400">This action cannot be undone.</p>
      </div>

      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          text
          @click="showDeleteDialog = false"
        />
        <Button
          label="Delete"
          icon="pi pi-trash"
          severity="danger"
          size="small"
          :disabled="(categoryToDelete?.document_count ?? 0) > 0"
          @click="executeDelete"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Checkbox from "primevue/checkbox";
import ToggleSwitch from "primevue/toggleswitch";
import { useToast } from "primevue/usetoast";
import {
  getAllCategories,
  createCategory,
  updateCategory,
  deleteCategory,
  toggleCategoryActive,
  reorderCategories,
  type DocumentCategory,
  type DocumentCategoryForm,
} from "@/services/documentCategoriesApi";

// ─── State ──────────────────────────────────────────────────────────────────

const toast = useToast();

const loading = ref(false);
const saving = ref(false);
const reordering = ref(false);
const categories = ref<DocumentCategory[]>([]);
const showInactive = ref(false);

// Form / dialogs
const showFormDialog = ref(false);
const editingCategory = ref<DocumentCategory | null>(null);
const showDeleteDialog = ref(false);
const categoryToDelete = ref<DocumentCategory | null>(null);

const emptyForm = (): DocumentCategoryForm => ({
  name: "",
  description: "",
  category_type: "client_document",
  requires_policy: false,
  sort_order: 0,
  is_active: true,
});

const form = ref<DocumentCategoryForm>(emptyForm());
const nameError = ref<string | null>(null);

// ─── Computed ────────────────────────────────────────────────────────────────

const filteredCategories = computed(() =>
  showInactive.value ? categories.value : categories.value.filter((c) => c.is_active),
);

const isFormValid = computed(() => {
  return form.value.name.trim().length > 0 && nameError.value === null;
});

// ─── Options ────────────────────────────────────────────────────────────────

const categoryTypeOptions = [
  { label: "Client Documents", value: "client_document" },
  { label: "Tax Documents", value: "tax_document" },
  { label: "General", value: "general" },
];

function categoryTypeLabel(type: string): string {
  return { client_document: "Client", tax_document: "Tax", general: "General" }[type] ?? type;
}

function categoryTypeSeverity(type: string): "info" | "warn" | "secondary" {
  return (
    ({ client_document: "info", tax_document: "warn", general: "secondary" } as const)[type] ??
    "secondary"
  );
}

// ─── Load ────────────────────────────────────────────────────────────────────

async function load() {
  loading.value = true;
  try {
    const data = await getAllCategories();
    categories.value = data.sort((a, b) => a.sort_order - b.sort_order);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load categories",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

// ─── Filter helper (called on toggle change — just reactivity) ──────────────

function applyFilter() {
  // filteredCategories computed handles the reactivity; this is a no-op hook
}

// ─── Drag-and-drop reorder ───────────────────────────────────────────────────

async function onRowReorder(event: { value: DocumentCategory[] }) {
  // event.value is the full re-ordered array of the currently displayed rows
  const reordered = event.value.map((cat, idx) => ({ ...cat, sort_order: idx + 1 }));

  // Update local state immediately for snappy UI
  if (showInactive.value) {
    categories.value = reordered;
  } else {
    const inactive = categories.value.filter((c) => !c.is_active);
    // Recompute sort_order for inactive items to sit after active ones
    const maxActive = reordered.length;
    const inactiveWithOrder = inactive.map((c, i) => ({ ...c, sort_order: maxActive + i + 1 }));
    categories.value = [...reordered, ...inactiveWithOrder];
  }

  const updates = reordered.map((c) => ({ id: c.id, sort_order: c.sort_order }));
  reordering.value = true;
  try {
    await reorderCategories(updates);
    toast.add({
      severity: "success",
      summary: "Reordered",
      detail: "Category order saved",
      life: 3000,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to save order — reloading",
      life: 4000,
    });
    await load();
  } finally {
    reordering.value = false;
  }
}

// ─── Create / Edit ───────────────────────────────────────────────────────────

function openCreateDialog() {
  editingCategory.value = null;
  const nextOrder =
    categories.value.length > 0 ? Math.max(...categories.value.map((c) => c.sort_order)) + 1 : 1;
  form.value = { ...emptyForm(), sort_order: nextOrder };
  nameError.value = null;
  showFormDialog.value = true;
}

function openEditDialog(cat: DocumentCategory) {
  editingCategory.value = cat;
  form.value = {
    name: cat.name,
    description: cat.description ?? "",
    category_type: cat.category_type,
    requires_policy: cat.requires_policy,
    sort_order: cat.sort_order,
    is_active: cat.is_active,
  };
  nameError.value = null;
  showFormDialog.value = true;
}

function closeFormDialog() {
  showFormDialog.value = false;
  editingCategory.value = null;
  form.value = emptyForm();
  nameError.value = null;
}

function validateName() {
  const v = form.value.name;
  if (!v.trim()) {
    nameError.value = "Name is required";
  } else if (!/^[A-Z0-9 _-]+$/.test(v)) {
    nameError.value = "Uppercase letters, numbers, spaces, hyphens, and underscores only";
  } else {
    nameError.value = null;
  }
}

async function saveCategory() {
  validateName();
  if (!isFormValid.value) return;

  saving.value = true;
  try {
    if (editingCategory.value) {
      await updateCategory(editingCategory.value.id, form.value);
      toast.add({
        severity: "success",
        summary: "Saved",
        detail: `"${form.value.name}" updated`,
        life: 3000,
      });
    } else {
      await createCategory(form.value);
      toast.add({
        severity: "success",
        summary: "Created",
        detail: `"${form.value.name}" created`,
        life: 3000,
      });
    }
    await load();
    closeFormDialog();
  } catch (err: any) {
    const msg =
      err?.response?.data?.error ?? err?.response?.data?.message ?? "Failed to save category";
    toast.add({ severity: "error", summary: "Error", detail: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}

// ─── Toggle active ───────────────────────────────────────────────────────────

async function handleToggleActive(cat: DocumentCategory) {
  try {
    await toggleCategoryActive(cat.id);
    const verb = cat.is_active ? "deactivated" : "activated";
    toast.add({
      severity: "success",
      summary: "Updated",
      detail: `"${cat.name}" ${verb}`,
      life: 3000,
    });
    await load();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to update status",
      life: 4000,
    });
  }
}

// ─── Delete ──────────────────────────────────────────────────────────────────

function confirmDelete(cat: DocumentCategory) {
  categoryToDelete.value = cat;
  showDeleteDialog.value = true;
}

async function executeDelete() {
  if (!categoryToDelete.value) return;
  try {
    await deleteCategory(categoryToDelete.value.id);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: `"${categoryToDelete.value.name}" deleted`,
      life: 3000,
    });
    await load();
  } catch (err: any) {
    const msg = err?.response?.data?.error ?? "Failed to delete category";
    toast.add({ severity: "error", summary: "Error", detail: msg, life: 5000 });
  } finally {
    showDeleteDialog.value = false;
    categoryToDelete.value = null;
  }
}

// ─── Init ────────────────────────────────────────────────────────────────────

onMounted(load);
</script>
