<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import Avatar from "primevue/avatar";
import {
  clientsApi,
  type AccountMember,
} from "@/services/clientsApi";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import { formatDate } from "@/utils/formatters";
import GoogleContactSyncDialog from "@/components/contacts/GoogleContactSyncDialog.vue";

const props = defineProps<{ customerCode: string; customerType: string | null }>();
const emit = defineEmits<{
  (e: "client-changed"): void;
  (e: "edit-member", member: AccountMember): void;
  (e: "add-member"): void;
}>();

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
    accountMembers.value = await clientsApi.listMembers(props.customerCode);
  } catch {
    accountMembers.value = [];
  } finally {
    membersLoading.value = false;
  }
}


// ── Google Contact section ───────────────────────────────────────────────────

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

const gcSyncVisible = ref(false);
const gcSyncContact = ref<GoogleContact | null>(null);

function openGcSync(contact: LinkedGoogleContact | GoogleContact | undefined | null) {
  if (!contact) return;
  gcSyncContact.value = contact;
  gcSyncVisible.value = true;
}

function onGcSynced(updated: GoogleContact) {
  const idx = linkedGoogleContacts.value.findIndex((c) => c.id === updated.id);
  if (idx !== -1) {
    const prev = linkedGoogleContacts.value[idx]!;
    linkedGoogleContacts.value[idx] = {
      ...updated,
      linked_member_id: prev.linked_member_id,
      linked_member_name: prev.linked_member_name,
    };
  } else {
    linkedGoogleContacts.value.push({
      ...updated,
      linked_member_id: null,
      linked_member_name: null,
    });
  }
}

async function unlinkGc(gc: LinkedGoogleContact) {
  try {
    await googleContactsApi.unlink(gc.id);
    linkedGoogleContacts.value = linkedGoogleContacts.value.filter((c) => c.id !== gc.id);
    if (gc.linked_member_id != null) {
      const member = accountMembers.value.find((m) => m.id === gc.linked_member_id);
      if (member) member.google_contact_id = null;
    }
    toast.add({
      severity: "success",
      summary: "Unlinked",
      detail: `${gc.display_name} unlinked`,
      life: 3000,
    });
    emit("client-changed");
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to unlink contact",
      life: 3000,
    });
  }
}

// Create & Link Google Contact
const gcCreateVisible = ref(false);
const gcCreateLoading = ref(false);
const gcCreateMember = ref<AccountMember | null>(null);

function openGcCreateForMember(m: AccountMember) {
  gcCreateMember.value = m;
  gcCreateVisible.value = true;
}

async function confirmGcCreate() {
  if (!gcCreateMember.value) return;
  gcCreateLoading.value = true;
  const m = gcCreateMember.value;
  try {
    await googleContactsApi.createAndLink({
      member_id: m.id,
      given_name: m.first_name ?? null,
      family_name: m.last_name ?? null,
      phones: (m.phones ?? []).map((p) => ({ value: p.number, type: p.type })),
      emails: (m.emails ?? []).map((e) => ({ value: e.email, type: e.type })),
    });
    gcCreateVisible.value = false;
    gcCreateMember.value = null;
    await Promise.all([loadLinkedGoogleContact(), loadMembers()]);
    toast.add({ severity: "success", summary: "Google Contact Created", detail: "Contact linked successfully.", life: 3000 });
    emit("client-changed");
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
    toast.add({
      severity: "error",
      summary: "Error",
      detail: detail ?? "Failed to create Google Contact. Check that Google is connected.",
      life: 5000,
    });
  } finally {
    gcCreateLoading.value = false;
  }
}

const gcFindVisible = ref(false);
const gcFindQuery = ref("");
const gcFindLoading = ref(false);
const gcFindResults = ref<GoogleContact[]>([]);
const gcFindSelected = ref<GoogleContact | null>(null);
const gcFindSearched = ref(false);
const gcLinkLoading = ref(false);
const gcLinkForMemberId = ref<number | null>(null);

async function openGcLinkForMember(m: AccountMember) {
  gcLinkForMemberId.value = m.id;
  gcFindQuery.value =
    m.member_type === "entity"
      ? (m.company_name ?? "")
      : `${m.first_name ?? ""}${m.last_name ? " " + m.last_name : ""}`.trim();
  gcFindResults.value = [];
  gcFindSelected.value = null;
  gcFindSearched.value = false;
  gcFindVisible.value = true;
  if (gcFindQuery.value) searchGcContacts();
}

async function searchGcContacts() {
  gcFindLoading.value = true;
  gcFindSearched.value = false;
  try {
    const res = await googleContactsApi.list({ search: gcFindQuery.value, per_page: 20 });
    gcFindResults.value = res.data?.data?.contacts ?? [];
    gcFindSearched.value = true;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to search Google Contacts",
      life: 3000,
    });
  } finally {
    gcFindLoading.value = false;
  }
}

async function confirmGcLink() {
  if (!gcFindSelected.value) return;
  gcLinkLoading.value = true;
  try {
    const res = await googleContactsApi.approve(
      gcFindSelected.value.id,
      props.customerCode,
      gcLinkForMemberId.value ?? undefined,
    );
    gcFindVisible.value = false;
    gcLinkForMemberId.value = null;
    await Promise.all([loadLinkedGoogleContact(), loadMembers()]);
    const linked =
      linkedGoogleContacts.value.find((c) => c.id === res.data.data.id) ?? res.data.data;
    openGcSync(linked);
    emit("client-changed");
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to link contact",
      life: 3000,
    });
  } finally {
    gcLinkLoading.value = false;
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
          <!-- Google Contact row -->
          <div
            v-if="m.member_type !== 'entity'"
            class="flex items-center gap-1.5 pt-0.5 border-t border-surface-100 mt-0.5"
          >
            <template v-if="memberGcMap.get(m.id)">
              <i class="pi pi-google text-[11px] text-primary" />
              <span class="text-xs text-surface-500 flex-1 truncate">{{
                memberGcMap.get(m.id)?.display_name ?? "Google Contact"
              }}</span>
              <Button
                icon="pi pi-sync"
                text
                rounded
                size="small"
                v-tooltip.top="'Sync with Google Contact'"
                @click="openGcSync(memberGcMap.get(m.id))"
              />
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="danger"
                v-tooltip.top="'Unlink Google Contact'"
                @click="unlinkGc(memberGcMap.get(m.id)!)"
              />
            </template>
            <template v-else>
              <i class="pi pi-google text-[11px] text-surface-300" />
              <span class="text-xs text-surface-400 flex-1">Not linked</span>
              <Button
                label="Create"
                icon="pi pi-google"
                text
                size="small"
                class="text-xs!"
                v-tooltip.top="'Create a new Google Contact and link'"
                @click="openGcCreateForMember(m)"
              />
              <Button
                label="Link"
                icon="pi pi-link"
                text
                size="small"
                class="text-xs!"
                v-tooltip.top="'Link to an existing Google Contact'"
                @click="openGcLinkForMember(m)"
              />
            </template>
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

  <!-- ── Google Contact Sync dialog ─────────────────────────────────────── -->
  <GoogleContactSyncDialog
    v-model="gcSyncVisible"
    :contact="gcSyncContact"
    :customer-code="customerCode"
    @synced="onGcSynced"
  />

  <!-- ── Google Contact Create & Link dialog ──────────────────────────── -->
  <Dialog
    v-model:visible="gcCreateVisible"
    header="Create Google Contact"
    :style="{ width: '480px' }"
    modal
  >
    <div class="flex flex-col gap-3">
      <p class="text-sm text-surface-600 m-0">
        A new Google Contact will be created and linked to this member.
      </p>
      <div v-if="gcCreateMember" class="rounded-lg bg-surface-50 border border-surface-200 px-3 py-2.5 space-y-1">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Member</p>
        <p class="text-sm font-semibold text-surface-900 m-0">
          <template v-if="gcCreateMember.member_type === 'entity'">{{ gcCreateMember.company_name }}</template>
          <template v-else>{{ gcCreateMember.first_name }} {{ gcCreateMember.last_name }}</template>
        </p>
        <p v-if="gcCreateMember.emails?.length" class="text-xs text-surface-500 m-0">{{ gcCreateMember.emails[0]!.email }}</p>
        <p v-if="gcCreateMember.phones?.length" class="text-xs text-surface-500 m-0">{{ gcCreateMember.phones[0]!.number }}</p>
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="gcCreateVisible = false" />
      <Button
        label="Create & Link"
        icon="pi pi-google"
        :loading="gcCreateLoading"
        @click="confirmGcCreate"
      />
    </template>
  </Dialog>
  <Dialog
    v-model:visible="gcFindVisible"
    header="Find &amp; Link Google Contact"
    :style="{ width: '560px' }"
    modal
  >
    <div class="flex flex-col gap-4">
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Search by name or email</label
        >
        <div class="flex gap-2">
          <InputText
            v-model="gcFindQuery"
            class="flex-1"
            size="small"
            placeholder="Type to search…"
            @keyup.enter="searchGcContacts"
          />
          <Button
            icon="pi pi-search"
            size="small"
            :loading="gcFindLoading"
            @click="searchGcContacts"
          />
        </div>
      </div>
      <div v-if="gcFindResults.length" class="flex flex-col gap-1">
        <div
          v-for="gc in gcFindResults"
          :key="gc.id"
          class="flex items-center gap-3 p-2.5 rounded-lg border border-surface-200 hover:border-primary hover:bg-primary/5 cursor-pointer transition-colors"
          :class="gcFindSelected?.id === gc.id ? 'border-primary bg-primary/5' : ''"
          @click="gcFindSelected = gc"
        >
          <Avatar
            :image="gc.photo_url || undefined"
            :label="gc.photo_url ? undefined : gc.display_name?.slice(0, 2)?.toUpperCase() || 'G'"
            shape="circle"
            class="bg-primary/10! text-primary! font-bold shrink-0"
          />
          <div class="min-w-0 flex-1">
            <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ gc.display_name }}</p>
            <p v-if="gc.organization" class="text-xs text-surface-500 m-0">{{ gc.organization }}</p>
            <p v-if="gc.emails?.length" class="text-xs text-surface-400 m-0">
              {{ gc.emails[0].value }}
            </p>
          </div>
          <i v-if="gcFindSelected?.id === gc.id" class="pi pi-check-circle text-primary" />
        </div>
      </div>
      <p
        v-else-if="gcFindSearched && !gcFindLoading"
        class="text-sm text-surface-400 text-center py-3 m-0"
      >
        No contacts found
      </p>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="gcFindVisible = false" />
      <Button
        label="Link Contact"
        icon="pi pi-link"
        :disabled="!gcFindSelected"
        :loading="gcLinkLoading"
        @click="confirmGcLink"
      />
    </template>
  </Dialog>
</template>
