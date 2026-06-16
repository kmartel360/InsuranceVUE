<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import {
  clientsApi,
  type AccountMember,
  type AccountMemberPayload,
  type AddressEntry,
  type MemberRelationshipType,
} from "@/services/clientsApi";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  customerType: string | null;
  member: AccountMember | null;
  /** Existing members — used for "copy address" hint when adding */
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

// ── Form state ───────────────────────────────────────────────────────────────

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

const drawerHeader = computed(() => {
  if (isEditing.value) {
    return props.member!.member_type === "entity" ? "Edit Entity" : "Edit Member";
  }
  return form.value.member_type === "entity"
    ? "Add Entity"
    : props.customerType === "commercial"
      ? "Add Contact"
      : "Add Member";
});

const relationshipTypeOptions = computed(() =>
  props.relationshipTypes.map((r) => ({ label: r.label, value: r.code })),
);

const addressTypeOptions = [
  { label: "Mailing", value: "mailing" },
  { label: "Home", value: "home" },
  { label: "Billing", value: "billing" },
  { label: "Other", value: "other" },
];

// ── Address helpers ───────────────────────────────────────────────────────────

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
  if (formAddresses.value.length === 0) addr.is_primary = true;
  formAddresses.value.push(addr);
}

function removeAddress(idx: number) {
  formAddresses.value.splice(idx, 1);
  if (formAddresses.value.length > 0 && !formAddresses.value.some((a) => a.is_primary)) {
    formAddresses.value[0]!.is_primary = true;
  }
}

function setPrimaryAddress(idx: number) {
  formAddresses.value.forEach((a, i) => {
    a.is_primary = i === idx;
  });
}

function copyAddressesFrom(source: AccountMember) {
  formAddresses.value = source.addresses?.map((a) => ({ ...a })) ?? [];
}

// ── Open / populate ───────────────────────────────────────────────────────────

function populateFromMember(m: AccountMember) {
  form.value = {
    member_type: m.member_type,
    relationship: m.relationship,
    company_name: m.company_name ?? "",
    first_name: m.first_name ?? "",
    last_name: m.last_name ?? "",
    dob: m.dob ? new Date(m.dob) : null,
    is_primary: m.is_primary,
    notes: m.notes ?? "",
  };
  formPhones.value = m.phones?.map((p) => ({ ...p })) ?? [];
  formEmails.value = m.emails?.map((e) => ({ ...e })) ?? [];
  formAddresses.value = m.addresses?.map((a) => ({ ...a })) ?? [];
  copyFromMember.value = null;
}

function populateForNew() {
  const isCommercial = (props.customerType ?? "") === "commercial";
  const hasEntity = (props.allMembers ?? []).some((x) => x.member_type === "entity");
  const defaultType: "insured" | "contact" | "entity" = isCommercial
    ? hasEntity
      ? "contact"
      : "entity"
    : "insured";
  form.value = { ...emptyForm(), member_type: defaultType };
  formPhones.value = [];
  formEmails.value = [];
  formAddresses.value = [];
  const withAddr = (props.allMembers ?? []).find((x) => x.addresses?.length);
  copyFromMember.value = withAddr ?? null;
}

// ── Drawer v-model ────────────────────────────────────────────────────────────

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
    if (v) {
      if (props.member) {
        populateFromMember(props.member);
      } else {
        populateForNew();
      }
    }
  },
);
watch(visible, (v) => emit("update:modelValue", v));

// Also re-populate when member prop changes while already open
watch(
  () => props.member,
  (m) => {
    if (visible.value) {
      if (m) populateFromMember(m);
      else populateForNew();
    }
  },
);

// ── Save ─────────────────────────────────────────────────────────────────────

async function saveMember() {
  const isEntity = form.value.member_type === "entity";
  if (isEntity ? !form.value.company_name.trim() : !form.value.first_name.trim()) return;
  saving.value = true;
  try {
    const phones = formPhones.value.filter((p) => p.number.trim());
    const emails = formEmails.value.filter((e) => e.email.trim());
    const payload: AccountMemberPayload = {
      member_type: form.value.member_type,
      relationship: isEntity ? null : form.value.relationship || null,
      company_name: isEntity ? form.value.company_name.trim() || null : null,
      first_name: isEntity ? null : form.value.first_name.trim() || null,
      last_name: isEntity ? null : form.value.last_name?.trim() || null,
      dob: form.value.dob ? form.value.dob.toISOString().slice(0, 10) : null,
      phones,
      emails,
      addresses: formAddresses.value.filter((a) => a.address1.trim()),
      is_primary: form.value.is_primary,
      notes: form.value.notes?.trim() || null,
    };

    let result: AccountMember;
    if (props.member) {
      result = await clientsApi.updateMember(props.customerCode, props.member.id, payload);
    } else {
      result = await clientsApi.createMember(props.customerCode, payload);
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

// ── Delete ────────────────────────────────────────────────────────────────────

function deleteMember() {
  if (!props.member) return;
  const m = props.member;
  confirm.require({
    message:
      m.member_type === "entity"
        ? `Remove company entity "${m.company_name ?? "this entity"}" from this account?`
        : `Remove ${m.first_name ?? "this member"}${m.last_name ? " " + m.last_name : ""} from this account?`,
    header: m.member_type === "entity" ? "Delete Entity" : "Delete Member",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await clientsApi.deleteMember(props.customerCode, m.id);
        visible.value = false;
        toast.add({ severity: "success", summary: "Deleted", detail: "Member removed", life: 2500 });
        emit("deleted", m.id);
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
    :style="{ width: '480px' }"
    :modal="true"
  >
    <template #default>
      <div class="flex flex-col gap-5 py-1">

        <!-- member_type — commercial only -->
        <div v-if="customerType === 'commercial'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
          <Select
            v-model="form.member_type"
            :options="[
              { label: 'Entity (Company)', value: 'entity' },
              { label: 'Contact (Person)', value: 'contact' },
              { label: 'Insured', value: 'insured' },
            ]"
            optionLabel="label"
            optionValue="value"
            class="w-full"
            :disabled="isEditing"
          />
        </div>

        <!-- Entity: company name -->
        <div v-if="form.member_type === 'entity'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
            Company Name <span class="text-red-400">*</span>
          </label>
          <InputText v-model="form.company_name" class="w-full" />
        </div>

        <!-- Person: name -->
        <div v-else class="grid grid-cols-2 gap-3">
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

        <!-- Relationship -->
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

        <!-- DOB -->
        <div v-if="form.member_type !== 'entity'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
          <DatePicker v-model="form.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
        </div>

        <!-- Phones -->
        <div class="flex flex-col gap-2">
          <div class="flex items-center justify-between">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Phones</label>
            <Button
              label="Add"
              icon="pi pi-plus"
              text
              size="small"
              class="text-xs!"
              @click="formPhones.push({ type: 'mobile', number: '' })"
            />
          </div>
          <div v-for="(p, i) in formPhones" :key="i" class="flex gap-2 items-center">
            <InputText v-model="p.type" class="w-24 shrink-0" size="small" placeholder="mobile" />
            <InputText v-model="p.number" class="flex-1" size="small" placeholder="e.g. 416-555-1234" />
            <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="formPhones.splice(i, 1)" />
          </div>
          <p v-if="!formPhones.length" class="text-xs text-surface-400 m-0">No phones — click Add to add one.</p>
        </div>

        <!-- Emails -->
        <div class="flex flex-col gap-2">
          <div class="flex items-center justify-between">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Emails</label>
            <Button
              label="Add"
              icon="pi pi-plus"
              text
              size="small"
              class="text-xs!"
              @click="formEmails.push({ type: 'personal', email: '' })"
            />
          </div>
          <div v-for="(e, i) in formEmails" :key="i" class="flex gap-2 items-center">
            <InputText v-model="e.type" class="w-24 shrink-0" size="small" placeholder="personal" />
            <InputText v-model="e.email" class="flex-1" size="small" placeholder="e.g. name@example.com" />
            <Button icon="pi pi-times" text rounded size="small" severity="danger" @click="formEmails.splice(i, 1)" />
          </div>
          <p v-if="!formEmails.length" class="text-xs text-surface-400 m-0">No emails — click Add to add one.</p>
        </div>

        <!-- Primary flag -->
        <div class="flex items-center gap-2">
          <Checkbox v-model="form.is_primary" binary inputId="memberDrawerPrimary" />
          <label for="memberDrawerPrimary" class="text-sm text-surface-700 cursor-pointer">Primary member</label>
        </div>

        <!-- Notes -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
          <Textarea v-model="form.notes" rows="2" class="w-full" />
        </div>

        <!-- Addresses -->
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
            v-for="(addr, idx) in formAddresses"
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
                class="flex-1 text-sm!"
              />
              <Button
                v-if="!addr.is_primary"
                label="Set Primary"
                text
                size="small"
                class="text-xs! shrink-0"
                @click="setPrimaryAddress(idx)"
              />
              <Tag v-else value="Primary" severity="info" class="text-xs! py-0! shrink-0" />
              <Button icon="pi pi-trash" text rounded size="small" severity="danger" @click="removeAddress(idx)" />
            </div>
            <InputText v-model="addr.address1" placeholder="Street address" class="w-full" />
            <InputText v-model="addr.address2" placeholder="Unit / Suite (optional)" class="w-full" />
            <div class="grid grid-cols-3 gap-2">
              <InputText v-model="addr.city" placeholder="City" class="w-full" />
              <InputText v-model="addr.province" placeholder="Province" class="w-full" />
              <InputText v-model="addr.postal_code" placeholder="Postal" class="w-full" />
            </div>
          </div>

          <p v-if="!formAddresses.length" class="text-xs text-surface-400 m-0">
            No addresses — click Add Address to add one.
          </p>
        </div>

      </div>
    </template>

    <template #footer>
      <div class="flex items-center gap-2 w-full">
        <Button
          v-if="isEditing"
          label="Delete"
          icon="pi pi-trash"
          severity="danger"
          text
          @click="deleteMember"
          class="mr-auto"
        />
        <Button label="Cancel" severity="secondary" @click="visible = false" />
        <Button
          label="Save"
          icon="pi pi-check"
          :loading="saving"
          :disabled="form.member_type === 'entity' ? !form.company_name?.trim() : !form.first_name.trim()"
          @click="saveMember"
        />
      </div>
    </template>
  </Drawer>
</template>
