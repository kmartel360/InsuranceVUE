<template>
  <div>
    <div class="flex items-center justify-between mb-4">
      <p class="text-sm text-surface-500 m-0">
        Standalone OAP-1 auto policies linked to this account.
      </p>
      <Button icon="pi pi-plus" label="New Auto Policy" size="small" @click="goNew" />
    </div>

    <div v-if="loading" class="py-10 text-center text-surface-400 text-sm">Loading…</div>

    <div v-else-if="policies.length === 0" class="py-10 text-center text-surface-400">
      <i class="pi pi-car text-4xl mb-3 block opacity-30" />
      <p class="text-sm m-0">No auto policies yet.</p>
      <Button
        label="Bind First Policy"
        size="small"
        severity="secondary"
        outlined
        class="mt-3"
        @click="goNew"
      />
    </div>

    <DataTable v-else :value="policies" size="small" striped-rows>
      <Column field="policy_number" header="Policy #" style="width: 160px">
        <template #body="{ data }">
          <span class="text-sm font-semibold text-surface-900">{{ data.policy_number }}</span>
        </template>
      </Column>
      <Column field="insurer_name" header="Insurer">
        <template #body="{ data }">
          <span class="text-sm text-surface-700">{{ data.insurer_name ?? "—" }}</span>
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
          <span v-if="data.premium != null" class="text-sm font-semibold text-primary">
            {{ fmtCurrency(data.premium) }}
          </span>
          <span v-else class="text-surface-300">—</span>
        </template>
      </Column>
      <Column field="policy_status" header="Status" style="width: 100px">
        <template #body="{ data }">
          <Tag :severity="statusSeverity(data.policy_status)" :value="data.policy_status" />
        </template>
      </Column>
      <Column header="" style="width: 100px" body-class="text-right">
        <template #body="{ data }">
          <div class="flex items-center justify-end gap-1">
            <Button
              icon="pi pi-pencil"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip="'Make a change'"
              @click="router.push(`/auto-policies/${data.id}/change`)"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip="'View policy'"
              @click="router.push(`/auto-policies/${data.id}`)"
            />
          </div>
        </template>
      </Column>
    </DataTable>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import { autoApi, type AutoPolicy } from "@/services/autoPolicyApi";

const props = defineProps<{
  customerCode: string;
  insuredName: string;
}>();

const router = useRouter();
const toast = useToast();

const policies = ref<AutoPolicy[]>([]);
const loading = ref(true);

async function load() {
  loading.value = true;
  try {
    const res = await autoApi.listPolicies({ customer_code: props.customerCode });
    policies.value = res.data;
  } catch {
    toast.add({ severity: "error", summary: "Failed to load auto policies", life: 3000 });
  } finally {
    loading.value = false;
  }
}

function goNew() {
  // Pass account context via query params so the wizard can pre-populate
  router.push({
    path: "/auto-policies/new",
    query: {
      customer_code: props.customerCode,
      insured_name: props.insuredName,
    },
  });
}

function statusSeverity(s: string) {
  if (s === "active") return "success";
  if (s === "cancelled") return "danger";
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
