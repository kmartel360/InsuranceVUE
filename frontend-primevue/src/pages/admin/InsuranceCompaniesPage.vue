<template>
  <div class="space-y-4">
    <!-- Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Insurance Companies
        </h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Manage carrier directory, commission agreements, short-rate tables, and auto offerings
        </p>
      </div>
      <div class="flex items-center gap-2">
        <Button
          icon="pi pi-refresh"
          severity="secondary"
          outlined
          size="small"
          aria-label="Refresh insurance companies"
          :loading="loading"
          @click="load"
        />
        <Button
          v-if="canManageInsurers"
          label="Add Company"
          icon="pi pi-plus"
          size="small"
          @click="openNewDrawer"
        />
      </div>
    </header>

    <!-- 4-Cell Joined Hairline Admin Readiness Strip -->
    <section
      aria-label="Carrier directory summary"
      class="grid grid-cols-2 gap-px overflow-hidden rounded-[2px] border border-surface-200 bg-surface-200 lg:grid-cols-4"
    >
      <div class="bg-surface-0 px-4 py-3.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Total Carriers
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ loading && companies.length === 0 ? "—" : companies.length }}
        </div>
        <div class="mt-0.5 text-xs text-surface-500">Active insurers in directory</div>
      </div>

      <button
        type="button"
        class="cursor-pointer border-none bg-surface-0 px-4 py-3.5 text-left transition-colors hover:bg-surface-50"
        @click="readinessFilter = missingAgreementsCount > 0 ? 'missing_agreements' : 'all'"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Commission Agreements
          </span>
          <span
            v-if="missingAgreementsCount > 0"
            class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300"
          >
            {{ missingAgreementsCount }} missing
          </span>
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ withAgreementsCount }}
          <span class="text-sm font-medium text-surface-400">/ {{ companies.length }}</span>
        </div>
        <div class="mt-0.5 text-xs text-surface-500">Carriers with active rates</div>
      </button>

      <div class="bg-surface-0 px-4 py-3.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Short Rate Tables
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ withShortRateCount }}
          <span class="text-sm font-medium text-surface-400">/ {{ companies.length }}</span>
        </div>
        <div class="mt-0.5 text-xs text-surface-500">Custom schedules configured</div>
      </div>

      <button
        type="button"
        class="cursor-pointer border-none bg-surface-0 px-4 py-3.5 text-left transition-colors hover:bg-surface-50"
        @click="readinessFilter = missingContactCount > 0 ? 'missing_contact' : 'all'"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Contact Info
          </span>
          <span
            v-if="missingContactCount > 0"
            class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
          >
            {{ missingContactCount }} incomplete
          </span>
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ withContactCount }}
          <span class="text-sm font-medium text-surface-400">/ {{ companies.length }}</span>
        </div>
        <div class="mt-0.5 text-xs text-surface-500">With phone or email on file</div>
      </button>
    </section>

    <!-- Directory Card -->
    <section class="im-panel overflow-hidden">
      <!-- Filter & Search Toolbar -->
      <div
        class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 px-4 py-2.5"
      >
        <div class="flex flex-wrap items-center gap-2.5">
          <div class="relative w-full sm:w-72 max-w-full">
            <i
              class="pi pi-search pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-xs text-surface-400"
            />
            <InputText
              v-model="searchText"
              placeholder="Search insurer, city, phone, or email…"
              class="w-full pl-8! text-xs!"
              size="small"
              aria-label="Search insurance companies"
            />
          </div>

          <div
            class="inline-flex items-center rounded border border-surface-200 bg-surface-100 p-0.5"
            role="group"
            aria-label="Filter carriers by readiness"
          >
            <button
              v-for="pill in filterPills"
              :key="pill.value"
              type="button"
              class="cursor-pointer rounded-[2px] border-none px-2.5 py-1 text-xs font-medium transition-colors"
              :class="
                readinessFilter === pill.value
                  ? 'bg-surface-0 font-semibold text-surface-900'
                  : 'bg-transparent text-surface-500 hover:text-surface-900'
              "
              :aria-pressed="readinessFilter === pill.value"
              @click="readinessFilter = pill.value"
            >
              {{ pill.label }}
              <span class="ml-1 tabular-nums opacity-70">{{ pill.count }}</span>
            </button>
          </div>
        </div>

        <div class="flex items-center gap-2">
          <Select
            v-model="sortBy"
            :options="sortOptions"
            option-label="label"
            option-value="value"
            size="small"
            class="w-48 text-xs!"
            aria-label="Sort companies"
          />
        </div>
      </div>

      <!-- Loading Skeleton -->
      <div v-if="loading && companies.length === 0" class="space-y-2 p-4">
        <Skeleton v-for="i in 6" :key="i" height="3.25rem" border-radius="2px" />
      </div>

      <!-- Clickable Directory Table (No row expander, no duplicate View/Edit buttons) -->
      <div v-else class="overflow-x-auto">
        <table class="w-full border-collapse text-sm">
          <thead>
            <tr class="border-b border-surface-200 bg-surface-50">
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Company
              </th>
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Primary Contact
              </th>
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Agreements
              </th>
              <th
                class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Short Rate
              </th>
              <th class="w-20 px-4 py-2.5 text-right" />
            </tr>
          </thead>
          <tbody>
            <tr v-if="filteredCompanies.length === 0">
              <td colspan="5" class="px-4 py-12 text-center text-sm text-surface-400">
                <i class="pi pi-building mb-2 block text-2xl opacity-40" />
                No insurance companies match your filter.
              </td>
            </tr>

            <tr
              v-for="company in filteredCompanies"
              :key="company.id"
              class="group cursor-pointer border-b border-surface-100 transition-colors last:border-b-0 hover:bg-surface-50"
              @click="openCompany(company)"
            >
              <!-- Company + Location -->
              <td class="px-4 py-3">
                <div class="flex items-center gap-3 min-w-0">
                  <div
                    class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-xs font-bold text-surface-700"
                  >
                    {{ companyInitials(company.name) }}
                  </div>
                  <div class="min-w-0">
                    <div
                      class="truncate text-sm font-semibold text-surface-900 group-hover:text-primary"
                    >
                      {{ company.name }}
                    </div>
                    <div class="truncate text-xs text-surface-500">
                      {{ formatLocation(company) }}
                    </div>
                  </div>
                </div>
              </td>

              <!-- Primary Contact (replaces the old row expander dropdown) -->
              <td class="px-4 py-3">
                <div v-if="primaryPhone(company) || primaryEmail(company)" class="space-y-0.5">
                  <div
                    v-if="primaryPhone(company)"
                    class="flex items-center gap-1.5 text-xs text-surface-700 tabular-nums"
                  >
                    <i class="pi pi-phone text-[10px] text-surface-400" />
                    <span>{{ primaryPhone(company) }}</span>
                    <span
                      v-if="extraPhonesCount(company) > 0"
                      class="rounded bg-surface-100 px-1.5 py-0.2 text-[10px] font-medium text-surface-500"
                    >
                      +{{ extraPhonesCount(company) }}
                    </span>
                  </div>
                  <div
                    v-if="primaryEmail(company)"
                    class="flex items-center gap-1.5 text-xs text-surface-500"
                  >
                    <i class="pi pi-envelope text-[10px] text-surface-400" />
                    <span class="max-w-[220px] truncate">{{ primaryEmail(company) }}</span>
                    <span
                      v-if="extraEmailsCount(company) > 0"
                      class="rounded bg-surface-100 px-1.5 py-0.2 text-[10px] font-medium text-surface-500"
                    >
                      +{{ extraEmailsCount(company) }}
                    </span>
                  </div>
                </div>
                <span v-else class="text-xs text-surface-400">No contact info</span>
              </td>

              <!-- Commission Agreements Status Badge (deep-links to Agreements tab) -->
              <td class="px-4 py-3" @click.stop>
                <button
                  type="button"
                  class="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border px-2 py-0.5 text-[11px] font-semibold tabular-nums transition-colors"
                  :class="
                    (company.active_agreements_count ?? 0) > 0
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300 dark:hover:bg-emerald-950/60'
                      : 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300 dark:hover:bg-amber-950/60'
                  "
                  :aria-label="`Manage commission agreements for ${company.name}`"
                  @click="openCompany(company, 'agreements')"
                >
                  <span
                    class="h-1.5 w-1.5 shrink-0"
                    :class="
                      (company.active_agreements_count ?? 0) > 0
                        ? 'bg-emerald-600'
                        : 'bg-amber-500'
                    "
                  />
                  {{
                    (company.active_agreements_count ?? 0) > 0
                      ? `${company.active_agreements_count} active`
                      : "None set"
                  }}
                </button>
              </td>

              <!-- Short Rate Status Badge (deep-links to Short Rate tab) -->
              <td class="px-4 py-3" @click.stop>
                <button
                  type="button"
                  class="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border px-2 py-0.5 text-[11px] font-medium tabular-nums transition-colors"
                  :class="
                    (company.short_rate_tables_count ?? 0) > 0
                      ? 'border-surface-200 bg-surface-100 text-surface-700 hover:bg-surface-200'
                      : 'border-surface-200 bg-surface-0 text-surface-400 hover:bg-surface-50 hover:text-surface-600'
                  "
                  :aria-label="`Manage short rate tables for ${company.name}`"
                  @click="openCompany(company, 'short-rate')"
                >
                  {{
                    (company.short_rate_tables_count ?? 0) > 0
                      ? `${company.short_rate_tables_count} ${company.short_rate_tables_count === 1 ? "table" : "tables"}`
                      : "Not configured"
                  }}
                </button>
              </td>

              <!-- Clean Row Affordance: overflow menu + chevron -->
              <td class="px-4 py-3 text-right" @click.stop>
                <div class="inline-flex items-center justify-end gap-1">
                  <Button
                    v-if="canManageInsurers"
                    icon="pi pi-ellipsis-h"
                    text
                    size="small"
                    severity="secondary"
                    :aria-label="`More actions for ${company.name}`"
                    @click="openRowMenu($event, company)"
                  />
                  <Button
                    icon="pi pi-chevron-right"
                    text
                    size="small"
                    severity="secondary"
                    :aria-label="`Open ${company.name}`"
                    @click="openCompany(company)"
                  />
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div
        class="flex flex-wrap items-center justify-between gap-2 border-t border-surface-100 px-4 py-2.5 text-xs text-surface-500"
      >
        <span>
          Showing {{ filteredCompanies.length }} of {{ companies.length }}
          {{ companies.length === 1 ? "company" : "companies" }}
        </span>
        <span>Click any row to manage contacts, agreements, short-rate tables, and auto offerings</span>
      </div>
    </section>

    <!-- Single Shared Row Overflow Menu -->
    <Menu ref="rowMenuRef" :model="rowMenuItems" popup />

    <!-- Add New Company Slide-Over Drawer -->
    <Drawer
      v-model:visible="drawerVisible"
      position="right"
      header="Add Insurance Company"
      :style="{ width: 'min(94vw, 34rem)' }"
    >
      <div class="flex flex-col gap-4">
        <p class="m-0 text-xs text-surface-500">
          Add the carrier's contact profile below. You can configure commission agreements,
          short-rate tables, and auto offerings immediately after creation.
        </p>

        <!-- Name -->
        <div>
          <label
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Company Name <span class="text-red-600">*</span>
          </label>
          <InputText
            v-model="form.name"
            class="w-full"
            size="small"
            placeholder="e.g. Intact Insurance"
            :invalid="formErrors.name"
            maxlength="200"
            @blur="validateName"
          />
          <small v-if="formErrors.name" class="text-xs text-red-600">
            Company name is required
          </small>
        </div>

        <!-- Address lines -->
        <div class="space-y-3">
          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Address Line 1
            </label>
            <InputText
              v-model="form.address1"
              class="w-full"
              size="small"
              placeholder="Street address"
            />
          </div>
          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Address Line 2
            </label>
            <InputText
              v-model="form.address2"
              class="w-full"
              size="small"
              placeholder="Suite, unit, floor"
            />
          </div>
        </div>

        <!-- City / Province / Postal -->
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              City
            </label>
            <InputText v-model="form.city" class="w-full" size="small" />
          </div>
          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Province
            </label>
            <InputText
              v-model="form.province"
              class="w-full"
              size="small"
              maxlength="2"
              placeholder="ON"
              :invalid="formErrors.province"
              @blur="validateProvince"
            />
            <small v-if="formErrors.province" class="text-xs text-red-600">Max 2 characters</small>
          </div>
          <div>
            <label
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Postal Code
            </label>
            <InputText
              v-model="form.postal_code"
              class="w-full tabular-nums"
              size="small"
              placeholder="N6A 1A1"
            />
          </div>
        </div>

        <!-- Phones & Emails -->
        <div class="rounded-[2px] border border-surface-200 p-3.5">
          <PhoneEmailEditor v-model:phones="form.phones" v-model:emails="form.emails" />
        </div>
      </div>

      <template #footer>
        <div class="flex items-center justify-end gap-2">
          <Button
            label="Cancel"
            severity="secondary"
            text
            size="small"
            :disabled="saving"
            @click="drawerVisible = false"
          />
          <Button
            label="Create &amp; Configure"
            icon="pi pi-arrow-right"
            icon-pos="right"
            size="small"
            :loading="saving"
            @click="createCompany"
          />
        </div>
      </template>
    </Drawer>

    <!-- Confirm Delete -->
    <ConfirmDialog group="ic-delete" />
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import ConfirmDialog from "primevue/confirmdialog";
import Drawer from "primevue/drawer";
import InputText from "primevue/inputtext";
import Menu from "primevue/menu";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import type { MenuItem } from "primevue/menuitem";
import {
  insuranceCompaniesApi,
  type EmailEntry,
  type InsuranceCompany,
  type InsuranceCompanyForm,
  type PhoneEntry,
} from "@/services/insuranceCompaniesApi";
import PhoneEmailEditor from "@/components/ui/PhoneEmailEditor.vue";
import { useAuthStore } from "@/stores/auth";

type ReadinessFilter = "all" | "missing_agreements" | "missing_contact";
type SortOption = "name" | "agreements_desc" | "agreements_asc" | "location";

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const authStore = useAuthStore();

const canManageInsurers = computed(
  () =>
    authStore.isAdmin ||
    (typeof authStore.hasPermission === "function"
      ? authStore.hasPermission("insurers.manage")
      : false),
);

// Data & Filters
const companies = ref<InsuranceCompany[]>([]);
const loading = ref(false);
const searchText = ref("");
const readinessFilter = ref<ReadinessFilter>("all");
const sortBy = ref<SortOption>("name");
let firstActivation = true;

const sortOptions: Array<{ label: string; value: SortOption }> = [
  { label: "Sort: Name (A → Z)", value: "name" },
  { label: "Sort: Most Agreements", value: "agreements_desc" },
  { label: "Sort: Fewest Agreements", value: "agreements_asc" },
  { label: "Sort: Location", value: "location" },
];

// Helpers
function primaryPhone(c: InsuranceCompany): string | null {
  if (c.phones && c.phones.length > 0) return c.phones[0]?.number ?? null;
  return null;
}

function extraPhonesCount(c: InsuranceCompany): number {
  return c.phones && c.phones.length > 1 ? c.phones.length - 1 : 0;
}

function primaryEmail(c: InsuranceCompany): string | null {
  if (c.emails && c.emails.length > 0) return c.emails[0]?.email ?? null;
  return null;
}

function extraEmailsCount(c: InsuranceCompany): number {
  return c.emails && c.emails.length > 1 ? c.emails.length - 1 : 0;
}

function hasContactInfo(c: InsuranceCompany): boolean {
  return Boolean(primaryPhone(c) || primaryEmail(c));
}

function formatLocation(c: InsuranceCompany): string {
  const loc = [c.city, c.province].filter(Boolean).join(", ");
  return loc || "Location not set";
}

function companyInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return `${words[0]![0]}${words[1]![0]}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase() || "IC";
}

// Summary KPIs
const withAgreementsCount = computed(
  () => companies.value.filter((c) => (c.active_agreements_count ?? 0) > 0).length,
);
const missingAgreementsCount = computed(
  () => companies.value.length - withAgreementsCount.value,
);
const withShortRateCount = computed(
  () => companies.value.filter((c) => (c.short_rate_tables_count ?? 0) > 0).length,
);
const withContactCount = computed(
  () => companies.value.filter((c) => hasContactInfo(c)).length,
);
const missingContactCount = computed(
  () => companies.value.length - withContactCount.value,
);

const filterPills = computed<Array<{ label: string; value: ReadinessFilter; count: number }>>(() => [
  { label: "All", value: "all", count: companies.value.length },
  { label: "Missing Agreements", value: "missing_agreements", count: missingAgreementsCount.value },
  { label: "Missing Contact", value: "missing_contact", count: missingContactCount.value },
]);

const filteredCompanies = computed(() => {
  const q = searchText.value.trim().toLowerCase();
  const list = companies.value.filter((c) => {
    if (readinessFilter.value === "missing_agreements" && (c.active_agreements_count ?? 0) > 0) {
      return false;
    }
    if (readinessFilter.value === "missing_contact" && hasContactInfo(c)) {
      return false;
    }
    if (!q) return true;
    const phoneMatch = (c.phones ?? []).some((p) => p.number.toLowerCase().includes(q));
    const emailMatch = (c.emails ?? []).some((e) => e.email.toLowerCase().includes(q));
    return (
      c.name.toLowerCase().includes(q) ||
      (c.city?.toLowerCase().includes(q) ?? false) ||
      (c.province?.toLowerCase().includes(q) ?? false) ||
      phoneMatch ||
      emailMatch
    );
  });

  return [...list].sort((a, b) => {
    if (sortBy.value === "agreements_desc") {
      return (b.active_agreements_count ?? 0) - (a.active_agreements_count ?? 0) || a.name.localeCompare(b.name);
    }
    if (sortBy.value === "agreements_asc") {
      return (a.active_agreements_count ?? 0) - (b.active_agreements_count ?? 0) || a.name.localeCompare(b.name);
    }
    if (sortBy.value === "location") {
      return formatLocation(a).localeCompare(formatLocation(b)) || a.name.localeCompare(b.name);
    }
    return a.name.localeCompare(b.name);
  });
});

// Load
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
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
    return;
  }
  void load();
});

// Navigation
function openCompany(company: InsuranceCompany, tab?: "contact" | "agreements" | "short-rate" | "auto-offerings") {
  void router.push(
    tab
      ? { path: `/admin/insurance-companies/${company.id}`, query: { tab } }
      : { path: `/admin/insurance-companies/${company.id}` },
  );
}

// Row Overflow Menu
const rowMenuRef = ref();
const activeMenuCompany = ref<InsuranceCompany | null>(null);

const rowMenuItems = computed<MenuItem[]>(() => {
  const company = activeMenuCompany.value;
  if (!company) return [];
  return [
    {
      label: "Contact & Profile",
      icon: "pi pi-id-card",
      command: () => openCompany(company, "contact"),
    },
    {
      label: "Commission Agreements",
      icon: "pi pi-file",
      command: () => openCompany(company, "agreements"),
    },
    {
      label: "Short Rate Tables",
      icon: "pi pi-table",
      command: () => openCompany(company, "short-rate"),
    },
    {
      label: "Auto Offerings",
      icon: "pi pi-car",
      command: () => openCompany(company, "auto-offerings"),
    },
    { separator: true },
    {
      label: "Delete Company",
      icon: "pi pi-trash",
      class: "text-red-600",
      command: () => confirmDelete(company),
    },
  ];
});

function openRowMenu(event: Event, company: InsuranceCompany) {
  activeMenuCompany.value = company;
  rowMenuRef.value?.toggle(event);
}

// Add Company Drawer
const drawerVisible = ref(false);
const saving = ref(false);

interface FormState {
  name: string;
  address1: string;
  address2: string;
  city: string;
  province: string;
  postal_code: string;
  phones: PhoneEntry[];
  emails: EmailEntry[];
}

function emptyForm(): FormState {
  return {
    name: "",
    address1: "",
    address2: "",
    city: "",
    province: "",
    postal_code: "",
    phones: [],
    emails: [],
  };
}

const form = ref<FormState>(emptyForm());
const formErrors = ref({ name: false, province: false });

function validateName() {
  formErrors.value.name = !form.value.name.trim();
}

function validateProvince() {
  formErrors.value.province = form.value.province.trim().length > 2;
}

function openNewDrawer() {
  form.value = emptyForm();
  formErrors.value = { name: false, province: false };
  drawerVisible.value = true;
}

async function createCompany() {
  validateName();
  validateProvince();
  if (formErrors.value.name || formErrors.value.province) return;

  const payload: InsuranceCompanyForm = {
    name: form.value.name.trim(),
    address1: form.value.address1.trim() || null,
    address2: form.value.address2.trim() || null,
    city: form.value.city.trim() || null,
    province: form.value.province.trim().toUpperCase() || null,
    postal_code: form.value.postal_code.trim() || null,
    phones: form.value.phones.filter((p) => p.number.trim()),
    emails: form.value.emails.filter((e) => e.email.trim()),
  };

  saving.value = true;
  try {
    const created = await insuranceCompaniesApi.create(payload);
    toast.add({
      severity: "success",
      summary: "Company Created",
      detail: `${created.name} added to the directory`,
      life: 3000,
    });
    drawerVisible.value = false;
    openCompany(created, "agreements");
  } catch (err: unknown) {
    const detail =
      (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
        ?.error ??
      (err as { response?: { data?: { message?: string } } })?.response?.data?.message ??
      "Failed to create company";
    toast.add({ severity: "error", summary: "Error", detail, life: 5000 });
  } finally {
    saving.value = false;
  }
}

// Delete
function confirmDelete(company: InsuranceCompany) {
  confirm.require({
    group: "ic-delete",
    header: "Delete Insurance Company",
    message: `Delete "${company.name}"? Companies referenced by policies or commission agreements cannot be deleted.`,
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await insuranceCompaniesApi.delete(company.id);
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: `${company.name} removed`,
          life: 3000,
        });
        await load();
      } catch (err: unknown) {
        const detail =
          (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
            ?.error ??
          (err as { response?: { data?: { message?: string } } })?.response?.data?.message ??
          "Could not delete company";
        toast.add({ severity: "error", summary: "Cannot Delete", detail, life: 5000 });
      }
    },
  });
}
</script>
