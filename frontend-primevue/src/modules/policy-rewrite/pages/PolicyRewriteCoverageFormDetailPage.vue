<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import { policyRewriteApi, type PolicyRewriteFormBundle, type PolicyRewriteQuote } from "@/services/policyRewriteApi";
import PolicyRewriteCoverageFormEditor from "../components/PolicyRewriteCoverageFormEditor.vue";
import { useAuthStore } from "@/stores/auth";
import { useTabStore } from "@/stores/tabs";

const props = defineProps<{ customerCode: string; quoteId: string }>();
const router = useRouter();
const auth = useAuthStore();
const tabs = useTabStore();
const quote = ref<PolicyRewriteQuote<Record<string, unknown>> | null>(null);
const bundle = ref<PolicyRewriteFormBundle | null>(null);
const loading = ref(true);
const error = ref("");
const pageKey = window.location.pathname;

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const [loadedQuote, formBundle] = await Promise.all([
      policyRewriteApi.getQuote(props.customerCode, id),
      policyRewriteApi.getQuoteCoverageForm(id),
    ]);
    if (loadedQuote.contract_type !== "form") {
      throw new Error("This policy does not use a Coverage Builder Rewrite form.");
    }
    if (loadedQuote.status !== "issued") {
      await router.replace({
        name: "policy-rewrite-form-quote-edit",
        params: { customerCode: props.customerCode, quoteId: id },
      });
      return;
    }
    quote.value = loadedQuote;
    bundle.value = formBundle;
    tabs.setTitle(pageKey, `Commercial Policy · ${loadedQuote.policy_number ?? loadedQuote.id}`);
  } catch (cause) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy could not be loaded.");
  } finally {
    loading.value = false;
  }
}
function openAssets() {
  void router.push({
    name: "policy-rewrite-form-assets",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
  });
}
function openChanges() {
  tabs.pendingNewTab = true;
  void router.push({
    name: "policy-rewrite-form-changes",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
  });
}
function back() {
  void router.push(`/accounts/${encodeURIComponent(props.customerCode)}?tab=policies`);
}

onMounted(() => void load());
</script>

<template>
  <div class="space-y-5">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading commercial policy">
      <Skeleton height="3rem" />
      <Skeleton height="18rem" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button label="Back to account" severity="secondary" @click="back" />
      <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
    </div>
    <template v-else-if="quote && bundle?.contract_data">
      <header class="flex flex-wrap items-start justify-between gap-3">
        <div class="flex items-start gap-3">
          <Button
            icon="pi pi-arrow-left"
            aria-label="Back to account policies"
            text
            rounded
            severity="secondary"
            size="small"
            @click="back"
          />
          <div>
            <h2 class="text-2xl font-bold text-surface-900 m-0">
              {{ quote.policy_number || `Policy ${quote.id}` }}
            </h2>
            <p class="text-sm text-surface-500 m-0 mt-0.5">
              {{ quote.line_of_business_name }} · {{ quote.insurance_company_name }}
            </p>
          </div>
        </div>
        <div class="flex flex-wrap gap-2">
          <Button
            label="Policy changes"
            icon="pi pi-file-edit"
            severity="secondary"
            @click="openChanges"
          />
          <Button
            v-if="auth.isAdmin"
            label="Edit assets"
            icon="pi pi-pencil"
            severity="secondary"
            @click="openAssets"
          />
        </div>
      </header>

      <section class="grid grid-cols-2 gap-4 rounded-lg border border-surface-200 p-4 sm:grid-cols-4">
        <div>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Effective</p>
          <p class="text-sm text-surface-700 m-0 mt-1">{{ quote.start_date }}</p>
        </div>
        <div>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Expiry</p>
          <p class="text-sm text-surface-700 m-0 mt-1">{{ quote.expiry_date }}</p>
        </div>
        <div>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Total premium</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">
            {{ quote.premium == null ? "—" : new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(quote.premium) }}
          </p>
        </div>
        <div>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Status</p>
          <Tag class="mt-1" severity="success" value="Issued" />
        </div>
      </section>

      <PolicyRewriteCoverageFormEditor
        :form="bundle.form"
        :model-value="bundle.contract_data"
        :source-context="bundle.source_context"
        readonly
      />
    </template>
  </div>
</template>
