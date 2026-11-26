<script setup lang="ts">
// DEPRECATED(modernization): Used only by the deprecated Classic Account Detail layout.
// Replaced by AccountMembersRail.vue in AccountDetailRedesigned.vue; remove once Classic is retired.
import { ref, computed, onMounted } from "vue";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import { membersApi, type AccountMember } from "@/services/membersApi";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import { formatDate } from "@/utils/formatters";

const props = defineProps<{ customerCode: string; customerType: string | null }>();
const emit = defineEmits<{
  (e: "client-changed"): void;
  (e: "edit-member", member: AccountMember): void;
  (e: "edit-link", member: AccountMember): void;
  (e: "add-member"): void;
}>();

const confirm = useConfirm();
const toast = useToast();

// ── Account Members ─────────────────────────────────────────────────────────

const accountMembers = ref<AccountMember[]>([]);
const membersLoading = ref(false);

const nonEntityMembers = computed(() =>
  accountMembers.value.filter((m) => m.member_type !== "entity"),
);
const sortedMembers = computed(() => [
  ...accountMembers.value.filter((m) => m.member_type === "entity"),
  ...accountMembers.value.filter((m) => m.member_type !== "entity"),
]);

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

function memberDisplayName(m: AccountMember): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  return [m.first_name, m.last_name].filter(Boolean).join(" ") || "(unnamed)";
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

// ── Google Contact status (read-only) ───────────────────────────────────────
// Full Google Contact management (find/link/create/sync/unlink) now lives on
// the member's Profile Page — this card only shows an at-a-glance indicator.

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

async function loadLinkedGoogleContact() {
  try {
    const res = await googleContactsApi.byClient(props.customerCode);
    linkedGoogleContacts.value = (res.data?.data ?? []) as unknown as LinkedGoogleContact[];
  } catch {
    linkedGoogleContacts.value = [];
  }
}

onMounted(async () => {
  await Promise.all([loadMembers(), loadLinkedGoogleContact()]);
});

defineExpose({ accountMembers, loadMembers });
</script>

<template>
  <div class="border-surface-100">
    <!-- Header -->
    <div class="flex items-center justify-between mb-3">
      <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
        <i class="pi pi-users mr-1.5" />
        Contacts
        <span v-if="nonEntityMembers.length" class="text-xs text-surface-400 font-normal ml-1">
          ({{ nonEntityMembers.length }})
        </span>
      </span>
      <Button
        icon="pi pi-plus"
        text
        rounded
        size="small"
        v-tooltip.top="customerType === 'commercial' ? 'Add contact' : 'Add member'"
        @click="emit('add-member')"
      />
    </div>

    <!-- Loading -->
    <div v-if="membersLoading" class="flex justify-center py-3">
      <i class="pi pi-spin pi-spinner text-surface-400" />
    </div>

    <!-- Members list -->
    <div v-else-if="sortedMembers.length" class="flex flex-col gap-2 mt-1">
      <div
        v-for="m in sortedMembers"
        :key="m.id"
        class="rounded-lg border border-surface-200 overflow-hidden"
      >
        <!-- Identity strip -->
        <div class="flex items-stretch divide-x divide-surface-200 bg-surface-50">
          <!-- Name -->
          <div class="flex flex-col gap-0.5 px-3 py-2 min-w-0 flex-1">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Name</p>
            <p class="text-sm font-semibold text-surface-900 m-0 truncate">
              <template v-if="m.member_type === 'entity'">{{ m.company_name ?? "—" }}</template>
              <template v-else
                >{{ m.first_name ?? "" }}{{ m.last_name ? " " + m.last_name : "" }}</template
              >
            </p>
            <p v-if="(m.account_count ?? 0) > 1" class="text-xs text-surface-400 m-0">
              Also linked to {{ (m.account_count ?? 1) - 1 }} other account{{
                (m.account_count ?? 1) - 1 === 1 ? "" : "s"
              }}
            </p>
          </div>
          <!-- Role -->
          <div class="flex flex-col gap-0.5 px-3 py-2 shrink-0">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Role</p>
            <div class="flex items-center gap-1 flex-wrap">
              <Tag
                v-if="m.member_type === 'entity'"
                value="Entity"
                severity="warn"
                class="text-xs!"
              />
              <template v-else-if="m.member_type === 'insured'">
                <Tag v-if="m.is_primary" value="Primary Insured" severity="info" class="text-xs!" />
                <Tag v-else value="Insured" severity="secondary" class="text-xs!" />
              </template>
              <template v-else>
                <!-- contact type: dependent in personal, company contact in commercial -->
                <Tag
                  v-if="customerType === 'commercial'"
                  value="Contact"
                  severity="secondary"
                  class="text-xs!"
                />
                <Tag v-else value="Dependent" severity="secondary" class="text-xs!" />
              </template>
              <Button
                icon="pi pi-pencil"
                text
                rounded
                size="small"
                class="w-5! h-5!"
                v-tooltip.top="'Edit role for this account'"
                @click="emit('edit-link', m)"
              />
            </div>
          </div>
          <!-- Phone (first) -->
          <div
            v-if="m.phones?.length"
            class="min-w-0 shrink-0 px-3 py-2 max-sm:hidden sm:flex sm:flex-col sm:gap-0.5"
          >
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Phone</p>
            <a
              :href="'tel:' + m.phones[0]!.number"
              class="text-sm font-semibold text-surface-900 hover:text-primary transition-colors no-underline truncate"
              >{{ m.phones[0]!.number }}</a
            >
          </div>
          <!-- Email (first) -->
          <div
            v-if="m.emails?.length"
            class="min-w-0 shrink-0 px-3 py-2 max-md:hidden md:flex md:flex-col md:gap-0.5"
          >
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Email</p>
            <a
              :href="'mailto:' + m.emails[0]!.email"
              class="text-sm text-primary hover:underline truncate"
              >{{ m.emails[0]!.email }}</a
            >
          </div>
          <!-- Actions -->
          <div class="flex items-center px-1 shrink-0">
            <Button
              icon="pi pi-pencil"
              text
              rounded
              size="small"
              v-tooltip.top="'Edit'"
              @click="emit('edit-member', m)"
            />
            <Button
              icon="pi pi-user-minus"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip.top="'Remove from this account'"
              @click="confirmRemoveMember(m)"
            />
          </div>
        </div>

        <!-- Overflow: extra phones/emails, addresses, DOB, GC footer -->
        <div
          v-if="
            (m.phones?.length ?? 0) > 1 ||
            (m.emails?.length ?? 0) > 1 ||
            m.addresses?.length ||
            m.dob ||
            m.member_type !== 'entity'
          "
          class="px-3 py-2 flex flex-col gap-1.5 border-t border-surface-100"
        >
          <!-- Extra phones -->
          <template v-if="(m.phones?.length ?? 0) > 1">
            <div v-for="ph in m.phones!.slice(1)" :key="ph.number" class="flex items-center gap-2">
              <i class="pi pi-phone text-xs text-surface-400 shrink-0" />
              <a
                :href="'tel:' + ph.number"
                class="text-sm font-semibold text-surface-900 hover:text-primary no-underline"
                >{{ ph.number }}</a
              >
              <span class="text-[10px] text-surface-400 uppercase">{{ ph.type }}</span>
            </div>
          </template>
          <!-- Mobile phone on small screens -->
          <div v-if="m.phones?.length" class="flex items-center gap-2 sm:hidden">
            <i class="pi pi-phone text-xs text-surface-400 shrink-0" />
            <a
              :href="'tel:' + m.phones[0]!.number"
              class="text-sm font-semibold text-surface-900 hover:text-primary no-underline"
              >{{ m.phones[0]!.number }}</a
            >
          </div>
          <!-- Extra emails -->
          <template v-if="(m.emails?.length ?? 0) > 1">
            <div
              v-for="em in m.emails!.slice(1)"
              :key="em.email"
              class="flex items-center gap-2 min-w-0"
            >
              <i class="pi pi-envelope text-xs text-surface-400 shrink-0" />
              <a
                :href="'mailto:' + em.email"
                class="text-sm text-primary hover:underline truncate"
                >{{ em.email }}</a
              >
              <span class="text-[10px] text-surface-400 uppercase shrink-0">{{ em.type }}</span>
            </div>
          </template>
          <!-- Email on medium screens -->
          <div v-if="m.emails?.length" class="flex items-center gap-2 min-w-0 md:hidden">
            <i class="pi pi-envelope text-xs text-surface-400 shrink-0" />
            <a
              :href="'mailto:' + m.emails[0]!.email"
              class="text-sm text-primary hover:underline truncate"
              >{{ m.emails[0]!.email }}</a
            >
          </div>
          <!-- Addresses -->
          <template v-if="m.addresses?.length">
            <div
              v-for="addr in m.addresses"
              :key="addr.type + addr.address1"
              class="flex items-start gap-1.5"
            >
              <i class="pi pi-map-marker text-xs text-surface-400 mt-0.5 shrink-0" />
              <span class="text-sm text-surface-700 min-w-0">
                {{ addr.address1 }}{{ addr.address2 ? ", " + addr.address2 : "" }}, {{ addr.city }}
                {{ addr.province }} {{ addr.postal_code }}
              </span>
              <span class="text-[10px] text-surface-400 uppercase shrink-0 mt-0.5">{{
                addr.is_primary ? "Primary" : "Secondary"
              }}</span>
            </div>
          </template>
          <!-- DOB -->
          <div v-if="m.dob" class="flex items-center gap-1.5">
            <i class="pi pi-calendar text-xs text-surface-400 shrink-0" />
            <span class="text-sm text-surface-700">DOB: {{ formatDate(m.dob) }}</span>
          </div>
          <!-- Google Contact status (read-only — managed on the member's Profile Page) -->
          <div
            v-if="m.member_type !== 'entity'"
            class="flex items-center gap-1.5 pt-0.5 border-t border-surface-100 mt-0.5"
          >
            <template v-if="memberGcMap.get(m.id)">
              <i class="pi pi-google text-[11px] text-primary" />
              <span class="text-xs text-surface-500 flex-1 truncate">{{
                memberGcMap.get(m.id)?.display_name ?? "Google Contact"
              }}</span>
            </template>
            <template v-else>
              <i class="pi pi-google text-[11px] text-surface-300" />
              <span class="text-xs text-surface-400 flex-1">Not linked</span>
            </template>
            <Button
              label="Manage"
              text
              size="small"
              class="text-xs!"
              v-tooltip.top="'Manage on the member profile page'"
              @click="emit('edit-member', m)"
            />
          </div>
        </div>
      </div>
    </div>

    <!-- Empty state -->
    <div v-else class="flex items-center gap-2 py-1">
      <p class="text-sm text-surface-400 m-0 flex-1">
        No {{ customerType === "commercial" ? "contacts" : "members" }} added
      </p>
      <Button
        :label="customerType === 'commercial' ? 'Add Contact' : 'Add Member'"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        outlined
        @click="emit('add-member')"
      />
    </div>
  </div>
</template>
