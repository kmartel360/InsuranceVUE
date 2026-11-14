<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { type Policy, type Client, type AccountMember } from "@/services/clientsApi";
import { policiesApi } from "@/services/policiesApi";
import EditQuoteDialog from "@/components/policies/EditQuoteDialog.vue";
import IssueQuoteDialog from "@/components/policies/IssueQuoteDialog.vue";
import RewriteIssueDialog from "@/modules/policy-rewrite/components/RewriteIssueDialog.vue";
import NewPolicyDialog from "@/components/policies/NewPolicyDialog.vue";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import { useTabStore } from "@/stores/tabs";
import { formatDate, formatCurrency } from "@/utils/formatters";
import { autoApi } from "@/services/autoPolicyApi";
import { homeApi } from "@/services/homePolicyApi";
import { policyRewriteApi, type PolicyRewriteLineQuote } from "@/services/policyRewriteApi";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import RewriteDocumentActions from "@/modules/policy-rewrite/components/RewriteDocumentActions.vue";
import { documentContextForQuote } from "@/modules/policy-rewrite/services/documentGeneration";

const props = defineProps<{
  quotes: Policy[];
  customerCode: string;
  client?: Client;
  accountMembers?: AccountMember[];
  rewriteQuotes?: PolicyRewriteLineQuote[];
  rewriteLoading?: boolean;
  rewriteLoadError?: string;
  hideLegacy?: boolean;
}>();
const emit = defineEmits<{ reload: [switchTo?: string] }>();
const toast = useToast();
const router = useRouter();
const tabStore = useTabStore();

const showNewQuoteDialog = ref(false);
const showEditQuoteDialog = ref(false);
const editingQuote = ref<Policy | null>(null);
const showIssueDialog = ref(false);
const issuingQuote = ref<Policy | null>(null);
const showDeleteConfirm = ref(false);
const deletingQuote = ref<Policy | null>(null);
const deleteLoading = ref(false);
const withdrawingRewriteQuote = ref<PolicyRewriteLineQuote | null>(null);
const withdrawRewriteLoading = ref(false);
const withdrawRewriteError = ref("");
const withdrawRewriteConflict = ref(false);
const showGenerateDialog = ref(false);
const generateDocPolicyId = ref<number | null>(null);
const unissuedRewriteQuotes = computed(() =>
  (props.rewriteQuotes ?? []).filter(
    (quote) => quote.status === "quote" || quote.status === "withdrawn",
  ),
);
const rewriteActionId = ref<number | null>(null);
const showRewriteIssueDialog = ref(false);
const issuingRewriteQuote = ref<PolicyRewriteLineQuote | null>(null);
const showRewriteQuotes = computed(() =>
  Boolean(
    props.hideLegacy ||
    props.client?.policy_rewrite_available ||
    unissuedRewriteQuotes.value.length ||
    props.rewriteLoadError,
  ),
);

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

function openNewPolicyQuote(lineOfBusinessId: number) {
  showNewQuoteDialog.value = false;
  tabStore.pendingNewTab = true;
  router.push({
    name: "policy-quote-new",
    params: { customerCode: props.customerCode, lineOfBusinessId },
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
  // Unissued quotes may have no reviewed snapshot yet, so open the editor.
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

function onCoverageV2(q: Policy) {
  tabStore.pendingNewTab = true;
  router.push({
    path: "/commercial-coverage-v2/new",
    query: { policyId: q.id, returnTo: router.currentRoute.value.fullPath },
  });
}

async function onCoverage(q: Policy) {
  // An explicit CoverageTemplate assigned to the LOB (Admin > Lines of Business)
  // always wins — it overrides the auto/home/commercial keyword heuristics below.
  if (q.coverage_template_id) {
    onCoverageV2(q);
    return;
  }
  // lob_coverage_type is authoritative; fall back to name-matching for LOBs without it set
  const lobName = (q.line_of_business ?? "").toLowerCase();
  const isAuto =
    q.lob_coverage_type === "auto" ||
    lobName.includes("auto") ||
    lobName.includes("automobile") ||
    lobName.includes("fleet") ||
    lobName.includes("garage");
  if (isAuto) {
    // q.auto_policy_id may be stale — fetch fresh if null
    let autoId: number | null = q.auto_policy_id ?? null;
    if (!autoId) {
      try {
        const fresh = await policiesApi.get(q.id);
        autoId = fresh.auto_policy_id ?? null;
      } catch {
        /* fall through */
      }
    }
    if (autoId) {
      tabStore.pendingNewTab = true;
      router.push({
        path: `/auto-policies/${autoId}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
      return;
    }
    // No AutoPolicy linked yet — convert the legacy policy on-demand (imports any
    // existing vehicle data from the legacy AutoCoverage JSON) then land on the new module.
    try {
      const autoPolicy = await autoApi.convertLegacy(q.id);
      tabStore.pendingNewTab = true;
      router.push({
        path: `/auto-policies/${autoPolicy.id}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
    } catch (err: any) {
      toast.add({
        severity: "error",
        summary: "Could not open coverage",
        detail:
          err?.response?.data?.message ??
          "Failed to set up the Auto Policy module for this policy.",
        life: 5000,
      });
    }
    return;
  }
  const isHome =
    q.lob_coverage_type === "home" ||
    lobName.includes("home") ||
    lobName.includes("tenant") ||
    lobName.includes("condo") ||
    lobName.includes("dwelling") ||
    lobName.includes("property");
  if (isHome) {
    let homeId: number | null = q.home_policy_id ?? null;
    if (!homeId) {
      try {
        const fresh = await policiesApi.get(q.id);
        homeId = fresh.home_policy_id ?? null;
      } catch {
        /* fall through */
      }
    }
    if (homeId) {
      tabStore.pendingNewTab = true;
      router.push({
        path: `/home-policies/${homeId}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
      return;
    }
    try {
      const homePolicy = await homeApi.convertLegacy(q.id);
      tabStore.pendingNewTab = true;
      router.push({
        path: `/home-policies/${homePolicy.id}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
    } catch (err: any) {
      toast.add({
        severity: "error",
        summary: "Could not open coverage",
        detail:
          err?.response?.data?.message ??
          "Failed to set up the Home Policy module for this policy.",
        life: 5000,
      });
    }
    return;
  }
  // Everything else (commercial LOBs and any unmatched LOB) goes to the v2
  // schema-driven coverage page — the legacy flat coverage page and intake
  // wizard have been removed.
  onCoverageV2(q);
}

function onEditQuote(q: Policy) {
  editingQuote.value = q;
  showEditQuoteDialog.value = true;
}

function onGenerateDoc(q: Policy) {
  generateDocPolicyId.value = q.id;
  showGenerateDialog.value = true;
}

function onEditQuoteSuccess() {
  showEditQuoteDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Quote Updated",
    detail: "Quote details saved.",
    life: 3000,
  });
  emit("reload");
}

function onEditQuoteError(msg: string) {
  toast.add({ severity: "error", summary: "Update Failed", detail: msg, life: 5000 });
}

function onOpenIssueDialog(q: Policy) {
  issuingQuote.value = q;
  showIssueDialog.value = true;
}

function onIssueSuccess() {
  showIssueDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Policy Issued",
    detail: "Policy has been issued and New Business transaction recorded.",
    life: 4000,
  });
  emit("reload", "policies");
}

function onIssueError(msg: string) {
  toast.add({ severity: "error", summary: "Issue Failed", detail: msg, life: 5000 });
}

function onOpenDeleteConfirm(q: Policy) {
  deletingQuote.value = q;
  showDeleteConfirm.value = true;
}

async function onDeleteQuote() {
  if (!deletingQuote.value) return;
  deleteLoading.value = true;
  try {
    const quote = deletingQuote.value;
    if (quote.version == null || !Number.isInteger(quote.version) || quote.version < 1) {
      throw new Error("The loaded quote has no valid version. Reload and review before deleting.");
    }
    await policiesApi.delete(quote.id, quote.version);
    showDeleteConfirm.value = false;
    toast.add({ severity: "success", summary: "Deleted", detail: "Quote deleted.", life: 3000 });
    emit("reload");
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    toast.add({
      severity: "error",
      summary: "Delete Failed",
      detail:
        resp?.message ??
        resp?.error ??
        (err instanceof Error ? err.message : "Failed to delete quote."),
      life: 5000,
    });
  } finally {
    deleteLoading.value = false;
  }
}
</script>

<template>
  <div>
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-3">
      <div class="text-sm text-surface-500">
        {{
          hideLegacy
            ? "Choose a quote type to start a new policy."
            : "Imported quotes appear here as pending policies."
        }}
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button
          v-if="client && !hideLegacy"
          label="New Quote"
          icon="pi pi-plus"
          size="small"
          @click="showNewQuoteDialog = true"
        />
        <Button
          v-if="client?.policy_rewrite_available"
          label="New Auto Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewAutoRewriteQuote"
        />
        <Button
          v-if="client?.policy_rewrite_available"
          label="New Home Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewHomeRewriteQuote"
        />
        <Button
          v-if="client?.policy_rewrite_available"
          label="New Commercial Quote"
          icon="pi pi-plus"
          size="small"
          outlined
          @click="openNewCommercialRewriteQuote"
        />
      </div>
    </div>

    <Message
      v-if="hideLegacy && client && !client.policy_rewrite_available"
      severity="warn"
      :closable="false"
      class="mb-3"
    >
      New quotes are globally paused. Existing policies and quotes remain accessible.
    </Message>

    <section v-if="showRewriteQuotes" class="mb-6">
      <div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between mb-3">
        <div>
          <h3 class="text-base font-semibold text-surface-900 m-0">
            {{ hideLegacy ? "Quotes" : "Policy-rewrite quotes" }}
          </h3>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{
              hideLegacy
                ? "Draft and withdrawn quotes. Issued policies appear in the Policies tab."
                : "These quotes use the new contract workflow and are not written to legacy policy records."
            }}
          </p>
        </div>
      </div>
      <Message
        v-if="!hideLegacy && client && !client.policy_rewrite_global_enabled"
        severity="warn"
        :closable="false"
        class="mb-3"
      >
        New quotes are globally paused. Existing rewrite quotes remain available.
      </Message>
      <Message v-if="rewriteLoadError" severity="error" :closable="false" class="mb-3">
        {{ rewriteLoadError }}
      </Message>
      <Button
        v-if="rewriteLoadError"
        label="Reload rewrite quotes"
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
          <div class="text-center py-5 text-surface-400 text-sm">
            No unissued or withdrawn policy-rewrite quotes.
          </div>
        </template>
        <Column field="policy_number" header="Policy #" style="min-width: 150px">
          <template #body="{ data: quote }">
            <button
              type="button"
              class="text-sm font-semibold text-primary hover:underline"
              @click="openRewriteDetail(quote)"
            >
              {{ quote.policy_number || `Rewrite quote ${quote.id}` }}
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
            <Tag
              v-if="quote.status === 'issued'"
              severity="success"
              :value="
                quote.transaction?.status === 'pending' ? 'Issued · finance pending' : 'Issued'
              "
            />
            <Tag v-else-if="quote.status === 'withdrawn'" severity="secondary" value="Withdrawn" />
            <Tag v-else severity="info" value="Quote" />
          </template>
        </Column>
        <Column header="Actions" style="min-width: 230px">
          <template #body="{ data: quote }">
            <div class="flex items-center gap-1">
              <Button
                icon="pi pi-eye"
                aria-label="View rewrite contract snapshots"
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
                compact
              />
              <template v-if="quote.status === 'quote'">
                <Button
                  icon="pi pi-pencil"
                  aria-label="Edit rewrite quote"
                  v-tooltip.top="'Edit quote'"
                  text
                  rounded
                  size="small"
                  :disabled="rewriteActionId === quote.id"
                  @click="openEditRewriteQuote(quote)"
                />
                <Button
                  icon="pi pi-check-circle"
                  aria-label="Issue rewrite quote"
                  v-tooltip.top="'Issue policy'"
                  text
                  rounded
                  size="small"
                  severity="success"
                  :loading="rewriteActionId === quote.id"
                  @click="issueRewriteQuote(quote)"
                />
                <Button
                  icon="pi pi-times-circle"
                  aria-label="Withdraw rewrite quote"
                  v-tooltip.top="'Withdraw draft'"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  :disabled="rewriteActionId === quote.id || withdrawRewriteLoading"
                  @click="openWithdrawRewriteQuote(quote)"
                />
              </template>
              <span v-else-if="quote.status === 'issued'" class="text-xs text-surface-500">
                {{ quote.opening_type || quote.transaction?.transaction_type || "NBS" }}
                {{ quote.transaction?.status ?? "pending" }}
              </span>
            </div>
          </template>
        </Column>
      </DataTable>
    </section>

    <DataTable v-if="!hideLegacy" :value="quotes" data-key="id" size="small" striped-rows>
      <template #empty>
        <div class="text-center py-8 text-surface-400 text-sm">
          No quotes found. Use Actions → New Policy to create one.
        </div>
      </template>
      <Column field="policy_number" header="Policy #" style="min-width: 130px">
        <template #body="{ data: q }">
          <span class="text-sm font-semibold text-surface-900">{{ q.policy_number }}</span>
        </template>
      </Column>
      <Column field="insurance_company" header="Insurer" style="min-width: 140px">
        <template #body="{ data: q }">
          <span class="text-sm text-surface-700">{{ q.insurance_company ?? "—" }}</span>
        </template>
      </Column>
      <Column field="line_of_business" header="LOB" style="min-width: 120px">
        <template #body="{ data: q }">
          <span class="text-sm text-surface-700">{{ q.line_of_business ?? "—" }}</span>
        </template>
      </Column>
      <Column header="Term" style="min-width: 210px">
        <template #body="{ data: q }">
          <span class="text-sm text-surface-700"
            >{{ formatDate(q.start_date) }} &ndash; {{ formatDate(q.expiry_date) }}</span
          >
        </template>
      </Column>
      <Column header="Premium" style="width: 120px">
        <template #body="{ data: q }">
          <span class="text-sm font-semibold text-surface-900">{{
            formatCurrency(q.premium)
          }}</span>
        </template>
      </Column>
      <Column header="Actions" style="width: 240px">
        <template #body="{ data: q }">
          <div class="flex items-center gap-0.5">
            <Button
              icon="pi pi-shield"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Coverage'"
              @click.stop="onCoverage(q)"
            />
            <Button
              icon="pi pi-pencil"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Edit Quote'"
              @click.stop="onEditQuote(q)"
            />
            <Button
              icon="pi pi-file-export"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Generate Document'"
              @click.stop="onGenerateDoc(q)"
            />
            <Button
              icon="pi pi-check-circle"
              size="small"
              text
              severity="success"
              v-tooltip.top="'Issue Policy'"
              @click.stop="onOpenIssueDialog(q)"
            />
            <Button
              icon="pi pi-trash"
              size="small"
              text
              severity="danger"
              v-tooltip.top="'Delete Quote'"
              @click.stop="onOpenDeleteConfirm(q)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <NewPolicyDialog
      v-if="client && !hideLegacy"
      v-model="showNewQuoteDialog"
      :client="client"
      @select-lob="openNewPolicyQuote"
    />
    <EditQuoteDialog
      v-if="editingQuote"
      v-model="showEditQuoteDialog"
      :quote="editingQuote"
      @success="onEditQuoteSuccess"
      @error="onEditQuoteError"
    />
    <IssueQuoteDialog
      v-if="issuingQuote"
      v-model="showIssueDialog"
      :quote="issuingQuote"
      :client-customer-code="customerCode"
      @success="onIssueSuccess"
      @error="onIssueError"
    />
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
      header="Withdraw rewrite draft?"
      modal
      :style="{ width: 'min(94vw, 440px)' }"
      :closable="!withdrawRewriteLoading"
      @update:visible="!withdrawRewriteLoading && (withdrawingRewriteQuote = null)"
    >
      <p class="m-0 text-sm text-surface-700">
        Withdraw
        <strong>{{
          withdrawingRewriteQuote?.policy_number || `Rewrite quote ${withdrawingRewriteQuote?.id}`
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
      <template #footer
        ><Button
          label="Keep Draft"
          severity="secondary"
          :disabled="withdrawRewriteLoading"
          @click="withdrawingRewriteQuote = null" /><Button
          label="Withdraw Draft"
          icon="pi pi-times-circle"
          severity="danger"
          :loading="withdrawRewriteLoading"
          :disabled="withdrawRewriteConflict"
          @click="withdrawRewriteQuote"
      /></template>
    </Dialog>
    <GenerateDocumentDialog
      v-if="!hideLegacy"
      v-model="showGenerateDialog"
      :client-code="customerCode"
      :policies="quotes"
      :preselected-policy-id="generateDocPolicyId"
    />

    <Dialog
      v-model:visible="showDeleteConfirm"
      header="Delete Quote"
      :style="{ width: '420px' }"
      modal
      :closable="!deleteLoading"
    >
      <p class="text-sm text-surface-700 m-0 pt-1">
        Delete quote <strong>{{ deletingQuote?.policy_number }}</strong
        >? This cannot be undone.
      </p>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          :disabled="deleteLoading"
          @click="showDeleteConfirm = false"
        />
        <Button
          label="Delete"
          icon="pi pi-trash"
          severity="danger"
          size="small"
          :loading="deleteLoading"
          @click="onDeleteQuote"
        />
      </template>
    </Dialog>
  </div>
</template>
