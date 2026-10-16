<template>
  <div class="space-y-5">
    <div>
      <h2 class="text-xl font-semibold text-surface-900 m-0">Commercial Coverage Gaps</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Commercial policies with no v2 Commercial Coverage record yet.
      </p>
    </div>

    <div>
      <p class="text-sm text-surface-500 m-0 mb-3">
        <span class="font-semibold text-surface-700">{{ total ?? 0 }}</span> matching polic{{
          total === 1 ? "y" : "ies"
        }}
      </p>
      <DataTable
        :value="rows"
        :loading="loading"
        size="small"
        row-hover
        data-key="id"
        paginator
        :rows="perPage"
        :total-records="total ?? 0"
        :lazy="true"
        :first="(page - 1) * perPage"
        @page="onPage"
      >
        <Column header="Policy #" style="width: 140px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <RouterLink
              :to="`/accounts/${data.client_customer_code}`"
              class="text-sm font-semibold text-primary hover:underline"
              >{{ data.policy_number ?? "—" }}</RouterLink
            >
          </template>
        </Column>
        <Column header="Client">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <span class="text-sm text-surface-700">{{ data.client_name ?? "—" }}</span>
          </template>
        </Column>
        <Column header="Line of Business" style="width: 180px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <span class="text-sm text-surface-700">{{ data.line_of_business ?? "—" }}</span>
          </template>
        </Column>
        <Column header="Insurer" style="width: 160px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <span class="text-sm text-surface-700">{{ data.insurance_company ?? "—" }}</span>
          </template>
        </Column>
        <Column header="Status" style="width: 110px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <Tag
              :severity="statusSeverity(data.policy_status)"
              :value="data.policy_status ?? '—'"
            />
          </template>
        </Column>
        <Column header="Term" style="width: 90px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <span class="text-sm text-surface-700">{{ data.term_type ?? "—" }}</span>
          </template>
        </Column>
        <Column header="Expiry" style="width: 110px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <span class="text-sm text-surface-700">{{ formatDate(data.expiry_date) }}</span>
          </template>
        </Column>
        <Column header="Premium" style="width: 120px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <span class="text-sm font-semibold text-surface-900">{{
              formatCurrency(data.premium)
            }}</span>
          </template>
        </Column>
        <Column header="" style="width: 150px">
          <template #body="{ data }: { data: MissingCoveragePolicyRow }">
            <Button
              label="Create Coverage"
              icon="pi pi-plus"
              size="small"
              text
              @click="createCoverage(data)"
            />
          </template>
        </Column>
        <template #empty>
          <div class="text-center py-10 text-sm text-surface-400">
            {{ loading ? "Loading…" : "No commercial policies are missing a v2 coverage record." }}
          </div>
        </template>
      </DataTable>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Button from "primevue/button";
import {
  commercialCoverageV2Api,
  type MissingCoveragePolicyRow,
} from "@/services/commercialCoverageV2Api";

const router = useRouter();

const rows = ref<MissingCoveragePolicyRow[]>([]);
const loading = ref(false);
const page = ref(1);
const perPage = 25;
const total = ref<number | null>(null);

function statusSeverity(status: string | null): string {
  switch (status) {
    case "active":
      return "success";
    case "cancelled":
      return "danger";
    case "lapsed":
      return "warn";
    case "quoted":
    case "pending":
      return "info";
    default:
      return "secondary";
  }
}

function formatDate(date: string | null): string {
  if (!date) return "—";
  return new Date(date).toLocaleDateString("en-CA");
}

function formatCurrency(val: number | null): string {
  if (val == null) return "—";
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(val);
}

function createCoverage(data: MissingCoveragePolicyRow) {
  router.push({ path: "/commercial-coverage-v2/new", query: { policyId: data.id } });
}

async function load() {
  loading.value = true;
  try {
    const result = await commercialCoverageV2Api.getPoliciesMissingCoverage({
      page: page.value,
      per_page: perPage,
    });
    rows.value = result.policies;
    total.value = result.total;
  } catch {
    rows.value = [];
  } finally {
    loading.value = false;
  }
}

function onPage(event: { page: number }) {
  page.value = event.page + 1;
  void load();
}

onMounted(load);
</script>
