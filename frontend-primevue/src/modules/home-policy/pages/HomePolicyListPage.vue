<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Home Policies</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Homeowner, condo &amp; tenant policies</p>
      </div>
      <Button
        icon="pi pi-plus"
        label="New Policy"
        size="small"
        @click="router.push('/home-policies/new')"
      />
    </div>

    <!-- Filters -->
    <Card class="mb-4">
      <template #content>
        <div class="flex items-center gap-3">
          <IconField class="flex-1">
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="search"
              placeholder="Search by policy number or insured name…"
              class="w-full"
              @update:model-value="onSearch"
            />
          </IconField>
          <Select
            v-model="statusFilter"
            :options="STATUS_OPTIONS"
            option-label="label"
            option-value="value"
            placeholder="All statuses"
            show-clear
            style="width: 180px"
            @update:model-value="load"
          />
        </div>
      </template>
    </Card>

    <!-- Table -->
    <Card>
      <template #content>
        <DataTable
          :value="policies"
          :loading="loading"
          size="small"
          striped-rows
          paginator
          :rows="25"
          :total-records="total"
          lazy
          @page="onPage"
        >
          <template #empty>No home policies found.</template>

          <Column field="policy_number" header="Policy #" style="width: 160px">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.policy_number }}</span>
            </template>
          </Column>

          <Column field="insured_name" header="Insured">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.insured_name }}</span>
            </template>
          </Column>

          <Column field="insurer_name" header="Insurer" style="width: 180px">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{ data.insurer_name ?? "—" }}</span>
            </template>
          </Column>

          <Column field="start_date" header="Effective" style="width: 120px">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.start_date }}</span>
            </template>
          </Column>

          <Column field="expiry_date" header="Expiry" style="width: 120px">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.expiry_date ?? "—" }}</span>
            </template>
          </Column>

          <Column field="premium" header="Premium" style="width: 130px">
            <template #body="{ data }">
              <span v-if="data.premium != null" class="text-sm font-semibold text-surface-900">
                {{ fmtCurrency(data.premium) }}
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column field="policy_status" header="Status" style="width: 110px">
            <template #body="{ data }">
              <Tag :severity="statusSeverity(data.policy_status)" :value="data.policy_status" />
            </template>
          </Column>

          <Column header="" style="width: 60px" body-class="text-right">
            <template #body="{ data }">
              <Button
                icon="pi pi-arrow-right"
                text
                rounded
                severity="secondary"
                size="small"
                @click="router.push(`/home-policies/${data.id}`)"
              />
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import InputText from "primevue/inputtext";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import Select from "primevue/select";
import { homeApi, type HomePolicy } from "@/services/homePolicyApi";

const router = useRouter();
const toast = useToast();

const policies = ref<HomePolicy[]>([]);
const total = ref(0);
const loading = ref(false);
const search = ref("");
const statusFilter = ref<string | null>(null);
const currentPage = ref(1);

const STATUS_OPTIONS = [
  { value: "quote", label: "Quote" },
  { value: "active", label: "Active" },
  { value: "cancelled", label: "Cancelled" },
  { value: "expired", label: "Expired" },
];

async function load() {
  loading.value = true;
  try {
    const params: Parameters<typeof homeApi.listPolicies>[0] = { page: currentPage.value };
    if (search.value) params.search = search.value;
    if (statusFilter.value) params.status = statusFilter.value;
    const res = await homeApi.listPolicies(params);
    policies.value = res.data;
    total.value = res.total;
  } catch {
    toast.add({ severity: "error", summary: "Failed to load policies", life: 3000 });
  } finally {
    loading.value = false;
  }
}

let searchTimer: ReturnType<typeof setTimeout> | null = null;
function onSearch() {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(load, 300);
}

function onPage(e: { page: number }) {
  currentPage.value = e.page + 1;
  load();
}

function statusSeverity(status: string) {
  if (status === "active") return "success";
  if (status === "cancelled") return "danger";
  if (status === "quote") return "warn";
  return "secondary";
}

function fmtCurrency(n: number) {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(n);
}

onMounted(load);
</script>
