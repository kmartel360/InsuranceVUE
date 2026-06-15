<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Avatar from "primevue/avatar";
import {
  clientsApi,
  type AccountMember,
  type AddressEntry,
  type AccountMemberPayload,
  type MemberRelationshipType,
} from "@/services/clientsApi";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";
import GoogleContactSyncDialog from "@/components/contacts/GoogleContactSyncDialog.vue";

const props = defineProps<{ customerCode: string; customerType: string | null }>();
const emit = defineEmits<{ clientChanged: [] }>();

const toast = useToast();
const confirm = useConfirm();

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

// ── Member form ──────────────────────────────────────────────────────────────

const memberFormVisible = ref(false);
const memberFormSaving = ref(false);
const memberFormMember = ref<AccountMember | null>(null);
const memberFormCopyFrom = ref<AccountMember | null>(null);
const relationshipTypes = ref<MemberRelationshipType[]>([]);

const relationshipTypeOptions = computed(() =>
  relationshipTypes.value.map((r) => ({ label: r.label, value: r.code })),
);

const emptyMemberForm = () => ({
  member_type: "insured" as "insured" | "contact" | "entity",
  relationship: null as string | null,
  company_name: "",
  first_name: "",
  last_name: "",
  dob: null as Date | null,
  is_primary: false,
  notes: "",
});

const memberForm = ref(emptyMemberForm());
const memberFormPhones = ref<{ type: string; number: string }[]>([]);
const memberFormEmails = ref<{ type: string; email: string }[]>([]);
const memberFormAddresses = ref<AddressEntry[]>([]);

const addressTypeOptions = [
  { label: "Mailing", value: "mailing" },
  { label: "Home", value: "home" },
  { label: "Billing", value: "billing" },
  { label: "Other", value: "other" },
];

function emptyAddress(): AddressEntry {
  return {
    type: "mailing",
    is_primary: false,
    address1: "",
    address2: null,
    city: "",
    province: "",
    postal_code: "",
  };
}

function addAddress() {
  const addr = emptyAddress();
  if (memberFormAddresses.value.length === 0) addr.is_primary = true;
  memberFormAddresses.value.push(addr);
}

function removeAddress(idx: number) {
  memberFormAddresses.value.splice(idx, 1);
  if (
    memberFormAddresses.value.length > 0 &&
    !memberFormAddresses.value.some((a) => a.is_primary)
  ) {
    memberFormAddresses.value[0]!.is_primary = true;
  }
}

function setPrimaryAddress(idx: number) {
  memberFormAddresses.value.forEach((a, i) => {
    a.is_primary = i === idx;
  });
}

function copyAddressesFrom(source: AccountMember) {
  memberFormAddresses.value = source.addresses?.map((a) => ({ ...a })) ?? [];
}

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

async function loadRelationshipTypes() {
  try {
    relationshipTypes.value = await clientsApi.listRelationshipTypes();
  } catch {
    /* non-critical */
  }
}

function openMemberForm(m: AccountMember | null) {
  memberFormMember.value = m;
  memberFormCopyFrom.value = null;
  if (m) {
    memberForm.value = {
      member_type: m.member_type,
      relationship: m.relationship,
      company_name: m.company_name ?? "",
      first_name: m.first_name ?? "",
      last_name: m.last_name ?? "",
      dob: m.dob ? new Date(m.dob) : null,
      is_primary: m.is_primary,
      notes: m.notes ?? "",
    };
    memberFormPhones.value = m.phones?.map((p) => ({ ...p })) ?? [];
    memberFormEmails.value = m.emails?.map((e) => ({ ...e })) ?? [];
    memberFormAddresses.value = m.addresses?.map((a) => ({ ...a })) ?? [];
  } else {
    const isCommercial = (props.customerType ?? "") === "commercial";
    const hasEntity = accountMembers.value.some((x) => x.member_type === "entity");
    const defaultType: "insured" | "contact" | "entity" = isCommercial
      ? hasEntity
        ? "contact"
        : "entity"
      : "insured";
    memberForm.value = { ...emptyMemberForm(), member_type: defaultType };
    memberFormPhones.value = [];
    memberFormEmails.value = [];
    memberFormAddresses.value = [];
    const withAddr = accountMembers.value.find((x) => x.addresses?.length);
    if (withAddr) memberFormCopyFrom.value = withAddr;
  }
  memberFormVisible.value = true;
}

async function saveMember() {
  const isEntity = memberForm.value.member_type === "entity";
  if (isEntity ? !memberForm.value.company_name.trim() : !memberForm.value.first_name.trim())
    return;
  memberFormSaving.value = true;
  try {
    const phones = memberFormPhones.value.filter((p) => p.number.trim());
    const emails = memberFormEmails.value.filter((e) => e.email.trim());

    const payload: AccountMemberPayload = {
      member_type: memberForm.value.member_type,
      relationship: isEntity ? null : memberForm.value.relationship || null,
      company_name: isEntity ? memberForm.value.company_name.trim() || null : null,
      first_name: isEntity ? null : memberForm.value.first_name.trim() || null,
      last_name: isEntity ? null : memberForm.value.last_name?.trim() || null,
      dob: memberForm.value.dob ? memberForm.value.dob.toISOString().slice(0, 10) : null,
      phones,
      emails,
      addresses: memberFormAddresses.value.filter((a) => a.address1.trim()),
      is_primary: memberForm.value.is_primary,
      notes: memberForm.value.notes?.trim() || null,
    };

    if (memberFormMember.value) {
      const updated = await clientsApi.updateMember(
        props.customerCode,
        memberFormMember.value.id,
        payload,
      );
      const idx = accountMembers.value.findIndex((m) => m.id === updated.id);
      if (idx !== -1) accountMembers.value[idx] = updated;
      if (updated.is_primary)
        accountMembers.value = accountMembers.value.map((m) =>
          m.id !== updated.id && m.member_type === updated.member_type
            ? { ...m, is_primary: false }
            : m,
        );
      emit("clientChanged");
    } else {
      const created = await clientsApi.createMember(props.customerCode, payload);
      if (created.is_primary)
        accountMembers.value = accountMembers.value.map((m) =>
          m.member_type === created.member_type ? { ...m, is_primary: false } : m,
        );
      accountMembers.value.push(created);
      accountMembers.value.sort((a, b) => (b.is_primary ? 1 : 0) - (a.is_primary ? 1 : 0));
      emit("clientChanged");
    }
    memberFormVisible.value = false;
    toast.add({ severity: "success", summary: "Saved", detail: "Member saved", life: 2500 });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to save member", life: 3000 });
  } finally {
    memberFormSaving.value = false;
  }
}

async function deleteMember(m: AccountMember) {
  confirm.require({
    message:
      m.member_type === "entity"
        ? `Remove company entity "${m.company_name ?? "this entity"}" from this account?`
        : `Remove ${m.first_name ?? "this member"}${m.last_name ? " " + m.last_name : ""} from this account?`,
    header: m.member_type === "entity" ? "Delete Entity" : "Delete Member",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    accept: async () => {
      try {
        await clientsApi.deleteMember(props.customerCode, m.id);
        accountMembers.value = accountMembers.value.filter((x) => x.id !== m.id);
        emit("clientChanged");
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: "Member removed",
          life: 2500,
        });
      } catch {
        toast.add({
          severity: "error",
          summary: "Error",
          detail: "Failed to delete member",
          life: 3000,
        });
      }
    },
  });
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
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to unlink contact",
      life: 3000,
    });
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
  await Promise.all([loadMembers(), loadRelationshipTypes(), loadLinkedGoogleContact()]);
});

defineExpose({ accountMembers });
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
        @click="openMemberForm(null)"
      />
    </div>

    <!-- Loading -->
    <div v-if="membersLoading" class="flex justify-center py-3">
      <i class="pi pi-spin pi-spinner text-surface-400" />
    </div>

    <!-- Members list -->
    <div v-else-if="accountMembers.length" class="flex flex-col gap-2 mt-1">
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
          </div>
          <!-- Role -->
          <div class="flex flex-col gap-0.5 px-3 py-2 shrink-0">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0">Role</p>
            <div class="flex items-center gap-1 flex-wrap">
              <Tag
                v-if="m.member_type === 'entity'"
                value="Entity"
                severity="warn"
                class="!text-xs"
              />
              <Tag v-else-if="m.is_primary" value="Primary" severity="info" class="!text-xs" />
              <Tag v-else value="Member" severity="secondary" class="!text-xs" />
            </div>
          </div>
          <!-- Phone (first) -->
          <div
            v-if="m.phones?.length"
            class="flex flex-col gap-0.5 px-3 py-2 min-w-0 shrink-0 hidden sm:flex"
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
            class="flex flex-col gap-0.5 px-3 py-2 min-w-0 shrink-0 hidden md:flex"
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
              @click="openMemberForm(m)"
            />
            <Button
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip.top="'Delete'"
              @click="deleteMember(m)"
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
            <span class="text-sm text-surface-700">DOB: {{ m.dob }}</span>
          </div>
          <!-- Google Contact row -->
          <div
            v-if="m.member_type !== 'entity'"
            class="flex items-center gap-1.5 pt-0.5 border-t border-surface-100 mt-0.5"
          >
            <template v-if="memberGcMap.get(m.id)">
              <i class="pi pi-google text-[11px] text-blue-500" />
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
                label="Link"
                icon="pi pi-link"
                text
                size="small"
                class="!text-xs"
                v-tooltip.top="'Link to a Google Contact'"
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
        @click="openMemberForm(null)"
      />
    </div>
  </div>

  <!-- ── Member form dialog ──────────────────────────────────────────────── -->
  <Dialog
    v-model:visible="memberFormVisible"
    :header="
      memberFormMember
        ? memberFormMember.member_type === 'entity'
          ? 'Edit Entity'
          : 'Edit Member'
        : memberForm.member_type === 'entity'
          ? 'Add Entity'
          : customerType === 'commercial'
            ? 'Add Contact'
            : 'Add Member'
    "
    :style="{ width: '560px' }"
    modal
  >
    <div class="flex flex-col gap-4 pt-1">
      <!-- member_type — only for commercial -->
      <div v-if="customerType === 'commercial'" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
        <Select
          v-model="memberForm.member_type"
          :options="[
            { label: 'Entity (Company)', value: 'entity' },
            { label: 'Contact (Person)', value: 'contact' },
            { label: 'Insured', value: 'insured' },
          ]"
          optionLabel="label"
          optionValue="value"
          class="w-full"
        />
      </div>

      <!-- Entity: company name -->
      <div v-if="memberForm.member_type === 'entity'" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Company Name <span class="text-red-400">*</span></label
        >
        <InputText v-model="memberForm.company_name" class="w-full" />
      </div>
      <!-- Person: name -->
      <div v-else class="grid grid-cols-2 gap-3">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >First Name <span class="text-red-400">*</span></label
          >
          <InputText v-model="memberForm.first_name" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Last Name</label
          >
          <InputText v-model="memberForm.last_name" class="w-full" />
        </div>
      </div>

      <div v-if="memberForm.member_type !== 'entity'" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Relationship</label
        >
        <Select
          v-model="memberForm.relationship"
          :options="relationshipTypeOptions"
          optionLabel="label"
          optionValue="value"
          placeholder="Select…"
          class="w-full"
          showClear
        />
      </div>

      <div v-if="memberForm.member_type !== 'entity'" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Date of Birth</label
        >
        <DatePicker v-model="memberForm.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
      </div>

      <!-- Phones -->
      <div class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Phones</label
          >
          <Button
            label="Add"
            icon="pi pi-plus"
            text
            size="small"
            class="!text-xs"
            @click="memberFormPhones.push({ type: 'mobile', number: '' })"
          />
        </div>
        <div v-for="(p, i) in memberFormPhones" :key="i" class="flex gap-2 items-center">
          <InputText v-model="p.type" class="w-24 shrink-0" size="small" placeholder="mobile" />
          <InputText
            v-model="p.number"
            class="flex-1"
            size="small"
            placeholder="e.g. 416-555-1234"
          />
          <Button
            icon="pi pi-times"
            text
            rounded
            size="small"
            severity="danger"
            @click="memberFormPhones.splice(i, 1)"
          />
        </div>
        <p v-if="!memberFormPhones.length" class="text-xs text-surface-400 m-0">
          No phones — click Add to add one.
        </p>
      </div>

      <!-- Emails -->
      <div class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Emails</label
          >
          <Button
            label="Add"
            icon="pi pi-plus"
            text
            size="small"
            class="!text-xs"
            @click="memberFormEmails.push({ type: 'personal', email: '' })"
          />
        </div>
        <div v-for="(e, i) in memberFormEmails" :key="i" class="flex gap-2 items-center">
          <InputText v-model="e.type" class="w-24 shrink-0" size="small" placeholder="personal" />
          <InputText
            v-model="e.email"
            class="flex-1"
            size="small"
            placeholder="e.g. name@example.com"
          />
          <Button
            icon="pi pi-times"
            text
            rounded
            size="small"
            severity="danger"
            @click="memberFormEmails.splice(i, 1)"
          />
        </div>
        <p v-if="!memberFormEmails.length" class="text-xs text-surface-400 m-0">
          No emails — click Add to add one.
        </p>
      </div>

      <div class="flex items-center gap-2">
        <Checkbox v-model="memberForm.is_primary" binary inputId="memberPrimary" />
        <label for="memberPrimary" class="text-sm text-surface-700">Primary member</label>
      </div>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <Textarea v-model="memberForm.notes" rows="2" class="w-full" />
      </div>

      <!-- Addresses -->
      <div class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Addresses</label
          >
          <div class="flex items-center gap-1.5">
            <Button
              v-if="!memberFormMember && memberFormCopyFrom && memberFormCopyFrom.addresses?.length"
              :label="
                'Copy from ' +
                (memberFormCopyFrom.company_name ?? memberFormCopyFrom.first_name ?? 'previous')
              "
              icon="pi pi-copy"
              text
              size="small"
              class="!text-xs"
              @click="copyAddressesFrom(memberFormCopyFrom)"
            />
            <Button
              label="Add Address"
              icon="pi pi-plus"
              text
              size="small"
              class="!text-xs"
              @click="addAddress"
            />
          </div>
        </div>

        <div
          v-for="(addr, idx) in memberFormAddresses"
          :key="idx"
          class="flex flex-col gap-2 rounded-lg border p-3"
          :class="addr.is_primary ? 'border-primary/40 bg-primary/5' : 'border-surface-200'"
        >
          <div class="flex items-center gap-2">
            <Select
              v-model="addr.type"
              :options="addressTypeOptions"
              optionLabel="label"
              optionValue="value"
              class="flex-1 !text-sm"
            />
            <Button
              v-if="!addr.is_primary"
              label="Set Primary"
              text
              size="small"
              class="!text-xs shrink-0"
              @click="setPrimaryAddress(idx)"
            />
            <Tag v-else value="Primary" severity="info" class="!text-xs !py-0 shrink-0" />
            <Button
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              @click="removeAddress(idx)"
            />
          </div>
          <InputText v-model="addr.address1" placeholder="Street address" class="w-full" />
          <InputText v-model="addr.address2" placeholder="Unit / Suite (optional)" class="w-full" />
          <div class="grid grid-cols-3 gap-2">
            <InputText v-model="addr.city" placeholder="City" class="w-full" />
            <InputText v-model="addr.province" placeholder="Province" class="w-full" />
            <InputText v-model="addr.postal_code" placeholder="Postal" class="w-full" />
          </div>
        </div>

        <p v-if="!memberFormAddresses.length" class="text-xs text-surface-400 m-0">
          No addresses — click Add Address to add one.
        </p>
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" @click="memberFormVisible = false" />
      <Button
        label="Save"
        icon="pi pi-check"
        :loading="memberFormSaving"
        :disabled="
          memberForm.member_type === 'entity'
            ? !memberForm.company_name?.trim()
            : !memberForm.first_name.trim()
        "
        @click="saveMember"
      />
    </template>
  </Dialog>

  <!-- ── Google Contact Sync dialog ─────────────────────────────────────── -->
  <GoogleContactSyncDialog
    v-model="gcSyncVisible"
    :contact="gcSyncContact"
    :customer-code="customerCode"
    @synced="onGcSynced"
  />

  <!-- ── Google Contact Find & Link dialog ──────────────────────────────── -->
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
            class="!bg-primary/10 !text-primary font-bold shrink-0"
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
