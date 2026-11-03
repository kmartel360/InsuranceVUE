<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { type Policy, type Client, type AccountMember } from "@/services/clientsApi";
import { policiesApi } from "@/services/policiesApi";
import EditQuoteDialog from "@/components/policies/EditQuoteDialog.vue";
import IssueQuoteDialog from "@/components/policies/IssueQuoteDialog.vue";
import NewPolicyDialog from "@/components/policies/NewPolicyDialog.vue";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import { useTabStore } from "@/stores/tabs";
import { formatDate, formatCurrency } from "@/utils/formatters";
import { autoApi } from "@/services/autoPolicyApi";
import { homeApi } from "@/services/homePolicyApi";

const props = defineProps<{
  quotes: Policy[];
  customerCode: string;
  client?: Client;
  accountMembers?: AccountMember[];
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
const showGenerateDialog = ref(false);
const generateDocPolicyId = ref<number | null>(null);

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
    <div class="flex items-center justify-between gap-3 mb-3">
      <div class="text-sm text-surface-500">Imported quotes appear here as pending policies.</div>
      <div class="flex items-center gap-2">
        <Button
          v-if="client"
          label="New Quote"
          icon="pi pi-plus"
          size="small"
          @click="showNewQuoteDialog = true"
        />
      </div>
    </div>

    <DataTable :value="quotes" data-key="id" size="small" striped-rows>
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
      v-if="client"
      v-model="showNewQuoteDialog"
      :client="client"
      v-bind="accountMembers ? { members: accountMembers } : {}"
      @success="emit('reload')"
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
    <GenerateDocumentDialog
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
