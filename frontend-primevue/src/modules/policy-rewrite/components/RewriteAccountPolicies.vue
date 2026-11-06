<script setup lang="ts">
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import type { PolicyRewriteQuote } from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { formatCurrency, formatDate } from "@/utils/formatters";

defineProps<{
  policies: PolicyRewriteQuote[];
  customerCode: string;
  loading: boolean;
  error: string;
}>();
defineEmits<{ reload: [] }>();
const router = useRouter();
const tabs = useTabStore();
function open(customerCode: string, policy: PolicyRewriteQuote) {
  tabs.pendingNewTab = true;
  return router.push({
    name: "policy-rewrite-auto-detail",
    params: { customerCode, quoteId: policy.id },
  });
}
</script>

<template>
  <section
    v-if="policies.length || loading || error"
    class="mb-6 space-y-3"
    aria-label="Issued rewrite Auto policies"
  >
    <div>
      <h3 class="m-0 text-base font-semibold text-surface-900">Policy-rewrite Auto policies</h3>
      <p class="m-0 mt-0.5 text-sm text-surface-500">
        Issued contracts. Financial readiness is separate from coverage dates.
      </p>
    </div>
    <div v-if="error" class="space-y-2">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button
        label="Reload rewrite policies"
        icon="pi pi-refresh"
        severity="secondary"
        size="small"
        @click="$emit('reload')"
      />
    </div>
    <DataTable :value="policies" data-key="id" size="small" :loading="loading">
      <template #empty
        ><span class="text-sm text-surface-700">{{
          error ? "Rewrite policies could not be loaded." : "No issued rewrite policies."
        }}</span></template
      >
      <Column header="Policy #">
        <template #body="{ data }">
          <button
            type="button"
            class="text-sm font-semibold text-primary hover:underline"
            @click="open(customerCode, data)"
          >
            {{ data.policy_number || `Auto policy ${data.id}` }}
          </button>
        </template>
      </Column>
      <Column header="Insurer">
        <template #body="{ data }"
          ><span class="text-sm text-surface-700">{{ data.insurance_company_name }}</span></template
        >
      </Column>
      <Column header="LOB">
        <template #body="{ data }"
          ><span class="text-sm text-surface-700">{{ data.line_of_business_name }}</span></template
        >
      </Column>
      <Column header="Term">
        <template #body="{ data }"
          ><span class="text-sm text-surface-700"
            >{{ formatDate(data.start_date) }} – {{ formatDate(data.expiry_date) }}</span
          ></template
        >
      </Column>
      <Column header="Net term premium">
        <template #body="{ data }"
          ><span class="text-sm font-semibold text-surface-900">{{
            data.financial_summary
              ? data.financial_summary.premium_complete
                ? formatCurrency(data.financial_summary.net_term_premium)
                : "Incomplete — premium pending"
              : formatCurrency(data.premium)
          }}</span></template
        >
      </Column>
      <Column header="Status">
        <template #body><Tag value="Issued" severity="success" /></template>
      </Column>
      <Column header="Financials">
        <template #body="{ data }">
          <Tag
            v-if="data.transaction && data.financial_summary?.pending_transactions"
            :value="`Pending (${data.financial_summary.pending_transactions})`"
            severity="warn"
          />
          <Tag
            v-else-if="data.transaction?.status === 'confirmed'"
            value="Finalized"
            severity="success"
          />
          <Tag v-else-if="data.transaction?.status === 'pending'" value="Pending" severity="warn" />
          <Tag v-else value="Transaction missing" severity="danger" />
        </template>
      </Column>
      <Column header="Actions">
        <template #body="{ data }"
          ><Button
            icon="pi pi-eye"
            aria-label="View issued rewrite policy"
            text
            rounded
            size="small"
            @click="open(customerCode, data)"
        /></template>
      </Column>
    </DataTable>
  </section>
</template>
