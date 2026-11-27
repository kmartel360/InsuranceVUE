<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import type { Account } from "@/services/accountsApi";
import RewriteIssueDialog from "@/modules/policy-rewrite/components/RewriteIssueDialog.vue";
import { useTabStore } from "@/stores/tabs";
import { formatDate, formatCurrency } from "@/utils/formatters";
import { policyRewriteApi, type PolicyRewriteLineQuote } from "@/services/policyRewriteApi";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import RewriteDocumentActions from "@/modules/policy-rewrite/components/RewriteDocumentActions.vue";
import { documentContextForQuote } from "@/modules/policy-rewrite/services/documentGeneration";

const props = defineProps<{
  customerCode: string;
  client?: Account;
  rewriteQuotes?: PolicyRewriteLineQuote[];
  rewriteLoading?: boolean;
  rewriteLoadError?: string;
}>();
const emit = defineEmits<{ reload: [switchTo?: string] }>();
const toast = useToast();
const router = useRouter();
const tabStore = useTabStore();
const withdrawingRewriteQuote = ref<PolicyRewriteLineQuote | null>(null);
const withdrawRewriteLoading = ref(false);
const withdrawRewriteError = ref("");
const withdrawRewriteConflict = ref(false);
const unissuedRewriteQuotes = computed(() =>
  (props.rewriteQuotes ?? []).filter(
    (quote) => quote.status === "quote" || quote.status === "withdrawn",
  ),
);
const showRewriteIssueDialog = ref(false);
const issuingRewriteQuote = ref<PolicyRewriteLineQuote | null>(null);

function openNewAutoRewriteQuote() {
  tabStore.pendingNewTab = true;
  router.push({
    name: "policy-rewrite-auto-quote-new",
    params: { customerCode: props.customerCode },
    query: { returnTo: router.currentRoute.value.fullPath },
  });
}

function openNewHomeRewriteQuote() {
  tabStore.pendingNewTab = true;
  router.push({
    name: "policy-rewrite-home-quote-new",
    params: { customerCode: props.customerCode },
    query: { returnTo: router.currentRoute.value.fullPath },
  });
}

function openNewCommercialRewriteQuote() {
  tabStore.pendingNewTab = true;
  router.push({
    name: "policy-rewrite-commercial-quote-new",
    params: { customerCode: props.customerCode },
    query: { returnTo: router.currentRoute.value.fullPath },
  });
}

function openNewGarageAutoRewriteQuote() {
  tabStore.pendingNewTab = true;
  router.push({
    name: "policy-rewrite-garage-auto-quote-new",
    params: { customerCode: props.customerCode },
    query: { returnTo: router.currentRoute.value.fullPath },
  });
}

function openEditRewriteQuote(quote: PolicyRewriteLineQuote) {
  tabStore.pendingNewTab = true;
  router.push({
    name: rewritePolicyRoute(quote, "quote-edit"),
    params: { customerCode: props.customerCode, quoteId: quote.id },
    query: { returnTo: router.currentRoute.value.fullPath },
  });
}

function openRewriteDetail(quote: PolicyRewriteLineQuote) {
  if (quote.status === "quote") return openEditRewriteQuote(quote);
  tabStore.pendingNewTab = true;
  return router.push({
    name: rewritePolicyRoute(quote, "detail"),
    params: { customerCode: props.customerCode, quoteId: quote.id },
  });
}

function issueRewriteQuote(quote: PolicyRewriteLineQuote) {
  issuingRewriteQuote.value = quote;
  showRewriteIssueDialog.value = true;
}

function openWithdrawRewriteQuote(quote: PolicyRewriteLineQuote) {
  if (quote.status !== "quote") return;
  withdrawingRewriteQuote.value = quote;
  withdrawRewriteError.value = "";
  withdrawRewriteConflict.value = false;
}

async function withdrawRewriteQuote() {
  const quote = withdrawingRewriteQuote.value;
  if (
    !quote ||
    quote.status !== "quote" ||
    withdrawRewriteLoading.value ||
    withdrawRewriteConflict.value
  )
    return;
  if (!Number.isInteger(quote.version) || quote.version < 1) {
    withdrawRewriteError.value =
      "The loaded quote has no valid version. Reload quotes before withdrawing.";
    return;
  }
  withdrawRewriteLoading.value = true;
  withdrawRewriteError.value = "";
  try {
    await policyRewriteApi.withdrawQuote(props.customerCode, quote.id, quote.version);
    withdrawingRewriteQuote.value = null;
    toast.add({
      severity: "success",
      summary: "Draft withdrawn",
      detail: "The quote was archived. Its saved revisions remain available.",
      life: 3500,
    });
    emit("reload");
  } catch (cause: unknown) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    withdrawRewriteConflict.value = response.response?.status === 409;
    withdrawRewriteError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not withdraw this draft.");
  } finally {
    withdrawRewriteLoading.value = false;
  }
}

function onRewriteIssued(quote: PolicyRewriteLineQuote) {
  showRewriteIssueDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Policy issued",
    detail:
      quote.transaction?.status === "confirmed"
        ? "The policy was issued and its financials finalized."
        : "The policy was issued with financials pending.",
    life: 4000,
  });
  emit("reload", "policies");
}

function reloadRewriteIssue() {
  showRewriteIssueDialog.value = false;
  emit("reload");
}
</script>

<template>
  <div>
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-3">
      <p class="text-sm text-surface-500 m-0">Choose a quote type to start a new policy.</p>
      <div v-if="client?.policy_rewrite_global_enabled" class="flex flex-wrap items-center gap-2">
        <Button
          label="New Auto Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewAutoRewriteQuote"
        />
        <Button
          label="New Home Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewHomeRewriteQuote"
        />
        <Button
          label="New Commercial Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewCommercialRewriteQuote"
        />
        <Button
          label="New Garage Auto Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewGarageAutoRewriteQuote"
        />
      </div>
    </div>
    <Message
      v-if="client && !client.policy_rewrite_global_enabled"
      severity="warn"
      :closable="false"
      class="mb-3"
    >
      New quotes are globally paused. Existing policies and quotes remain accessible.
    </Message>
    <section>
      <h3 class="text-base font-semibold text-surface-900 m-0">Quotes</h3>
      <p class="text-sm text-surface-500 m-0 mt-0.5 mb-3">
        Draft and withdrawn quotes. Issued policies appear in the Policies tab.
      </p>
      <Message v-if="rewriteLoadError" severity="error" :closable="false" class="mb-3">
        {{ rewriteLoadError }}
      </Message>
      <Button
        v-if="rewriteLoadError"
        label="Reload quotes"
        icon="pi pi-refresh"
        severity="secondary"
        size="small"
        class="mb-3"
        @click="emit('reload')"
      />
      <DataTable
        :value="unissuedRewriteQuotes"
        data-key="id"
        size="small"
        striped-rows
        :loading="rewriteLoading"
      >
        <template #empty>
          <div class="text-center py-5 text-surface-500 text-sm">
            No draft or withdrawn quotes. Choose a quote type above to get started.
          </div>
        </template>
        <Column field="policy_number" header="Policy #" style="min-width: 150px">
          <template #body="{ data: quote }">
            <button
              type="button"
              class="text-sm font-semibold text-primary hover:underline"
              @click="openRewriteDetail(quote)"
            >
              {{ quote.policy_number || `Quote ${quote.id}` }}
            </button>
          </template>
        </Column>
        <Column header="Term" style="min-width: 190px">
          <template #body="{ data: quote }">
            <span class="text-sm text-surface-700">
              {{ formatDate(quote.start_date) }} – {{ formatDate(quote.expiry_date) }}
            </span>
          </template>
        </Column>
        <Column field="insurance_company_name" header="Insurer" style="min-width: 140px">
          <template #body="{ data: quote }">
            <span class="text-sm text-surface-700">{{ quote.insurance_company_name }}</span>
          </template>
        </Column>
        <Column field="line_of_business_name" header="LOB" style="min-width: 110px">
          <template #body="{ data: quote }">
            <span class="text-sm text-surface-700">{{ quote.line_of_business_name }}</span>
          </template>
        </Column>
        <Column header="Premium" style="width: 125px">
          <template #body="{ data: quote }">
            <span v-if="quote.premium !== null" class="text-sm font-semibold text-surface-900">
              {{ formatCurrency(quote.premium) }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>
        <Column header="Status" style="width: 130px">
          <template #body="{ data: quote }">
            <Tag v-if="quote.status === 'withdrawn'" severity="secondary" value="Withdrawn" />
            <Tag v-else severity="info" value="Quote" />
          </template>
        </Column>
        <Column header="Actions" style="min-width: 230px">
          <template #body="{ data: quote }">
            <div class="flex items-center gap-1">
              <Button
                icon="pi pi-eye"
                aria-label="View contract snapshots"
                text
                rounded
                size="small"
                @click="openRewriteDetail(quote)"
              />
              <RewriteDocumentActions
                :customer-code="customerCode"
                :quote-id="quote.id"
                :context="documentContextForQuote(quote)"
                initial-source-key="quote"
                quote-proposal
                compact
              />
              <template v-if="quote.status === 'quote'">
                <Button
                  icon="pi pi-pencil"
                  aria-label="Edit quote"
                  v-tooltip.top="'Edit quote'"
                  text
                  rounded
                  size="small"
                  @click="openEditRewriteQuote(quote)"
                />
                <Button
                  icon="pi pi-check-circle"
                  aria-label="Issue quote"
                  v-tooltip.top="'Issue policy'"
                  text
                  rounded
                  size="small"
                  severity="success"
                  @click="issueRewriteQuote(quote)"
                />
                <Button
                  icon="pi pi-times-circle"
                  aria-label="Withdraw quote"
                  v-tooltip.top="'Withdraw draft'"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  :disabled="withdrawRewriteLoading"
                  @click="openWithdrawRewriteQuote(quote)"
                />
              </template>
            </div>
          </template>
        </Column>
      </DataTable>
    </section>
    <RewriteIssueDialog
      v-if="issuingRewriteQuote"
      v-model="showRewriteIssueDialog"
      :quote="issuingRewriteQuote"
      :customer-code="customerCode"
      :account-owner-id="client?.writing_user_id ?? null"
      @issued="onRewriteIssued"
      @reload="reloadRewriteIssue"
    />
    <Dialog
      :visible="!!withdrawingRewriteQuote"
      header="Withdraw draft?"
      modal
      :style="{ width: 'min(94vw, 440px)' }"
      :closable="!withdrawRewriteLoading"
      @update:visible="!withdrawRewriteLoading && (withdrawingRewriteQuote = null)"
    >
      <p class="m-0 text-sm text-surface-700">
        Withdraw
        <strong>{{
          withdrawingRewriteQuote?.policy_number || `Quote ${withdrawingRewriteQuote?.id}`
        }}</strong
        >? The draft and saved revisions remain in Quotes as withdrawn. No coverage or financial
        transaction changes.
      </p>
      <Message v-if="withdrawRewriteError" severity="error" :closable="false" class="mt-3">{{
        withdrawRewriteError
      }}</Message>
      <Button
        v-if="withdrawRewriteConflict"
        label="Reload quotes"
        icon="pi pi-refresh"
        severity="secondary"
        class="mt-3"
        @click="emit('reload')"
      />
      <template #footer>
        <Button
          label="Keep Draft"
          severity="secondary"
          :disabled="withdrawRewriteLoading"
          @click="withdrawingRewriteQuote = null"
        />
        <Button
          label="Withdraw Draft"
          icon="pi pi-times-circle"
          severity="danger"
          :loading="withdrawRewriteLoading"
          :disabled="withdrawRewriteConflict"
          @click="withdrawRewriteQuote"
        />
      </template>
    </Dialog>
  </div>
</template>
