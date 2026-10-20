<template>
  <div class="space-y-5">
    <!-- Page header -->
    <div class="flex items-start justify-between gap-4">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Document Templates</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Manage categories and .docx templates for automated document generation
        </p>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <Button
          label="New Category"
          icon="pi pi-folder-plus"
          severity="secondary"
          size="small"
          @click="openCreateCategory"
        />
        <Button
          label="Download Starter Template"
          icon="pi pi-download"
          severity="secondary"
          size="small"
          v-tooltip="'Download the Auto Policy Change Letter starter .docx'"
          @click="downloadStarterTemplate"
        />
        <Button
          label="Upload Template"
          icon="pi pi-upload"
          size="small"
          @click="openUploadWizard"
        />
      </div>
    </div>

    <!-- Filters -->
    <div class="flex items-center gap-3">
      <div class="flex-1 relative">
        <i
          class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10"
        />
        <InputText
          v-model="searchQuery"
          placeholder="Search templates by name or description..."
          class="w-full pl-8!"
          size="small"
        />
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <ToggleSwitch v-model="showInactive" inputId="show-inactive" size="small" />
        <label for="show-inactive" class="text-sm text-surface-700 cursor-pointer select-none"
          >Show inactive</label
        >
      </div>
    </div>

    <!-- Loading skeleton -->
    <div v-if="loading" class="space-y-2">
      <Skeleton v-for="n in 4" :key="n" height="56px" border-radius="8px" />
    </div>

    <!-- Empty state -->
    <div v-else-if="categories.length === 0" class="text-center py-16 text-surface-400">
      <i class="pi pi-folder-open text-4xl mb-3 block opacity-40" />
      <p class="text-sm m-0">No categories yet. Click "New Category" to create one.</p>
    </div>

    <!-- Category list -->
    <div v-else class="space-y-2">
      <div
        v-for="(cat, catIdx) in sortedCategories"
        :key="cat.id"
        class="border rounded-lg overflow-hidden"
        :class="
          cat.is_active
            ? 'border-surface-200 bg-white'
            : 'border-surface-200 bg-surface-50 opacity-70'
        "
      >
        <!-- Category header row -->
        <div class="flex items-center gap-3 px-4 py-3">
          <!-- Drag handle -->
          <i
            class="pi pi-bars text-surface-300 cursor-grab active:cursor-grabbing shrink-0"
            draggable="true"
            @dragstart="onDragStart(catIdx)"
            @dragover.prevent
            @drop.prevent="onDrop(catIdx)"
          />

          <!-- Icon -->
          <i
            :class="[
              'pi text-base shrink-0',
              getCategoryIcon(cat.name),
              getCategoryIconClass(cat.name),
            ]"
          />

          <!-- Info -->
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="text-sm font-semibold text-surface-900">{{ cat.name }}</span>
              <Tag v-if="!cat.is_active" value="Inactive" severity="danger" class="text-[10px]" />
            </div>
            <p class="text-xs text-surface-500 m-0 mt-0.5">
              {{ cat.description || "No description" }} ·
              {{ visibleTemplatesForCategory(cat.name).length }} template(s)
            </p>
          </div>

          <!-- Actions -->
          <div class="flex items-center gap-1 shrink-0">
            <Button
              icon="pi pi-pencil"
              severity="secondary"
              text
              rounded
              size="small"
              v-tooltip.top="'Edit category'"
              @click="openEditCategory(cat)"
            />
            <Button
              v-if="visibleTemplatesForCategory(cat.name).length === 0"
              icon="pi pi-trash"
              severity="danger"
              text
              rounded
              size="small"
              v-tooltip.top="'Delete category'"
              @click="confirmDeleteCategory(cat)"
            />
            <Button
              :icon="expandedIds.has(cat.id) ? 'pi pi-chevron-up' : 'pi pi-chevron-down'"
              severity="secondary"
              text
              rounded
              size="small"
              @click="toggleExpand(cat.id)"
            />
          </div>
        </div>

        <!-- Expanded template list -->
        <div v-if="expandedIds.has(cat.id)" class="border-t border-surface-100">
          <div v-if="visibleTemplatesForCategory(cat.name).length === 0" class="px-4 py-3">
            <p class="text-xs text-surface-400 m-0 italic">
              No templates in this category. Upload a template with this category to populate it.
            </p>
          </div>
          <div v-else>
            <div
              v-for="tpl in visibleTemplatesForCategory(cat.name)"
              :key="tpl.id"
              class="flex items-center gap-3 px-4 py-2.5 border-b border-surface-50 last:border-b-0 hover:bg-surface-50 transition-colors"
              :class="{ 'opacity-60': !tpl.is_active }"
            >
              <i
                :class="[
                  'pi pi-file-word text-base shrink-0',
                  tpl.is_active ? 'text-violet-500' : 'text-surface-400',
                ]"
              />
              <div class="flex-1 min-w-0">
                <div class="flex items-center gap-2">
                  <span class="text-sm font-semibold text-surface-900">{{ tpl.name }}</span>
                  <Tag
                    v-if="!tpl.is_active"
                    value="Inactive"
                    severity="danger"
                    class="text-[10px]"
                  />
                </div>
                <p class="text-xs text-surface-500 m-0 mt-0.5">
                  {{ tpl.description || "No description" }}
                  · {{ getFieldCount(tpl) }} field(s) mapped · v{{ tpl.version }} ·
                  {{ formatDate(tpl.uploaded_at) }}
                </p>
              </div>
              <div class="flex items-center gap-1 shrink-0">
                <Button
                  icon="pi pi-play"
                  severity="success"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Generate document'"
                  @click="openGenerate(tpl)"
                />
                <Button
                  icon="pi pi-sitemap"
                  severity="info"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Field mappings'"
                  @click="openFieldMapping(tpl)"
                />
                <Button
                  icon="pi pi-pencil"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Edit template'"
                  @click="openEditTemplate(tpl)"
                />
                <Button
                  icon="pi pi-trash"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Delete template'"
                  @click="confirmDeleteTemplate(tpl)"
                />
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Uncategorized bucket -->
      <div
        v-if="uncategorizedTemplates.length > 0"
        class="border border-dashed border-surface-300 rounded-lg overflow-hidden"
      >
        <div class="flex items-center gap-3 px-4 py-3">
          <i class="pi pi-question-circle text-base text-surface-400 shrink-0 ml-5" />
          <div class="flex-1 min-w-0">
            <span class="text-sm font-semibold text-surface-700">UNCATEGORIZED</span>
            <p class="text-xs text-surface-500 m-0 mt-0.5">
              Templates without a category · {{ uncategorizedTemplates.length }} template(s)
            </p>
          </div>
          <Button
            :icon="expandedIds.has(-1) ? 'pi pi-chevron-up' : 'pi pi-chevron-down'"
            severity="secondary"
            text
            rounded
            size="small"
            @click="toggleExpand(-1)"
          />
        </div>

        <div v-if="expandedIds.has(-1)" class="border-t border-surface-100">
          <div
            v-for="tpl in uncategorizedTemplates"
            :key="tpl.id"
            class="flex items-center gap-3 px-4 py-2.5 border-b border-surface-50 last:border-b-0 hover:bg-surface-50 transition-colors"
          >
            <i class="pi pi-file-word text-base text-violet-500 shrink-0" />
            <div class="flex-1 min-w-0">
              <span class="text-sm font-semibold text-surface-900">{{ tpl.name }}</span>
              <p class="text-xs text-surface-500 m-0 mt-0.5">
                {{ tpl.description || "No description" }}
                · {{ getFieldCount(tpl) }} field(s) mapped · v{{ tpl.version }} ·
                {{ formatDate(tpl.uploaded_at) }}
              </p>
            </div>
            <div class="flex items-center gap-1 shrink-0">
              <Button
                icon="pi pi-play"
                severity="success"
                text
                rounded
                size="small"
                v-tooltip.top="'Generate document'"
                @click="openGenerate(tpl)"
              />
              <Button
                icon="pi pi-sitemap"
                severity="info"
                text
                rounded
                size="small"
                v-tooltip.top="'Field mappings'"
                @click="openFieldMapping(tpl)"
              />
              <Button
                icon="pi pi-pencil"
                severity="secondary"
                text
                rounded
                size="small"
                v-tooltip.top="'Edit template'"
                @click="openEditTemplate(tpl)"
              />
              <Button
                icon="pi pi-trash"
                severity="danger"
                text
                rounded
                size="small"
                v-tooltip.top="'Delete template'"
                @click="confirmDeleteTemplate(tpl)"
              />
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ── Dialogs ───────────────────────────────────────────────────────── -->

    <!-- Upload (field mapping now lives on its own full page) -->
    <TemplateWizardDialog v-model="showWizardDialog" @saved="loadTemplates" />

    <!-- Generate document dialogs are available on the client detail page -->

    <!-- Edit template -->
    <Dialog
      v-model:visible="showEditDialog"
      header="Edit Template"
      :style="{ width: '520px', maxWidth: '96vw' }"
      modal
    >
      <div class="space-y-3 pt-1">
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Name <span class="text-red-500">*</span></label
          >
          <InputText v-model="editForm.name" class="w-full" size="small" />
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Description</label
          >
          <Textarea v-model="editForm.description" class="w-full" rows="2" auto-resize />
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Category</label
          >
          <Select
            v-model="editForm.category"
            :options="categoryOptions"
            option-label="title"
            option-value="value"
            placeholder="Select category..."
            class="w-full"
            size="small"
          />
        </div>
        <div class="grid grid-cols-2 gap-2 pt-1">
          <div class="flex items-center gap-2">
            <Checkbox
              v-model="editForm.requires_policy"
              :binary="true"
              inputId="edit-req-policy"
            /><label for="edit-req-policy" class="text-sm text-surface-700 cursor-pointer"
              >Requires Policy</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="editForm.is_active" :binary="true" inputId="edit-is-active" /><label
              for="edit-is-active"
              class="text-sm text-surface-700 cursor-pointer"
              >Active</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox
              v-model="editForm.show_coverages"
              :binary="true"
              inputId="edit-show-cov"
            /><label for="edit-show-cov" class="text-sm text-surface-700 cursor-pointer"
              >Show Coverages</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox
              v-model="editForm.show_certificate_holder"
              :binary="true"
              inputId="edit-show-cert"
            /><label for="edit-show-cert" class="text-sm text-surface-700 cursor-pointer"
              >Cert Holder</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox
              v-model="editForm.show_named_insured"
              :binary="true"
              inputId="edit-show-ni"
            /><label for="edit-show-ni" class="text-sm text-surface-700 cursor-pointer"
              >Named Insured</label
            >
          </div>
        </div>
        <div class="mt-3">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Policy Type Filter</label
          >
          <Select
            v-model="editForm.policy_type"
            :options="[
              { label: 'Auto / Vehicle', value: 'auto' },
              { label: 'Home / Property', value: 'home' },
              { label: 'Commercial / Liability', value: 'commercial' },
            ]"
            option-label="label"
            option-value="value"
            placeholder="All policies (no filter)"
            class="w-full"
            size="small"
            show-clear
          />
        </div>
        <div class="mt-3">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Template Purpose</label
          >
          <Select
            v-model="editForm.template_purpose"
            :options="[
              { label: 'Policy Change Letter (shared, all LOBs)', value: 'policy_change_letter' },
            ]"
            option-label="label"
            option-value="value"
            placeholder="None (plain client document)"
            class="w-full"
            size="small"
            show-clear
          />
        </div>
        <div class="mt-3">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Coverage Template</label
          >
          <Select
            v-model="editForm.coverage_template_id"
            :options="coverageTemplateOptions"
            option-label="label"
            option-value="value"
            placeholder="None (universal fields only)"
            class="w-full"
            size="small"
            show-clear
            :loading="loadingCoverageTemplates"
          />
          <p class="text-xs text-surface-400 mt-1 mb-0">
            Scopes the field-mapping picker to this CoverageTemplate's assigned components only
            (e.g. "Certificate of Liability" → "General Liability"), instead of every component in
            the builder. Policy/Account/Client/Insurance Company fields remain available either way.
          </p>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showEditDialog = false" />
        <Button
          label="Save"
          icon="pi pi-check"
          :loading="saving"
          :disabled="!editForm.name"
          @click="handleSaveTemplate"
        />
      </template>
    </Dialog>

    <!-- Delete template confirm -->
    <ConfirmDialog group="template-delete" />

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
import ConfirmDialog from "primevue/confirmdialog";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { templateApi, type DocumentTemplate } from "@/services/templateApi";
import { commercialWizardApi, type CoverageTemplate } from "@/services/commercialWizardApi";
import { api } from "@/services/api";
import { fmtDate } from "@/utils/datetime";
import {
  getAllCategories,
  createCategory,
  updateCategory,
  deleteCategory,
  reorderCategories,
  type DocumentCategory,
  type DocumentCategoryForm,
} from "@/services/documentCategoriesApi";
import TemplateWizardDialog from "@/components/templates/TemplateWizardDialog.vue";

const toast = useToast();
const confirm = useConfirm();
const router = useRouter();

// ─── State ───────────────────────────────────────────────────────────────────
const loading = ref(false);
const saving = ref(false);
const templates = ref<DocumentTemplate[]>([]);
const categories = ref<DocumentCategory[]>([]);
const expandedIds = ref<Set<number>>(new Set());
const searchQuery = ref("");
const showInactive = ref(false);

// ─── Dialog flags ─────────────────────────────────────────────────────────────
const showWizardDialog = ref(false);

async function downloadStarterTemplate() {
  try {
    const response = await api.get("/auto-policy/change-letter-template/starter", {
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data as Blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "auto_change_letter_template.docx";
    a.click();
    URL.revokeObjectURL(url);
  } catch {
    toast.add({ severity: "error", summary: "Download failed", life: 4000 });
  }
}
const showEditDialog = ref(false);
const showCategoryDialog = ref(false);

// ─── Selected items ───────────────────────────────────────────────────────────
const editingTemplate = ref<DocumentTemplate | null>(null);
const editingCategory = ref<DocumentCategory | null>(null);

// ─── Forms ────────────────────────────────────────────────────────────────────
const editForm = ref({
  name: "",
  description: "",
  category: "",
  requires_policy: false,
  policy_type: null as string | null,
  show_coverages: false,
  show_certificate_holder: false,
  show_named_insured: false,
  is_active: true,
  template_purpose: null as string | null,
  coverage_template_id: null as number | null,
});

const coverageTemplates = ref<CoverageTemplate[]>([]);
const loadingCoverageTemplates = ref(false);
const coverageTemplateOptions = computed(() =>
  coverageTemplates.value.map((t) => ({ label: t.name, value: t.id })),
);

async function fetchCoverageTemplates() {
  loadingCoverageTemplates.value = true;
  try {
    const res = await commercialWizardApi.getCoverageTemplates({ is_active: true });
    coverageTemplates.value = res.data.application_types;
  } catch {
    // non-fatal
  } finally {
    loadingCoverageTemplates.value = false;
  }
}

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

// ─── Computed ─────────────────────────────────────────────────────────────────
const sortedCategories = computed(() =>
  [...categories.value].sort((a, b) => a.sort_order - b.sort_order),
);

const categoryOptions = computed(() =>
  categories.value.filter((c) => c.is_active).map((c) => ({ value: c.name, title: c.name })),
);

function filteredTemplates(): DocumentTemplate[] {
  let list = templates.value;
  if (!showInactive.value) list = list.filter((t) => t.is_active);
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase();
    list = list.filter(
      (t) => t.name.toLowerCase().includes(q) || (t.description ?? "").toLowerCase().includes(q),
    );
  }
  return list;
}

function visibleTemplatesForCategory(catName: string): DocumentTemplate[] {
  return filteredTemplates().filter((t) => t.category === catName);
}

const uncategorizedTemplates = computed(() =>
  filteredTemplates().filter((t) => !t.category || t.category === ""),
);

// ─── Drag-to-reorder categories ───────────────────────────────────────────────
let dragFromIdx = -1;

function onDragStart(idx: number) {
  dragFromIdx = idx;
}

async function onDrop(toIdx: number) {
  if (dragFromIdx === toIdx || dragFromIdx < 0) {
    dragFromIdx = -1;
    return;
  }
  const sorted = [...sortedCategories.value];
  const [moved] = sorted.splice(dragFromIdx, 1);
  sorted.splice(toIdx, 0, moved);
  // Optimistically update
  sorted.forEach((c, i) => {
    c.sort_order = i + 1;
  });
  categories.value = sorted;
  dragFromIdx = -1;
  try {
    await reorderCategories(sorted.map((c, i) => ({ id: c.id, sort_order: i + 1 })));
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

// ─── Helpers ──────────────────────────────────────────────────────────────────
function toggleExpand(id: number) {
  if (expandedIds.value.has(id)) {
    expandedIds.value.delete(id);
  } else {
    expandedIds.value.add(id);
  }
  expandedIds.value = new Set(expandedIds.value);
}

function getFieldCount(tpl: DocumentTemplate): number {
  const fm = tpl.field_mappings;
  return (fm?.database_fields?.length ?? 0) + (fm?.custom_fields?.length ?? 0);
}

function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return "N/A";
  return fmtDate(dateStr);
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
  CERTIFICATE: "text-emerald-500",
  BINDER: "text-blue-500",
  INVOICE: "text-amber-500",
  POLICY: "text-violet-500",
  COMMERCIAL: "text-sky-500",
  AUTO: "text-indigo-500",
  HOME: "text-green-500",
};
function getCategoryIcon(name: string): string {
  return categoryIconMap[name.toUpperCase()] ?? "pi-folder";
}
function getCategoryIconClass(name: string): string {
  return categoryColorMap[name.toUpperCase()] ?? "text-surface-400";
}

// ─── Data loading ─────────────────────────────────────────────────────────────
async function loadAll() {
  loading.value = true;
  try {
    await Promise.all([loadCategories(), loadTemplates()]);
  } finally {
    loading.value = false;
  }
}

async function loadCategories() {
  const data = await getAllCategories();
  categories.value = data.sort((a, b) => a.sort_order - b.sort_order);
}

async function loadTemplates() {
  const params: { is_active?: boolean } = {};
  if (!showInactive.value) params.is_active = true;
  const data = await templateApi.list(params);
  templates.value = data;
}

onMounted(loadAll);
onMounted(fetchCoverageTemplates);

// ─── Template actions ─────────────────────────────────────────────────────────
function openUploadWizard() {
  showWizardDialog.value = true;
}

function openFieldMapping(tpl: DocumentTemplate) {
  router.push({ name: "admin-template-field-mapping", params: { id: tpl.id } });
}

function openGenerate(_tpl: DocumentTemplate) {
  toast.add({
    severity: "info",
    summary: "Generate Document",
    detail:
      "To generate documents from templates, navigate to a client's page and open the Documents section.",
    life: 6000,
  });
}

function openEditTemplate(tpl: DocumentTemplate) {
  editingTemplate.value = tpl;
  editForm.value = {
    name: tpl.name,
    description: tpl.description ?? "",
    category: tpl.category ?? "",
    requires_policy: tpl.requires_policy,
    policy_type: tpl.policy_type ?? null,
    show_coverages: tpl.show_coverages,
    show_certificate_holder: tpl.show_certificate_holder,
    show_named_insured: tpl.show_named_insured,
    is_active: tpl.is_active,
    template_purpose: tpl.template_purpose ?? null,
    coverage_template_id: tpl.coverage_template_id ?? null,
  };
  showEditDialog.value = true;
}

async function handleSaveTemplate() {
  if (!editingTemplate.value || !editForm.value.name) return;
  saving.value = true;
  try {
    await templateApi.update(editingTemplate.value.id, editForm.value);
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: `"${editForm.value.name}" updated`,
      life: 3000,
    });
    showEditDialog.value = false;
    await loadTemplates();
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to save",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

function confirmDeleteTemplate(tpl: DocumentTemplate) {
  confirm.require({
    group: "template-delete",
    header: "Delete Template",
    message: `Are you sure you want to delete "${tpl.name}"? This cannot be undone.`,
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    accept: async () => {
      try {
        await templateApi.delete(tpl.id);
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: `"${tpl.name}" deleted`,
          life: 3000,
        });
        await loadTemplates();
      } catch (e: any) {
        toast.add({
          severity: "error",
          summary: "Error",
          detail: e?.response?.data?.message ?? "Failed to delete",
          life: 4000,
        });
      }
    },
  });
}

// ─── Category actions ─────────────────────────────────────────────────────────
function openCreateCategory() {
  editingCategory.value = null;
  const nextOrder =
    categories.value.length > 0 ? Math.max(...categories.value.map((c) => c.sort_order)) + 1 : 1;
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
    category_type: cat.category_type,
    requires_policy: cat.requires_policy,
    sort_order: cat.sort_order,
    is_active: cat.is_active,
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
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to save",
      life: 4000,
    });
  } finally {
    saving.value = false;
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
        await Promise.all([loadCategories(), loadTemplates()]);
      } catch (e: any) {
        toast.add({
          severity: "error",
          summary: "Error",
          // Backend returns the 409 reason under 'error', not 'message' — see
          // delete_document_category() in app/api/document.py.
          detail: e?.response?.data?.error ?? e?.response?.data?.message ?? "Failed to delete",
          life: 4000,
        });
      }
    },
  });
}
</script>
