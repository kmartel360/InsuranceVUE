<script setup lang="ts">
import { ref } from "vue";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import type { Policy } from "@/services/clientsApi";
import EditQuoteDialog from "@/components/policies/EditQuoteDialog.vue";
import IssueQuoteDialog from "@/components/policies/IssueQuoteDialog.vue";
import { formatDate, formatCurrency } from "@/utils/formatters";

const props = defineProps<{ quotes: Policy[]; customerCode: string }>();
const emit = defineEmits<{ reload: [switchTo?: string] }>();
const toast = useToast();

const showEditQuoteDialog = ref(false);
const editingQuote = ref<Policy | null>(null);
const showIssueDialog = ref(false);
const issuingQuote = ref<Policy | null>(null);
const showDeleteConfirm = ref(false);
const deletingQuote = ref<Policy | null>(null);
const deleteLoading = ref(false);

function onEditQuote(q: Policy) {
  editingQuote.value = q;
  showEditQuoteDialog.value = true;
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
    await api.delete(`/policies/${deletingQuote.value.id}`);
    showDeleteConfirm.value = false;
    toast.add({ severity: "success", summary: "Deleted", detail: "Quote deleted.", life: 3000 });
    emit("reload");
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    toast.add({
      severity: "error",
      summary: "Delete Failed",
      detail: resp?.error ?? resp?.message ?? "Failed to delete quote.",
      life: 5000,
    });
  } finally {
    deleteLoading.value = false;
  }
}
</script>

<template>
  <div>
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
      <Column header="Actions" style="width: 160px">
        <template #body="{ data: q }">
          <div class="flex items-center gap-0.5">
            <Button
              icon="pi pi-pencil"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Edit Quote'"
              @click.stop="onEditQuote(q)"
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
