<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { api } from "@/services/api";
import { commercialApplicationsApi } from "@/services/commercialApplicationsApi";
import { formatDate } from "@/utils/formatters";

const props = defineProps<{ customerCode: string }>();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

interface CommercialApp {
  id: number;
  application_type: string;
  status: string;
  created_at: string;
  updated_at: string;
  generated_document_id: number | null;
}

const apps = ref<CommercialApp[]>([]);
const loading = ref(false);

async function load() {
  loading.value = true;
  try {
    const { data } = await api.get(`/accounts/${props.customerCode}/commercial-applications`);
    apps.value = data.data ?? [];
  } catch {
    apps.value = [];
  } finally {
    loading.value = false;
  }
}

function appTypeLabel(t: string): string {
  return t ? t.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()) : "—";
}

function appStatusSeverity(status: string): "secondary" | "info" | "success" {
  switch (status) {
    case "completed":
    case "submitted":
      return "info";
    case "bound":
      return "success";
    default:
      return "secondary";
  }
}

async function downloadApp(app: CommercialApp) {
  try {
    const { data: blob } = await commercialApplicationsApi.download(app.id);
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `application_${app.id}.docx`;
    anchor.click();
    URL.revokeObjectURL(url);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Download failed", life: 3000 });
  }
}

async function duplicateApp(app: CommercialApp) {
  try {
    await commercialApplicationsApi.duplicate(app.id);
    toast.add({
      severity: "success",
      summary: "Duplicated",
      detail: "Application duplicated as draft",
      life: 3000,
    });
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Duplicate failed", life: 3000 });
  }
}

function deleteApp(app: CommercialApp) {
  confirm.require({
    message: `Delete this ${appTypeLabel(app.application_type)} application? This cannot be undone.`,
    header: "Delete Application",
    icon: "pi pi-trash",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Delete", severity: "danger" },
    accept: async () => {
      try {
        await commercialApplicationsApi.del(app.id);
        toast.add({ severity: "success", summary: "Deleted", detail: "Application deleted", life: 3000 });
        await load();
      } catch (e: any) {
        const msg = e?.response?.data?.error ?? "Delete failed";
        toast.add({ severity: "error", summary: "Error", detail: msg, life: 5000 });
      }
    },
  });
}

onMounted(load);
</script>

<template>
  <div>
    <div class="flex items-center justify-between mb-4">
      <p class="m-0 text-sm text-surface-500">Commercial insurance applications for this client.</p>
      <Button
        icon="pi pi-plus"
        label="New Application"
        size="small"
        @click="() => {
          console.log('[NewApp] customerCode:', customerCode);
          console.log('[NewApp] navigating to commercial-application-wizard');
          router.push({
            name: 'commercial-application-wizard',
            params: { clientCode: customerCode, id: 'new' },
          }).then(() => console.log('[NewApp] navigation resolved, current route:', router.currentRoute.value.fullPath))
            .catch((e: unknown) => console.error('[NewApp] navigation error:', e));
        }"
      />
    </div>

    <div v-if="loading" class="flex justify-center py-10">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>
    <DataTable v-else :value="apps" size="small" striped-rows>
      <template #empty>
        <div class="text-center py-10 text-surface-400 text-sm">
          <i class="pi pi-briefcase text-3xl mb-3 block opacity-40" />
          No commercial applications yet.
        </div>
      </template>
      <Column header="Type" style="min-width: 220px">
        <template #body="{ data: a }">
          <span class="text-sm text-surface-700">{{ appTypeLabel(a.application_type) }}</span>
        </template>
      </Column>
      <Column header="Status" style="width: 110px">
        <template #body="{ data: a }">
          <Tag
            :value="a.status"
            :severity="appStatusSeverity(a.status)"
            class="capitalize text-xs"
          />
        </template>
      </Column>
      <Column header="Created" style="width: 150px">
        <template #body="{ data: a }"
          ><span class="text-sm text-surface-700">{{ formatDate(a.created_at) }}</span></template
        >
      </Column>
      <Column header="Last Updated" style="width: 150px">
        <template #body="{ data: a }"
          ><span class="text-sm text-surface-700">{{ formatDate(a.updated_at) }}</span></template
        >
      </Column>
      <Column header="Document" style="width: 120px">
        <template #body="{ data: a }">
          <Tag
            v-if="a.generated_document_id"
            value="Generated"
            severity="success"
            class="text-xs"
          />
          <span v-else class="text-surface-300 text-sm">—</span>
        </template>
      </Column>
      <Column header="" style="width: 120px" body-class="text-right">
        <template #body="{ data: a }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip="'Open Application'"
              @click="
                router.push({
                  name: 'commercial-application-wizard',
                  params: { clientCode: customerCode, id: String(a.id) },
                })
              "
            />
            <Button
              icon="pi pi-download"
              text
              rounded
              size="small"
              severity="info"
              v-tooltip="'Download Document'"
              :disabled="!a.generated_document_id"
              @click="downloadApp(a)"
            />
            <Button
              icon="pi pi-copy"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip="'Duplicate'"
              @click="duplicateApp(a)"
            />
            <Button
              v-if="a.status === 'draft'"
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip="'Delete'"
              @click="deleteApp(a)"
            />
          </div>
        </template>
      </Column>
    </DataTable>
  </div>
</template>
