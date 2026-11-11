<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { policyRewriteApi, type PolicyRewriteFormBundle, type PolicyRewriteFormContract, type PolicyRewriteQuote } from "@/services/policyRewriteApi";
import { useAuthStore } from "@/stores/auth";
import PolicyRewriteCoverageFormEditor from "../components/PolicyRewriteCoverageFormEditor.vue";

const props = defineProps<{ customerCode: string; quoteId: string }>();
const router = useRouter();
const auth = useAuthStore();
const quote = ref<PolicyRewriteQuote<Record<string, unknown>> | null>(null);
const bundle = ref<PolicyRewriteFormBundle | null>(null);
const contract = ref<PolicyRewriteFormContract | null>(null);
const loading = ref(true);
const saving = ref(false);
const error = ref("");
const conflict = ref(false);

async function load() {
  loading.value = true;
  error.value = "";
  conflict.value = false;
  try {
    if (!auth.isAdmin) throw new Error("Administrator access is required to correct policy assets.");
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const [loadedQuote, formBundle] = await Promise.all([
      policyRewriteApi.getQuote(props.customerCode, id),
      policyRewriteApi.getQuoteCoverageForm(id),
    ]);
    if (loadedQuote.contract_type !== "form" || loadedQuote.status !== "issued") {
      throw new Error("Only issued Coverage Builder Rewrite policies can be corrected here.");
    }
    if (!formBundle.contract_data || formBundle.quote_version == null) {
      throw new Error("The current issued contract snapshot is unavailable.");
    }
    quote.value = loadedQuote;
    bundle.value = formBundle;
    contract.value = formBundle.contract_data;
  } catch (cause) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    conflict.value = response.response?.status === 409;
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy assets could not be loaded.");
  } finally {
    loading.value = false;
  }
}
async function save() {
  if (!quote.value || !contract.value) return;
  saving.value = true;
  error.value = "";
  conflict.value = false;
  try {
    await policyRewriteApi.correctAssets(props.customerCode, quote.value.id, {
      version: quote.value.version,
      contract_data: contract.value,
    });
    await router.replace({
      name: "policy-rewrite-form-detail",
      params: { customerCode: props.customerCode, quoteId: props.quoteId },
    });
  } catch (cause) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    conflict.value = response.response?.status === 409;
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy assets could not be saved.");
  } finally {
    saving.value = false;
  }
}
function cancel() {
  void router.push({
    name: "policy-rewrite-form-detail",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
  });
}
onMounted(() => void load());
</script>

<template>
  <div class="space-y-5">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading policy assets">
      <Skeleton height="3rem" />
      <Skeleton height="18rem" />
    </div>
    <div v-else-if="error && !bundle" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button label="Back to policy" severity="secondary" @click="cancel" />
      <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
    </div>
    <template v-else-if="quote && bundle && contract">
      <header class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">Correct policy assets</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ quote.policy_number || `Policy ${quote.id}` }} · {{ quote.line_of_business_name }}
          </p>
        </div>
        <Button
          label="Back to policy"
          icon="pi pi-arrow-left"
          severity="secondary"
          text
          @click="cancel"
        />
      </header>

      <Message severity="info" :closable="false">
        This is an audited correction to the current contract record. It does not create a policy
        change or alter premium, commission, or financial transactions.
      </Message>
      <Message v-if="error" severity="error" :closable="false">
        {{ error }}
        <Button
          v-if="conflict"
          label="Reload current assets"
          icon="pi pi-refresh"
          text
          size="small"
          @click="load"
        />
      </Message>

      <PolicyRewriteCoverageFormEditor
        v-model="contract"
        :form="bundle.form"
        :source-context="bundle.source_context"
      />

      <div class="flex flex-wrap justify-end gap-2">
        <Button label="Cancel" severity="secondary" :disabled="saving" @click="cancel" />
        <Button
          label="Save correction"
          icon="pi pi-check"
          :loading="saving"
          :disabled="saving || conflict"
          @click="save"
        />
      </div>
    </template>
  </div>
</template>
