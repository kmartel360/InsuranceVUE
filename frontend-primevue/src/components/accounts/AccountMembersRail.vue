<script setup lang="ts">
import { ref, computed, onMounted, watch } from "vue";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import { membersApi, type AccountMember } from "@/services/membersApi";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import { useAuthStore } from "@/stores/auth";
import { formatDate } from "@/utils/formatters";

const props = defineProps<{
  customerCode: string;
  customerType: string | null;
  accountOwnerId?: number | null;
}>();
const emit = defineEmits<{
  (e: "client-changed"): void;
  (e: "edit-member", member: AccountMember): void;
  (e: "edit-link", member: AccountMember): void;
  (e: "add-member"): void;
  (e: "email-member", email: string): void;
}>();

const confirm = useConfirm();
const toast = useToast();
const authStore = useAuthStore();
const canWriteClient = computed(() => {
  const ownerId = props.accountOwnerId ?? null;
  if (typeof authStore.canManageOwned === "function") {
    return authStore.canManageOwned("clients.write", ownerId);
  }
  if (ownerId != null && authStore.user?.id === ownerId) return true;
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("clients.write")
    : true;
});

const canDeleteClient = computed(() => {
  if (authStore.isAdmin) return true;
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("clients.delete")
    : true;
});

const accountMembers = ref<AccountMember[]>([]);
const membersLoading = ref(false);
const expandedIds = ref<Record<number, boolean>>({});

const nonEntityMembers = computed(() =>
  accountMembers.value.filter((m) => m.member_type !== "entity"),
);
const sortedMembers = computed(() => [
  ...accountMembers.value.filter((m) => m.member_type === "entity"),
  ...accountMembers.value.filter((m) => m.member_type !== "entity"),
]);

type LinkedGoogleContact = GoogleContact & {
  linked_member_id: number | null;
  linked_member_name: string | null;
};
const linkedGoogleContacts = ref<LinkedGoogleContact[]>([]);

const memberGcMap = computed(() => {
  const m = new Map<number, LinkedGoogleContact>();
  for (const gc of linkedGoogleContacts.value) {
    if (gc.linked_member_id != null) m.set(gc.linked_member_id, gc);
  }
  return m;
});

async function loadMembers() {
  membersLoading.value = true;
  try {
    accountMembers.value = await membersApi.listForAccount(props.customerCode);
  } catch {
    accountMembers.value = [];
  } finally {
    membersLoading.value = false;
  }
}

async function loadLinkedGoogleContact() {
  try {
    const res = await googleContactsApi.byClient(props.customerCode);
    linkedGoogleContacts.value = (res.data?.data ?? []) as unknown as LinkedGoogleContact[];
  } catch {
    linkedGoogleContacts.value = [];
  }
}

function memberDisplayName(m: AccountMember): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  return [m.first_name, m.last_name].filter(Boolean).join(" ") || "(unnamed)";
}

function roleLabel(m: AccountMember): {
  value: string;
  severity: "warn" | "info" | "secondary";
} {
  if (m.member_type === "entity") return { value: "Entity", severity: "warn" };
  if (m.member_type === "insured") {
    return m.is_primary
      ? { value: "Primary Insured", severity: "info" }
      : { value: "Insured", severity: "secondary" };
  }
  return {
    value: props.customerType === "commercial" ? "Contact" : "Dependent",
    severity: "secondary",
  };
}

function toggleExpanded(id: number) {
  expandedIds.value = {
    ...expandedIds.value,
    [id]: !expandedIds.value[id],
  };
}

async function copyValue(label: string, val: string) {
  try {
    await navigator.clipboard?.writeText(val);
    toast.add({ severity: "success", summary: `Copied ${label}`, detail: val, life: 2000 });
  } catch {
    // Clipboard unavailable
  }
}

function confirmRemoveMember(m: AccountMember) {
  confirm.require({
    header: "Remove from Account",
    message: `Remove "${memberDisplayName(m)}" from this account? Their profile and any other account links or policy roles are kept \u2014 only this account's link is removed.`,
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Remove",
    acceptProps: { severity: "danger" },
    rejectLabel: "Cancel",
    rejectProps: { severity: "secondary", text: true },
    accept: () => removeMember(m),
  });
}

async function removeMember(m: AccountMember) {
  try {
    if (m.account_version == null) throw new Error("Missing loaded Account version");
    await membersApi.unlinkFromAccount(props.customerCode, m.id, m.account_version);
    await loadMembers();
    emit("client-changed");
    toast.add({ severity: "success", summary: "Removed from account", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Failed to remove member", life: 4000 });
  }
}

watch(
  () => props.customerCode,
  async () => {
    expandedIds.value = {};
    await Promise.all([loadMembers(), loadLinkedGoogleContact()]);
  },
);

onMounted(async () => {
  await Promise.all([loadMembers(), loadLinkedGoogleContact()]);
});

defineExpose({ accountMembers, loadMembers });
</script>

<template>
  <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
    <div class="flex items-center justify-between border-b border-surface-200 px-4 py-3">
      <div class="flex items-center gap-2">
        <i class="pi pi-users text-xs text-surface-500" />
        <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
          {{ customerType === "commercial" ? "Contacts" : "Household" }}
        </span>
        <span
          v-if="sortedMembers.length"
          class="rounded-full border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-xs tabular-nums text-surface-500"
        >
          {{ customerType === "commercial" ? sortedMembers.length : nonEntityMembers.length || sortedMembers.length }}
        </span>
      </div>
      <Button
        v-if="canWriteClient"
        label="Add"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        outlined
        class="h-7! px-2.5! text-xs!"
        @click="emit('add-member')"
      />
    </div>

    <div v-if="membersLoading" class="flex justify-center py-5">
      <i class="pi pi-spin pi-spinner text-surface-400" />
    </div>

    <div v-else-if="sortedMembers.length" class="divide-y divide-surface-200">
      <div v-for="m in sortedMembers" :key="m.id" class="p-3.5 space-y-1.5">
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                class="m-0 border-none bg-transparent p-0 text-left text-sm font-semibold text-surface-900 hover:text-primary hover:underline cursor-pointer truncate"
                @click="emit('edit-member', m)"
              >
                {{ memberDisplayName(m) }}
              </button>
              <Tag
                :value="roleLabel(m).value"
                :severity="roleLabel(m).severity"
                class="text-xs!"
              />
            </div>
            <p v-if="(m.account_count ?? 0) > 1" class="m-0 mt-0.5 text-xs text-surface-400">
              Also linked to {{ (m.account_count ?? 1) - 1 }} other account{{
                (m.account_count ?? 1) - 1 === 1 ? "" : "s"
              }}
            </p>
          </div>
          <Button
            :label="expandedIds[m.id] ? 'Less' : 'More'"
            text
            size="small"
            severity="secondary"
            class="h-6! shrink-0 px-2! text-xs!"
            @click="toggleExpanded(m.id)"
          />
        </div>

        <!-- Primary phone + email -->
        <div class="space-y-1 text-xs">
          <div v-if="m.phones?.length" class="flex items-center gap-1.5 min-w-0">
            <i class="pi pi-phone text-xs text-surface-400 shrink-0" />
            <a
              :href="'tel:' + m.phones[0]!.number"
              class="text-xs font-medium tabular-nums text-surface-900 hover:text-primary no-underline truncate"
            >
              {{ m.phones[0]!.number }}
            </a>
            <button
              type="button"
              class="ml-auto border-none bg-transparent p-0.5 text-surface-400 hover:text-surface-700 cursor-pointer"
              title="Copy phone"
              aria-label="Copy phone"
              @click="copyValue('phone', m.phones[0]!.number)"
            >
              <i class="pi pi-copy text-xs" />
            </button>
          </div>

          <div v-if="m.emails?.length" class="flex items-center gap-1.5 min-w-0">
            <i class="pi pi-envelope text-xs text-surface-400 shrink-0" />
            <button
              type="button"
              class="border-none bg-transparent p-0 text-left text-xs text-primary hover:underline truncate cursor-pointer"
              title="Compose email"
              @click="emit('email-member', m.emails[0]!.email)"
            >
              {{ m.emails[0]!.email }}
            </button>
            <button
              type="button"
              class="ml-auto border-none bg-transparent p-0.5 text-surface-400 hover:text-surface-700 cursor-pointer"
              title="Copy email"
              aria-label="Copy email"
              @click="copyValue('email', m.emails[0]!.email)"
            >
              <i class="pi pi-copy text-xs" />
            </button>
          </div>

          <div
            v-if="!m.phones?.length && !m.emails?.length && m.dob"
            class="flex items-center gap-1.5 text-surface-500"
          >
            <i class="pi pi-calendar text-xs text-surface-400 shrink-0" />
            <span>DOB: {{ formatDate(m.dob) }}</span>
          </div>
        </div>

        <!-- Expandable secondary details -->
        <div
          v-if="expandedIds[m.id]"
          class="mt-2 space-y-1.5 rounded-[2px] border border-surface-200 bg-surface-50 p-2.5 text-xs"
        >
          <div v-if="m.dob" class="flex items-center justify-between gap-2">
            <span class="text-surface-500">Date of Birth</span>
            <span class="font-medium tabular-nums text-surface-900">{{ formatDate(m.dob) }}</span>
          </div>

          <template v-if="(m.phones?.length ?? 0) > 1">
            <div
              v-for="ph in m.phones!.slice(1)"
              :key="ph.number"
              class="flex items-center justify-between gap-2"
            >
              <span class="text-surface-500 capitalize">{{ ph.type || "Alt Phone" }}</span>
              <a
                :href="'tel:' + ph.number"
                class="font-medium tabular-nums text-surface-900 hover:text-primary no-underline"
              >
                {{ ph.number }}
              </a>
            </div>
          </template>

          <template v-if="(m.emails?.length ?? 0) > 1">
            <div
              v-for="em in m.emails!.slice(1)"
              :key="em.email"
              class="flex items-center justify-between gap-2 min-w-0"
            >
              <span class="text-surface-500 capitalize shrink-0">{{ em.type || "Alt Email" }}</span>
              <button
                type="button"
                class="border-none bg-transparent p-0 text-right truncate text-xs text-primary hover:underline cursor-pointer"
                title="Compose email"
                @click="emit('email-member', em.email)"
              >
                {{ em.email }}
              </button>
            </div>
          </template>

          <template v-if="m.addresses?.length">
            <div
              v-for="addr in m.addresses"
              :key="addr.type + addr.address1"
              class="pt-1 border-t border-surface-200"
            >
              <span class="text-surface-500">
                {{ addr.is_primary ? "Address" : "Secondary Address" }}:
              </span>
              <span class="text-surface-700 ml-1">
                {{ addr.address1 }}{{ addr.address2 ? ", " + addr.address2 : "" }}, {{ addr.city }}
                {{ addr.province }} {{ addr.postal_code }}
              </span>
            </div>
          </template>

          <div
            v-if="m.member_type !== 'entity'"
            class="flex items-center justify-between gap-2 pt-1 border-t border-surface-200"
          >
            <span class="inline-flex items-center gap-1 text-surface-500">
              <i class="pi pi-google text-xs" />
              Google Contact
            </span>
            <span
              class="truncate font-medium"
              :class="memberGcMap.get(m.id) ? 'text-emerald-700' : 'text-surface-400'"
            >
              {{ memberGcMap.get(m.id)?.display_name ?? "Not linked" }}
            </span>
          </div>

          <div class="flex items-center justify-between gap-2 pt-1.5 border-t border-surface-200">
            <button
              v-if="canWriteClient"
              type="button"
              class="border-none bg-transparent p-0 text-xs font-medium text-primary hover:underline cursor-pointer"
              @click="emit('edit-link', m)"
            >
              Change Role
            </button>
            <button
              type="button"
              class="border-none bg-transparent p-0 text-xs font-medium text-primary hover:underline cursor-pointer"
              @click="emit('edit-member', m)"
            >
              Full Profile
            </button>
            <button
              v-if="canDeleteClient"
              type="button"
              class="border-none bg-transparent p-0 text-xs font-medium text-red-600 hover:underline cursor-pointer"
              @click="confirmRemoveMember(m)"
            >
              Unlink
            </button>
          </div>
        </div>
      </div>
    </div>

    <div v-else class="flex items-center justify-between gap-2 p-4">
      <p class="m-0 text-xs text-surface-500">
        No {{ customerType === "commercial" ? "contacts" : "household members" }} linked yet.
      </p>
      <Button
        v-if="canWriteClient"
        :label="customerType === 'commercial' ? 'Add Contact' : 'Add Member'"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        outlined
        @click="emit('add-member')"
      />
    </div>
  </section>
</template>
