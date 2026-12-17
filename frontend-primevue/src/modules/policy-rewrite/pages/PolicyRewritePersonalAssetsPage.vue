<script setup lang="ts">
import { onActivated, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import {
  policyRewriteApi,
  defaultRewritePolicyInformation,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
} from "@/services/policyRewriteApi";
import { useAuthStore } from "@/stores/auth";
import PolicyRewriteAutoQuoteForm from "@/components/policies/PolicyRewriteAutoQuoteForm.vue";
import RewriteHomeQuoteForm from "../components/RewriteHomeQuoteForm.vue";
import RewriteGarageAutoQuoteForm from "../components/RewriteGarageAutoQuoteForm.vue";
import {
  normalizeRewriteHomeContract,
  type RewriteHomeContract,
} from "../services/homeReferenceApi";
import {
  normalizeGarageAutoContract,
  type RewriteGarageAutoContract,
} from "../services/garageAutoContract";

const props = defineProps<{
  customerCode: string;
  quoteId: string;
  coverageType: "auto" | "home" | "garage_auto";
}>();
const auth = useAuthStore();
const router = useRouter();
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const autoQuote = ref<PolicyRewriteQuote | null>(null);
const homeQuote = ref<PolicyRewriteQuote<RewriteHomeContract> | null>(null);
const garageAutoQuote = ref<PolicyRewriteQuote<RewriteGarageAutoContract> | null>(null);
const loading = ref(true);
const error = ref("");
const formKey = ref(0);

function back() {
  const routeSegment = props.coverageType === "garage_auto" ? "garage-auto" : props.coverageType;
  return router.push({
    name: `policy-rewrite-${routeSegment}-detail`,
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
  });
}

async function currentQuote<TContract>(id: number) {
  const [quote, changes] = await Promise.all([
    policyRewriteApi.getQuote<TContract>(props.customerCode, id),
    policyRewriteApi.listChanges<TContract>(props.customerCode, id),
  ]);
  if (quote.status !== "issued" || quote.contract_type !== props.coverageType)
    throw new Error("This policy is not supported by this asset editor.");
  if (quote.is_historical_stub)
    throw new Error("Historical stub terms are read-only and cannot have assets edited.");
  if (quote.version !== changes.version)
    throw new Error("The policy changed while loading. Reload before correcting assets.");
  return {
    ...quote,
    contract_data: changes.latest_contract.contract_data,
    named_insureds: changes.latest_contract.named_insureds,
    policy_information: {
      ...defaultRewritePolicyInformation(),
      ...changes.latest_contract.policy_information,
    },
    resolved_addresses: changes.latest_contract.resolved_addresses,
  };
}

let loadSeq = 0;

async function load() {
  const seq = ++loadSeq;
  loading.value = true;
  error.value = "";
  autoQuote.value = null;
  homeQuote.value = null;
  garageAutoQuote.value = null;
  try {
    if (!auth.isAdmin)
      throw new Error("Administrator access is required to correct policy assets.");
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const [loadedAccount, loadedMembers] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
    ]);
    if (seq !== loadSeq) return;
    account.value = loadedAccount;
    members.value = loadedMembers;
    if (props.coverageType === "home") {
      const quote = await currentQuote<RewriteHomeContract>(id);
      if (seq !== loadSeq) return;
      homeQuote.value = {
        ...quote,
        contract_data: normalizeRewriteHomeContract(quote.contract_data),
      };
    } else if (props.coverageType === "garage_auto") {
      const quote = await currentQuote<RewriteGarageAutoContract>(id);
      if (seq !== loadSeq) return;
      garageAutoQuote.value = {
        ...quote,
        contract_data: normalizeGarageAutoContract(quote.contract_data),
      };
    } else {
      const quote = await currentQuote<PolicyRewriteQuote["contract_data"]>(id);
      if (seq !== loadSeq) return;
      if (
        !Array.isArray(quote.contract_data.vehicles) ||
        !Array.isArray(quote.contract_data.drivers)
      )
        throw new Error("The saved Auto contract is invalid.");
      autoQuote.value = quote;
    }
    formKey.value++;
  } catch (cause) {
    if (seq !== loadSeq) return;
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The policy assets could not be loaded.");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}

async function save<TContract>(payload: PolicyRewriteQuoteInput<TContract>) {
  const quote = homeQuote.value ?? autoQuote.value ?? garageAutoQuote.value;
  if (!quote) throw new Error("Reload the policy before correcting assets.");
  await policyRewriteApi.correctAssets(props.customerCode, quote.id, {
    version: quote.version,
    contract_data: payload.contract_data,
    ...(payload.policy_information ? { policy_information: payload.policy_information } : {}),
    ...(payload.refresh_account_address ? { refresh_account_address: true } : {}),
  });
}

onMounted(() => void load());
watch(
  () => [props.customerCode, props.quoteId, props.coverageType],
  () => void load(),
);
let firstActivation = true;
onActivated(() => {
  if (firstActivation) firstActivation = false;
  else void load();
});
</script>

<template>
  <div class="space-y-4">
    <header>
      <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">Edit assets</h2>
      <p class="text-xs tabular-nums text-surface-500 m-0 mt-0.5">
        {{
          homeQuote?.policy_number ||
          autoQuote?.policy_number ||
          garageAutoQuote?.policy_number ||
          coverageType
        }}
      </p>
    </header>
    <div v-if="loading" role="status" aria-label="Loading policy assets" class="space-y-4">
      <Skeleton height="3rem" border-radius="2px" />
      <Skeleton height="18rem" border-radius="2px" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button label="Back to policy" severity="secondary" @click="back" />
      <Button label="Retry" severity="secondary" @click="load" />
    </div>
    <template v-else-if="account">
      <Message severity="info" :closable="false">
        This audited correction updates recorded assets only. It does not create a policy change or
        alter premium, commission or financial transactions.
      </Message>
      <RewriteHomeQuoteForm
        v-if="homeQuote"
        :key="formKey"
        :customer-code="customerCode"
        :account="account"
        :members="members"
        :quote="homeQuote"
        :change-draft="{ save }"
        asset-correction
        @saved="back"
        @cancel="back"
        @reload="load"
      />
      <PolicyRewriteAutoQuoteForm
        v-else-if="autoQuote"
        :key="formKey"
        :customer-code="customerCode"
        :account="account"
        :members="members"
        :quote="autoQuote"
        :change-draft="{ effectiveDate: autoQuote.start_date, save }"
        asset-correction
        @saved="back"
        @cancel="back"
        @reload="load"
      />
      <RewriteGarageAutoQuoteForm
        v-else-if="garageAutoQuote"
        :key="formKey"
        :customer-code="customerCode"
        :account="account"
        :members="members"
        :quote="garageAutoQuote"
        :change-draft="{ save }"
        asset-correction
        @saved="back"
        @cancel="back"
        @reload="load"
      />
    </template>
  </div>
</template>
