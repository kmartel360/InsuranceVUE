<template>
  <div class="space-y-4">
    <!-- Page header -->
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2.5">
        <Button
          icon="pi pi-arrow-left"
          severity="secondary"
          outlined
          size="small"
          aria-label="Back to admin"
          @click="router.push('/admin')"
        />
        <div class="min-w-0">
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
            Document Categories
          </h2>
          <p class="m-0 mt-0.5 text-sm text-surface-500">
            Organize uploaded client documents and policy document templates. Drag handles to
            reorder.
          </p>
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2 shrink-0">
        <Button
          label="Policy Templates"
          icon="pi pi-file-export"
          severity="secondary"
          outlined
          size="small"
          @click="router.push('/admin/policy-rewrite/document-templates')"
        />
        <Button
          label="New Category"
          icon="pi pi-folder-plus"
          size="small"
          @click="openCreateCategory"
        />
      </div>
    </header>

    <!-- Filters -->
    <section class="im-panel flex flex-wrap items-center gap-3 px-4 py-3">
      <div class="relative min-w-[200px] flex-1">
        <i
          class="pi pi-search absolute left-2.5 top-1/2 z-10 -translate-y-1/2 text-xs text-surface-400"
        />
        <InputText
          v-model="searchQuery"
          placeholder="Search categories by name or description..."
          class="w-full pl-8!"
          size="small"
        />
      </div>
      <div class="flex shrink-0 items-center gap-2">
        <ToggleSwitch v-model="showInactive" inputId="show-inactive" size="small" />
        <label for="show-inactive" class="cursor-pointer select-none text-sm text-surface-700"
          >Show inactive</label
        >
      </div>
    </section>

    <!-- Loading skeleton -->
    <div v-if="loading" class="space-y-2">
      <Skeleton v-for="n in 4" :key="n" height="56px" border-radius="2px" />
    </div>

    <!-- Load error -->
    <Message v-else-if="loadError" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span>{{ loadError }}</span>
        <Button
          label="Retry"
          icon="pi pi-refresh"
          size="small"
          text
          severity="danger"
          @click="loadCategories"
        />
      </div>
    </Message>

    <!-- Empty state -->
    <section
      v-else-if="visibleCategories.length === 0"
      class="im-panel py-14 text-center text-surface-400"
    >
      <i class="pi pi-folder-open mb-3 block text-3xl opacity-40" />
      <p class="m-0 text-sm">
        {{
          categories.length === 0
            ? 'No categories yet. Click "New Category" to create one.'
            : "No categories match the current filter."
        }}
      </p>
    </section>

    <!-- Category list -->
    <div v-else class="space-y-2">
      <section
        v-for="(cat, catIdx) in visibleCategories"
        :key="cat.id"
        class="im-panel overflow-hidden"
        :class="{ 'bg-surface-50 opacity-75': !cat.is_active }"
      >
        <div class="flex items-center gap-3 px-4 py-3">
          <!-- Drag handle (only when unfiltered so sort order stays deterministic) -->
          <i
            v-if="canReorder"
            class="pi pi-bars shrink-0 cursor-grab text-surface-300 active:cursor-grabbing"
            draggable="true"
            @dragstart="onDragStart(catIdx)"
            @dragover.prevent
            @drop.prevent="onDrop(catIdx)"
          />

          <!-- Icon -->
          <i
            :class="[
              'pi shrink-0 text-base',
              getCategoryIcon(cat.name),
              getCategoryIconClass(cat.name),
            ]"
          />

          <!-- Info -->
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-sm font-semibold text-surface-900">{{ cat.name }}</span>
              <Tag :value="formatCategoryType(cat.category_type)" severity="secondary" class="text-[10px]" />
              <Tag v-if="cat.requires_policy" value="Requires Policy" severity="info" class="text-[10px]" />
              <Tag v-if="!cat.is_active" value="Inactive" severity="danger" class="text-[10px]" />
            </div>
            <p class="m-0 mt-0.5 text-xs text-surface-500">
              {{ cat.description || "No description" }} ·
              <span class="tabular-nums">{{ cat.document_count ?? 0 }}</span> document(s)
            </p>
          </div>

          <!-- Actions -->
          <div class="flex shrink-0 items-center gap-1">
            <Button
              :icon="cat.is_active ? 'pi pi-eye-slash' : 'pi pi-eye'"
              severity="secondary"
              text
              size="small"
              :aria-label="cat.is_active ? 'Deactivate category' : 'Activate category'"
              v-tooltip.top="cat.is_active ? 'Deactivate' : 'Activate'"
              @click="handleToggleActive(cat)"
            />
            <Button
              icon="pi pi-pencil"
              severity="secondary"
              text
              size="small"
              aria-label="Edit category"
              v-tooltip.top="'Edit category'"
              @click="openEditCategory(cat)"
            />
            <Button
              v-if="(cat.document_count ?? 0) === 0"
              icon="pi pi-trash"
              severity="danger"
              text
              size="small"
              aria-label="Delete category"
              v-tooltip.top="'Delete category'"
              @click="confirmDeleteCategory(cat)"
            />
          </div>
        </div>
      </section>
    </div>

    <!-- Category dialog (create / edit) -->
    <Dialog
      v-model:visible="showCategoryDialog"
      :header="editingCategory ? 'Edit Category' : 'New Category'"
      :style="{ width: '520px', maxWidth: '96vw' }"
      modal
    >
      <div class="space-y-3 pt-1">
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Name <span class="text-red-500">*</span></label
          >
          <InputText
            v-model="catForm.name"
            class="w-full"
            size="small"
            placeholder="UPPERCASE_NAME"
          />
          <p class="text-xs text-surface-400 mt-1 m-0">
            Uppercase letters, numbers, spaces, hyphens, underscores only
          </p>
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Description</label
          >
          <Textarea v-model="catForm.description" class="w-full" rows="2" auto-resize />
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Category Type</label
          >
          <Select
            v-model="catForm.category_type"
            :options="catTypeOptions"
            option-label="label"
            option-value="value"
            class="w-full"
            size="small"
          />
        </div>
        <div class="flex items-center gap-3">
          <div class="flex items-center gap-2">
            <Checkbox
              v-model="catForm.requires_policy"
              :binary="true"
              inputId="cat-req-policy"
            /><label for="cat-req-policy" class="text-sm text-surface-700 cursor-pointer"
              >Requires Policy</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="catForm.is_active" :binary="true" inputId="cat-is-active" /><label
              for="cat-is-active"
              class="text-sm text-surface-700 cursor-pointer"
              >Active</label
            >
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showCategoryDialog = false" />
        <Button
          :label="editingCategory ? 'Save Changes' : 'Create Category'"
          icon="pi pi-check"
          :loading="saving"
          :disabled="!catForm.name"
          @click="handleSaveCategory"
        />
      </template>
    </Dialog>

    <!-- Delete category confirm -->
    <ConfirmDialog group="category-delete" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import ToggleSwitch from "primevue/toggleswitch";
import Dialog from "primevue/dialog";
import Tag from "primevue/tag";
import Skeleton from "primevue/skeleton";
import Message from "primevue/message";
import ConfirmDialog from "primevue/confirmdialog";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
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

const toast = useToast();
const confirm = useConfirm();
const router = useRouter();

const loading = ref(false);
const loadError = ref("");
const saving = ref(false);
const categories = ref<DocumentCategory[]>([]);
const searchQuery = ref("");
const showInactive = ref(false);
const showCategoryDialog = ref(false);
const editingCategory = ref<DocumentCategory | null>(null);

const catForm = ref<DocumentCategoryForm>({
  name: "",
  description: "",
  category_type: "client_document",
  requires_policy: false,
  sort_order: 0,
  is_active: true,
});

const catTypeOptions = [
  { label: "Client Document", value: "client_document" },
  { label: "Tax Document", value: "tax_document" },
  { label: "General", value: "general" },
];

const sortedCategories = computed(() =>
  [...categories.value].sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0)),
);

const canReorder = computed(() => !searchQuery.value.trim() && showInactive.value === false);

const visibleCategories = computed(() => {
  let list = sortedCategories.value;
  if (!showInactive.value) list = list.filter((c) => c.is_active);
  const q = searchQuery.value.trim().toLowerCase();
  if (q) {
    list = list.filter(
      (c) => c.name.toLowerCase().includes(q) || (c.description ?? "").toLowerCase().includes(q),
    );
  }
  return list;
});

function formatCategoryType(type: string | null | undefined): string {
  const found = catTypeOptions.find((opt) => opt.value === type);
  return found ? found.label : type || "General";
}

const categoryIconMap: Record<string, string> = {
  CERTIFICATE: "pi-verified",
  BINDER: "pi-file-edit",
  INVOICE: "pi-receipt",
  POLICY: "pi-shield",
  COMMERCIAL: "pi-building",
  AUTO: "pi-car",
  HOME: "pi-home",
  UNCATEGORIZED: "pi-question",
};
const categoryColorMap: Record<string, string> = {
  CERTIFICATE: "text-emerald-600 dark:text-emerald-400",
  BINDER: "text-navy-700 dark:text-surface-200",
  INVOICE: "text-amber-600 dark:text-amber-400",
  POLICY: "text-navy-700 dark:text-surface-200",
  COMMERCIAL: "text-navy-700 dark:text-surface-200",
  AUTO: "text-navy-700 dark:text-surface-200",
  HOME: "text-emerald-600 dark:text-emerald-400",
};
function getCategoryIcon(name: string): string {
  return categoryIconMap[name.toUpperCase()] ?? "pi-folder";
}
function getCategoryIconClass(name: string): string {
  return categoryColorMap[name.toUpperCase()] ?? "text-surface-400";
}

let dragFromIdx = -1;
function onDragStart(idx: number) {
  dragFromIdx = idx;
}

async function onDrop(toIdx: number) {
  if (dragFromIdx === toIdx || dragFromIdx < 0) {
    dragFromIdx = -1;
    return;
  }
  const active = [...visibleCategories.value];
  const [moved] = active.splice(dragFromIdx, 1);
  active.splice(toIdx, 0, moved);
  const inactive = sortedCategories.value.filter((c) => !c.is_active);
  const merged = [...active, ...inactive];
  merged.forEach((c, i) => {
    c.sort_order = i + 1;
  });
  categories.value = merged;
  dragFromIdx = -1;
  try {
    await reorderCategories(merged.map((c, i) => ({ id: c.id, sort_order: i + 1 })));
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Category order updated",
      life: 2000,
    });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to save order", life: 3000 });
    await loadCategories();
  }
}

async function loadCategories() {
  loading.value = true;
  loadError.value = "";
  try {
    const data = await getAllCategories();
    categories.value = data.sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
  } catch (e) {
    loadError.value =
      e instanceof Error && e.message ? e.message : "Failed to load document categories.";
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: loadError.value,
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

onMounted(loadCategories);

function openCreateCategory() {
  editingCategory.value = null;
  const nextOrder =
    categories.value.length > 0
      ? Math.max(...categories.value.map((c) => c.sort_order ?? 0)) + 1
      : 1;
  catForm.value = {
    name: "",
    description: "",
    category_type: "client_document",
    requires_policy: false,
    sort_order: nextOrder,
    is_active: true,
  };
  showCategoryDialog.value = true;
}

function openEditCategory(cat: DocumentCategory) {
  editingCategory.value = cat;
  catForm.value = {
    name: cat.name,
    description: cat.description ?? "",
    category_type:
      (cat.category_type as DocumentCategoryForm["category_type"]) ?? "client_document",
    requires_policy: Boolean(cat.requires_policy),
    sort_order: cat.sort_order ?? 0,
    is_active: Boolean(cat.is_active),
  };
  showCategoryDialog.value = true;
}

async function handleSaveCategory() {
  if (!catForm.value.name) return;
  saving.value = true;
  try {
    if (editingCategory.value) {
      await updateCategory(editingCategory.value.id, catForm.value);
      toast.add({
        severity: "success",
        summary: "Saved",
        detail: `"${catForm.value.name}" updated`,
        life: 3000,
      });
    } else {
      await createCategory(catForm.value);
      toast.add({
        severity: "success",
        summary: "Created",
        detail: `"${catForm.value.name}" created`,
        life: 3000,
      });
    }
    showCategoryDialog.value = false;
    await loadCategories();
  } catch (e: unknown) {
    const err = e as { response?: { data?: { error?: string; message?: string } } };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err?.response?.data?.error ?? err?.response?.data?.message ?? "Failed to save",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

async function handleToggleActive(cat: DocumentCategory) {
  try {
    await toggleCategoryActive(cat.id);
    toast.add({
      severity: "success",
      summary: "Updated",
      detail: `"${cat.name}" ${cat.is_active ? "deactivated" : "activated"}`,
      life: 2500,
    });
    await loadCategories();
  } catch (e: unknown) {
    const err = e as { response?: { data?: { error?: string; message?: string } } };
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err?.response?.data?.error ?? err?.response?.data?.message ?? "Failed to update",
      life: 4000,
    });
  }
}

function confirmDeleteCategory(cat: DocumentCategory) {
  confirm.require({
    group: "category-delete",
    header: "Delete Category",
    message: `Delete category "${cat.name}"? This cannot be undone.`,
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    accept: async () => {
      try {
        await deleteCategory(cat.id);
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: `"${cat.name}" deleted`,
          life: 3000,
        });
        await loadCategories();
      } catch (e: unknown) {
        const err = e as { response?: { data?: { error?: string; message?: string } } };
        toast.add({
          severity: "error",
          summary: "Error",
          detail: err?.response?.data?.error ?? err?.response?.data?.message ?? "Failed to delete",
          life: 4000,
        });
      }
    },
  });
}
</script>
