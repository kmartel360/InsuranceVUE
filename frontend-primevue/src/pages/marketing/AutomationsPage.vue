<template>
  <div class="flex flex-col gap-5">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Automations</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Trigger-based rules that queue emails automatically every day — renewal reminders,
          win-back, birthdays, and prospect follow-up
        </p>
      </div>
      <div class="flex gap-2">
        <Button
          label="Run Daily Pass"
          icon="pi pi-play"
          severity="secondary"
          :loading="runningDaily"
          @click="runDaily"
        />
        <Button label="New Automation" icon="pi pi-plus" @click="openCreate" />
      </div>
    </div>

    <!-- Table -->
    <Card>
      <template #content>
        <DataTable :value="automations" size="small" :loading="loading" data-key="id">
          <template #empty
            ><span class="text-sm text-surface-500">No automations yet.</span></template
          >
          <Column field="name" header="Name">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
            </template>
          </Column>
          <Column field="trigger_type" header="Trigger">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ triggerLabel(data.trigger_type) }}</span>
            </template>
          </Column>
          <Column field="config" header="Config">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{ configSummary(data) }}</span>
            </template>
          </Column>
          <Column field="template_name" header="Template">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{ data.template_name ?? "—" }}</span>
            </template>
          </Column>
          <Column field="is_active" header="Status" style="width: 100px">
            <template #body="{ data }">
              <Tag
                :severity="data.is_active ? 'success' : 'secondary'"
                :value="data.is_active ? 'Active' : 'Paused'"
              />
            </template>
          </Column>
          <Column header="" style="width: 120px; text-align: right">
            <template #body="{ data }">
              <div class="flex gap-1 justify-end">
                <Button
                  :icon="data.is_active ? 'pi pi-pause' : 'pi pi-play'"
                  text
                  rounded
                  size="small"
                  :title="data.is_active ? 'Pause' : 'Activate'"
                  @click="toggle(data)"
                />
                <Button icon="pi pi-pencil" text rounded size="small" @click="openEdit(data)" />
                <Button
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
      :header="editingId ? 'Edit Automation' : 'New Automation'"
      :style="{ width: '560px' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Name</label
          >
          <InputText
            v-model="form.name"
            class="w-full"
            placeholder="e.g. 90-Day Renewal Reminder"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Trigger Type</label
          >
          <Select
            v-model="form.trigger_type"
            :options="triggerOptions"
            option-label="label"
            option-value="value"
            class="w-full"
            @change="form.config_days = defaultConfigDays(form.trigger_type)"
          />
        </div>

        <!-- Config: renewal_reminder -->
        <div v-if="form.trigger_type === 'renewal_reminder'">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Days Before Renewal</label
          >
          <InputText v-model="form.config_days" class="w-full" type="number" placeholder="90" />
          <p class="text-xs text-surface-400 mt-1">
            Fires each day for policies expiring exactly N days from today.
          </p>
        </div>

        <!-- Config: win_back -->
        <div v-if="form.trigger_type === 'win_back'">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Sequence Days (comma-separated)</label
          >
          <InputText v-model="form.config_days" class="w-full" placeholder="30, 60, 90" />
          <p class="text-xs text-surface-400 mt-1">
            Send emails at these many days after the policy lapse date. e.g. "30, 60, 90".
          </p>
        </div>

        <!-- Config: welcome (lead nurture) -->
        <div v-if="form.trigger_type === 'welcome'">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Sequence Days (comma-separated)</label
          >
          <InputText v-model="form.config_days" class="w-full" placeholder="1, 3, 7, 14" />
          <p class="text-xs text-surface-400 mt-1">
            Send emails at these many days after a Prospect is created. e.g. "1, 3, 7, 14".
          </p>
        </div>

        <!-- Config: birthday -->
        <div v-if="form.trigger_type === 'birthday'">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Days Before Birthday</label
          >
          <InputText v-model="form.config_days" class="w-full" type="number" placeholder="0" />
          <p class="text-xs text-surface-400 mt-1">
            0 = send on the birthday itself. Matches any account member's date of birth.
          </p>
        </div>

        <!-- Config: prospect_x_date (prospect follow-up) -->
        <div v-if="form.trigger_type === 'prospect_x_date'" class="flex flex-col gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Days Before X-Date</label
            >
            <InputText v-model="form.config_days" class="w-full" type="number" placeholder="30" />
            <p class="text-xs text-surface-400 mt-1">
              Fires for prospects with a quote whose X-date is exactly N days away.
            </p>
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Line of Business <span class="text-surface-400 font-normal">(optional)</span></label
            >
            <Select
              v-model="form.config_lob"
              :options="lobOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              placeholder="All"
              show-clear
            />
          </div>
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
        <div class="flex items-center gap-2">
          <ToggleSwitch v-model="form.is_active" inputId="auto-active" />
          <label for="auto-active" class="text-sm text-surface-700">Active</label>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" @click="showDialog = false" />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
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
import ToggleSwitch from "primevue/toggleswitch";
import { api } from "@/services/api";
import {
  automationsApi,
  type MarketingAutomation,
  type AutomationTrigger,
} from "@/services/marketingApi";

const confirm = useConfirm();
const toast = useToast();

const automations = ref<MarketingAutomation[]>([]);
const templates = ref<Array<{ id: number; name: string }>>([]);
const loading = ref(false);
const saving = ref(false);
const runningDaily = ref(false);

const showDialog = ref(false);
const editingId = ref<number | null>(null);
const form = ref<{
  name: string;
  trigger_type: AutomationTrigger;
  config_days: string;
  config_lob: string | null;
  email_template_id: number | null;
  is_active: boolean;
}>({
  name: "",
  trigger_type: "renewal_reminder",
  config_days: "90",
  config_lob: null,
  email_template_id: null,
  is_active: true,
});

const triggerOptions = [
  { label: "Renewal Reminder", value: "renewal_reminder" },
  { label: "Win-Back", value: "win_back" },
  { label: "Welcome", value: "welcome" },
  { label: "Birthday", value: "birthday" },
  { label: "Prospect Follow-up (Before X-Date)", value: "prospect_x_date" },
  { label: "Custom", value: "custom" },
];

const lobOptions = [
  { label: "Home", value: "home" },
  { label: "Auto", value: "auto" },
  { label: "Commercial", value: "commercial" },
  { label: "Life", value: "life" },
  { label: "Other", value: "other" },
];

function triggerLabel(t: string) {
  return triggerOptions.find((o) => o.value === t)?.label ?? t;
}

function configSummary(auto: MarketingAutomation) {
  const cfg = auto.config || {};
  if (auto.trigger_type === "renewal_reminder") return `${cfg.days_before ?? "?"} days before`;
  if (auto.trigger_type === "win_back")
    return `days: ${Array.isArray(cfg.sequence_days) ? cfg.sequence_days.join(", ") : (cfg.sequence_days ?? "30,60,90")}`;
  if (auto.trigger_type === "welcome")
    return `days: ${Array.isArray(cfg.sequence_days) ? cfg.sequence_days.join(", ") : (cfg.sequence_days ?? "1,3,7,14")}`;
  if (auto.trigger_type === "birthday") return `${cfg.days_before ?? 0} days before`;
  if (auto.trigger_type === "prospect_x_date")
    return `${cfg.days_before ?? "?"} days before${cfg.lob ? `, ${cfg.lob}` : ""}`;
  return JSON.stringify(cfg);
}

async function load() {
  loading.value = true;
  try {
    const [autoResult, tmplResult] = await Promise.all([
      automationsApi.list(),
      api
        .get("/email-templates?per_page=200")
        .then((r: import("axios").AxiosResponse) => r.data.data ?? r.data.items ?? []),
    ]);
    automations.value = autoResult;
    templates.value = tmplResult;
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  form.value = {
    name: "",
    trigger_type: "renewal_reminder",
    config_days: "90",
    config_lob: null,
    email_template_id: null,
    is_active: true,
  };
  showDialog.value = true;
}

function defaultConfigDays(trigger: AutomationTrigger): string {
  if (trigger === "win_back") return "30, 60, 90";
  if (trigger === "welcome") return "1, 3, 7, 14";
  if (trigger === "birthday") return "0";
  if (trigger === "prospect_x_date") return "30";
  return "90";
}

function openEdit(a: MarketingAutomation) {
  editingId.value = a.id;
  const cfg = a.config || {};
  let configDays: string;
  if (a.trigger_type === "renewal_reminder") {
    configDays = String(cfg.days_before ?? 90);
  } else if (a.trigger_type === "win_back") {
    configDays = Array.isArray(cfg.sequence_days) ? cfg.sequence_days.join(", ") : "30, 60, 90";
  } else if (a.trigger_type === "welcome") {
    configDays = Array.isArray(cfg.sequence_days) ? cfg.sequence_days.join(", ") : "1, 3, 7, 14";
  } else if (a.trigger_type === "birthday") {
    configDays = String(cfg.days_before ?? 0);
  } else if (a.trigger_type === "prospect_x_date") {
    configDays = String(cfg.days_before ?? 30);
  } else {
    configDays = "";
  }
  form.value = {
    name: a.name,
    trigger_type: a.trigger_type,
    config_days: configDays,
    config_lob: (cfg.lob as string) ?? null,
    email_template_id: a.email_template_id,
    is_active: a.is_active,
  };
  showDialog.value = true;
}

function buildConfig() {
  if (form.value.trigger_type === "renewal_reminder") {
    return { days_before: parseInt(form.value.config_days) || 90 };
  }
  if (form.value.trigger_type === "win_back") {
    const seqDays = form.value.config_days
      .split(",")
      .map((s) => parseInt(s.trim()))
      .filter((n) => !isNaN(n) && n > 0);
    return { sequence_days: seqDays.length ? seqDays : [30, 60, 90] };
  }
  if (form.value.trigger_type === "welcome") {
    const seqDays = form.value.config_days
      .split(",")
      .map((s) => parseInt(s.trim()))
      .filter((n) => !isNaN(n) && n > 0);
    return { sequence_days: seqDays.length ? seqDays : [1, 3, 7, 14] };
  }
  if (form.value.trigger_type === "birthday") {
    return { days_before: parseInt(form.value.config_days) || 0 };
  }
  if (form.value.trigger_type === "prospect_x_date") {
    const config: Record<string, unknown> = { days_before: parseInt(form.value.config_days) || 30 };
    if (form.value.config_lob) config.lob = form.value.config_lob;
    return config;
  }
  return {};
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
      trigger_type: form.value.trigger_type,
      config: buildConfig(),
      email_template_id: form.value.email_template_id,
      is_active: form.value.is_active,
    };
    if (editingId.value) {
      await automationsApi.update(editingId.value, payload);
      toast.add({ severity: "success", summary: "Automation updated", life: 3000 });
    } else {
      await automationsApi.create(payload);
      toast.add({ severity: "success", summary: "Automation created", life: 3000 });
    }
    showDialog.value = false;
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Save failed", life: 4000 });
  } finally {
    saving.value = false;
  }
}

async function toggle(a: MarketingAutomation) {
  try {
    await automationsApi.toggle(a.id);
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Toggle failed", life: 3000 });
  }
}

function confirmDelete(a: MarketingAutomation) {
  confirm.require({
    message: `Delete automation "${a.name}"?`,
    header: "Confirm Delete",
    icon: "pi pi-trash",
    rejectLabel: "Cancel",
    acceptLabel: "Delete",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await automationsApi.delete(a.id);
        toast.add({ severity: "success", summary: "Deleted", life: 3000 });
        await load();
      } catch {
        toast.add({ severity: "error", summary: "Delete failed", life: 4000 });
      }
    },
  });
}

async function runDaily() {
  runningDaily.value = true;
  try {
    const result = await automationsApi.runDaily();
    toast.add({
      severity: "success",
      summary: "Daily pass complete",
      detail: `${result.queued} email(s) queued, ${result.skipped} already queued today`,
      life: 6000,
    });
  } catch {
    toast.add({ severity: "error", summary: "Run failed", life: 4000 });
  } finally {
    runningDaily.value = false;
  }
}

onMounted(load);
</script>
