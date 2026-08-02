<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Drawer from "primevue/drawer";
import Tag from "primevue/tag";
import {
  clientsApi,
  type AccountMember,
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
  /** Pre-fill the new-member form (from MemberFinderDialog's "create new" step). */
  createSeed?: { first_name: string; last_name: string; dob: string | null } | null;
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
const gcCreateLoading = ref(false);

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

// Editable mirror of Google's data (bidirectional sync)
const googleEditForm = ref({
  given_name: "",
  family_name: "",
  organization: "",
  dob: "",
  emails: [] as { type: string; value: string }[],
  phones: [] as { type: string; value: string }[],
  address1: "",
  city: "",
  province: "",
  postal_code: "",
});

function initGoogleEditForm() {
  const gc = linkedContact.value;
  if (!gc) return;
  googleEditForm.value = {
    given_name: gc.given_name ?? "",
    family_name: gc.family_name ?? "",
    organization: gc.organization ?? "",
    dob: gc.google_dob ?? "",
    emails: gc.emails.map((e) => ({ type: e.type || "home", value: e.value })),
    phones: gc.phone_numbers.map((p) => ({ type: p.type || "mobile", value: p.value })),
    address1: gc.google_address1 ?? "",
    city: gc.google_city ?? "",
    province: gc.google_province ?? "",
    postal_code: gc.google_postal_code ?? "",
  };
}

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
  if (field === "first_name") form.value.first_name = googleEditForm.value.given_name;
  if (field === "last_name") form.value.last_name = googleEditForm.value.family_name;
  if (field === "dob") {
    form.value.dob = googleEditForm.value.dob ? new Date(googleEditForm.value.dob) : null;
  }
}

function pushNameToGoogle(field: "first_name" | "last_name" | "dob") {
  if (field === "first_name") googleEditForm.value.given_name = form.value.first_name;
  if (field === "last_name") googleEditForm.value.family_name = form.value.last_name;
  if (field === "dob") googleEditForm.value.dob = form.value.dob ? form.value.dob.toISOString().slice(0, 10) : "";
}

function copyGooglePhones() {
  if (!linkedContact.value) return;
  formPhones.value = googleEditForm.value.phones.map((p) => ({ type: p.type || "mobile", number: p.value }));
}

function pushPhonesToGoogle() {
  googleEditForm.value.phones = formPhones.value
    .filter((p) => p.number.trim())
    .map((p) => ({ type: p.type || "mobile", value: p.number }));
}

function copyGoogleEmails() {
  if (!linkedContact.value) return;
  formEmails.value = googleEditForm.value.emails.map((e) => ({ type: e.type || "personal", email: e.value }));
}

function pushEmailsToGoogle() {
  googleEditForm.value.emails = formEmails.value
    .filter((e) => e.email.trim())
    .map((e) => ({ type: e.type || "personal", value: e.email }));
}

function copyGoogleAddress() {
  const address = ensurePrimaryAddress();
  address.address1 = googleEditForm.value.address1;
  address.city = googleEditForm.value.city;
  address.province = googleEditForm.value.province;
  address.postal_code = googleEditForm.value.postal_code;
}

function pushAddressToGoogle() {
  const address = formAddresses.value.find((a) => a.is_primary) ?? formAddresses.value[0];
  googleEditForm.value.address1 = address?.address1 ?? "";
  googleEditForm.value.city = address?.city ?? "";
  googleEditForm.value.province = address?.province ?? "";
  googleEditForm.value.postal_code = address?.postal_code ?? "";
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
    initGoogleEditForm();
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
  if (!isCommercial && props.createSeed) {
    form.value.first_name = props.createSeed.first_name;
    form.value.last_name = props.createSeed.last_name;
    form.value.dob = props.createSeed.dob ? new Date(props.createSeed.dob) : null;
  }
  formPhones.value = [];
  formEmails.value = [];
  formAddresses.value = [];
  copyFromMember.value = (props.allMembers ?? []).find((member) => member.addresses?.length) ?? null;
  linkedContact.value = null;
}

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (visibleNow) => {
    visible.value = visibleNow;
    if (visibleNow) {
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
    toast.add({ severity: "success", summary: "Unlinked", detail: "Google contact unlinked", life: 2500 });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to unlink Google contact", life: 3000 });
  }
}

async function createGoogleContact() {
  if (!props.member) return;
  gcCreateLoading.value = true;
  try {
    await googleContactsApi.createAndLink({
      member_id: props.member.id,
      given_name: form.value.first_name.trim() || null,
      family_name: form.value.last_name.trim() || null,
      phones: formPhones.value.filter((p) => p.number.trim()).map((p) => ({ value: p.number, type: p.type })),
      emails: formEmails.value.filter((e) => e.email.trim()).map((e) => ({ value: e.email, type: e.type })),
    });
    await loadLinkedContact();
    toast.add({ severity: "success", summary: "Created", detail: "Google contact created and linked", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to create Google contact", life: 4000 });
  } finally {
    gcCreateLoading.value = false;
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
      given_name: googleEditForm.value.given_name.trim() || null,
      family_name: googleEditForm.value.family_name.trim() || null,
      organization: googleEditForm.value.organization.trim() || entityCompanyName.value.trim() || null,
      emails: googleEditForm.value.emails.filter((e) => e.value.trim()).map((e) => ({ value: e.value.trim(), type: e.type || "other" })),
      phones: googleEditForm.value.phones.filter((p) => p.value.trim()).map((p) => ({ value: p.value.trim(), type: p.type || "other" })),
      address1: googleEditForm.value.address1.trim() || null,
      city: googleEditForm.value.city.trim() || null,
      province: googleEditForm.value.province.trim() || null,
      postal_code: googleEditForm.value.postal_code.trim() || null,
    },
  };
}

async function saveMember() {
  if (isEntity.value ? !form.value.company_name.trim() : !form.value.first_name.trim()) return;
  saving.value = true;
  try {
    const payload = {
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

    if (linkedContact.value) {
      try {
        await googleContactsApi.syncUpdate(linkedContact.value.id, buildSyncPayload());
      } catch {
        toast.add({ severity: "warn", summary: "Saved", detail: "Member saved, but sync to Google failed.", life: 4000 });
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
    header: member.member_type === "entity" ? "Remove Entity from Account" : "Remove Member from Account",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Remove",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await clientsApi.deleteMember(props.customerCode, member.id);
        visible.value = false;
        toast.add({ severity: "success", summary: "Deleted", detail: "Member removed", life: 2500 });
        emit("deleted", member.id);
      } catch (err: unknown) {
        const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
          ?.data;
        toast.add({
          severity: "error",
          summary: resp?.error ?? "Error",
          detail: resp?.message ?? "Failed to delete member",
          life: resp?.message ? 6000 : 3000,
        });
      }
    },
  });
}
</script>

<template>
  <Drawer
    v-model:visible="visible"
    position="right"
    :style="{ width: drawerWidth }"
    :modal="true"
  >
    <template #header>
      <div class="flex items-center gap-2">
        <span class="text-xl font-semibold">{{ drawerHeader }}</span>
        <Tag value="This account only" severity="secondary" class="text-xs!" />
      </div>
    </template>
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
              <p class="text-xs text-surface-400 m-0">Linked — edits below sync to Google on Save</p>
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
            <template v-else-if="props.member">
              <Button
                label="Find & Link"
                icon="pi pi-search"
                size="small"
                severity="secondary"
                outlined
                @click="primeGoogleSearch"
              />
              <Button
                label="Create in Google"
                icon="pi pi-google"
                size="small"
                severity="secondary"
                :loading="gcCreateLoading"
                @click="createGoogleContact"
              />
            </template>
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

          <div class="rounded-xl border border-blue-200 bg-blue-50/40 p-4 flex flex-col gap-4">
            <!-- Header -->
            <div class="flex items-center gap-2">
              <i class="pi pi-google text-blue-500" />
              <p class="text-xs font-semibold text-blue-700 uppercase tracking-wider m-0">Google Data</p>
              <p class="text-xs text-blue-400 m-0 ml-auto">← copy to app &nbsp;→ push to Google</p>
            </div>

            <!-- Name -->
            <div class="flex flex-col gap-2">
              <div class="grid grid-cols-[1fr_36px_1fr] items-end gap-1.5">
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 m-0">App First</p>
                  <p class="text-sm text-surface-800 truncate m-0">{{ form.first_name || '—' }}</p>
                </div>
                <div class="flex flex-col gap-0.5 items-center pb-0.5">
                  <Button icon="pi pi-arrow-left" text rounded size="small" v-tooltip.top="'← Copy from Google'" @click="copyGoogleName('first_name')" />
                  <Button icon="pi pi-arrow-right" text rounded size="small" v-tooltip.top="'→ Push to Google'" @click="pushNameToGoogle('first_name')" />
                </div>
                <div>
                  <p class="text-xs font-semibold text-blue-500 uppercase tracking-wider mb-1 m-0">Google Given</p>
                  <InputText v-model="googleEditForm.given_name" class="w-full" size="small" placeholder="Given name" />
                </div>
              </div>

              <div class="grid grid-cols-[1fr_36px_1fr] items-end gap-1.5">
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 m-0">App Last</p>
                  <p class="text-sm text-surface-800 truncate m-0">{{ form.last_name || '—' }}</p>
                </div>
                <div class="flex flex-col gap-0.5 items-center pb-0.5">
                  <Button icon="pi pi-arrow-left" text rounded size="small" v-tooltip.top="'← Copy from Google'" @click="copyGoogleName('last_name')" />
                  <Button icon="pi pi-arrow-right" text rounded size="small" v-tooltip.top="'→ Push to Google'" @click="pushNameToGoogle('last_name')" />
                </div>
                <div>
                  <p class="text-xs font-semibold text-blue-500 uppercase tracking-wider mb-1 m-0">Google Family</p>
                  <InputText v-model="googleEditForm.family_name" class="w-full" size="small" placeholder="Family name" />
                </div>
              </div>

              <!-- DOB -->
              <div class="grid grid-cols-[1fr_36px_1fr] items-end gap-1.5">
                <div>
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 m-0">App DOB</p>
                  <p class="text-sm text-surface-800 m-0">{{ form.dob ? form.dob.toISOString().slice(0,10) : '—' }}</p>
                </div>
                <div class="flex flex-col gap-0.5 items-center pb-0.5">
                  <Button icon="pi pi-arrow-left" text rounded size="small" v-tooltip.top="'← Copy from Google'" @click="copyGoogleName('dob')" />
                  <Button icon="pi pi-arrow-right" text rounded size="small" v-tooltip.top="'→ Push to Google'" @click="pushNameToGoogle('dob')" />
                </div>
                <div>
                  <p class="text-xs font-semibold text-blue-500 uppercase tracking-wider mb-1 m-0">Google DOB</p>
                  <InputText v-model="googleEditForm.dob" class="w-full" size="small" placeholder="YYYY-MM-DD" />
                </div>
              </div>
            </div>

            <Divider class="my-0" />

            <!-- Phones -->
            <div class="flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Phones</p>
                <div class="flex gap-1">
                  <Button label="← App" size="small" text severity="secondary" class="text-xs!" @click="copyGooglePhones" />
                  <Button label="Push →" size="small" text severity="secondary" class="text-xs!" @click="pushPhonesToGoogle" />
                </div>
              </div>
              <div class="flex flex-col gap-1.5">
                <div v-for="(p, i) in googleEditForm.phones" :key="i" class="flex gap-1.5 items-center">
                  <InputText v-model="p.type" class="w-20 shrink-0" size="small" placeholder="mobile" />
                  <InputText v-model="p.value" class="flex-1" size="small" placeholder="number" />
                  <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="googleEditForm.phones.splice(i,1)" />
                </div>
                <Button label="Add" icon="pi pi-plus" text size="small" class="self-start text-xs!" @click="googleEditForm.phones.push({type:'mobile',value:''})" />
              </div>
            </div>

            <Divider class="my-0" />

            <!-- Emails -->
            <div class="flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Emails</p>
                <div class="flex gap-1">
                  <Button label="← App" size="small" text severity="secondary" class="text-xs!" @click="copyGoogleEmails" />
                  <Button label="Push →" size="small" text severity="secondary" class="text-xs!" @click="pushEmailsToGoogle" />
                </div>
              </div>
              <div class="flex flex-col gap-1.5">
                <div v-for="(e, i) in googleEditForm.emails" :key="i" class="flex gap-1.5 items-center">
                  <InputText v-model="e.type" class="w-20 shrink-0" size="small" placeholder="home" />
                  <InputText v-model="e.value" class="flex-1" size="small" placeholder="email" />
                  <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="googleEditForm.emails.splice(i,1)" />
                </div>
                <Button label="Add" icon="pi pi-plus" text size="small" class="self-start text-xs!" @click="googleEditForm.emails.push({type:'home',value:''})" />
              </div>
            </div>

            <Divider class="my-0" />

            <!-- Address -->
            <div class="flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Address</p>
                <div class="flex gap-1">
                  <Button label="← App" size="small" text severity="secondary" class="text-xs!" @click="copyGoogleAddress" />
                  <Button label="Push →" size="small" text severity="secondary" class="text-xs!" @click="pushAddressToGoogle" />
                </div>
              </div>
              <InputText v-model="googleEditForm.address1" class="w-full" size="small" placeholder="Street address" />
              <div class="grid grid-cols-3 gap-1.5">
                <InputText v-model="googleEditForm.city" class="w-full" size="small" placeholder="City" />
                <InputText v-model="googleEditForm.province" class="w-full" size="small" placeholder="Prov" />
                <InputText v-model="googleEditForm.postal_code" class="w-full" size="small" placeholder="Postal" />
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
        <span v-if="showGooglePanel" class="text-xs text-blue-500 mr-auto">
          <i class="pi pi-google mr-1" />Google will be updated on Save
        </span>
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
