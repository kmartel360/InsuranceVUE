<template>
  <Dialog
    v-model:visible="visibleModel"
    :style="{ width: 'min(96vw, 560px)' }"
    modal
    @hide="onHide"
  >
    <template #header>
      <div class="flex items-center gap-2">
        <span class="text-xl font-semibold">{{
          member?.member_type === "entity" ? "Edit Entity" : "Edit Member"
        }}</span>
        <Tag value="Global profile — affects all accounts" severity="warn" class="text-xs!" />
      </div>
    </template>
    <div v-if="member" class="flex flex-col gap-4">
      <div v-if="member.member_type === 'entity'" class="flex flex-col gap-1">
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
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Last Name</label
          >
          <InputText v-model="form.last_name" class="w-full" />
        </div>
      </div>

      <div v-if="member.member_type !== 'entity'" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Date of Birth</label
        >
        <DatePicker v-model="form.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
      </div>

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
            class="text-xs!"
            @click="formPhones.push({ type: 'mobile', number: '' })"
          />
        </div>
        <div v-for="(phone, i) in formPhones" :key="i" class="flex gap-2 items-center">
          <InputText v-model="phone.type" class="w-24 shrink-0" size="small" placeholder="mobile" />
          <InputText
            v-model="phone.number"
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
            @click="formPhones.splice(i, 1)"
          />
        </div>
        <p v-if="!formPhones.length" class="text-xs text-surface-400 m-0">
          No phones — click Add to add one.
        </p>
      </div>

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
            class="text-xs!"
            @click="formEmails.push({ type: 'personal', email: '' })"
          />
        </div>
        <div v-for="(email, i) in formEmails" :key="i" class="flex gap-2 items-center">
          <InputText
            v-model="email.type"
            class="w-24 shrink-0"
            size="small"
            placeholder="personal"
          />
          <InputText
            v-model="email.email"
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
            @click="formEmails.splice(i, 1)"
          />
        </div>
        <p v-if="!formEmails.length" class="text-xs text-surface-400 m-0">
          No emails — click Add to add one.
        </p>
      </div>

      <div class="flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Addresses</label
          >
          <Button
            label="Add Address"
            icon="pi pi-plus"
            text
            size="small"
            class="text-xs!"
            @click="addAddress"
          />
        </div>

        <div
          v-for="(address, idx) in formAddresses"
          :key="idx"
          class="flex flex-col gap-2 rounded-[2px] border p-3"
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
            <Button
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              @click="removeAddress(idx)"
            />
          </div>
          <InputText v-model="address.address1" placeholder="Street address" class="w-full" />
          <InputText
            v-model="address.address2"
            placeholder="Unit / Suite (optional)"
            class="w-full"
          />
          <div class="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <InputText v-model="address.city" placeholder="City" class="w-full" />
            <InputText v-model="address.province" placeholder="Province" class="w-full" />
            <InputText v-model="address.postal_code" placeholder="Postal" class="w-full" />
          </div>
        </div>

        <p v-if="!formAddresses.length" class="text-xs text-surface-400 m-0">
          No addresses — click Add Address to add one.
        </p>
      </div>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <Textarea v-model="form.notes" rows="2" class="w-full" />
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="visibleModel = false" />
      <Button
        label="Save"
        icon="pi pi-check"
        :loading="saving"
        :disabled="!canSave"
        @click="save"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import DatePicker from "primevue/datepicker";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Button from "primevue/button";
import { membersApi, type AccountMember } from "@/services/membersApi";
import type { AddressEntry } from "@/services/accountsApi";
import { formatLocalDate, parseLocalDate } from "@/utils/datetime";

const props = defineProps<{
  visible: boolean;
  member: AccountMember | null;
}>();

const emit = defineEmits<{
  (e: "update:visible", val: boolean): void;
  (e: "saved", member: AccountMember): void;
}>();

const toast = useToast();
const saving = ref(false);

const visibleModel = computed({
  get: () => props.visible,
  set: (val) => emit("update:visible", val),
});

const form = ref({
  company_name: "",
  first_name: "",
  last_name: "",
  dob: null as Date | null,
  notes: "",
});
const formPhones = ref<{ type: string; number: string }[]>([]);
const formEmails = ref<{ type: string; email: string }[]>([]);
const formAddresses = ref<AddressEntry[]>([]);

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
  if (formAddresses.value.length > 0 && !formAddresses.value.some((a) => a.is_primary)) {
    formAddresses.value[0]!.is_primary = true;
  }
}

function setPrimaryAddress(idx: number) {
  formAddresses.value.forEach((address, index) => {
    address.is_primary = index === idx;
  });
}

const canSave = computed(() => {
  if (!props.member) return false;
  return props.member.member_type === "entity"
    ? !!form.value.company_name.trim()
    : !!form.value.first_name.trim();
});

function populateFrom(member: AccountMember) {
  form.value = {
    company_name: member.company_name ?? "",
    first_name: member.first_name ?? "",
    last_name: member.last_name ?? "",
    dob: parseLocalDate(member.dob),
    notes: member.notes ?? "",
  };
  formPhones.value = member.phones?.map((phone) => ({ ...phone })) ?? [];
  formEmails.value = member.emails?.map((email) => ({ ...email })) ?? [];
  formAddresses.value = member.addresses?.map((address) => ({ ...address })) ?? [];
}

watch(
  () => props.visible,
  (visibleNow) => {
    if (visibleNow && props.member) populateFrom(props.member);
  },
);

function onHide() {
  /* no-op — state resets next time the dialog opens with a member */
}

async function save() {
  if (!props.member || !canSave.value) return;
  saving.value = true;
  try {
    const isEntity = props.member.member_type === "entity";
    const payload = {
      version: props.member.version,
      company_name: isEntity ? form.value.company_name.trim() || null : null,
      first_name: isEntity ? null : form.value.first_name.trim() || null,
      last_name: isEntity ? null : form.value.last_name.trim() || null,
      dob: isEntity ? null : formatLocalDate(form.value.dob),
      phones: formPhones.value.filter((phone) => phone.number.trim()),
      emails: formEmails.value.filter((email) => email.email.trim()),
      addresses: formAddresses.value.filter((address) => address.address1.trim()),
      notes: form.value.notes.trim() || null,
    };
    const updated = await membersApi.update(props.member.id, payload);
    toast.add({ severity: "success", summary: "Member updated", life: 2500 });
    emit("saved", updated);
    visibleModel.value = false;
  } catch {
    toast.add({ severity: "error", summary: "Failed to update member", life: 4000 });
  } finally {
    saving.value = false;
  }
}
</script>
