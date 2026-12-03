<script setup lang="ts">
import { ref, watch, computed } from "vue";
import { useToast } from "primevue/usetoast";
import Drawer from "primevue/drawer";
import { accountsApi, type Client } from "@/services/accountsApi";
import { prospectsApi } from "@/services/prospectsApi";
import {
  brokeragesApi,
  branchesApi,
  type Brokerage,
  type Branch,
} from "@/services/organizationsApi";
import iamApi, { type IamUser } from "@/services/iamApi";
import { useAuthStore } from "@/stores/auth";

const props = defineProps<{
  modelValue: boolean;
  client: Client | null;
}>();
const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "saved", client: Client): void;
  (e: "request-change-code"): void;
  (e: "request-merge"): void;
  (e: "request-toggle-active"): void;
}>();

const toast = useToast();
const authStore = useAuthStore();
const saving = ref(false);

import { formatLocalDate, parseLocalDate } from "@/utils/datetime";

const isAdmin = computed(
  () =>
    authStore.isAdmin ||
    (authStore.user?.roles ?? []).some((role) => role.name.toLowerCase() === "admin"),
);
const canDirectPermission = (key: string) => {
  if (isAdmin.value) return true;
  return typeof authStore.hasPermission === "function" ? authStore.hasPermission(key) : true;
};
const canAssignOwner = computed(() => canDirectPermission("clients.assign_owner"));
const canMergeClient = computed(() => canDirectPermission("clients.merge"));
const canDeleteClient = computed(() => canDirectPermission("clients.delete"));
const canChangeCode = computed(() => isAdmin.value);

// ── Form state ───────────────────────────────────────────────────────────────

interface FormData {
  active: boolean;
  notes: string;
  brokerage_id: number | null;
  branch_id: number | null;
  writing_user_id: number | null;
  is_prospect: boolean;
  source: "referral" | "cold_call" | "web" | "walk_in" | "other" | null;
  follow_up_date: Date | null;
  do_not_solicit: boolean;
  estimated_annual_premium: number | null;
}

function blankForm(): FormData {
  return {
    active: true,
    notes: "",
    brokerage_id: null,
    branch_id: null,
    writing_user_id: null,
    is_prospect: false,
    source: null,
    follow_up_date: null,
    do_not_solicit: false,
    estimated_annual_premium: null,
  };
}

const form = ref<FormData>(blankForm());

const sourceOptions = [
  { label: "Referral", value: "referral" },
  { label: "Cold call", value: "cold_call" },
  { label: "Web", value: "web" },
  { label: "Walk-in", value: "walk_in" },
  { label: "Other", value: "other" },
];

function fromClient(c: Client): FormData {
  return {
    active: c.active ?? true,
    notes: c.notes ?? "",
    brokerage_id: c.brokerage_id ?? null,
    branch_id: c.branch_id ?? null,
    writing_user_id: c.writing_user_id ?? null,
    is_prospect: c.is_prospect ?? false,
    source: c.source ?? null,
    follow_up_date: parseLocalDate(c.follow_up_date),
    do_not_solicit: c.do_not_solicit ?? false,
    estimated_annual_premium: c.estimated_annual_premium ?? null,
  };
}

const brokerages = ref<Brokerage[]>([]);
const branches = ref<Branch[]>([]);
const users = ref<IamUser[]>([]);
const orgDataLoaded = ref(false);
let branchUsersRequest = 0;

// ── Drawer v-model passthrough ───────────────────────────────────────────────

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
    if (v && props.client) {
      form.value = fromClient(props.client);
      void loadBrokerData();
    }
  },
  { immediate: true },
);
watch(visible, (v) => emit("update:modelValue", v));
watch(
  () => props.client,
  (client) => {
    if (visible.value && client) {
      form.value = fromClient(client);
    }
  },
);

// ── Broker assignment data ───────────────────────────────────────────────────

const brokerageOptions = computed(() =>
  brokerages.value.map((b) => ({ label: b.name, value: b.id })),
);
const branchOptions = computed(() => {
  const filtered = form.value.brokerage_id
    ? branches.value.filter((b) => b.brokerage_id === form.value.brokerage_id)
    : branches.value;
  return filtered.map((b) => ({ label: b.name, value: b.id }));
});

function formatUserLabel(u: IamUser): string {
  const fullName =
    u.personal_info?.full_name?.trim() ||
    `${u.first_name ?? ""} ${u.last_name ?? ""}`.trim();
  return fullName || u.username || u.email || String(u.id);
}

const userOptions = computed(() =>
  users.value.map((u) => ({
    label: formatUserLabel(u),
    value: u.id,
  })),
);

async function loadUsersForCurrentScope(branchId: number | null) {
  const reqId = ++branchUsersRequest;
  try {
    if (authStore.isAdmin) {
      const res = await iamApi.getUsers({ active: true, per_page: 500 });
      if (reqId === branchUsersRequest) users.value = res.data;
      return;
    }
    if (branchId) {
      const branchUsers = await iamApi.getUsersByBranch(branchId, { is_active: true });
      if (reqId === branchUsersRequest) users.value = branchUsers;
      return;
    }
    if (reqId === branchUsersRequest) users.value = [];
  } catch {
    if (reqId === branchUsersRequest) users.value = [];
  }
}

async function loadBrokerData() {
  const promises: Promise<unknown>[] = [loadUsersForCurrentScope(form.value.branch_id)];
  if (!orgDataLoaded.value) {
    promises.push(
      Promise.allSettled([
        brokeragesApi.list({ is_active: true }),
        branchesApi.list({ is_active: true }),
      ]).then(([bRes, brRes]) => {
        if (bRes.status === "fulfilled") brokerages.value = bRes.value.brokerages;
        if (brRes.status === "fulfilled") branches.value = brRes.value.branches;
        orgDataLoaded.value = true;
      }),
    );
  }
  await Promise.all(promises);
}

// Clear branch/user when brokerage changes
watch(
  () => form.value.brokerage_id,
  (newVal, oldVal) => {
    if (newVal !== oldVal) {
      // Only clear if the current branch doesn't belong to new brokerage
      const currentBranch = branches.value.find((b) => b.id === form.value.branch_id);
      if (currentBranch && currentBranch.brokerage_id !== newVal) {
        form.value.branch_id = null;
        form.value.writing_user_id = null;
      }
    }
  },
);

// For non-admins, reload branch-scoped users whenever the selected branch changes
watch(
  () => form.value.branch_id,
  (newBranchId, oldBranchId) => {
    if (visible.value && !authStore.isAdmin && newBranchId !== oldBranchId) {
      void loadUsersForCurrentScope(newBranchId);
    }
  },
);

// ── Save ─────────────────────────────────────────────────────────────────────

async function save() {
  if (!props.client) return;
  const c = props.client;
  saving.value = true;
  let convertedClient: Client | null = null;
  try {
    let version = c.version;
    // Converting a prospect to a client goes through the dedicated convert endpoint
    // (keeps parity with the Prospects page conversion flow); everything else is a
    // plain client update.
    if (c.is_prospect && !form.value.is_prospect) {
      const converted = await prospectsApi.convert(c.customer_code, version);
      version = converted.version;
      convertedClient = { ...c, ...converted, is_prospect: false, lifecycle_status: "client" };
    }

    const payload: Partial<Omit<Client, "version">> & { version: number } = {
      version,
      notes: form.value.notes.trim() || null,
      ...(canAssignOwner.value
        ? {
            brokerage_id: form.value.brokerage_id,
            branch_id: form.value.branch_id,
            writing_user_id: form.value.writing_user_id,
          }
        : {}),
      lifecycle_status: form.value.is_prospect
        ? (c.lifecycle_status ?? "new")
        : "client",
      source: form.value.is_prospect ? form.value.source : null,
      follow_up_date: form.value.is_prospect
        ? formatLocalDate(form.value.follow_up_date)
        : null,
      do_not_solicit: form.value.is_prospect ? form.value.do_not_solicit : false,
      estimated_annual_premium: form.value.is_prospect ? form.value.estimated_annual_premium : null,
    };
    const saved = await accountsApi.update(c.customer_code, payload);
    visible.value = false;
    toast.add({ severity: "success", summary: "Saved", detail: "Client updated", life: 2500 });
    emit("saved", saved);
  } catch {
    if (convertedClient) {
      emit("saved", convertedClient);
      toast.add({
        severity: "warn",
        summary: "Converted, but remaining edits failed",
        detail: "The prospect was converted to a client, but additional field updates did not save. Please retry.",
        life: 5000,
      });
    } else {
      toast.add({
        severity: "error",
        summary: "Error",
        detail: "Failed to save changes",
        life: 3000,
      });
    }
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <Drawer
    v-model:visible="visible"
    header="Edit Account"
    position="right"
    :style="{ width: 'min(96vw, 440px)' }"
    :modal="true"
  >
    <template #default>
      <div v-if="client" class="flex flex-col gap-5 py-1">
        <!-- ── Account ──────────────────────────────────────────────────────── -->
        <div class="flex flex-col gap-3">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Account</span
          >

          <div
            class="flex items-center justify-between rounded-[2px] border border-surface-200 px-4 py-3"
          >
            <div>
              <p class="text-sm font-semibold text-surface-900 m-0">Customer Code</p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">{{ client.customer_code }}</p>
            </div>
            <Tag
              :value="client.customer_type ?? 'personal'"
              :severity="client.customer_type === 'commercial' ? 'warn' : 'info'"
              class="capitalize"
            />
          </div>

          <!-- Read-only account name (computed from members) -->
          <div
            class="flex items-center justify-between rounded-[2px] bg-surface-50 border border-surface-100 px-4 py-3"
          >
            <div class="min-w-0">
              <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">
                Account Name
              </p>
              <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5 truncate">
                {{ client.name }}
              </p>
            </div>
            <span class="text-xs text-surface-400 ml-3 shrink-0">from members</span>
          </div>
        </div>

        <!-- ── Notes ──────────────────────────────────────────────────────── -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Account Notes</label
          >
          <Textarea
            v-model="form.notes"
            rows="3"
            class="w-full"
            placeholder="Internal account notes…"
          />
        </div>

        <!-- ── Broker Assignment ───────────────────────────────────────────── -->
        <div class="flex flex-col gap-3">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Broker Assignment</span
          >

          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Brokerage</label
            >
            <Select
              v-model="form.brokerage_id"
              :options="brokerageOptions"
              optionLabel="label"
              optionValue="value"
              placeholder="Select brokerage…"
              class="w-full"
              showClear
              :disabled="!canAssignOwner"
            />
          </div>

          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Branch</label
            >
            <Select
              v-model="form.branch_id"
              :options="branchOptions"
              optionLabel="label"
              optionValue="value"
              placeholder="Select branch…"
              class="w-full"
              showClear
              :disabled="!canAssignOwner || (!form.brokerage_id && branchOptions.length === 0)"
            />
          </div>

          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Writing User</label
            >
            <Select
              v-model="form.writing_user_id"
              :options="userOptions"
              optionLabel="label"
              optionValue="value"
              placeholder="Select user…"
              class="w-full"
              showClear
              filter
              :disabled="!canAssignOwner"
            />
          </div>
        </div>

        <!-- ── Pipeline ─────────────────────────────────────────────────── -->
        <div class="flex flex-col gap-3">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Pipeline</span
          >

          <div
            v-if="client.is_prospect"
            class="flex items-center justify-between rounded-[2px] border border-surface-200 px-4 py-3"
          >
            <div>
              <p class="text-sm font-semibold text-surface-900 m-0">Prospect</p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">Toggle off to convert to a client</p>
            </div>
            <ToggleSwitch v-model="form.is_prospect" inputId="drawer-client-prospect" />
          </div>

          <template v-if="form.is_prospect">
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Source</label
              >
              <Select
                v-model="form.source"
                :options="sourceOptions"
                optionLabel="label"
                optionValue="value"
                placeholder="Select source"
                showClear
                class="w-full"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Follow-up Date</label
              >
              <DatePicker
                v-model="form.follow_up_date"
                dateFormat="yy-mm-dd"
                showButtonBar
                class="w-full"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Estimated Annual Premium</label
              >
              <InputNumber
                v-model="form.estimated_annual_premium"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                class="w-full"
              />
            </div>
            <div
              class="flex items-center justify-between rounded-[2px] border border-surface-200 px-4 py-3"
            >
              <div>
                <p class="text-sm font-semibold text-surface-900 m-0">Do Not Solicit</p>
                <p class="text-xs text-surface-400 m-0 mt-0.5">
                  Excluded from non-service outreach
                </p>
              </div>
              <ToggleSwitch v-model="form.do_not_solicit" inputId="drawer-client-dns" />
            </div>
          </template>
        </div>

        <div v-if="canChangeCode || canMergeClient || canDeleteClient" class="flex flex-col gap-3">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Advanced</span
          >

          <div class="grid grid-cols-1 gap-2">
            <Button
              v-if="canChangeCode"
              label="Change Customer Code"
              icon="pi pi-hashtag"
              severity="secondary"
              outlined
              class="justify-start"
              @click="emit('request-change-code')"
            />
            <Button
              v-if="canMergeClient"
              label="Merge Client"
              icon="pi pi-sitemap"
              severity="secondary"
              outlined
              class="justify-start"
              @click="emit('request-merge')"
            />
            <Button
              v-if="canDeleteClient"
              :label="form.active ? 'Deactivate Client' : 'Reactivate Client'"
              :icon="form.active ? 'pi pi-user-minus' : 'pi pi-user-plus'"
              :severity="form.active ? 'danger' : 'success'"
              outlined
              class="justify-start"
              @click="emit('request-toggle-active')"
            />
          </div>
        </div>
      </div>
    </template>

    <template #footer>
      <div class="flex justify-end gap-2 w-full">
        <Button label="Cancel" severity="secondary" @click="visible = false" />
        <Button label="Save Changes" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </template>
  </Drawer>
</template>
