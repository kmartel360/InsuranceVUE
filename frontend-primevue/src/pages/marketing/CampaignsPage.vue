<template>
  <div class="flex flex-col gap-5">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Email Campaigns</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Build a send queue for a segment, then copy each email into your mail client
        </p>
      </div>
      <Button label="New Campaign" icon="pi pi-plus" @click="openCreate" />
    </div>

    <!-- Table -->
    <Card>
      <template #content>
        <DataTable :value="campaigns" size="small" :loading="loading" data-key="id">
          <template #empty
            ><span class="text-sm text-surface-500">No campaigns yet.</span></template
          >
          <Column field="name" header="Name">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
            </template>
          </Column>
          <Column field="segment_name" header="Segment">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.segment_name ?? "—" }}</span>
            </template>
          </Column>
          <Column field="template_name" header="Template">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{ data.template_name ?? "—" }}</span>
            </template>
          </Column>
          <Column field="status" header="Status" style="width: 110px">
            <template #body="{ data }">
              <Tag :severity="statusSeverity(data.status)" :value="data.status" />
            </template>
          </Column>
          <Column field="total_sent" header="Sent" style="width: 100px; text-align: right">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{
                data.status === "draft" ? "—" : `${data.total_sent} / ${data.total_recipients}`
              }}</span>
            </template>
          </Column>
          <Column field="sent_at" header="Completed" style="width: 140px">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{
                data.sent_at ? fmtDate(data.sent_at) : "—"
              }}</span>
            </template>
          </Column>
          <Column header="" style="width: 160px; text-align: right">
            <template #body="{ data }">
              <div class="flex gap-1 justify-end">
                <Button
                  v-if="data.status === 'sending' || data.status === 'sent'"
                  icon="pi pi-list"
                  text
                  rounded
                  size="small"
                  title="Send Queue"
                  @click="openSendLog(data)"
                />
                <Button
                  v-if="data.segment_id"
                  icon="pi pi-file-export"
                  text
                  rounded
                  size="small"
                  title="Export Mail Merge"
                  @click="openMailMerge(data)"
                />
                <Button
                  v-if="data.status === 'draft'"
                  icon="pi pi-list"
                  text
                  rounded
                  size="small"
                  title="Generate Send Queue"
                  @click="confirmSend(data)"
                />
                <Button
                  v-if="data.status === 'draft'"
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  @click="openEdit(data)"
                />
                <Button
                  v-if="data.status === 'draft'"
                  icon="pi pi-trash"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  @click="confirmDelete(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Create/Edit dialog -->
    <Dialog
      v-model:visible="showDialog"
      :header="editingId ? 'Edit Campaign' : 'New Campaign'"
      :style="{ width: '560px' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Campaign Name</label
          >
          <InputText v-model="form.name" class="w-full" placeholder="e.g. Q3 Renewal Push" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Audience Segment</label
          >
          <Select
            v-model="form.segment_id"
            :options="segments"
            option-label="name"
            option-value="id"
            class="w-full"
            placeholder="Select segment"
            show-clear
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Email Template</label
          >
          <Select
            v-model="form.email_template_id"
            :options="templates"
            option-label="name"
            option-value="id"
            class="w-full"
            placeholder="Select template"
            show-clear
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Subject Override <span class="text-surface-400 font-normal">(optional)</span></label
          >
          <InputText
            v-model="form.subject_override"
            class="w-full"
            placeholder="Leave blank to use template subject"
          />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" @click="showDialog = false" />
        <Button label="Save Draft" icon="pi pi-check" :loading="saving" @click="save" />
      </template>
    </Dialog>

    <!-- Send Queue dialog -->
    <Dialog
      v-model:visible="showSendLog"
      :header="`Send Queue — ${sendLogCampaignName}`"
      :style="{ width: '820px' }"
      modal
    >
      <p class="text-sm text-surface-500 m-0 mb-3">
        Copy each email into your mail client, send it, then check it off below.
      </p>
      <DataTable :value="sendLog" size="small" :loading="sendLogLoading">
        <template #empty><span class="text-sm text-surface-500">No records.</span></template>
        <Column field="client_name" header="Client">
          <template #body="{ data }">
            <span class="text-sm font-semibold text-surface-900">{{
              data.client_name ?? data.email_address
            }}</span>
          </template>
        </Column>
        <Column field="email_address" header="Email">
          <template #body="{ data }">
            <span class="text-sm text-surface-700">{{ data.email_address }}</span>
          </template>
        </Column>
        <Column field="status" header="Status" style="width: 100px">
          <template #body="{ data }">
            <Tag :severity="sendStatusSeverity(data.status)" :value="data.status" />
          </template>
        </Column>
        <Column header="" style="width: 140px">
          <template #body="{ data }">
            <div class="flex gap-1 justify-end">
              <Button
                icon="pi pi-copy"
                text
                rounded
                size="small"
                title="Copy email body"
                @click="copySend(data)"
              />
              <Button
                :icon="data.status === 'sent' ? 'pi pi-check-square' : 'pi pi-stop'"
                text
                rounded
                size="small"
                :severity="data.status === 'sent' ? 'success' : 'secondary'"
                :title="data.status === 'sent' ? 'Mark as not sent' : 'Mark as sent'"
                @click="toggleSent(data)"
              />
            </div>
          </template>
        </Column>
      </DataTable>
      <template #footer>
        <Button label="Close" severity="secondary" @click="showSendLog = false" />
      </template>
    </Dialog>
    <!-- Mail Merge export dialog -->
    <Dialog
      v-model:visible="showMailMerge"
      header="Export Mail Merge"
      :style="{ width: '460px' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-2">
        <p class="text-sm text-surface-700 m-0">
          Generate a personalised letter for each client in the campaign's segment using a Word
          template. All documents will be downloaded as a single ZIP file.
        </p>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Letter Template</label
          >
          <Select
            v-model="mailMergeTemplateId"
            :options="letterTemplates"
            option-label="name"
            option-value="id"
            class="w-full"
            placeholder="Select a template"
          />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" @click="showMailMerge = false" />
        <Button
          label="Export ZIP"
          icon="pi pi-download"
          :loading="mailMergeLoading"
          :disabled="!mailMergeTemplateId"
          @click="runMailMerge"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import Card from "primevue/card";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Tag from "primevue/tag";
import { api } from "@/services/api";
import {
  campaignsApi,
  segmentsApi,
  letterTemplatesApi,
  mailMergeApi,
  queueApi,
  type MarketingCampaign,
  type MarketingEmailSend,
  type MarketingSegment,
  type DocumentTemplateOption,
} from "@/services/marketingApi";

const confirm = useConfirm();
const toast = useToast();

const campaigns = ref<MarketingCampaign[]>([]);
const segments = ref<MarketingSegment[]>([]);
const templates = ref<Array<{ id: number; name: string }>>([]);
const loading = ref(false);
const saving = ref(false);

const showDialog = ref(false);
const editingId = ref<number | null>(null);
const form = ref<{
  name: string;
  segment_id: number | null;
  email_template_id: number | null;
  subject_override: string;
}>({ name: "", segment_id: null, email_template_id: null, subject_override: "" });

const showSendLog = ref(false);
const sendLogLoading = ref(false);
const sendLogCampaignName = ref("");
const sendLog = ref<MarketingEmailSend[]>([]);

// Mail merge state
const showMailMerge = ref(false);
const mailMergeLoading = ref(false);
const mailMergeCampaignId = ref<number | null>(null);
const mailMergeTemplateId = ref<number | null>(null);
const letterTemplates = ref<DocumentTemplateOption[]>([]);

async function load() {
  loading.value = true;
  try {
    const [campResult, segResult, tmplResult, letterTmplResult] = await Promise.all([
      campaignsApi.list(1, 50),
      segmentsApi.list(),
      api
        .get("/email-templates?per_page=200")
        .then((r: import("axios").AxiosResponse) => r.data.data ?? r.data.items ?? []),
      letterTemplatesApi.list(),
    ]);
    campaigns.value = campResult.data;
    segments.value = segResult;
    templates.value = tmplResult;
    letterTemplates.value = letterTmplResult;
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  form.value = { name: "", segment_id: null, email_template_id: null, subject_override: "" };
  showDialog.value = true;
}

function openEdit(c: MarketingCampaign) {
  editingId.value = c.id;
  form.value = {
    name: c.name,
    segment_id: c.segment_id,
    email_template_id: c.email_template_id,
    subject_override: c.subject_override ?? "",
  };
  showDialog.value = true;
}

async function save() {
  if (!form.value.name.trim()) {
    toast.add({ severity: "warn", summary: "Name required", life: 3000 });
    return;
  }
  saving.value = true;
  try {
    const payload = {
      name: form.value.name.trim(),
      segment_id: form.value.segment_id,
      email_template_id: form.value.email_template_id,
      subject_override: form.value.subject_override || null,
    };
    if (editingId.value) {
      await campaignsApi.update(editingId.value, payload);
      toast.add({ severity: "success", summary: "Campaign updated", life: 3000 });
    } else {
      await campaignsApi.create(payload);
      toast.add({ severity: "success", summary: "Campaign created", life: 3000 });
    }
    showDialog.value = false;
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Save failed", life: 4000 });
  } finally {
    saving.value = false;
  }
}

function confirmDelete(c: MarketingCampaign) {
  confirm.require({
    message: `Delete campaign "${c.name}"?`,
    header: "Confirm Delete",
    icon: "pi pi-trash",
    rejectLabel: "Cancel",
    acceptLabel: "Delete",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await campaignsApi.delete(c.id);
        toast.add({ severity: "success", summary: "Deleted", life: 3000 });
        await load();
      } catch {
        toast.add({ severity: "error", summary: "Delete failed", life: 4000 });
      }
    },
  });
}

function confirmSend(c: MarketingCampaign) {
  confirm.require({
    message: `Generate the send queue for campaign "${c.name}" from its assigned segment? You'll copy each email into your mail client afterward.`,
    header: "Generate Send Queue",
    icon: "pi pi-list",
    rejectLabel: "Cancel",
    acceptLabel: "Generate",
    accept: async () => {
      try {
        const result = await campaignsApi.send(c.id);
        toast.add({
          severity: "success",
          summary: "Send queue generated",
          detail: `${result.queued} email(s) ready to copy and send`,
          life: 5000,
        });
        await load();
        openSendLog(c);
      } catch (err: unknown) {
        const msg =
          (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
          "Generate failed";
        toast.add({ severity: "error", summary: "Generate failed", detail: msg, life: 5000 });
      }
    },
  });
}

async function copySend(send: MarketingEmailSend) {
  const text = `Subject: ${send.subject}\n\n${send.body ?? ""}`;
  try {
    await navigator.clipboard.writeText(text);
    toast.add({ severity: "success", summary: "Copied to clipboard", life: 2000 });
  } catch {
    toast.add({ severity: "error", summary: "Copy failed", life: 3000 });
  }
}

async function toggleSent(send: MarketingEmailSend) {
  const nextSent = send.status !== "sent";
  try {
    const updated = await queueApi.markSent(send.id, nextSent);
    const idx = sendLog.value.findIndex((s) => s.id === send.id);
    if (idx !== -1) sendLog.value[idx] = updated;
  } catch {
    toast.add({ severity: "error", summary: "Update failed", life: 3000 });
  }
}

async function openSendLog(c: MarketingCampaign) {
  sendLogCampaignName.value = c.name;
  sendLog.value = [];
  showSendLog.value = true;
  sendLogLoading.value = true;
  try {
    const result = await campaignsApi.getSends(c.id, 1, 200);
    sendLog.value = result.data;
  } finally {
    sendLogLoading.value = false;
  }
}

function statusSeverity(status: string) {
  const map: Record<string, string> = {
    draft: "secondary",
    sending: "warn",
    sent: "success",
    cancelled: "danger",
  };
  return map[status] ?? "secondary";
}

function sendStatusSeverity(status: string) {
  const map: Record<string, string> = { sent: "success", pending: "warn", failed: "danger" };
  return map[status] ?? "secondary";
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-CA", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function openMailMerge(c: MarketingCampaign) {
  mailMergeCampaignId.value = c.id;
  mailMergeTemplateId.value = null;
  showMailMerge.value = true;
}

async function runMailMerge() {
  if (!mailMergeCampaignId.value || !mailMergeTemplateId.value) return;
  mailMergeLoading.value = true;
  try {
    const blob = await mailMergeApi.export(mailMergeCampaignId.value, mailMergeTemplateId.value);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `mail_merge_${mailMergeCampaignId.value}.zip`;
    a.click();
    URL.revokeObjectURL(url);
    showMailMerge.value = false;
    toast.add({
      severity: "success",
      summary: "Export ready",
      detail: "ZIP downloaded",
      life: 3000,
    });
  } catch {
    toast.add({ severity: "error", summary: "Export failed", life: 4000 });
  } finally {
    mailMergeLoading.value = false;
  }
}

onMounted(load);
</script>
