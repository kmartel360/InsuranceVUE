<template>
  <div class="p-6">
    <!-- Header -------------------------------------------------------------->
    <div class="flex items-start justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Insurance Companies</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Manage insurer records and contact information
        </p>
      </div>
      <Button v-if="isAdmin" label="Add Company" icon="pi pi-plus" @click="openNew" />
    </div>

    <!-- Search ------------------------------------------------------------->
    <div class="mb-4">
      <div class="relative w-80">
        <i
          class="pi pi-search absolute left-3 top-1/2 -translate-y-1/2 text-surface-400 text-sm pointer-events-none"
        />
        <InputText
          v-model="searchText"
          placeholder="Search by name, city, province..."
          class="w-full pl-9"
          size="small"
        />
      </div>
    </div>

    <!-- Table -------------------------------------------------------------->
    <DataTable
      v-model:expandedRows="expandedRows"
      :value="filteredCompanies"
      size="small"
      :loading="loading"
      row-hover
      striped-rows
      data-key="id"
    >
      <!-- Expander ----------------------------------------------------------->
      <Column expander style="width: 3rem" />

      <!-- Company Name -------------------------------------------------------->
      <Column field="name" header="Company" sortable>
        <template #body="{ data }: { data: InsuranceCompany }">
          <RouterLink
            :to="`/admin/insurance-companies/${data.id}`"
            class="text-sm font-semibold text-primary hover:underline"
          >
            {{ data.name }}
          </RouterLink>
        </template>
      </Column>

      <!-- Location ----------------------------------------------------------->
      <Column header="Location" sortable sort-field="city">
        <template #body="{ data }: { data: InsuranceCompany }">
          <span class="text-sm text-surface-700">
            {{ [data.city, data.province].filter(Boolean).join(", ") || "—" }}
          </span>
        </template>
      </Column>

      <!-- Contact summary ---------------------------------------------------->
      <Column header="Contact">
        <template #body="{ data }: { data: InsuranceCompany }">
          <span class="text-sm text-surface-500">
            <template v-if="data.phones && data.phones.length > 0">
              {{ data.phones[0].number }}
            </template>
            <template v-else-if="data.phone">
              {{ data.phone }}
            </template>
            <span v-else class="text-surface-300">—</span>
          </span>
        </template>
      </Column>

      <!-- Actions ----------------------------------------------------------->
      <Column header="Actions" style="width: 9rem">
        <template #body="{ data }: { data: InsuranceCompany }">
          <div class="flex gap-1">
            <Button
              icon="pi pi-eye"
              text
              size="small"
              severity="secondary"
              v-tooltip.top="'View Detail'"
              @click="viewCompany(data)"
            />
            <Button
              v-if="isAdmin"
              icon="pi pi-pencil"
              text
              size="small"
              severity="secondary"
              v-tooltip.top="'Edit'"
              @click="openEdit(data)"
            />
            <Button
              v-if="isAdmin"
              icon="pi pi-trash"
              text
              size="small"
              severity="danger"
              v-tooltip.top="'Delete'"
              @click="confirmDelete(data)"
            />
          </div>
        </template>
      </Column>

      <!-- Expanded row -------------------------------------------------------->
      <template #expansion="{ data }: { data: InsuranceCompany }">
        <div class="px-4 py-3 bg-surface-50 grid grid-cols-1 md:grid-cols-3 gap-6">
          <!-- Address --------------------------------------------------------->
          <div>
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              Address
            </p>
            <template v-if="data.address1 || data.city">
              <p class="text-sm text-surface-700 m-0">{{ data.address1 || "—" }}</p>
              <p v-if="data.address2" class="text-sm text-surface-700 m-0">{{ data.address2 }}</p>
              <p class="text-sm text-surface-700 m-0">
                {{ [data.city, data.province, data.postal_code].filter(Boolean).join(", ") }}
              </p>
            </template>
            <p v-else class="text-sm text-surface-300 m-0">No address on file</p>
          </div>

          <!-- Phones ---------------------------------------------------------->
          <div>
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              Phones
            </p>
            <template v-if="data.phones && data.phones.length > 0">
              <div v-for="(ph, i) in data.phones" :key="i" class="flex gap-2 mb-1">
                <span class="text-xs text-surface-400 capitalize w-16 shrink-0">{{ ph.type }}</span>
                <span class="text-sm text-surface-700">{{ ph.number }}</span>
              </div>
            </template>
            <template v-else-if="data.phone">
              <span class="text-sm text-surface-700">{{ data.phone }}</span>
            </template>
            <p v-else class="text-sm text-surface-300 m-0">No phones on file</p>
          </div>

          <!-- Emails ---------------------------------------------------------->
          <div>
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              Emails
            </p>
            <template v-if="data.emails && data.emails.length > 0">
              <div v-for="(em, i) in data.emails" :key="i" class="flex gap-2 mb-1">
                <span class="text-xs text-surface-400 capitalize w-16 shrink-0">{{ em.type }}</span>
                <span class="text-sm text-surface-700">{{ em.email }}</span>
              </div>
            </template>
            <p v-else class="text-sm text-surface-300 m-0">No emails on file</p>
          </div>
        </div>
      </template>

      <!-- Empty state --------------------------------------------------------->
      <template #empty>
        <div class="text-center py-10 text-sm text-surface-400">
          {{ loading ? "Loading…" : "No insurance companies found" }}
        </div>
      </template>
    </DataTable>

    <!-- Create / Edit Dialog ------------------------------------------------->
    <Dialog
      v-model:visible="dialogVisible"
      :header="editingCompany ? 'Edit Company' : 'New Insurance Company'"
      modal
      :style="{ width: '42rem' }"
      :draggable="false"
    >
      <div class="flex flex-col gap-4 mt-1">
        <!-- Name ----------------------------------------------------------->
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Company Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="form.name"
            class="w-full"
            :invalid="formErrors.name"
            maxlength="200"
            @blur="validateName"
          />
          <small v-if="formErrors.name" class="text-red-500 text-xs"
            >Company name is required</small
          >
        </div>

        <!-- Address lines -------------------------------------------------->
        <div class="grid grid-cols-1 gap-3">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Address Line 1</label
            >
            <InputText v-model="form.address1" class="w-full" />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Address Line 2</label
            >
            <InputText v-model="form.address2" class="w-full" />
          </div>
        </div>

        <!-- City / Province / Postal ---------------------------------------->
        <div class="grid grid-cols-3 gap-3">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >City</label
            >
            <InputText v-model="form.city" class="w-full" />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Province</label
            >
            <InputText
              v-model="form.province"
              class="w-full"
              maxlength="2"
              :invalid="formErrors.province"
              @blur="validateProvince"
            />
            <small v-if="formErrors.province" class="text-red-500 text-xs">Max 2 characters</small>
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Postal Code</label
            >
            <InputText v-model="form.postal_code" class="w-full" />
          </div>
        </div>

        <!-- Phones & Emails -------------------------------------------------->
        <div class="border border-surface-200 rounded-lg p-4">
          <PhoneEmailEditor v-model:phones="form.phones" v-model:emails="form.emails" />
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" text @click="dialogVisible = false" />
        <Button
          :label="editingCompany ? 'Save Changes' : 'Create Company'"
          :loading="saving"
          @click="saveCompany"
        />
      </template>
    </Dialog>

    <!-- Confirm Delete ----------------------------------------------------->
    <ConfirmDialog group="ic-delete" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Button from "primevue/button";
import ConfirmDialog from "primevue/confirmdialog";
import {
  insuranceCompaniesApi,
  type InsuranceCompany,
  type InsuranceCompanyForm,
  type PhoneEntry,
  type EmailEntry,
} from "@/services/insuranceCompaniesApi";
import PhoneEmailEditor from "@/components/ui/PhoneEmailEditor.vue";
import { useAuthStore } from "@/stores/auth";

// ─── Setup ────────────────────────────────────────────────────────────────────

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const authStore = useAuthStore();

const isAdmin = computed(() => authStore.user?.is_admin ?? false);

// ─── State ────────────────────────────────────────────────────────────────────

const companies = ref<InsuranceCompany[]>([]);
const loading = ref(false);
const searchText = ref("");
const expandedRows = ref<Record<number, boolean>>({});

// Dialog
const dialogVisible = ref(false);
const saving = ref(false);
const editingCompany = ref<InsuranceCompany | null>(null);

const emptyForm = (): InsuranceCompanyForm & { phones: PhoneEntry[]; emails: EmailEntry[] } => ({
  name: "",
  address1: "",
  address2: "",
  city: "",
  province: "",
  postal_code: "",
  phones: [],
  emails: [],
});

const form = ref(emptyForm());
const formErrors = ref({ name: false, province: false });

// ─── Computed ─────────────────────────────────────────────────────────────────

const filteredCompanies = computed(() => {
  const q = searchText.value.trim().toLowerCase();
  if (!q) return companies.value;
  return companies.value.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      (c.city ?? "").toLowerCase().includes(q) ||
      (c.province ?? "").toLowerCase().includes(q),
  );
});

// ─── Load ─────────────────────────────────────────────────────────────────────

async function load() {
  loading.value = true;
  try {
    companies.value = await insuranceCompaniesApi.list();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load insurance companies",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
}

onMounted(load);

// ─── Navigation ───────────────────────────────────────────────────────────────

function viewCompany(company: InsuranceCompany) {
  router.push(`/admin/insurance-companies/${company.id}`);
}

// ─── Dialog ───────────────────────────────────────────────────────────────────

function openNew() {
  editingCompany.value = null;
  form.value = emptyForm();
  formErrors.value = { name: false, province: false };
  dialogVisible.value = true;
}

function openEdit(company: InsuranceCompany) {
  editingCompany.value = company;
  form.value = {
    name: company.name,
    address1: company.address1 ?? "",
    address2: company.address2 ?? "",
    city: company.city ?? "",
    province: company.province ?? "",
    postal_code: company.postal_code ?? "",
    phones: (company.phones ?? []).map((p) => ({ ...p })),
    emails: (company.emails ?? []).map((e) => ({ ...e })),
  };
  formErrors.value = { name: false, province: false };
  dialogVisible.value = true;
}

function validateName(): boolean {
  formErrors.value.name = !form.value.name.trim();
  return !formErrors.value.name;
}

function validateProvince(): boolean {
  const prov = form.value.province ?? "";
  formErrors.value.province = prov.length > 2;
  return !formErrors.value.province;
}

function validateAll(): boolean {
  const n = validateName();
  const p = validateProvince();
  return n && p;
}

async function saveCompany() {
  if (!validateAll()) return;
  saving.value = true;
  try {
    const payload: InsuranceCompanyForm = {
      name: form.value.name.trim(),
      phones: form.value.phones.filter((p) => p.number.trim()),
      emails: form.value.emails.filter((e) => e.email.trim()),
    };
    if (form.value.address1?.trim()) payload.address1 = form.value.address1.trim();
    if (form.value.address2?.trim()) payload.address2 = form.value.address2.trim();
    if (form.value.city?.trim()) payload.city = form.value.city.trim();
    if (form.value.province?.trim()) payload.province = form.value.province.trim().toUpperCase();
    if (form.value.postal_code?.trim()) payload.postal_code = form.value.postal_code.trim();

    if (editingCompany.value) {
      const updated = await insuranceCompaniesApi.update(editingCompany.value.id, payload);
      const idx = companies.value.findIndex((c) => c.id === updated.id);
      if (idx >= 0) companies.value[idx] = updated;
      toast.add({
        severity: "success",
        summary: "Saved",
        detail: `${updated.name} updated`,
        life: 3000,
      });
    } else {
      const created = await insuranceCompaniesApi.create(payload);
      companies.value.push(created);
      companies.value.sort((a, b) => a.name.localeCompare(b.name));
      toast.add({
        severity: "success",
        summary: "Created",
        detail: `${created.name} added`,
        life: 3000,
      });
    }
    dialogVisible.value = false;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to save company",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

// ─── Delete ───────────────────────────────────────────────────────────────────

function confirmDelete(company: InsuranceCompany) {
  confirm.require({
    group: "ic-delete",
    header: "Delete Company",
    message: `Are you sure you want to delete "${company.name}"? This cannot be undone.`,
    icon: "pi pi-exclamation-triangle",
    rejectLabel: "Cancel",
    acceptLabel: "Delete",
    acceptClass: "p-button-danger",
    accept: () => deleteCompany(company),
  });
}

async function deleteCompany(company: InsuranceCompany) {
  try {
    await insuranceCompaniesApi.delete(company.id);
    companies.value = companies.value.filter((c) => c.id !== company.id);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: `${company.name} removed`,
      life: 3000,
    });
  } catch (err: any) {
    const status = err?.response?.status;
    if (status === 409) {
      toast.add({
        severity: "warn",
        summary: "Cannot Delete",
        detail: "This company has associated policies and cannot be deleted.",
        life: 5000,
      });
    } else {
      toast.add({
        severity: "error",
        summary: "Error",
        detail: "Failed to delete company",
        life: 4000,
      });
    }
  }
}
</script>
