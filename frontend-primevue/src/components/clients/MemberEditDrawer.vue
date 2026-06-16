<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Drawer from "primevue/drawer";
import {
  clientsApi,
  type AccountMember,
  type AccountMemberPayload,
  type AddressEntry,
  type MemberRelationshipType,
} from "@/services/clientsApi";
import { googleContactsApi, type GoogleContact } from "@/services/googleContactsApi";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  customerType: string | null;
  member: AccountMember | null;
  allMembers?: AccountMember[];
  relationshipTypes: MemberRelationshipType[];
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "saved", member: AccountMember): void;
  (e: "deleted", memberId: number): void;
}>();

const toast = useToast();
const confirm = useConfirm();
const saving = ref(false);
const loadingGoogle = ref(false);
const syncGoogleOnSave = ref(false);

interface LinkedGoogleContact extends GoogleContact {
  linked_member_id: number | null;
  linked_member_name: string | null;
}

const linkedContact = ref<LinkedGoogleContact | null>(null);
const gcFindVisible = ref(false);
const gcFindQuery = ref("");
const gcFindLoading = ref(false);
const gcFindResults = ref<GoogleContact[]>([]);
const gcFindSelected = ref<GoogleContact | null>(null);
const gcFindSearched = ref(false);
const gcLinkLoading = ref(false);

const emptyForm = () => ({
  member_type: "insured" as "insured" | "contact" | "entity",
  relationship: null as string | null,
  company_name: "",
  first_name: "",
  last_name: "",
  dob: null as Date | null,
  is_primary: false,
  notes: "",
});

const form = ref(emptyForm());
const formPhones = ref<{ type: string; number: string }[]>([]);
const formEmails = ref<{ type: string; email: string }[]>([]);
const formAddresses = ref<AddressEntry[]>([]);
const copyFromMember = ref<AccountMember | null>(null);

const isEditing = computed(() => !!props.member);
const isEntity = computed(() => form.value.member_type === "entity");
const canUseGoogle = computed(() => !!props.member && form.value.member_type !== "entity");
const showGooglePanel = computed(() => canUseGoogle.value && !!linkedContact.value);
const drawerWidth = computed(() =>
  showGooglePanel.value ? "min(96vw, 840px)" : "min(96vw, 480px)",
);
const entityCompanyName = computed(
  () => (props.allMembers ?? []).find((member) => member.member_type === "entity")?.company_name ?? "",
);

const drawerHeader = computed(() => {
  if (isEditing.value) {
    if (props.member!.member_type === "entity") return "Edit Entity";
    if (props.member!.member_type === "contact") return props.customerType === "commercial" ? "Edit Contact" : "Edit Dependent";
    return "Edit Insured";
  }
  if (form.value.member_type === "entity") return "Add Entity";
  if (form.value.member_type === "contact") return props.customerType === "commercial" ? "Add Contact" : "Add Dependent";
  return "Add Insured";
});

// Type options differ by account type:
// Personal/farm: insured (named on policies, drives account name) | contact (dependent — kid, other household)
// Commercial:    entity (the company) | contact (person at the company) | insured (person who can be named on policies)
const memberTypeOptions = computed(() => {
  if (props.customerType === "commercial") {
    return [
      { label: "Entity (Company)", value: "entity" },
      { label: "Contact (Person at company)", value: "contact" },
      { label: "Insured (Named on policies)", value: "insured" },
    ];
  }
  return [
    { label: "Insured (Named on account & policies)", value: "insured" },
    { label: "Dependent / Contact (e.g. child)", value: "contact" },
  ];
});

const relationshipTypeOptions = computed(() =>
  props.relationshipTypes.map((relationship) => ({ label: relationship.label, value: relationship.code })),
);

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
  const address = emptyAddress();
  if (formAddresses.value.length === 0) address.is_primary = true;
  formAddresses.value.push(address);
}

function removeAddress(idx: number) {
  formAddresses.value.splice(idx, 1);
  if (formAddresses.value.length > 0 && !formAddresses.value.some((address) => address.is_primary)) {
    formAddresses.value[0]!.is_primary = true;
  }
}

function setPrimaryAddress(idx: number) {
  formAddresses.value.forEach((address, index) => {
    address.is_primary = index === idx;
  });
}

function copyAddressesFrom(source: AccountMember) {
  formAddresses.value = source.addresses?.map((address) => ({ ...address })) ?? [];
}

function ensurePrimaryAddress(): AddressEntry {
  const existing = formAddresses.value.find((address) => address.is_primary) ?? formAddresses.value[0];
  if (existing) return existing;

  const address = emptyAddress();
  address.is_primary = true;
  formAddresses.value.push(address);
  return address;
}

function copyGoogleName(field: "first_name" | "last_name" | "dob") {
  if (!linkedContact.value) return;
  if (field === "first_name") form.value.first_name = linkedContact.value.given_name ?? "";
  if (field === "last_name") form.value.last_name = linkedContact.value.family_name ?? "";
  if (field === "dob") {
    form.value.dob = linkedContact.value.google_dob ? new Date(linkedContact.value.google_dob) : null;
  }
}

function copyGooglePhones() {
  if (!linkedContact.value) return;
  formPhones.value = linkedContact.value.phone_numbers.map((phone) => ({
    type: phone.type || "mobile",
    number: phone.value,
  }));
}

function copyGoogleEmails() {
  if (!linkedContact.value) return;
  formEmails.value = linkedContact.value.emails.map((email) => ({
    type: email.type || "personal",
    email: email.value,
  }));
}

function copyGoogleAddress() {
  if (!linkedContact.value) return;
  const address = ensurePrimaryAddress();
  address.address1 = linkedContact.value.google_address1 ?? "";
  address.city = linkedContact.value.google_city ?? "";
  address.province = linkedContact.value.google_province ?? "";
  address.postal_code = linkedContact.value.google_postal_code ?? "";
}

async function loadLinkedContact() {
  if (!props.member || props.member.member_type === "entity") {
    linkedContact.value = null;
    return;
  }

  loadingGoogle.value = true;
  try {
    const response = await googleContactsApi.byClient(props.customerCode);
    const contacts = response.data?.data ?? [];
    linkedContact.value =
      contacts.find((contact) => contact.linked_member_id === props.member?.id) ??
      contacts.find((contact) => contact.id === props.member?.google_contact_id) ??
      null;
  } catch {
    linkedContact.value = null;
  } finally {
    loadingGoogle.value = false;
  }
}

function populateFromMember(member: AccountMember) {
  form.value = {
    member_type: member.member_type,
    relationship: member.relationship,
    company_name: member.company_name ?? "",
    first_name: member.first_name ?? "",
    last_name: member.last_name ?? "",
    dob: member.dob ? new Date(member.dob) : null,
    is_primary: member.is_primary,
    notes: member.notes ?? "",
  };
  formPhones.value = member.phones?.map((phone) => ({ ...phone })) ?? [];
  formEmails.value = member.emails?.map((email) => ({ ...email })) ?? [];
  formAddresses.value = member.addresses?.map((address) => ({ ...address })) ?? [];
  copyFromMember.value = null;
}

function populateForNew() {
  const isCommercial = (props.customerType ?? "") === "commercial";
  const hasEntity = (props.allMembers ?? []).some((member) => member.member_type === "entity");
  const defaultType: "insured" | "contact" | "entity" = isCommercial
    ? hasEntity
      ? "contact"
      : "entity"
    : "insured";

  form.value = { ...emptyForm(), member_type: defaultType };
  formPhones.value = [];
  formEmails.value = [];
  formAddresses.value = [];
  copyFromMember.value = (props.allMembers ?? []).find((member) => member.addresses?.length) ?? null;
  linkedContact.value = null;
  syncGoogleOnSave.value = false;
}

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (visibleNow) => {
    visible.value = visibleNow;
    if (visibleNow) {
      syncGoogleOnSave.value = false;
      if (props.member) {
        populateFromMember(props.member);
        void loadLinkedContact();
      } else {
        populateForNew();
      }
    }
  },
);
watch(visible, (visibleNow) => emit("update:modelValue", visibleNow));
watch(
  () => props.member,
  (member) => {
    if (!visible.value) return;
    if (member) {
      populateFromMember(member);
      void loadLinkedContact();
    } else {
      populateForNew();
    }
  },
);

function primeGoogleSearch() {
  gcFindQuery.value = `${form.value.first_name} ${form.value.last_name}`.trim();
  gcFindResults.value = [];
  gcFindSelected.value = null;
  gcFindSearched.value = false;
  gcFindVisible.value = true;
  if (gcFindQuery.value) {
    void searchGoogleContacts();
  }
}

async function searchGoogleContacts() {
  gcFindLoading.value = true;
  gcFindSearched.value = false;
  try {
    const response = await googleContactsApi.list({ search: gcFindQuery.value, per_page: 20 });
    gcFindResults.value = response.data?.data?.contacts ?? [];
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

async function confirmGoogleLink() {
  if (!props.member || !gcFindSelected.value) return;
  gcLinkLoading.value = true;
  try {
    await googleContactsApi.approve(gcFindSelected.value.id, props.customerCode, props.member.id);
    gcFindVisible.value = false;
    await loadLinkedContact();
    toast.add({
      severity: "success",
      summary: "Linked",
      detail: "Google contact linked",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to link Google contact",
      life: 3000,
    });
  } finally {
    gcLinkLoading.value = false;
  }
}

async function unlinkGoogleContact() {
  if (!linkedContact.value) return;
  try {
    await googleContactsApi.unlink(linkedContact.value.id);
    linkedContact.value = null;
    syncGoogleOnSave.value = false;
    toast.add({
      severity: "success",
      summary: "Unlinked",
      detail: "Google contact unlinked",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to unlink Google contact",
      life: 3000,
    });
  }
}

function buildSyncPayload() {
  const primaryAddress = formAddresses.value.find((address) => address.is_primary) ?? formAddresses.value[0];
  const dob = form.value.dob ? form.value.dob.toISOString().slice(0, 10) : null;

  return {
    update_app: false,
    update_google: true,
    app: {
      first_name: form.value.first_name.trim() || null,
      last_name: form.value.last_name.trim() || null,
      company_name: entityCompanyName.value.trim() || null,
      contact: null,
      dob,
      emails: formEmails.value.filter((email) => email.email.trim()),
      phones: formPhones.value.filter((phone) => phone.number.trim()),
      address1: primaryAddress?.address1?.trim() || null,
      city: primaryAddress?.city?.trim() || null,
      province: primaryAddress?.province?.trim() || null,
      postal_code: primaryAddress?.postal_code?.trim() || null,
    },
    google: {
      given_name: form.value.first_name.trim() || null,
      family_name: form.value.last_name.trim() || null,
      organization: linkedContact.value?.organization ?? (entityCompanyName.value.trim() || null),
      emails: formEmails.value
        .filter((email) => email.email.trim())
        .map((email) => ({ value: email.email.trim(), type: email.type || "other" })),
      phones: formPhones.value
        .filter((phone) => phone.number.trim())
        .map((phone) => ({ value: phone.number.trim(), type: phone.type || "other" })),
      address1: primaryAddress?.address1?.trim() || null,
      city: primaryAddress?.city?.trim() || null,
      province: primaryAddress?.province?.trim() || null,
      postal_code: primaryAddress?.postal_code?.trim() || null,
    },
  };
}

async function saveMember() {
  if (isEntity.value ? !form.value.company_name.trim() : !form.value.first_name.trim()) return;
  saving.value = true;
  try {
    const payload: AccountMemberPayload = {
      member_type: form.value.member_type,
      relationship: isEntity.value ? null : form.value.relationship || null,
      company_name: isEntity.value ? form.value.company_name.trim() || null : null,
      first_name: isEntity.value ? null : form.value.first_name.trim() || null,
      last_name: isEntity.value ? null : form.value.last_name.trim() || null,
      dob: form.value.dob ? form.value.dob.toISOString().slice(0, 10) : null,
      phones: formPhones.value.filter((phone) => phone.number.trim()),
      emails: formEmails.value.filter((email) => email.email.trim()),
      addresses: formAddresses.value.filter((address) => address.address1.trim()),
      is_primary: form.value.is_primary,
      notes: form.value.notes.trim() || null,
    };

    let result: AccountMember;
    if (props.member) {
      result = await clientsApi.updateMember(props.customerCode, props.member.id, payload);
    } else {
      result = await clientsApi.createMember(props.customerCode, payload);
    }

    if (syncGoogleOnSave.value && linkedContact.value) {
      try {
        await googleContactsApi.syncUpdate(linkedContact.value.id, buildSyncPayload());
      } catch {
        toast.add({
          severity: "warn",
          summary: "Saved",
          detail: "Member saved, but sync to Google failed.",
          life: 4000,
        });
      }
    }

    visible.value = false;
    toast.add({ severity: "success", summary: "Saved", detail: "Member saved", life: 2500 });
    emit("saved", result);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to save member", life: 3000 });
  } finally {
    saving.value = false;
  }
}

function deleteMember() {
  if (!props.member) return;
  const member = props.member;
  confirm.require({
    message:
      member.member_type === "entity"
        ? `Remove company entity "${member.company_name ?? "this entity"}" from this account?`
        : `Remove ${member.first_name ?? "this member"}${member.last_name ? " " + member.last_name : ""} from this account?`,
    header: member.member_type === "entity" ? "Delete Entity" : "Delete Member",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await clientsApi.deleteMember(props.customerCode, member.id);
        visible.value = false;
        toast.add({ severity: "success", summary: "Deleted", detail: "Member removed", life: 2500 });
        emit("deleted", member.id);
      } catch {
        toast.add({ severity: "error", summary: "Error", detail: "Failed to delete member", life: 3000 });
      }
    },
  });
}
</script>

<template>
  <Drawer
    v-model:visible="visible"
    :header="drawerHeader"
    position="right"
    :style="{ width: drawerWidth }"
    :modal="true"
  >
    <template #default>
      <div class="flex flex-col gap-5 py-1">
        <div
          v-if="canUseGoogle"
          class="flex items-center justify-between rounded-lg border border-surface-200 px-4 py-3"
        >
          <div class="min-w-0">
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Google Contact</p>
            <p v-if="loadingGoogle" class="text-sm text-surface-500 m-0 mt-0.5">Loading…</p>
            <template v-else-if="linkedContact">
              <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5 truncate">
                {{ linkedContact.display_name || "(no name)" }}
              </p>
              <p class="text-xs text-surface-400 m-0">Linked and ready to sync</p>
            </template>
            <template v-else>
              <p class="text-sm text-surface-500 m-0 mt-0.5">No Google contact linked</p>
            </template>
          </div>
          <div class="flex items-center gap-2">
            <Button
              v-if="linkedContact"
              label="Unlink"
              icon="pi pi-times"
              severity="danger"
              text
              size="small"
              @click="unlinkGoogleContact"
            />
            <Button
              v-else-if="props.member"
              label="Link to Google"
              icon="pi pi-link"
              size="small"
              severity="secondary"
              outlined
              @click="primeGoogleSearch"
            />
          </div>
        </div>

        <div v-if="showGooglePanel" class="grid grid-cols-1 gap-5 xl:grid-cols-[1fr_320px] xl:items-start">
          <div class="flex flex-col gap-5">
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
              <Select
                v-model="form.member_type"
                :options="memberTypeOptions"
                optionLabel="label"
                optionValue="value"
                class="w-full"
                :disabled="isEditing"
              />
            </div>

            <div v-if="form.member_type === 'entity'" class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                Company Name <span class="text-red-400">*</span>
              </label>
              <InputText v-model="form.company_name" class="w-full" />
            </div>

            <div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                  First Name <span class="text-red-400">*</span>
                </label>
                <InputText v-model="form.first_name" class="w-full" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name</label>
                <InputText v-model="form.last_name" class="w-full" />
              </div>
            </div>

            <div v-if="form.member_type !== 'entity'" class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Relationship</label>
              <Select
                v-model="form.relationship"
                :options="relationshipTypeOptions"
                optionLabel="label"
                optionValue="value"
                placeholder="Select…"
                class="w-full"
                showClear
              />
            </div>

            <div v-if="form.member_type !== 'entity'" class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
              <DatePicker v-model="form.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
            </div>

            <div class="flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Phones</label>
                <Button label="Add" icon="pi pi-plus" text size="small" class="text-xs!" @click="formPhones.push({ type: 'mobile', number: '' })" />
              </div>
              <div v-for="(phone, i) in formPhones" :key="i" class="flex gap-2 items-center">
                <InputText v-model="phone.type" class="w-24 shrink-0" size="small" placeholder="mobile" />
                <InputText v-model="phone.number" class="flex-1" size="small" placeholder="e.g. 416-555-1234" />
                <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="formPhones.splice(i, 1)" />
              </div>
              <p v-if="!formPhones.length" class="text-xs text-surface-400 m-0">No phones — click Add to add one.</p>
            </div>

            <div class="flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Emails</label>
                <Button label="Add" icon="pi pi-plus" text size="small" class="text-xs!" @click="formEmails.push({ type: 'personal', email: '' })" />
              </div>
              <div v-for="(email, i) in formEmails" :key="i" class="flex gap-2 items-center">
                <InputText v-model="email.type" class="w-24 shrink-0" size="small" placeholder="personal" />
                <InputText v-model="email.email" class="flex-1" size="small" placeholder="e.g. name@example.com" />
                <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="formEmails.splice(i, 1)" />
              </div>
              <p v-if="!formEmails.length" class="text-xs text-surface-400 m-0">No emails — click Add to add one.</p>
            </div>

            <div class="flex items-center gap-2">
              <Checkbox v-model="form.is_primary" binary inputId="memberDrawerPrimary" />
              <label for="memberDrawerPrimary" class="text-sm text-surface-700 cursor-pointer">Primary member</label>
            </div>

            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
              <Textarea v-model="form.notes" rows="2" class="w-full" />
            </div>

            <div class="flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Addresses</label>
                <div class="flex items-center gap-1.5">
                  <Button
                    v-if="!isEditing && copyFromMember && copyFromMember.addresses?.length"
                    :label="'Copy from ' + (copyFromMember.company_name ?? copyFromMember.first_name ?? 'previous')"
                    icon="pi pi-copy"
                    text
                    size="small"
                    class="text-xs!"
                    @click="copyAddressesFrom(copyFromMember)"
                  />
                  <Button label="Add Address" icon="pi pi-plus" text size="small" class="text-xs!" @click="addAddress" />
                </div>
              </div>

              <div
                v-for="(address, idx) in formAddresses"
                :key="idx"
                class="flex flex-col gap-2 rounded-lg border p-3"
                :class="address.is_primary ? 'border-primary/40 bg-primary/5' : 'border-surface-200'"
              >
                <div class="flex items-center gap-2">
                  <Select
                    v-model="address.type"
                    :options="addressTypeOptions"
                    optionLabel="label"
                    optionValue="value"
                    class="flex-1 text-sm!"
                  />
                  <Button
                    v-if="!address.is_primary"
                    label="Set Primary"
                    text
                    size="small"
                    class="text-xs! shrink-0"
                    @click="setPrimaryAddress(idx)"
                  />
                  <Tag v-else value="Primary" severity="info" class="text-xs! py-0! shrink-0" />
                  <Button icon="pi pi-trash" text rounded size="small" severity="danger" @click="removeAddress(idx)" />
                </div>
                <InputText v-model="address.address1" placeholder="Street address" class="w-full" />
                <InputText v-model="address.address2" placeholder="Unit / Suite (optional)" class="w-full" />
                <div class="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  <InputText v-model="address.city" placeholder="City" class="w-full" />
                  <InputText v-model="address.province" placeholder="Province" class="w-full" />
                  <InputText v-model="address.postal_code" placeholder="Postal" class="w-full" />
                </div>
              </div>

              <p v-if="!formAddresses.length" class="text-xs text-surface-400 m-0">No addresses — click Add Address to add one.</p>
            </div>
          </div>

          <div class="rounded-xl border border-surface-200 bg-surface-50/60 p-4 flex flex-col gap-4">
            <div>
              <p class="text-xs font-semibold text-primary uppercase tracking-wider m-0">Google Data</p>
              <p class="text-sm text-surface-500 m-0 mt-0.5">Read-only reference with one-click copy.</p>
            </div>

            <div class="flex flex-col gap-3">
              <div class="rounded-lg bg-surface-0/80 border border-surface-200 p-3">
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">First Name</p>
                    <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5">{{ linkedContact?.given_name || '—' }}</p>
                  </div>
                  <Button icon="pi pi-arrow-left" text rounded size="small" @click="copyGoogleName('first_name')" />
                </div>
              </div>

              <div class="rounded-lg bg-surface-0/80 border border-surface-200 p-3">
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Last Name</p>
                    <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5">{{ linkedContact?.family_name || '—' }}</p>
                  </div>
                  <Button icon="pi pi-arrow-left" text rounded size="small" @click="copyGoogleName('last_name')" />
                </div>
              </div>

              <div class="rounded-lg bg-surface-0/80 border border-surface-200 p-3">
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Date of Birth</p>
                    <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5">{{ linkedContact?.google_dob || '—' }}</p>
                  </div>
                  <Button icon="pi pi-arrow-left" text rounded size="small" @click="copyGoogleName('dob')" />
                </div>
              </div>

              <div class="rounded-lg bg-surface-0/80 border border-surface-200 p-3 flex flex-col gap-2">
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Phones</p>
                    <p class="text-sm text-surface-500 m-0 mt-0.5">{{ linkedContact?.phone_numbers?.length || 0 }} Google phone(s)</p>
                  </div>
                  <Button icon="pi pi-arrow-left" text rounded size="small" @click="copyGooglePhones" />
                </div>
                <div v-if="linkedContact?.phone_numbers?.length" class="flex flex-col gap-1">
                  <div v-for="phone in linkedContact.phone_numbers" :key="phone.type + phone.value" class="text-sm text-surface-700">
                    {{ phone.value }}
                    <span class="text-xs text-surface-400 uppercase ml-1">{{ phone.type }}</span>
                  </div>
                </div>
                <p v-else class="text-sm text-surface-400 m-0">No phone numbers</p>
              </div>

              <div class="rounded-lg bg-surface-0/80 border border-surface-200 p-3 flex flex-col gap-2">
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Emails</p>
                    <p class="text-sm text-surface-500 m-0 mt-0.5">{{ linkedContact?.emails?.length || 0 }} Google email(s)</p>
                  </div>
                  <Button icon="pi pi-arrow-left" text rounded size="small" @click="copyGoogleEmails" />
                </div>
                <div v-if="linkedContact?.emails?.length" class="flex flex-col gap-1">
                  <div v-for="email in linkedContact.emails" :key="email.type + email.value" class="text-sm text-surface-700 break-all">
                    {{ email.value }}
                    <span class="text-xs text-surface-400 uppercase ml-1">{{ email.type }}</span>
                  </div>
                </div>
                <p v-else class="text-sm text-surface-400 m-0">No email addresses</p>
              </div>

              <div class="rounded-lg bg-surface-0/80 border border-surface-200 p-3 flex flex-col gap-2">
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Address</p>
                    <p class="text-sm text-surface-700 m-0 mt-0.5">{{ linkedContact?.google_address1 || '—' }}</p>
                    <p class="text-sm text-surface-700 m-0">{{ [linkedContact?.google_city, linkedContact?.google_province, linkedContact?.google_postal_code].filter(Boolean).join(', ') || '—' }}</p>
                  </div>
                  <Button icon="pi pi-arrow-left" text rounded size="small" @click="copyGoogleAddress" />
                </div>
              </div>
            </div>
          </div>
        </div>

        <div v-else class="flex flex-col gap-5">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
            <Select
              v-model="form.member_type"
              :options="memberTypeOptions"
              optionLabel="label"
              optionValue="value"
              class="w-full"
              :disabled="isEditing"
            />
          </div>

          <div v-if="form.member_type === 'entity'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Company Name <span class="text-red-400">*</span></label>
            <InputText v-model="form.company_name" class="w-full" />
          </div>

          <div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">First Name <span class="text-red-400">*</span></label>
              <InputText v-model="form.first_name" class="w-full" />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name</label>
              <InputText v-model="form.last_name" class="w-full" />
            </div>
          </div>

          <div v-if="form.member_type !== 'entity'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Relationship</label>
            <Select v-model="form.relationship" :options="relationshipTypeOptions" optionLabel="label" optionValue="value" placeholder="Select…" class="w-full" showClear />
          </div>

          <div v-if="form.member_type !== 'entity'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
            <DatePicker v-model="form.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
          </div>

          <div class="flex flex-col gap-2">
            <div class="flex items-center justify-between">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Phones</label>
              <Button label="Add" icon="pi pi-plus" text size="small" class="text-xs!" @click="formPhones.push({ type: 'mobile', number: '' })" />
            </div>
            <div v-for="(phone, i) in formPhones" :key="i" class="flex gap-2 items-center">
              <InputText v-model="phone.type" class="w-24 shrink-0" size="small" placeholder="mobile" />
              <InputText v-model="phone.number" class="flex-1" size="small" placeholder="e.g. 416-555-1234" />
              <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="formPhones.splice(i, 1)" />
            </div>
            <p v-if="!formPhones.length" class="text-xs text-surface-400 m-0">No phones — click Add to add one.</p>
          </div>

          <div class="flex flex-col gap-2">
            <div class="flex items-center justify-between">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Emails</label>
              <Button label="Add" icon="pi pi-plus" text size="small" class="text-xs!" @click="formEmails.push({ type: 'personal', email: '' })" />
            </div>
            <div v-for="(email, i) in formEmails" :key="i" class="flex gap-2 items-center">
              <InputText v-model="email.type" class="w-24 shrink-0" size="small" placeholder="personal" />
              <InputText v-model="email.email" class="flex-1" size="small" placeholder="e.g. name@example.com" />
              <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="formEmails.splice(i, 1)" />
            </div>
            <p v-if="!formEmails.length" class="text-xs text-surface-400 m-0">No emails — click Add to add one.</p>
          </div>

          <div class="flex items-center gap-2">
            <Checkbox v-model="form.is_primary" binary inputId="memberDrawerPrimaryBasic" />
            <label for="memberDrawerPrimaryBasic" class="text-sm text-surface-700 cursor-pointer">Primary member</label>
          </div>

          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
            <Textarea v-model="form.notes" rows="2" class="w-full" />
          </div>

          <div class="flex flex-col gap-2">
            <div class="flex items-center justify-between">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Addresses</label>
              <div class="flex items-center gap-1.5">
                <Button
                  v-if="!isEditing && copyFromMember && copyFromMember.addresses?.length"
                  :label="'Copy from ' + (copyFromMember.company_name ?? copyFromMember.first_name ?? 'previous')"
                  icon="pi pi-copy"
                  text
                  size="small"
                  class="text-xs!"
                  @click="copyAddressesFrom(copyFromMember)"
                />
                <Button label="Add Address" icon="pi pi-plus" text size="small" class="text-xs!" @click="addAddress" />
              </div>
            </div>

            <div
              v-for="(address, idx) in formAddresses"
              :key="idx"
              class="flex flex-col gap-2 rounded-lg border p-3"
              :class="address.is_primary ? 'border-primary/40 bg-primary/5' : 'border-surface-200'"
            >
              <div class="flex items-center gap-2">
                <Select v-model="address.type" :options="addressTypeOptions" optionLabel="label" optionValue="value" class="flex-1 text-sm!" />
                <Button v-if="!address.is_primary" label="Set Primary" text size="small" class="text-xs! shrink-0" @click="setPrimaryAddress(idx)" />
                <Tag v-else value="Primary" severity="info" class="text-xs! py-0! shrink-0" />
                <Button icon="pi pi-trash" text rounded size="small" severity="danger" @click="removeAddress(idx)" />
              </div>
              <InputText v-model="address.address1" placeholder="Street address" class="w-full" />
              <InputText v-model="address.address2" placeholder="Unit / Suite (optional)" class="w-full" />
              <div class="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <InputText v-model="address.city" placeholder="City" class="w-full" />
                <InputText v-model="address.province" placeholder="Province" class="w-full" />
                <InputText v-model="address.postal_code" placeholder="Postal" class="w-full" />
              </div>
            </div>

            <p v-if="!formAddresses.length" class="text-xs text-surface-400 m-0">No addresses — click Add Address to add one.</p>
          </div>
        </div>
      </div>
    </template>

    <template #footer>
      <div class="flex items-center gap-2 w-full">
        <Button v-if="isEditing" label="Delete" icon="pi pi-trash" severity="danger" text @click="deleteMember" class="mr-auto" />
        <div v-if="showGooglePanel" class="mr-auto flex items-center gap-2">
          <Checkbox v-model="syncGoogleOnSave" binary inputId="syncGoogleOnSave" />
          <label for="syncGoogleOnSave" class="text-sm text-surface-700 cursor-pointer">Sync saved changes to Google</label>
        </div>
        <Button label="Cancel" severity="secondary" @click="visible = false" />
        <Button label="Save" icon="pi pi-check" :loading="saving" :disabled="isEntity ? !form.company_name?.trim() : !form.first_name.trim()" @click="saveMember" />
      </div>
    </template>
  </Drawer>

  <Dialog v-model:visible="gcFindVisible" header="Find &amp; Link Google Contact" :style="{ width: '560px' }" modal>
    <div class="flex flex-col gap-4">
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Search by name or email</label>
        <div class="flex gap-2">
          <InputText v-model="gcFindQuery" class="flex-1" size="small" placeholder="Type to search…" @keyup.enter="searchGoogleContacts" />
          <Button icon="pi pi-search" size="small" :loading="gcFindLoading" @click="searchGoogleContacts" />
        </div>
      </div>

      <div v-if="gcFindResults.length" class="flex flex-col gap-1">
        <div
          v-for="contact in gcFindResults"
          :key="contact.id"
          class="flex items-center gap-3 p-2.5 rounded-lg border border-surface-200 hover:border-primary hover:bg-primary/5 cursor-pointer transition-colors"
          :class="gcFindSelected?.id === contact.id ? 'border-primary bg-primary/5' : ''"
          @click="gcFindSelected = contact"
        >
          <div class="min-w-0 flex-1">
            <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ contact.display_name }}</p>
            <p v-if="contact.organization" class="text-xs text-surface-500 m-0">{{ contact.organization }}</p>
            <p v-if="contact.emails?.length" class="text-xs text-surface-400 m-0">{{ contact.emails[0].value }}</p>
          </div>
          <i v-if="gcFindSelected?.id === contact.id" class="pi pi-check-circle text-primary" />
        </div>
      </div>

      <p v-else-if="gcFindSearched && !gcFindLoading" class="text-sm text-surface-400 text-center py-3 m-0">No contacts found</p>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="gcFindVisible = false" />
      <Button label="Link Contact" icon="pi pi-link" :disabled="!gcFindSelected" :loading="gcLinkLoading" @click="confirmGoogleLink" />
    </template>
  </Dialog>
</template>
