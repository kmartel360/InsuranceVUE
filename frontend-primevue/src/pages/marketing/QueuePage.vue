<template>
  <div class="flex flex-col gap-5">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Send Queue</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Personalised emails from campaigns and automations, ready to copy into your mail client
        </p>
      </div>
      <SelectButton
        v-model="statusFilter"
        :options="statusOptions"
        option-label="label"
        option-value="value"
        @change="load"
      />
    </div>

    <Card>
      <template #content>
        <DataTable :value="rows" size="small" :loading="loading" data-key="id">
          <template #empty><span class="text-sm text-surface-500">Nothing here.</span></template>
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
          <Column field="subject" header="Subject">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.subject }}</span>
            </template>
          </Column>
          <Column field="source" header="Source" style="width: 130px">
            <template #body="{ data }">
              <Tag
                :severity="data.source === 'campaign' ? 'info' : 'warn'"
                :value="data.source_name ?? data.source"
              />
            </template>
          </Column>
          <Column field="status" header="Status" style="width: 100px">
            <template #body="{ data }">
              <Tag
                :severity="data.status === 'sent' ? 'success' : 'secondary'"
                :value="data.status"
              />
            </template>
          </Column>
          <Column field="sent_at" header="Sent At" style="width: 140px">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{
                data.sent_at ? fmtDate(data.sent_at) : "—"
              }}</span>
            </template>
          </Column>
          <Column header="" style="width: 170px; text-align: right">
            <template #body="{ data }">
              <div class="flex gap-1 justify-end">
                <Button
                  icon="pi pi-eye"
                  text
                  rounded
                  size="small"
                  title="View email"
                  @click="openView(data)"
                />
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
      </template>
    </Card>

    <!-- View email dialog -->
    <Dialog v-model:visible="showView" header="Email Preview" :style="{ width: '640px' }" modal>
      <div v-if="viewSend" class="flex flex-col gap-3">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >To</label
          >
          <p class="text-sm text-surface-900 m-0">{{ viewSend.email_address }}</p>
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Subject</label
          >
          <p class="text-sm text-surface-900 m-0">{{ viewSend.subject }}</p>
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Body</label
          >
          <Textarea
            :model-value="viewSend.body ?? ''"
            rows="12"
            class="w-full font-mono"
            readonly
          />
        </div>
      </div>
      <template #footer>
        <Button label="Close" severity="secondary" @click="showView = false" />
        <Button label="Copy" icon="pi pi-copy" @click="viewSend && copySend(viewSend)" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import Card from "primevue/card";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import SelectButton from "primevue/selectbutton";
import Dialog from "primevue/dialog";
import Textarea from "primevue/textarea";
import { queueApi, type MarketingEmailSend } from "@/services/marketingApi";

const toast = useToast();

const rows = ref<MarketingEmailSend[]>([]);
const loading = ref(false);
const statusFilter = ref<"pending" | "sent">("pending");
const statusOptions = [
  { label: "Pending", value: "pending" },
  { label: "Sent", value: "sent" },
];

const showView = ref(false);
const viewSend = ref<MarketingEmailSend | null>(null);

async function load() {
  loading.value = true;
  try {
    const result = await queueApi.list(statusFilter.value, 1, 200);
    rows.value = result.data;
  } finally {
    loading.value = false;
  }
}

function openView(send: MarketingEmailSend) {
  viewSend.value = send;
  showView.value = true;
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
    await queueApi.markSent(send.id, nextSent);
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Update failed", life: 3000 });
  }
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-CA", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

onMounted(load);
</script>
