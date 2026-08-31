<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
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
          <h2 class="text-2xl font-bold text-surface-900 m-0">{{ policy.policy_number }}</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policy.insured_name }}
            <span v-if="mainPolicy?.insurance_company"> · {{ mainPolicy.insurance_company }}</span>
          </p>
        </div>
        <Tag :severity="statusSeverity(policy.policy_status)" :value="policy.policy_status" class="ml-2" />
      </div>
      <Button
        icon="pi pi-pencil"
        label="Make a Change"
        size="small"
        @click="router.push(`/auto-policies/${policy.id}/change`)"
      />
    </div>

    <!-- KPI strip: prefer main Policy data when available -->
    <div class="grid grid-cols-2 gap-4 mb-6 md:grid-cols-4">
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Insurer</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.insurance_company ?? policy.insurer_name ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Effective</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.start_date ?? policy.start_date }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Expiry</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.expiry_date ?? policy.expiry_date ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Premium</p>
          <p class="text-2xl font-bold text-primary m-0 mt-1">
            {{ premiumDisplay }}
          </p>
        </template>
      </Card>
    </div>

    <!-- Vehicles -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Vehicles
          <span class="text-xs text-surface-400 font-normal ml-2">{{ policy.vehicles?.length ?? 0 }}</span>
        </span>
      </template>
      <template #content>
        <DataTable :value="policy.vehicles ?? []" size="small" class="text-xs">
          <template #empty><span class="text-surface-400">No vehicles.</span></template>
          <Column header="Vehicle">
            <template #body="{ data }">
              <span class="font-semibold text-surface-900">{{ data.year }} {{ data.make }} {{ data.model }}</span>
              <span v-if="data.trim" class="text-surface-500 ml-1">{{ data.trim }}</span>
            </template>
          </Column>
          <Column field="vin" header="VIN">
            <template #body="{ data }"><span class="text-surface-700">{{ data.vin ?? '—' }}</span></template>
          </Column>
          <Column field="plate" header="Plate">
            <template #body="{ data }"><span class="text-surface-700">{{ data.plate ?? '—' }}</span></template>
          </Column>
          <Column field="use_code" header="Use">
            <template #body="{ data }"><span class="text-surface-500 capitalize">{{ data.use_code ?? '—' }}</span></template>
          </Column>
          <Column header="Coverages" style="width: 300px">
            <template #body="{ data }">
              <div class="flex flex-wrap gap-1">
                <Tag
                  v-for="c in activeCoverages(data)"
                  :key="c.coverage_code"
                  :value="coverageShortLabel(c.coverage_code)"
                  severity="secondary"
                  class="text-xs"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Drivers -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Drivers
          <span class="text-xs text-surface-400 font-normal ml-2">{{ policy.drivers?.length ?? 0 }}</span>
        </span>
      </template>
      <template #content>
        <DataTable :value="policy.drivers ?? []" size="small" class="text-xs">
          <template #empty><span class="text-surface-400">No drivers.</span></template>
          <Column header="Name">
            <template #body="{ data }">
              <span class="font-semibold text-surface-900">{{ data.first_name }} {{ data.last_name }}</span>
            </template>
          </Column>
          <Column field="date_of_birth" header="DOB">
            <template #body="{ data }"><span class="text-surface-700">{{ data.date_of_birth ?? '—' }}</span></template>
          </Column>
          <Column field="licence_class" header="Class">
            <template #body="{ data }"><span class="text-surface-700">{{ data.licence_class ?? '—' }}</span></template>
          </Column>
          <Column field="licence_number" header="Licence #">
            <template #body="{ data }"><span class="text-surface-700">{{ data.licence_number ?? '—' }}</span></template>
          </Column>
          <Column field="role" header="Role">
            <template #body="{ data }">
              <Tag
                :severity="data.role === 'principal' ? 'info' : data.role === 'excluded' ? 'danger' : 'secondary'"
                :value="data.role ?? '—'"
              />
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Named Insureds -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Named Insureds</span>
      </template>
      <template #content>
        <div v-if="!mainPolicy || mainPolicy.policy_insureds?.length === 0" class="text-sm text-surface-400 py-2">None recorded.</div>
        <div v-else class="flex flex-wrap gap-3">
          <div
            v-for="pi in mainPolicy.policy_insureds"
            :key="pi.id"
            class="flex items-center gap-2"
          >
            <span class="text-sm font-semibold text-surface-900">{{ pi.member ? `${pi.member.first_name ?? ''} ${pi.member.last_name ?? ''}`.trim() || pi.member.company_name : '—' }}</span>
            <Tag :value="pi.role.replace(/_/g, ' ')" severity="secondary" class="text-xs" />
          </div>
        </div>
      </template>
    </Card>

    <!-- Vehicles -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Vehicles
          <span class="text-xs text-surface-400 font-normal ml-2">{{ policy.vehicles?.length ?? 0 }}</span>
        </span>
      </template>
      <template #content>
        <DataTable :value="policy.vehicles ?? []" size="small" class="text-xs">
          <template #empty><span class="text-surface-400">No vehicles on record. Use Make a Change to add vehicles.</span></template>
          <Column header="Vehicle">
            <template #body="{ data }">
              <span class="font-semibold text-surface-900">{{ data.year }} {{ data.make }} {{ data.model }}</span>
              <span v-if="data.trim" class="text-surface-500 ml-1">{{ data.trim }}</span>
            </template>
          </Column>
          <Column field="vin" header="VIN">
            <template #body="{ data }"><span class="text-surface-700">{{ data.vin ?? '—' }}</span></template>
          </Column>
          <Column field="plate" header="Plate">
            <template #body="{ data }"><span class="text-surface-700">{{ data.plate ?? '—' }}</span></template>
          </Column>
          <Column field="use_code" header="Use">
            <template #body="{ data }"><span class="text-surface-500 capitalize">{{ data.use_code ?? '—' }}</span></template>
          </Column>
          <Column header="Coverages" style="width: 300px">
            <template #body="{ data }">
              <div class="flex flex-wrap gap-1">
                <Tag
                  v-for="c in activeCoverages(data)"
                  :key="c.coverage_code"
                  :value="coverageShortLabel(c.coverage_code)"
                  severity="secondary"
                  class="text-xs"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Drivers -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Drivers
          <span class="text-xs text-surface-400 font-normal ml-2">{{ policy.drivers?.length ?? 0 }}</span>
        </span>
      </template>
      <template #content>
        <DataTable :value="policy.drivers ?? []" size="small" class="text-xs">
          <template #empty><span class="text-surface-400">No drivers on record. Use Make a Change to add drivers.</span></template>
          <Column header="Name">
            <template #body="{ data }">
              <span class="font-semibold text-surface-900">{{ data.first_name }} {{ data.last_name }}</span>
            </template>
          </Column>
          <Column field="date_of_birth" header="DOB">
            <template #body="{ data }"><span class="text-surface-700">{{ data.date_of_birth ?? '—' }}</span></template>
          </Column>
          <Column field="licence_class" header="Class">
            <template #body="{ data }"><span class="text-surface-700">{{ data.licence_class ?? '—' }}</span></template>
          </Column>
          <Column field="licence_number" header="Licence #">
            <template #body="{ data }"><span class="text-surface-700">{{ data.licence_number ?? '—' }}</span></template>
          </Column>
          <Column field="role" header="Role">
            <template #body="{ data }">
              <Tag
                :severity="data.role === 'principal' ? 'info' : data.role === 'excluded' ? 'danger' : 'secondary'"
                :value="data.role ?? '—'"
              />
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Transaction History (from main policy) -->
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
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import ProgressSpinner from "primevue/progressspinner";
import { autoApi, type AutoPolicy, type AutoVehicleCoverage } from "@/services/autoApi";
import { policiesApi, type PolicyEvent, type Policy } from "@/services/policiesApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);

const policy = ref<AutoPolicy | null>(null);
const mainPolicy = ref<Policy | null>(null);
const loading = ref(true);
const eventsLoading = ref(true);
const events = ref<PolicyEvent[]>([]);

const premiumDisplay = computed(() => {
  const p = mainPolicy.value?.latest_premium ?? mainPolicy.value?.premium ?? policy.value?.premium;
  return p != null ? fmtCurrency(Number(p)) : '—';
});

const SHORT_LABELS: Record<string, string> = {
  tpl: "TPL", accident_benefits: "AB", dcpd: "DCPD", uninsured: "Unins.",
  collision: "Coll.", comprehensive: "Comp.", all_perils: "All Perils",
  specified_perils: "Spec. Perils", loss_of_use: "LOU", opcf27: "OPCF27",
};

function activeCoverages(vehicle: { coverages: AutoVehicleCoverage[] }) {
  return (vehicle.coverages ?? []).filter((c) => !c.is_waived);
}

function coverageShortLabel(code: string) {
  return SHORT_LABELS[code] ?? code;
}

function statusSeverity(s: string) {
  if (s === "active") return "success";
  if (s === "cancelled") return "danger";
  return "secondary";
}

function fmtCurrency(n: number) {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 }).format(n);
}

onMounted(async () => {
  try {
    policy.value = await autoApi.getPolicy(policyId);
  } catch {
    toast.add({ severity: "error", summary: "Policy not found", life: 3000 });
    return;
  } finally {
    loading.value = false;
  }

  // Load main Policy for financial data, insureds, transactions
  const linkedId = policy.value?.linked_policy_id;
  if (linkedId) {
    try {
      mainPolicy.value = await policiesApi.get(linkedId);
    } catch { /* non-fatal — show AutoPolicy data instead */ }

    try {
      events.value = await policiesApi.listEvents({ policy_id: linkedId, per_page: 50 });
    } catch { /* non-fatal */ } finally {
      eventsLoading.value = false;
    }
  } else {
    eventsLoading.value = false;
  }
});
</script>
