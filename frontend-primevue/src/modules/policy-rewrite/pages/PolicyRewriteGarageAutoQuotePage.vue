<script setup lang="ts">
import { computed, onActivated, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import { policyRewriteApi, type PolicyRewriteQuote } from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import RewriteGarageAutoQuoteForm from "../components/RewriteGarageAutoQuoteForm.vue";
import RewriteDocumentActions from "../components/RewriteDocumentActions.vue";
import type { RewriteGarageAutoContract } from "../services/garageAutoContract";

const props = defineProps<{ customerCode: string; quoteId?: string }>();
const route = useRoute();
const router = useRouter();
const tabStore = useTabStore();
const pageKey = computed(() => route.fullPath);
const returnTo = computed(() => {
  const requestedReturn = typeof route.query.returnTo === "string" ? route.query.returnTo : "";
  const resolvedReturn = requestedReturn.startsWith("/accounts/")
    ? router.resolve(requestedReturn)
    : null;
  return resolvedReturn?.name === "account-detail" &&
    resolvedReturn.params.id === props.customerCode
    ? requestedReturn
    : `/accounts/${encodeURIComponent(props.customerCode)}?tab=quotes`;
});

const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const quote = ref<PolicyRewriteQuote<RewriteGarageAutoContract> | null>(null);
const loading = ref(true);
const loadError = ref("");
const formKey = ref(0);
const saving = ref(false);
let completed = false;
let loadSeq = 0;

async function load() {
  const seq = ++loadSeq;
  loading.value = true;
  loadError.value = "";
  try {
    const quoteId = props.quoteId == null ? null : Number(props.quoteId);
    if (quoteId != null && (!Number.isSafeInteger(quoteId) || quoteId < 1)) {
      throw new Error("This Garage Auto quote link is invalid.");
    }
    const [loadedAccount, loadedMembers, loadedQuote] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
      quoteId == null
        ? Promise.resolve(null)
        : policyRewriteApi.getQuote<RewriteGarageAutoContract>(props.customerCode, quoteId),
    ]);
    if (seq !== loadSeq) return;
    if (
      loadedQuote &&
      loadedQuote.contract_type !== "garage_auto" &&
      loadedQuote.coverage_type !== "garage_auto"
    ) {
      throw new Error("This quote does not use a Garage Auto contract.");
    }
    if (loadedQuote?.status !== undefined && loadedQuote.status !== "quote") {
      throw new Error("Only unissued Garage Auto quotes can be edited.");
    }
    account.value = loadedAccount;
    members.value = loadedMembers;
    quote.value = loadedQuote;
    formKey.value += 1;
    completed = false;
    tabStore.setTitle(
      pageKey.value,
      `${loadedQuote ? "Edit" : "New"} Garage Auto Quote · ${loadedAccount.name}`,
    );
  } catch (cause: unknown) {
    if (seq !== loadSeq) return;
    const response = cause as { response?: { data?: { message?: string } } };
    loadError.value =
      response.response?.data?.message ??
      (cause instanceof Error
        ? cause.message
        : "Could not load the Garage Auto quote workspace.");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}

async function returnToAccount() {
  completed = true;
  const key = pageKey.value;
  await router.push(returnTo.value);
  tabStore.close(key);
}

onMounted(() => void load());
watch(
  () => [props.customerCode, props.quoteId],
  () => void load(),
);
onActivated(() => {
  if (completed) void load();
});
</script>

<template>
  <div>
    <div
      v-if="loading"
      class="space-y-4"
      role="status"
      aria-label="Loading Garage Auto quote workspace"
    >
      <Skeleton height="3rem" />
      <Skeleton height="22rem" />
    </div>
    <div v-else-if="loadError" class="space-y-4">
      <Message severity="error" :closable="false">{{ loadError }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to quotes" severity="secondary" @click="returnToAccount" />
        <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
      </div>
    </div>
    <RewriteGarageAutoQuoteForm
      v-else-if="account"
      :key="formKey"
      :customer-code="customerCode"
      :members="members"
      :quote="quote"
      :account="account"
      @saved="returnToAccount"
      @cancel="returnToAccount"
      @busy="saving = $event"
      @reload="load"
    >
      <template #heading>
        <div class="flex flex-wrap items-center gap-3">
          <Button
            icon="pi pi-arrow-left"
            aria-label="Back to account quotes"
            text
            severity="secondary"
            size="small"
            class="h-8! w-8! shrink-0"
            :disabled="saving"
            @click="returnToAccount"
          />
          <div>
            <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
              {{ quote ? "Edit Garage Auto Quote" : "New Garage Auto Quote" }}
            </h2>
            <p class="m-0 mt-0.5 text-xs text-surface-500">
              Ontario Garage Form (OAF 4)<span v-if="account"> · {{ account.name }}</span>
            </p>
          </div>
          <RewriteDocumentActions
            v-if="quote"
            :customer-code="customerCode"
            :quote-id="quote.id"
            :context="{
              contractType: 'garage_auto',
              lineOfBusinessId: quote.line_of_business_id,
            }"
            initial-source-key="quote"
            menu-mode
            class="ml-auto"
            :disabled="saving"
          />
        </div>
      </template>
    </RewriteGarageAutoQuoteForm>
  </div>
</template>
