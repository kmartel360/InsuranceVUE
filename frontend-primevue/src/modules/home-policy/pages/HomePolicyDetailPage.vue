<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!record" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back" size="small" severity="secondary" class="mt-4" @click="router.back()" />
  </div>

  <div v-else>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div class="flex items-center gap-3">
        <Button icon="pi pi-arrow-left" text rounded severity="secondary" size="small" @click="router.back()" />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">{{ record.policy.policy_number }}</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policyTypeLabel }} · {{ record.policy.insurance_company ?? '—' }}
          </p>
        </div>
        <Tag :severity="statusSeverity(record.policy.policy_status)" :value="record.policy.policy_status" class="ml-2" />
      </div>
      <Button
        icon="pi pi-pencil"
        label="Make a Change"
        size="small"
        @click="router.push(`/home-policy/${policyId}/change`)"
      />
    </div>

    <!-- KPI strip -->
    <div class="grid grid-cols-2 gap-4 mb-6 md:grid-cols-4">
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Insurer</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ record.policy.insurance_company ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Effective</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ record.policy.start_date ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Expiry</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ record.policy.expiry_date ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Premium</p>
          <p class="text-2xl font-bold text-primary m-0 mt-1">
            {{ record.policy.premium != null ? fmtCurrency(record.policy.premium) : '—' }}
          </p>
        </template>
      </Card>
    </div>

    <!-- Coverage summary + risk location -->
    <div class="grid grid-cols-1 gap-4 mb-4 md:grid-cols-2">
      <!-- Coverage amounts -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Coverage</span>
        </template>
        <template #content>
          <div v-if="!detail" class="text-sm text-surface-400 py-2">
            No coverage data yet.
            <Button
              label="Add Coverage"
              size="small"
              text
              class="ml-2"
              @click="router.push(`/home-policy/${policyId}/change`)"
            />
          </div>
          <div v-else class="space-y-2">
            <div v-if="detail.dwelling_limit != null" class="flex justify-between text-sm">
              <span class="text-surface-500">Dwelling</span>
              <span class="font-semibold text-surface-900">{{ fmtCurrency(detail.dwelling_limit) }}</span>
            </div>
            <div v-if="detail.improvements_limit != null" class="flex justify-between text-sm">
              <span class="text-surface-500">Improvements &amp; Betterments</span>
              <span class="font-semibold text-surface-900">{{ fmtCurrency(detail.improvements_limit) }}</span>
            </div>
            <div v-if="detail.contents_limit != null" class="flex justify-between text-sm">
              <span class="text-surface-500">Contents</span>
              <span class="font-semibold text-surface-900">{{ fmtCurrency(detail.contents_limit) }}</span>
            </div>
            <div v-if="detail.liability_limit != null" class="flex justify-between text-sm">
              <span class="text-surface-500">Liability</span>
              <span class="font-semibold text-surface-900">{{ fmtCurrency(detail.liability_limit) }}</span>
            </div>
            <div v-if="detail.additional_living != null" class="flex justify-between text-sm">
              <span class="text-surface-500">Additional Living Expense</span>
              <span class="font-semibold text-surface-900">{{ fmtCurrency(detail.additional_living) }}</span>
            </div>
            <div v-if="detail.all_peril_deductible != null" class="flex justify-between text-sm border-t border-surface-100 pt-2 mt-2">
              <span class="text-surface-500">All-Peril Deductible</span>
              <span class="text-surface-700">{{ fmtCurrency(detail.all_peril_deductible) }}</span>
            </div>
            <div class="flex justify-between text-sm">
              <span class="text-surface-500">Contents Coverage</span>
              <span class="text-surface-700">{{ detail.all_risk_contents ? 'All Risk' : 'Named Perils' }}</span>
            </div>
          </div>
        </template>
      </Card>

      <!-- Risk location -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Risk Location</span>
        </template>
        <template #content>
          <div v-if="!detail?.risk_address && !detail?.year_built" class="text-sm text-surface-400 py-2">
            No property details yet.
          </div>
          <div v-else class="space-y-2 text-sm">
            <div v-if="detail?.risk_address" class="text-surface-900 font-semibold">
              {{ detail.risk_address }}<span v-if="detail.risk_city">, {{ detail.risk_city }}</span>
              <span v-if="detail.risk_province"> {{ detail.risk_province }}</span>
              <span v-if="detail.risk_postal_code">  {{ detail.risk_postal_code }}</span>
            </div>
            <div class="grid grid-cols-2 gap-x-4 gap-y-1 mt-2">
              <template v-if="detail?.year_built">
                <span class="text-surface-500">Year Built</span>
                <span class="text-surface-700">{{ detail.year_built }}</span>
              </template>
              <template v-if="detail?.construction_type">
                <span class="text-surface-500">Construction</span>
                <span class="text-surface-700 capitalize">{{ detail.construction_type }}</span>
              </template>
              <template v-if="detail?.roof_type">
                <span class="text-surface-500">Roof</span>
                <span class="text-surface-700">{{ detail.roof_type.replace(/_/g, ' ') }}</span>
              </template>
              <template v-if="detail?.roof_year">
                <span class="text-surface-500">Roof Updated</span>
                <span class="text-surface-700">{{ detail.roof_year }}</span>
              </template>
              <template v-if="detail?.square_footage">
                <span class="text-surface-500">Square Footage</span>
                <span class="text-surface-700">{{ detail.square_footage.toLocaleString() }} sq ft</span>
              </template>
            </div>
          </div>
        </template>
      </Card>
    </div>

    <!-- Named Insureds + Mortgagee -->
    <div class="grid grid-cols-1 gap-4 mb-4 md:grid-cols-2">
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Named Insureds</span>
        </template>
        <template #content>
          <div v-if="record.policy.policy_insureds.length === 0" class="text-sm text-surface-400 py-2">None recorded.</div>
          <div v-else class="space-y-1">
            <div
              v-for="pi in record.policy.policy_insureds"
              :key="pi.id"
              class="flex items-center justify-between"
            >
              <span class="text-sm font-semibold text-surface-900">{{ pi.name }}</span>
              <Tag :value="pi.role.replace(/_/g, ' ')" severity="secondary" class="text-xs" />
            </div>
          </div>
        </template>
      </Card>

      <Card v-if="detail?.mortgagee_name">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Mortgagee / Loss Payee</span>
        </template>
        <template #content>
          <p class="text-sm font-semibold text-surface-900 m-0">{{ detail.mortgagee_name }}</p>
          <p v-if="detail.mortgagee_address" class="text-sm text-surface-500 m-0 mt-0.5">{{ detail.mortgagee_address }}</p>
        </template>
      </Card>
    </div>

    <!-- Endorsements -->
    <Card v-if="detail?.endorsements?.length" class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Endorsements</span>
      </template>
      <template #content>
        <div class="flex flex-wrap gap-2">
          <div
            v-for="e in detail.endorsements"
            :key="e.code"
            class="flex flex-col items-start rounded-lg border border-surface-200 px-3 py-2 text-xs"
          >
            <span class="font-semibold text-surface-900">{{ e.label }}</span>
            <span v-if="e.limit != null" class="text-surface-500">Limit: {{ fmtCurrency(e.limit) }}</span>
            <span v-if="e.deductible != null" class="text-surface-500">Ded: {{ fmtCurrency(e.deductible) }}</span>
          </div>
        </div>
      </template>
    </Card>

    <!-- Transaction history -->
    <Card>
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Transaction History</span>
      </template>
      <template #content>
        <div v-if="eventsLoading" class="py-6 text-center text-surface-400 text-sm">Loading…</div>
        <div v-else-if="events.length === 0" class="py-6 text-center text-surface-400 text-sm">No transactions yet.</div>
        <DataTable v-else :value="events" size="small">
          <Column field="statement_month" header="Month" style="width: 110px">
            <template #body="{ data }"><span class="text-sm text-surface-700">{{ data.statement_month ?? '—' }}</span></template>
          </Column>
          <Column field="transaction_type" header="Type" style="width: 90px">
            <template #body="{ data }"><span class="text-sm text-surface-700">{{ data.transaction_type }}</span></template>
          </Column>
          <Column field="premium" header="Premium" style="width: 130px">
            <template #body="{ data }">
              <span v-if="data.premium != null" class="text-sm font-semibold text-surface-900">{{ fmtCurrency(data.premium) }}</span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>
          <Column field="actual_commission" header="Commission" style="width: 130px">
            <template #body="{ data }">
              <span v-if="data.actual_commission != null" class="text-sm font-semibold text-primary">{{ fmtCurrency(data.actual_commission) }}</span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>
          <Column field="transaction_date" header="Date" style="width: 110px">
            <template #body="{ data }"><span class="text-sm text-surface-500">{{ data.transaction_date ?? '—' }}</span></template>
          </Column>
        </DataTable>
      </template>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import Tag from "primevue/tag";
import ProgressSpinner from "primevue/progressspinner";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import { homeApi, POLICY_TYPES, type HomePolicyRecord, type HomePolicyDetail } from "@/services/homeApi";
import { policiesApi, type PolicyEvent } from "@/services/policiesApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);

const record = ref<HomePolicyRecord | null>(null);
const loading = ref(true);
const eventsLoading = ref(true);
const events = ref<PolicyEvent[]>([]);

const detail = computed<HomePolicyDetail | null>(() => record.value?.detail ?? null);

const policyTypeLabel = computed(() => {
  const t = detail.value?.policy_type;
  return POLICY_TYPES.find((p) => p.value === t)?.label ?? (record.value?.policy.line_of_business ?? "Home Policy");
});

function fmtCurrency(v: number): string {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", minimumFractionDigits: 0, maximumFractionDigits: 0 }).format(v);
}

function statusSeverity(s: string): "success" | "danger" | "warn" | "secondary" {
  return s === "active" ? "success" : s === "cancelled" ? "danger" : s === "lapsed" ? "warn" : "secondary";
}

onMounted(async () => {
  try {
    record.value = await homeApi.get(policyId);
  } catch {
    toast.add({ severity: "error", summary: "Failed to load policy", life: 3000 });
  } finally {
    loading.value = false;
  }

  try {
    events.value = await policiesApi.listEvents({ policy_id: policyId, per_page: 50 });
  } catch {
    // non-critical
  } finally {
    eventsLoading.value = false;
  }
});
</script>
