<script setup lang="ts">
import { computed, onMounted, onActivated, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import RadioButton from "primevue/radiobutton";
import Dialog from "primevue/dialog";
import Tag from "primevue/tag";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import {
  policyRewriteApi,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
  type PolicyRewriteChange,
  type PolicyRewriteChanges,
  type PolicyRewriteChangeResult,
  type PolicyRewriteChangeTransaction,
  defaultRewritePolicyInformation,
} from "@/services/policyRewriteApi";
import PolicyRewriteAutoQuoteForm from "@/components/policies/PolicyRewriteAutoQuoteForm.vue";
import RewriteSnapshotFields from "../components/RewriteSnapshotFields.vue";
import { useTabStore } from "@/stores/tabs";
import { formatCurrency } from "@/utils/formatters";
import { historyAmount, historyEffectiveDate } from "../services/transactionHistory";
import { snapshotChanges } from "../services/snapshotChanges";

const props = defineProps<{
  customerCode: string;
  quoteId: string;
  newChange?: boolean;
  changeId?: string | (string | null)[] | undefined;
}>();
const router = useRouter();
const tabs = useTabStore();
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const quote = ref<PolicyRewriteQuote | null>(null);
const detail = ref<PolicyRewriteChanges | null>(null);
const selectedId = ref<number | null>(null);
const selected = computed(() => detail.value?.changes.find((row) => row.id === selectedId.value));
const loading = ref(true);
const busy = ref(false);
const editorBusy = ref(false);
const error = ref("");
const notice = ref("");
const editing = ref(false);
const effectiveAt = ref("");
const changePremium = ref<number | null>(null);
const notes = ref("");
const editorKey = ref(0);
const confirmation = ref<"issue" | "reverse" | null>(null);
const financialChoice = ref<"" | "pending" | "finalize">("");
const month = ref("");
const boundAt = ref("");
const financialTarget = ref<PolicyRewriteChangeTransaction | null>(null);
const finalPremium = ref<number | null>(null);
const finalMonth = ref("");
const disabled = computed(() => busy.value || editorBusy.value);
const currentSource = computed(
  () => selected.value?.source_change_id === detail.value?.latest_change_id,
);
const baseSnapshot = computed(() => {
  const source = selected.value?.source_change_id;
  return source
    ? detail.value?.changes.find((row) => row.id === source)?.contract_snapshot
    : detail.value?.opening_contract;
});
const differences = computed(() => {
  if (!baseSnapshot.value || !selected.value) return [];
  const before = baseSnapshot.value;
  const after = selected.value.contract_snapshot;
  return (
    ["named_insureds", "policy_information", "resolved_addresses", "auto_contract"] as const
  ).flatMap((key) => {
    const difference = snapshotChanges(before[key], after[key]);
    return difference
      ? [
          {
            key,
            label: key.replaceAll("_", " "),
            before: { [key]: difference.before },
            after: { [key]: difference.after },
          },
        ]
      : [];
  });
});
const editorQuote = computed<PolicyRewriteQuote | null>(() => {
  if (!quote.value || !selected.value || !detail.value) return null;
  const snapshot = selected.value.contract_snapshot;
  return {
    ...quote.value,
    version: detail.value.version,
    named_insureds: snapshot.named_insureds,
    auto_contract: snapshot.auto_contract,
    policy_information: { ...defaultRewritePolicyInformation(), ...snapshot.policy_information },
    commission_basis: snapshot.commission_basis,
  };
});
const canFinalizeAtConfirmation = computed(() =>
  confirmation.value === "issue"
    ? selected.value?.premium != null
    : selected.value?.transactions.find((row) => row.transaction_type === "PCH")?.status ===
      "confirmed",
);
const reversalOriginal = computed(() =>
  selected.value?.transactions.find((row) => row.id === financialTarget.value?.reversal_of_id),
);
const quoteId = computed(() => Number(props.quoteId));
function changeTransaction(change: PolicyRewriteChange) {
  return change.transactions.find((transaction) => transaction.transaction_type === "PCH");
}

function message(cause: unknown) {
  const response = cause as { response?: { data?: { message?: string } } };
  return (
    response.response?.data?.message ??
    (cause instanceof Error ? cause.message : "The policy change could not be saved.")
  );
}
function apply(result: PolicyRewriteChangeResult) {
  if (!detail.value) return;
  const changedVersion = detail.value.version !== result.version;
  detail.value.version = result.version;
  detail.value.changes = [
    result.change,
    ...detail.value.changes
      .filter((row) => row.id !== result.change.id)
      .map((row) => (changedVersion ? { ...row, reviewed: false } : row)),
  ];
  selectedId.value = result.change.id;
}
function choose(change: PolicyRewriteChange) {
  if (disabled.value) return;
  selectedId.value = change.id;
  editing.value = false;
  error.value = "";
  notice.value = "";
}
function edit() {
  if (!selected.value) return;
  effectiveAt.value = selected.value.effective_at;
  changePremium.value = selected.value.premium;
  notes.value = selected.value.notes ?? "";
  editorKey.value++;
  editing.value = true;
}
async function load() {
  loading.value = true;
  error.value = "";
  try {
    if (!Number.isSafeInteger(quoteId.value) || quoteId.value < 1)
      throw new Error("This policy link is invalid.");
    const [loadedAccount, loadedMembers, loadedQuote, changes] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
      policyRewriteApi.getAutoQuote(props.customerCode, quoteId.value),
      policyRewriteApi.listAutoChanges(props.customerCode, quoteId.value),
    ]);
    account.value = loadedAccount;
    members.value = loadedMembers;
    quote.value = loadedQuote;
    detail.value = changes;
    if (!changes.changes.some((row) => row.id === selectedId.value)) selectedId.value = null;
    editing.value = false;
    tabs.setTitle(
      router.currentRoute.value.fullPath,
      `${loadedQuote.policy_number || "Auto"} · Changes`,
    );
    const today = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Toronto",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date());
    effectiveAt.value = `${today < loadedQuote.start_date ? loadedQuote.start_date : today}T00:01`;
    const latest = changes.changes.find((row) => row.id === changes.latest_change_id);
    if (latest && effectiveAt.value < latest.effective_at) effectiveAt.value = latest.effective_at;
    if (props.changeId !== undefined) {
      const id =
        typeof props.changeId === "string" && /^[1-9]\d*$/.test(props.changeId)
          ? Number(props.changeId)
          : NaN;
      const draft = changes.changes.find((row) => row.id === id && row.status === "draft");
      if (!Number.isSafeInteger(id) || !draft)
        throw new Error("This change draft is invalid or no longer available.");
      selectedId.value = draft.id;
      if (draft.source_change_id === changes.latest_change_id) edit();
    }
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    loading.value = false;
  }
}
async function start() {
  if (!detail.value || disabled.value || !effectiveAt.value) return;
  busy.value = true;
  error.value = "";
  try {
    apply(
      await policyRewriteApi.startAutoChange(
        props.customerCode,
        quoteId.value,
        detail.value.version,
        effectiveAt.value,
      ),
    );
    edit();
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    busy.value = false;
  }
}
async function saveDraft(payload: PolicyRewriteQuoteInput) {
  if (!detail.value || !selected.value) throw new Error("Reload this policy before saving.");
  apply(
    await policyRewriteApi.updateAutoChange(props.customerCode, quoteId.value, selected.value.id, {
      version: detail.value.version,
      effective_at: effectiveAt.value,
      premium: changePremium.value,
      notes: notes.value.trim() || null,
      named_insured_ids: payload.named_insured_ids,
      auto_contract: payload.auto_contract,
      policy_information: payload.policy_information ?? defaultRewritePolicyInformation(),
    }),
  );
}
async function review() {
  if (!detail.value || !selected.value || disabled.value) return;
  busy.value = true;
  error.value = "";
  notice.value = "";
  try {
    apply(
      await policyRewriteApi.commandAutoChange(
        props.customerCode,
        quoteId.value,
        selected.value.id,
        "review",
        { version: detail.value.version },
      ),
    );
    notice.value =
      "Review saved. Check the before/after contract and signed premium below before issuing.";
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    busy.value = false;
  }
}
async function prepareIssue(payload: PolicyRewriteQuoteInput) {
  await saveDraft(payload);
  if (!detail.value || !selected.value) throw new Error("Reload this policy before issuing.");
  apply(
    await policyRewriteApi.commandAutoChange(
      props.customerCode,
      quoteId.value,
      selected.value.id,
      "review",
      { version: detail.value.version },
    ),
  );
}
function draftSaved(action?: "issue") {
  editorBusy.value = false;
  editing.value = false;
  if (action === "issue") confirm("issue");
}
function confirm(action: "issue" | "reverse") {
  financialChoice.value = "";
  month.value = "";
  boundAt.value = "";
  error.value = "";
  confirmation.value = action;
}
async function submitConfirmation() {
  if (
    !detail.value ||
    !selected.value ||
    !confirmation.value ||
    !financialChoice.value ||
    disabled.value
  )
    return;
  busy.value = true;
  error.value = "";
  try {
    const result = await policyRewriteApi.commandAutoChange(
      props.customerCode,
      quoteId.value,
      selected.value.id,
      confirmation.value,
      {
        version: detail.value.version,
        financials: financialChoice.value === "finalize" ? { statement_month: month.value } : null,
        ...(confirmation.value === "issue" ? { bound_at: boundAt.value || null } : {}),
      },
    );
    apply(result);
    confirmation.value = null;
    await load();
    notice.value =
      result.change.status === "reversed"
        ? "Change reversed. Prior coverage is restored; original history is retained."
        : "Policy change issued. Its effective time and financial status are recorded separately.";
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    busy.value = false;
  }
}
function openFinancials(transaction: PolicyRewriteChangeTransaction) {
  financialTarget.value = transaction;
  finalMonth.value = "";
  error.value = "";
  const original = selected.value?.transactions.find(
    (row) => row.id === transaction.reversal_of_id,
  );
  finalPremium.value =
    transaction.transaction_type === "PCH_REV"
      ? original?.premium == null
        ? null
        : -original.premium
      : transaction.premium;
}
async function finalize() {
  if (!detail.value || !financialTarget.value || finalPremium.value == null || disabled.value)
    return;
  busy.value = true;
  error.value = "";
  try {
    await policyRewriteApi.finalizeAutoChangeTransaction(
      props.customerCode,
      quoteId.value,
      financialTarget.value.id,
      {
        version: detail.value.version,
        premium: finalPremium.value,
        statement_month: finalMonth.value,
      },
    );
    financialTarget.value = null;
    await load();
    notice.value = "Financials finalized using the term's saved commission basis.";
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    busy.value = false;
  }
}
function back() {
  return router.push(`/accounts/${encodeURIComponent(props.customerCode)}?tab=policies`);
}
onMounted(() => void load());
let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else if (!editing.value && !disabled.value && !confirmation.value && !financialTarget.value) {
    void load();
  }
});
</script>

<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex items-start gap-3">
        <Button
          icon="pi pi-arrow-left"
          aria-label="Back to account policies"
          text
          rounded
          severity="secondary"
          :disabled="disabled"
          @click="back"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">
            {{ quote?.policy_number || "Auto policy" }} ·
            {{ newChange ? "Policy Change" : "Policy changes" }}
          </h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            Draft → review → issue · All effective and binding times are America/Toronto.
          </p>
        </div>
      </div>
      <Button
        label="Reload saved policy"
        icon="pi pi-refresh"
        severity="secondary"
        :disabled="disabled || editing"
        @click="load"
      />
    </header>
    <Message v-if="error" severity="error" :closable="false"
      >{{ error }} Reload saved policy and review before retrying a version conflict; inputs are
      never retried automatically.</Message
    >
    <Message v-if="notice" severity="success" :closable="false">{{ notice }}</Message>
    <div v-if="loading" role="status" aria-label="Loading policy changes">
      <Skeleton height="20rem" />
    </div>
    <template v-else-if="detail && quote">
      <div
        class="flex flex-wrap items-center justify-between gap-4 border-b border-surface-200 pb-4"
      >
        <p v-if="!newChange" class="text-sm text-surface-700 m-0">
          Net term premium:
          <strong class="font-semibold text-primary">{{
            detail.premium_complete
              ? formatCurrency(detail.net_term_premium)
              : "Incomplete — premium pending"
          }}</strong
          >. Future changes do not replace coverage applicable today.
        </p>
        <div v-if="!editing" class="flex flex-wrap items-end gap-2">
          <label class="flex flex-col gap-1 text-sm text-surface-700"
            >Change effective time (Toronto)<InputText
              v-model="effectiveAt"
              type="datetime-local"
              :disabled="disabled"
          /></label>
          <Button
            label="Start policy change"
            icon="pi pi-plus"
            :disabled="disabled || !effectiveAt"
            :loading="busy"
            @click="start"
          />
        </div>
      </div>
      <Message v-if="!newChange" severity="info" :closable="false"
        >Changes are sequential. To enter an earlier change, explicitly reverse later issued changes
        first, latest first. Drafts never alter coverage.</Message
      >
      <h3 v-if="!newChange" class="m-0 text-base font-semibold text-surface-900">
        Change Drafts &amp; History
      </h3>
      <DataTable
        v-if="!newChange"
        :value="detail.changes"
        data-key="id"
        size="small"
        :paginator="detail.changes.length > 10"
        :rows="10"
        aria-label="Policy change history"
        class="border border-surface-200 rounded-md overflow-hidden"
        :table-style="{ minWidth: '36rem' }"
      >
        <template #empty
          ><span class="text-sm text-surface-700"
            >No changes yet. Start a draft from the latest issued contract.</span
          ></template
        >
        <Column header="Effective Date"
          ><template #body="{ data }"
            ><span class="text-sm text-surface-700">{{
              historyEffectiveDate(data.effective_at)
            }}</span></template
          ></Column
        >
        <Column header="Type"
          ><template #body="{ data }"
            ><button
              class="text-sm font-semibold text-primary hover:underline"
              :disabled="disabled || editing"
              @click="choose(data)"
            >
              Policy Change #{{ data.id }}
            </button>
            <Tag
              class="ml-2"
              :value="data.status"
              :severity="
                data.status === 'issued'
                  ? 'success'
                  : data.status === 'reversed'
                    ? 'secondary'
                    : 'info'
              "
            /> </template
        ></Column>
        <Column header="Premium"
          ><template #body="{ data }"
            ><span class="text-sm font-semibold text-surface-900">{{
              historyAmount(data.premium)
            }}</span></template
          ></Column
        >
        <Column header="Commission"
          ><template #body="{ data }"
            ><span class="text-sm font-semibold text-primary">{{
              historyAmount(changeTransaction(data)?.gross_commission)
            }}</span></template
          ></Column
        >
        <Column header="Statement Month"
          ><template #body="{ data }"
            ><span class="text-sm text-surface-700">{{
              changeTransaction(data)?.statement_month ?? "-"
            }}</span></template
          ></Column
        >
      </DataTable>
      <section
        v-if="selected"
        class="space-y-4 border-t border-surface-200 pt-4"
        aria-label="Selected policy change"
      >
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h3 class="m-0 text-lg font-semibold text-surface-900">
            Change #{{ selected.id }} · {{ selected.status }}
          </h3>
          <div v-if="!editing" class="flex flex-wrap gap-2">
            <Button
              v-if="selected.status === 'draft'"
              label="Edit draft"
              icon="pi pi-pencil"
              severity="secondary"
              :disabled="disabled || !currentSource"
              @click="edit"
            />
            <Button
              v-if="selected.status === 'draft'"
              label="Review saved change"
              icon="pi pi-eye"
              severity="secondary"
              :disabled="disabled || !currentSource"
              @click="review"
            />
            <Button
              v-if="selected.status === 'draft'"
              label="Issue reviewed change"
              icon="pi pi-check"
              :disabled="disabled || !selected.reviewed || !currentSource"
              @click="confirm('issue')"
            />
            <Button
              v-if="selected.status === 'issued' && selected.id === detail.latest_change_id"
              label="Reverse change"
              icon="pi pi-undo"
              severity="danger"
              outlined
              :disabled="disabled"
              @click="confirm('reverse')"
            />
          </div>
        </div>
        <Message
          v-if="selected.status === 'draft' && !currentSource"
          severity="warn"
          :closable="false"
          >This draft is based on superseded coverage and is retained for reference. Start a new
          draft from the current contract and reapply the intended changes explicitly.</Message
        >
        <template v-if="editing && editorQuote && account">
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <label class="flex flex-col gap-1 text-sm text-surface-700"
              >Effective time (Toronto)<InputText
                v-model="effectiveAt"
                type="datetime-local"
                :disabled="editorBusy"
            /></label>
            <label class="flex flex-col gap-1 text-sm text-surface-700"
              >Signed change premium<InputNumber
                v-model="changePremium"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :disabled="editorBusy"
              /><span class="text-sm text-surface-500"
                >Additional/refund for the remainder of the term; leave blank if unknown. $0 is
                valid.</span
              ></label
            >
            <label class="flex flex-col gap-1 text-sm text-surface-700"
              >Notes (optional)<Textarea v-model="notes" rows="2" :disabled="editorBusy"
            /></label>
          </div>
          <Message severity="info" :closable="false"
            >Insurer, policy number, term dates and opening premium are read-only. Commission rates
            are the term's saved rates, not current agreement rates.</Message
          >
          <PolicyRewriteAutoQuoteForm
            :key="editorKey"
            :customer-code="customerCode"
            :account="account"
            :members="members"
            :quote="editorQuote"
            :change-draft="{
              effectiveDate: effectiveAt.slice(0, 10),
              save: saveDraft,
              issue: prepareIssue,
            }"
            @busy="editorBusy = $event"
            @saved="draftSaved"
            @cancel="editing = false"
          >
            <template #heading
              ><h3 class="m-0 text-lg font-semibold text-surface-900">
                Edit change draft
              </h3></template
            >
          </PolicyRewriteAutoQuoteForm>
        </template>
        <template v-else>
          <p class="text-sm text-surface-700">
            Effective {{ selected.effective_at.replace("T", " ") }} Toronto · Signed quoted change
            premium:
            <strong>{{
              selected.premium == null ? "Pending" : formatCurrency(selected.premium)
            }}</strong
            ><span v-if="selected.bound_at">
              · Bound {{ selected.bound_at.replace("T", " ") }} Toronto</span
            >
          </p>
          <p v-if="selected.notes" class="text-sm text-surface-700 whitespace-pre-wrap">
            {{ selected.notes }}
          </p>
          <div
            v-for="difference in differences"
            :key="difference.key"
            class="space-y-2"
            :aria-label="`${difference.label} changes`"
          >
            <h4 class="m-0 text-sm font-semibold text-surface-900 capitalize">
              {{ difference.label }}
            </h4>
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div class="min-w-0 overflow-auto rounded-lg border border-surface-200 p-3">
                <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">Before</h5>
                <RewriteSnapshotFields :value="difference.before" compact missing-value="-" />
              </div>
              <div class="min-w-0 overflow-auto rounded-lg border border-surface-200 p-3">
                <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">After</h5>
                <RewriteSnapshotFields :value="difference.after" compact missing-value="-" />
              </div>
            </div>
          </div>
          <p v-if="!differences.length" class="text-sm text-surface-500">
            No saved contract differences. Edit and save the draft before review.
          </p>
          <section
            v-if="selected.transactions.length"
            class="space-y-3"
            aria-label="Change financial transactions"
          >
            <h4 class="m-0 text-sm font-semibold text-surface-900">Financial transactions</h4>
            <div
              v-for="transaction in selected.transactions"
              :key="transaction.id"
              class="flex flex-wrap items-center gap-3 border-t border-surface-200 pt-3"
            >
              <span class="text-sm font-semibold text-surface-900"
                >{{ transaction.transaction_type === "PCH_REV" ? "Reversal" : "Policy change" }} #{{
                  transaction.id
                }}</span
              >
              <Tag
                :value="transaction.status === 'confirmed' ? 'Finalized' : 'Pending'"
                :severity="transaction.status === 'confirmed' ? 'success' : 'warn'"
              />
              <span class="text-sm text-surface-700"
                >Premium
                {{ transaction.premium == null ? "Pending" : formatCurrency(transaction.premium) }}
                · Statement {{ transaction.statement_month || "Pending" }}</span
              >
              <span v-if="transaction.status === 'confirmed'" class="text-sm text-surface-700"
                >Gross {{ formatCurrency(transaction.gross_commission) }} · Brokerage
                {{ formatCurrency(transaction.brokerage_amount) }} · Branch
                {{ formatCurrency(transaction.branch_amount) }} · Agent
                {{ formatCurrency(transaction.agent_amount) }}</span
              >
              <Button
                v-else
                label="Finalize financials"
                icon="pi pi-calculator"
                severity="secondary"
                size="small"
                :disabled="disabled"
                @click="openFinancials(transaction)"
              />
            </div>
          </section>
        </template>
      </section>
    </template>
    <Dialog
      :visible="!!confirmation"
      :header="
        confirmation === 'reverse' ? 'Reverse this policy change?' : 'Issue reviewed policy change?'
      "
      modal
      :closable="!busy"
      :close-on-escape="!busy"
      :style="{ width: '38rem', maxWidth: 'calc(100vw - 2rem)' }"
      @update:visible="!busy && (confirmation = null)"
    >
      <div class="space-y-4">
        <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
        <p class="text-sm text-surface-700">
          {{
            confirmation === "reverse"
              ? "Restore the prior contract as if this change had not applied. The original issue and its linked financial reversal remain in history. This does not cancel the policy."
              : "Issue only the saved reviewed contract shown in the before/after comparison. Draft edits are not issued."
          }}
        </p>
        <label class="flex items-center gap-2 text-sm text-surface-700"
          ><RadioButton v-model="financialChoice" input-id="change-pending" value="pending" /><span
            >Leave financials pending</span
          ></label
        >
        <label class="flex items-center gap-2 text-sm text-surface-700"
          ><RadioButton
            v-model="financialChoice"
            input-id="change-finalize"
            value="finalize"
            :disabled="!canFinalizeAtConfirmation"
          /><span>Finalize financials now</span></label
        >
        <p v-if="!canFinalizeAtConfirmation" class="text-sm text-surface-500">
          {{
            confirmation === "issue"
              ? "A known signed premium is required to finalize; coverage can still be issued with financials pending."
              : "Finalize the original transaction first, or reverse coverage now with financials pending."
          }}
        </p>
        <label
          v-if="financialChoice === 'finalize'"
          class="flex flex-col gap-1 text-sm text-surface-700"
          >Statement month<InputText v-model="month" type="month"
        /></label>
        <label v-if="confirmation === 'issue'" class="flex flex-col gap-1 text-sm text-surface-700"
          >Actual binding time (Toronto, optional)<InputText
            v-model="boundAt"
            type="datetime-local"
          /><span class="text-sm text-surface-500"
            >Leave blank to record binding now. Entry time is recorded separately.</span
          ></label
        >
      </div>
      <template #footer
        ><Button
          label="Cancel"
          severity="secondary"
          :disabled="busy"
          @click="confirmation = null" /><Button
          :label="confirmation === 'reverse' ? 'Confirm reversal' : 'Issue policy change'"
          :severity="confirmation === 'reverse' ? 'danger' : 'primary'"
          :loading="busy"
          :disabled="
            !financialChoice ||
            (financialChoice === 'finalize' &&
              (!canFinalizeAtConfirmation || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month)))
          "
          @click="submitConfirmation"
      /></template>
    </Dialog>
    <Dialog
      :visible="!!financialTarget"
      header="Finalize change financials"
      modal
      :closable="!busy"
      :close-on-escape="!busy"
      :style="{ width: '34rem', maxWidth: 'calc(100vw - 2rem)' }"
      @update:visible="!busy && (financialTarget = null)"
    >
      <div class="space-y-4">
        <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
        <Message
          v-if="
            financialTarget?.transaction_type === 'PCH_REV' &&
            reversalOriginal?.status !== 'confirmed'
          "
          severity="warn"
          :closable="false"
          >Finalize the original change first. The reversal must exactly negate its finalized
          premium and commission amounts.</Message
        >
        <label class="flex flex-col gap-1 text-sm text-surface-700"
          >Signed insurer premium<InputNumber
            v-model="finalPremium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :disabled="busy || financialTarget?.transaction_type === 'PCH_REV'"
        /></label>
        <label class="flex flex-col gap-1 text-sm text-surface-700"
          >Statement month<InputText v-model="finalMonth" type="month" :disabled="busy"
        /></label>
        <p class="text-sm text-surface-500">
          The term's original commission basis applies. Finalization does not modify coverage or
          saved revisions. Confirmed financials are read-only.
        </p>
      </div>
      <template #footer
        ><Button
          label="Cancel"
          severity="secondary"
          :disabled="busy"
          @click="financialTarget = null" /><Button
          label="Confirm financials"
          :loading="busy"
          :disabled="
            finalPremium == null ||
            !/^\d{4}-(0[1-9]|1[0-2])$/.test(finalMonth) ||
            (financialTarget?.transaction_type === 'PCH_REV' &&
              reversalOriginal?.status !== 'confirmed')
          "
          @click="finalize"
      /></template>
    </Dialog>
  </div>
</template>
