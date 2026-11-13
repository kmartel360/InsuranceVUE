<script setup lang="ts">
import { onActivated, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import { policyRewriteApi, type PolicyRewriteQuote } from "@/services/policyRewriteApi";
import PolicyRewriteAutoQuoteForm from "@/components/policies/PolicyRewriteAutoQuoteForm.vue";
import RewriteGenerateDocumentDialog from "../components/RewriteGenerateDocumentDialog.vue";
import { useTabStore } from "@/stores/tabs";

const props = defineProps<{ customerCode: string; quoteId?: string }>();
const route = useRoute();
const router = useRouter();
const tabStore = useTabStore();
const pageKey = route.fullPath;
const requestedReturn = typeof route.query.returnTo === "string" ? route.query.returnTo : "";
const resolvedReturn = requestedReturn.startsWith("/accounts/")
  ? router.resolve(requestedReturn)
  : null;
const returnTo =
  resolvedReturn?.name === "account-detail" && resolvedReturn.params.id === props.customerCode
    ? requestedReturn
    : `/accounts/${encodeURIComponent(props.customerCode)}?tab=quotes`;
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const quote = ref<PolicyRewriteQuote | null>(null);
const loading = ref(true);
const loadError = ref("");
const formKey = ref(0);
const saving = ref(false);
const showDocuments = ref(false);
let completed = false;

async function load() {
  loading.value = true;
  loadError.value = "";
  try {
    const quoteId = props.quoteId == null ? null : Number(props.quoteId);
    if (quoteId != null && (!Number.isSafeInteger(quoteId) || quoteId < 1)) {
      throw new Error("This Auto quote link is invalid.");
    }
    const [loadedAccount, loadedMembers, loadedQuote] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
      quoteId == null
        ? Promise.resolve(null)
        : policyRewriteApi.getAutoQuote(props.customerCode, quoteId),
    ]);
    if (loadedQuote?.status === "issued") {
      throw new Error("This Auto quote has already been issued and cannot be edited.");
    }
    if (!loadedQuote && !loadedAccount.policy_rewrite_available) {
      throw new Error(
        "Starting an Auto quote requires account enrollment and the global policy-rewrite switch.",
      );
    }
    account.value = loadedAccount;
    members.value = loadedMembers;
    quote.value = loadedQuote;
    formKey.value += 1;
    completed = false;
    tabStore.setTitle(
      pageKey,
      `${props.quoteId ? "Edit" : "New"} Auto Quote · ${loadedAccount.name}`,
    );
  } catch (error: unknown) {
    const response = error as { response?: { data?: { message?: string } } };
    loadError.value =
      response.response?.data?.message ??
      (error instanceof Error ? error.message : "Could not load the Auto quote workspace.");
  } finally {
    loading.value = false;
  }
}

async function returnToAccount() {
  completed = true;
  await router.push(returnTo);
  tabStore.close(pageKey);
}

onMounted(() => void load());
onActivated(() => {
  if (completed) void load();
});
</script>

<template>
  <div>
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading Auto quote workspace">
      <Skeleton height="3rem" />
      <Skeleton height="22rem" />
    </div>
    <div v-else-if="loadError" class="space-y-4">
      <Message severity="error" :closable="false">{{ loadError }}</Message>
      <Button label="Back to quotes" severity="secondary" @click="returnToAccount" />
      <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
    </div>
    <PolicyRewriteAutoQuoteForm
      v-else-if="account"
      :key="formKey"
      :customer-code="customerCode"
      :members="members"
      :quote="quote"
      :account="account"
      @saved="returnToAccount"
      @cancel="returnToAccount"
      @busy="saving = $event"
    >
      <template #heading>
        <div class="flex flex-wrap items-center gap-3">
          <Button
            icon="pi pi-arrow-left"
            aria-label="Back to account quotes"
            text
            rounded
            severity="secondary"
            size="small"
            :disabled="saving"
            @click="returnToAccount"
          />
          <div>
            <h2 class="text-2xl font-bold text-surface-900 m-0">
              {{ quoteId ? "Edit Auto Quote" : "New Auto Quote" }}
            </h2>
            <p class="text-sm text-surface-500 m-0 mt-0.5">
              Ontario OAP-1<span v-if="account"> · {{ account.name }}</span> · Policy rewrite pilot
            </p>
          </div>
          <Button
            v-if="quote"
            label="Generate document"
            icon="pi pi-file"
            severity="secondary"
            class="ml-auto"
            :disabled="saving"
            @click="showDocuments = true"
          />
        </div>
      </template>
    </PolicyRewriteAutoQuoteForm>
    <RewriteGenerateDocumentDialog
      v-if="quote && showDocuments"
      v-model="showDocuments"
      :customer-code="customerCode"
      :quote-id="quote.id"
      contract-type="auto"
      preview-on-success
      :line-of-business-id="quote.line_of_business_id"
    />
  </div>
</template>
