<script setup lang="ts">
import { ref, watch, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import Drawer from "primevue/drawer";
import { clientsApi, type Client, type AccountMember, type AccountMemberPayload } from "@/services/clientsApi";
import { brokeragesApi, branchesApi, type Brokerage, type Branch } from "@/services/organizationsApi";
import userManagementApi, { type User } from "@/services/userManagementApi";

const props = defineProps<{
  modelValue: boolean;
  client: Client | null;
  primaryMember?: AccountMember | null;
  entityMember?: AccountMember | null;
}>();
const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "saved", client: Client): void;
  (e: "request-change-code"): void;
  (e: "request-merge"): void;
  (e: "request-toggle-active"): void;
}>();

const toast = useToast();
const saving = ref(false);

// ── Form state ───────────────────────────────────────────────────────────────

interface FormData {
  active: boolean;
  first_name: string;
  last_name: string;
  company_name: string;
  notes: string;
  brokerage_id: number | null;
  branch_id: number | null;
  writing_user_id: number | null;
}

function blankForm(): FormData {
  return {
    active: true,
    first_name: "",
    last_name: "",
    company_name: "",
    notes: "",
    brokerage_id: null,
    branch_id: null,
    writing_user_id: null,
  };
}

const form = ref<FormData>(blankForm());

function fromClient(c: Client): FormData {
  const isCommercial = c.customer_type === "commercial";
  const identityMember = isCommercial ? props.entityMember : props.primaryMember;

  return {
    active: c.active ?? true,
    first_name: identityMember?.first_name ?? c.first_name ?? "",
    last_name: identityMember?.last_name ?? c.last_name ?? "",
    company_name: identityMember?.company_name ?? c.company_name ?? "",
    notes: c.notes ?? "",
    brokerage_id: c.brokerage_id ?? null,
    branch_id: c.branch_id ?? null,
    writing_user_id: c.writing_user_id ?? null,
  };
}

// ── Drawer v-model passthrough ───────────────────────────────────────────────

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
    if (v && props.client) {
      form.value = fromClient(props.client);
    }
  },
);
watch(visible, (v) => emit("update:modelValue", v));
watch(
  [() => props.client, () => props.primaryMember, () => props.entityMember],
  ([client]) => {
    if (visible.value && client) {
      form.value = fromClient(client);
    }
  },
);

// ── Broker assignment data ───────────────────────────────────────────────────

const brokerages = ref<Brokerage[]>([]);
const branches = ref<Branch[]>([]);
const users = ref<User[]>([]);

const brokerageOptions = computed(() =>
  brokerages.value.map((b) => ({ label: b.name, value: b.id })),
);
const branchOptions = computed(() => {
  const filtered = form.value.brokerage_id
    ? branches.value.filter((b) => b.brokerage_id === form.value.brokerage_id)
    : branches.value;
  return filtered.map((b) => ({ label: b.name, value: b.id }));
});
const userOptions = computed(() =>
  users.value.map((u) => ({
    label: `${u.first_name ?? ""} ${u.last_name ?? ""}`.trim() || u.username || String(u.id),
    value: u.id,
  })),
);

async function loadBrokerData() {
  const [bRes, brRes, uRes] = await Promise.allSettled([
    brokeragesApi.list({ is_active: true }),
    branchesApi.list({ is_active: true }),
    userManagementApi.getUsers({ active: true }),
  ]);
  if (bRes.status === "fulfilled") brokerages.value = bRes.value.brokerages;
  if (brRes.status === "fulfilled") branches.value = brRes.value.branches;
  if (uRes.status === "fulfilled") users.value = uRes.value.data;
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

// ── Save ─────────────────────────────────────────────────────────────────────

async function save() {
  if (!props.client) return;
  const c = props.client;
  saving.value = true;
  try {
    const isCommercial = c.customer_type === "commercial";
    const payload: Partial<Client> = {
      active: form.value.active,
      notes: form.value.notes.trim() || null,
      brokerage_id: form.value.brokerage_id,
      branch_id: form.value.branch_id,
      writing_user_id: form.value.writing_user_id,
    };
    let memberUpdate: Promise<AccountMember> | null = null;

    if (isCommercial) {
      payload.company_name = form.value.company_name.trim() || null;
      if (props.entityMember) {
        const entityPayload: Partial<AccountMemberPayload> = {
          company_name: form.value.company_name.trim() || null,
        };
        memberUpdate = clientsApi.updateMember(c.customer_code, props.entityMember.id, entityPayload);
      }
    } else {
      payload.first_name = form.value.first_name.trim() || null;
      payload.last_name = form.value.last_name.trim() || null;
      if (props.primaryMember) {
        const memberPayload: Partial<AccountMemberPayload> = {
          first_name: form.value.first_name.trim() || null,
          last_name: form.value.last_name.trim() || null,
        };
        memberUpdate = clientsApi.updateMember(c.customer_code, props.primaryMember.id, memberPayload);
      }
    }

    const requests: [Promise<Client>, ...Promise<unknown>[]] = [clientsApi.update(c.customer_code, payload)];
    if (memberUpdate) requests.push(memberUpdate);

    const [saved] = await Promise.all(requests);
    visible.value = false;
    toast.add({ severity: "success", summary: "Saved", detail: "Client updated", life: 2500 });
    emit("saved", saved);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to save changes", life: 3000 });
  } finally {
    saving.value = false;
  }
}

onMounted(loadBrokerData);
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
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Account</span>

          <div class="flex items-center justify-between rounded-lg border border-surface-200 px-4 py-3">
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

          <div class="flex items-center gap-3">
            <ToggleSwitch v-model="form.active" inputId="drawer-client-active" />
            <label for="drawer-client-active" class="text-sm text-surface-700 cursor-pointer">
              Client is active
            </label>
          </div>
        </div>

        <!-- ── Identity ───────────────────────────────────────────────────── -->
        <div class="flex flex-col gap-3">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Identity</span>

          <!-- Commercial -->
          <div v-if="client.customer_type === 'commercial'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Company Name</label>
            <InputText v-model="form.company_name" class="w-full" />
          </div>

          <!-- Personal -->
          <div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">First Name</label>
              <InputText v-model="form.first_name" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name</label>
              <InputText v-model="form.last_name" class="w-full" />
            </div>
          </div>
        </div>

        <!-- ── Notes ──────────────────────────────────────────────────────── -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Account Notes</label>
          <Textarea
            v-model="form.notes"
            rows="3"
            class="w-full"
            placeholder="Internal account notes…"
          />
        </div>

        <!-- ── Broker Assignment ───────────────────────────────────────────── -->
        <div class="flex flex-col gap-3">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Broker Assignment</span>

          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Brokerage</label>
            <Select
              v-model="form.brokerage_id"
              :options="brokerageOptions"
              optionLabel="label"
              optionValue="value"
              placeholder="Select brokerage…"
              class="w-full"
              showClear
            />
          </div>

          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Branch</label>
            <Select
              v-model="form.branch_id"
              :options="branchOptions"
              optionLabel="label"
              optionValue="value"
              placeholder="Select branch…"
              class="w-full"
              showClear
              :disabled="!form.brokerage_id && branchOptions.length === 0"
            />
          </div>

          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Writing User</label>
            <Select
              v-model="form.writing_user_id"
              :options="userOptions"
              optionLabel="label"
              optionValue="value"
              placeholder="Select user…"
              class="w-full"
              showClear
              filter
            />
          </div>
        </div>

        <div class="flex flex-col gap-3">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Advanced</span>

          <div class="grid grid-cols-1 gap-2">
            <Button
              label="Change Customer Code"
              icon="pi pi-hashtag"
              severity="secondary"
              outlined
              class="justify-start"
              @click="emit('request-change-code')"
            />
            <Button
              label="Merge Client"
              icon="pi pi-sitemap"
              severity="secondary"
              outlined
              class="justify-start"
              @click="emit('request-merge')"
            />
            <Button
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
