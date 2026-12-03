<script setup lang="ts">
import { computed, ref } from "vue";
import { getActivePinia } from "pinia";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import type { Account } from "@/services/accountsApi";
import RewriteIssueDialog from "@/modules/policy-rewrite/components/RewriteIssueDialog.vue";
import { useAuthStore } from "@/stores/auth";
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
const authStore = getActivePinia() ? useAuthStore() : null;
function canStrict(permission: string): boolean {
  if (!authStore) return true;
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission(permission)
    : true;
}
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

function openNewFormRewriteQuote() {
  tabStore.pendingNewTab = true;
  router.push({
    name: "policy-rewrite-form-quote-new",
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
  if (quote.status === "quote" && canStrict("policies.write")) return openEditRewriteQuote(quote);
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
    <div
      v-if="canStrict('policies.write')"
      class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-3"
    >
      <p class="text-sm text-surface-500 m-0">Choose a quote type to start a new policy.</p>
      <div class="flex flex-wrap items-center gap-2">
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
        <Button
          label="New Boat / Form Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewFormRewriteQuote"
        />
      </div>
    </div>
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
        <Column field="policy_number" header="Policy #">
          <template #body="{ data: quote }">
            <div class="min-w-0">
              <button
                type="button"
                class="text-left text-sm font-semibold text-primary hover:underline tabular-nums border-none bg-transparent p-0 cursor-pointer"
                @click="openRewriteDetail(quote)"
              >
                {{ quote.policy_number || `Quote ${quote.id}` }}
              </button>
              <div class="md:hidden mt-0.5 space-y-0.5 text-[11px] text-surface-500">
                <div class="truncate">
                  <span v-if="quote.line_of_business_name" class="font-medium text-surface-700">{{
                    quote.line_of_business_name
                  }}</span>
                  <template v-if="quote.insurance_company_name">
                    &middot; {{ quote.insurance_company_name }}
                  </template>
                </div>
                <div class="flex flex-wrap items-center gap-x-2 tabular-nums">
                  <span>{{ formatDate(quote.start_date) }} – {{ formatDate(quote.expiry_date) }}</span>
                  <span v-if="quote.premium !== null" class="sm:hidden font-semibold text-surface-900">
                    &middot; {{ formatCurrency(quote.premium) }}
                  </span>
                </div>
              </div>
            </div>
          </template>
        </Column>
        <Column
          header="Term"
          header-class="hidden md:table-cell"
          body-class="hidden md:table-cell"
          style="min-width: 190px"
        >
          <template #body="{ data: quote }">
            <span class="text-sm text-surface-700 tabular-nums">
              {{ formatDate(quote.start_date) }} – {{ formatDate(quote.expiry_date) }}
            </span>
          </template>
        </Column>
        <Column
          field="insurance_company_name"
          header="Insurer"
          header-class="hidden md:table-cell"
          body-class="hidden md:table-cell"
          style="min-width: 140px"
        >
          <template #body="{ data: quote }">
            <span class="text-sm text-surface-700">{{ quote.insurance_company_name }}</span>
          </template>
        </Column>
        <Column
          field="line_of_business_name"
          header="LOB"
          header-class="hidden lg:table-cell"
          body-class="hidden lg:table-cell"
          style="min-width: 110px"
        >
          <template #body="{ data: quote }">
            <span class="text-sm text-surface-700">{{ quote.line_of_business_name }}</span>
          </template>
        </Column>
        <Column
          header="Premium"
          header-class="hidden sm:table-cell"
          body-class="hidden sm:table-cell"
          style="width: 120px"
        >
          <template #body="{ data: quote }">
            <span
              v-if="quote.premium !== null"
              class="text-sm font-semibold tabular-nums text-surface-900"
            >
              {{ formatCurrency(quote.premium) }}
            </span>
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>
        <Column
          header="Status"
          header-class="hidden sm:table-cell"
          body-class="hidden sm:table-cell"
          style="width: 110px"
        >
          <template #body="{ data: quote }">
            <Tag v-if="quote.status === 'withdrawn'" severity="secondary" value="Withdrawn" />
            <Tag v-else severity="info" value="Quote" />
          </template>
        </Column>
        <Column header="Actions">
          <template #body="{ data: quote }">
            <div class="flex flex-wrap items-center justify-end gap-0.5">
              <Button
                icon="pi pi-eye"
                aria-label="View contract snapshots"
                text
                size="small"
                severity="secondary"
                class="h-7! w-7!"
                @click="openRewriteDetail(quote)"
              />
              <RewriteDocumentActions
                v-if="canStrict('documents.generate')"
                :customer-code="customerCode"
                :quote-id="quote.id"
                :context="documentContextForQuote(quote)"
                initial-source-key="quote"
                quote-proposal
                compact
              />
              <template v-if="quote.status === 'quote'">
                <Button
                  v-if="canStrict('policies.write')"
                  icon="pi pi-pencil"
                  aria-label="Edit quote"
                  v-tooltip.top="'Edit quote'"
                  text
                  size="small"
                  severity="secondary"
                  class="h-7! w-7!"
                  @click="openEditRewriteQuote(quote)"
                />
                <Button
                  v-if="canStrict('policies.issue')"
                  icon="pi pi-check-circle"
                  aria-label="Issue quote"
                  v-tooltip.top="'Issue policy'"
                  text
                  size="small"
                  severity="success"
                  class="h-7! w-7!"
                  @click="issueRewriteQuote(quote)"
                />
                <Button
                  v-if="canStrict('policies.write')"
                  icon="pi pi-times-circle"
                  aria-label="Withdraw quote"
                  v-tooltip.top="'Withdraw draft'"
                  text
                  size="small"
                  severity="danger"
                  class="h-7! w-7!"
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
