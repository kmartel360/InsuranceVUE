<template>
  <div class="p-6">
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Insurance Companies</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Insurer contact and location information</p>
      </div>
    </div>

    <!-- Search -->
    <div class="mb-4">
      <div class="relative w-80">
        <i
          class="pi pi-search absolute left-3 top-1/2 -translate-y-1/2 text-surface-400 text-sm pointer-events-none"
        />
        <InputText
          v-model="searchText"
          placeholder="Search by name, city, or province…"
          class="w-full pl-9"
          size="small"
        />
      </div>
    </div>

    <!-- Table -->
    <DataTable
      v-model:expandedRows="expandedRows"
      :value="filteredCompanies"
      size="small"
      :loading="loading"
      row-hover
      striped-rows
      data-key="id"
    >
      <!-- Expander -->
      <Column expander style="width: 3rem" />

      <!-- Company Name -->
      <Column field="name" header="Company" sortable>
        <template #body="{ data }: { data: InsuranceCompany }">
          <RouterLink
            :to="`/insurance-companies/${data.id}`"
            class="text-sm font-semibold text-primary hover:underline"
          >
            {{ data.name }}
          </RouterLink>
        </template>
      </Column>

      <!-- Location -->
      <Column header="Location" sortable sort-field="city">
        <template #body="{ data }: { data: InsuranceCompany }">
          <span class="text-sm text-surface-700">
            {{ [data.city, data.province].filter(Boolean).join(", ") || "—" }}
          </span>
        </template>
      </Column>

      <!-- Primary phone -->
      <Column header="Phone">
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

      <!-- Actions -->
      <Column style="width: 5rem">
        <template #body="{ data }: { data: InsuranceCompany }">
          <Button
            icon="pi pi-eye"
            text
            rounded
            size="small"
            severity="secondary"
            v-tooltip.top="'View Details'"
            @click="router.push(`/insurance-companies/${data.id}`)"
          />
        </template>
      </Column>

      <!-- Expanded row -->
      <template #expansion="{ data }: { data: InsuranceCompany }">
        <div class="px-4 py-3 bg-surface-50 grid grid-cols-1 md:grid-cols-3 gap-6">
          <!-- Address -->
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

          <!-- Phones -->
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

          <!-- Emails -->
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

      <!-- Empty state -->
      <template #empty>
        <div class="text-center py-10 text-sm text-surface-400">
          {{ loading ? "Loading…" : "No insurance companies found" }}
        </div>
      </template>
    </DataTable>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import InputText from "primevue/inputtext";
import Button from "primevue/button";
import { insuranceCompaniesApi, type InsuranceCompany } from "@/services/insuranceCompaniesApi";

const router = useRouter();
const toast = useToast();

const companies = ref<InsuranceCompany[]>([]);
const loading = ref(false);
const searchText = ref("");
const expandedRows = ref<Record<number, boolean>>({});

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
</script>
