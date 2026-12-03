<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from "vue";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import { activitiesApi } from "@/services/activitiesApi";
import ActivityDialog from "@/components/ActivityDialog.vue";
import CloseActivityDialog from "@/components/CloseActivityDialog.vue";
import EmailActivityViewerDialog from "@/components/email/EmailActivityViewerDialog.vue";
import { formatDate } from "@/utils/formatters";

const props = defineProps<{
  customerCode: string;
  clientName: string | null;
  initialFilter?: string | undefined;
}>();
const emit = defineEmits<{ (e: "changed"): void }>();
const toast = useToast();

interface Activity {
  id: number;
  activity_type: string;
  title: string;
  description: string | null;
  status: string;
  priority: string;
  created_at: string;
  follow_up_date: string | null;
}

const activities = ref<Activity[]>([]);
const loading = ref(false);
const activityFilter = ref(props.initialFilter ?? "all");
const activityFilterOptions = [
  { label: "All Activities", value: "all" },
  { label: "Open Only", value: "open" },
  { label: "Emails", value: "emails" },
  { label: "Policy Changes", value: "policy_change" },
  { label: "Documents", value: "documents" },
  { label: "Manual", value: "manual" },
];

const filteredActivities = computed(() => {
  const f = activityFilter.value;
  if (f === "all") return activities.value;
  if (f === "open") return activities.value.filter((a) => a.status === "open");
  if (f === "emails")
    return activities.value.filter(
      (a) => a.activity_type === "email_received" || a.activity_type === "email_sent",
    );
  if (f === "documents")
    return activities.value.filter(
      (a) => a.activity_type === "document_generated" || a.activity_type === "document_uploaded",
    );
  return activities.value.filter((a) => a.activity_type === f);
});

const showActivityDialog = ref(false);
const showCloseDialog = ref(false);
const showEmailViewer = ref(false);
const viewingEmailActivityId = ref<number | null>(null);
const activityToClose = ref<{ id: number; title: string; client_name?: string | null } | null>(
  null,
);
const closingActivityId = ref<number | null>(null);

function isEmailActivity(a: Activity): boolean {
  return a.activity_type === "email_received" || a.activity_type === "email_sent";
}

function openEmailViewer(a: Activity) {
  viewingEmailActivityId.value = a.id;
  showEmailViewer.value = true;
}

function openLogEmail() {
  window.dispatchEvent(new CustomEvent("insure:open-email-intake", { detail: { file: null } }));
}

function onEmailIngested(event: Event) {
  const detail = (event as CustomEvent<{ customerCode?: string }>).detail;
  if (detail?.customerCode === props.customerCode) {
    void load();
    emit("changed");
  }
}

async function load() {
  if (!props.customerCode) return;
  loading.value = true;
  try {
    const { data } = await api.get("/activities", {
      params: {
        "filter[client_customer_code_eq]": props.customerCode,
        sort: "created_at",
        order: "desc",
        limit: 200,
      },
    });
    activities.value = data.data ?? data;
  } catch {
    activities.value = [];
  } finally {
    loading.value = false;
  }
}

function onActivitySaved() {
  showActivityDialog.value = false;
  void load();
  emit("changed");
}

function onActivityClosed() {
  void load();
  emit("changed");
}

function setFilter(filter: string) {
  activityFilter.value = filter;
}

function openNewActivity() {
  showActivityDialog.value = true;
}

async function toggleActivityStatus(activity: Activity) {
  if (activity.status === "open") {
    activityToClose.value = {
      id: activity.id,
      title: activity.title,
      client_name: props.clientName,
    };
    showCloseDialog.value = true;
    return;
  }
  closingActivityId.value = activity.id;
  try {
    await activitiesApi.reopen(activity.id);
    await load();
    emit("changed");
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to reopen activity",
      life: 3000,
    });
  } finally {
    closingActivityId.value = null;
  }
}

function activityPrioritySeverity(p: string): "secondary" | "info" | "warn" | "danger" {
  switch (p) {
    case "low":
      return "secondary";
    case "medium":
      return "info";
    case "high":
      return "warn";
    case "urgent":
      return "danger";
    default:
      return "secondary";
  }
}

onMounted(() => {
  void load();
  window.addEventListener("insure:email-ingested", onEmailIngested);
});
onUnmounted(() => {
  window.removeEventListener("insure:email-ingested", onEmailIngested);
});
defineExpose({ load, setFilter, openNewActivity });
</script>

<template>
  <div>
    <div class="flex items-center justify-between mb-4">
      <Select
        v-model="activityFilter"
        :options="activityFilterOptions"
        option-label="label"
        option-value="value"
        size="small"
        class="w-44"
      />
      <div class="flex items-center gap-2">
        <Button
          icon="pi pi-envelope"
          label="Log Email"
          size="small"
          severity="secondary"
          outlined
          @click="openLogEmail"
        />
        <Button
          icon="pi pi-plus"
          label="New Activity"
          size="small"
          @click="showActivityDialog = true"
        />
      </div>
    </div>

    <div v-if="loading" class="flex justify-center py-10">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>
    <DataTable v-else :value="filteredActivities" size="small" striped-rows>
      <template #empty>
        <div class="text-center py-10 text-surface-400 text-sm">
          <i class="pi pi-list-check text-3xl mb-3 block opacity-40" />
          No activities recorded.
        </div>
      </template>
      <Column
        header="Date"
        header-class="hidden md:table-cell"
        body-class="hidden md:table-cell"
        style="width: 130px"
      >
        <template #body="{ data: a }">
          <span class="text-sm text-surface-700 tabular-nums">{{ formatDate(a.created_at) }}</span>
        </template>
      </Column>
      <Column header="Title">
        <template #body="{ data: a }">
          <div class="min-w-0">
            <span class="block text-sm font-semibold text-surface-900">{{ a.title }}</span>
            <div class="md:hidden mt-0.5 flex flex-wrap items-center gap-x-2 text-[11px] text-surface-500 tabular-nums">
              <span>{{ formatDate(a.created_at) }}</span>
              <span v-if="a.activity_type" class="capitalize">
                &middot; {{ a.activity_type.replace(/_/g, " ") }}
              </span>
              <span v-if="a.priority" class="sm:hidden capitalize font-medium text-surface-700">
                &middot; {{ a.priority }}
              </span>
            </div>
            <p v-if="a.description" class="lg:hidden m-0 mt-0.5 text-xs text-surface-500 line-clamp-2">
              {{ a.description }}
            </p>
          </div>
        </template>
      </Column>
      <Column
        header="Type"
        header-class="hidden lg:table-cell"
        body-class="hidden lg:table-cell"
        style="width: 160px"
      >
        <template #body="{ data: a }">
          <span class="text-sm text-surface-500 capitalize">{{
            a.activity_type?.replace(/_/g, " ")
          }}</span>
        </template>
      </Column>
      <Column header="Status" style="width: 90px">
        <template #body="{ data: a }">
          <Tag
            :value="a.status"
            :severity="a.status === 'open' ? 'warn' : 'secondary'"
            class="capitalize text-xs"
          />
        </template>
      </Column>
      <Column
        header="Priority"
        header-class="hidden sm:table-cell"
        body-class="hidden sm:table-cell"
        style="width: 100px"
      >
        <template #body="{ data: a }">
          <Tag
            :value="a.priority"
            :severity="activityPrioritySeverity(a.priority)"
            class="capitalize text-xs"
          />
        </template>
      </Column>
      <Column
        header="Description"
        header-class="hidden lg:table-cell"
        body-class="hidden lg:table-cell"
        style="min-width: 200px"
      >
        <template #body="{ data: a }">
          <span class="text-xs text-surface-500 line-clamp-2">{{ a.description ?? "—" }}</span>
        </template>
      </Column>
      <Column style="width: 145px">
        <template #body="{ data: a }">
          <div class="flex items-center justify-end gap-1">
            <Button
              v-if="isEmailActivity(a)"
              icon="pi pi-envelope"
              label="Read"
              size="small"
              severity="info"
              text
              @click="openEmailViewer(a)"
            />
            <Button
              v-if="a.status === 'open'"
              label="Close"
              size="small"
              severity="secondary"
              text
              :loading="closingActivityId === a.id"
              @click="toggleActivityStatus(a)"
            />
            <Button
              v-else
              label="Reopen"
              size="small"
              severity="secondary"
              text
              :loading="closingActivityId === a.id"
              @click="toggleActivityStatus(a)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <ActivityDialog
      v-model:visible="showActivityDialog"
      :prefilled-client-code="customerCode"
      @saved="onActivitySaved"
    />
    <CloseActivityDialog
      :visible="showCloseDialog"
      :activity="activityToClose"
      @update:visible="showCloseDialog = $event"
      @closed="onActivityClosed"
    />
    <EmailActivityViewerDialog
      v-model="showEmailViewer"
      :activity-id="viewingEmailActivityId"
    />
  </div>
</template>
