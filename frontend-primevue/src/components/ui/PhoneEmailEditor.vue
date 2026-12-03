<template>
  <div class="phone-email-editor">
    <!-- Phones ---------------------------------------------------------------->
    <div class="mb-5">
      <div class="flex items-center justify-between mb-2">
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Phone Numbers</span
        >
        <Button
          v-if="!props.disabled"
          label="Add Phone"
          icon="pi pi-plus"
          text
          size="small"
          @click="addPhone"
        />
      </div>

      <div v-if="localPhones.length === 0" class="text-sm text-surface-400 italic mb-1">
        No phone numbers added
      </div>

      <div v-for="(phone, index) in localPhones" :key="index" class="flex gap-2 mb-2 items-start">
        <Select
          v-model="phone.type"
          :options="phoneTypes"
          editable
          placeholder="Type"
          class="w-36 shrink-0"
          size="small"
          :disabled="props.disabled"
          @change="emitPhones"
        />
        <InputText
          v-model="phone.number"
          placeholder="Phone number"
          class="flex-1"
          size="small"
          :disabled="props.disabled"
          @input="emitPhones"
        />
        <Button
          v-if="!props.disabled"
          icon="pi pi-times"
          text
          severity="danger"
          size="small"
          class="shrink-0"
          @click="removePhone(index)"
        />
      </div>
    </div>

    <!-- Emails ---------------------------------------------------------------->
    <div>
      <div class="flex items-center justify-between mb-2">
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Email Addresses</span
        >
        <Button
          v-if="!props.disabled"
          label="Add Email"
          icon="pi pi-plus"
          text
          size="small"
          @click="addEmail"
        />
      </div>

      <div v-if="localEmails.length === 0" class="text-sm text-surface-400 italic mb-1">
        No email addresses added
      </div>

      <div v-for="(email, index) in localEmails" :key="index" class="flex gap-2 mb-2 items-start">
        <Select
          v-model="email.type"
          :options="emailTypes"
          editable
          placeholder="Type"
          class="w-36 shrink-0"
          size="small"
          :disabled="props.disabled"
          @change="emitEmails"
        />
        <InputText
          v-model="email.email"
          placeholder="Email address"
          type="email"
          class="flex-1"
          size="small"
          :disabled="props.disabled"
          @input="emitEmails"
        />
        <Button
          v-if="!props.disabled"
          icon="pi pi-times"
          text
          severity="danger"
          size="small"
          class="shrink-0"
          @click="removeEmail(index)"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import Button from "primevue/button";
import Select from "primevue/select";
import InputText from "primevue/inputtext";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Phone {
  type: string;
  number: string;
}

interface Email {
  type: string;
  email: string;
}

// ─── Props & Emits ────────────────────────────────────────────────────────────

const props = withDefaults(
  defineProps<{
    phones?: Phone[];
    emails?: Email[];
    disabled?: boolean;
  }>(),
  {
    phones: () => [],
    emails: () => [],
    disabled: false,
  },
);

const emit = defineEmits<{
  "update:phones": [phones: Phone[]];
  "update:emails": [emails: Email[]];
}>();

// ─── Constants ────────────────────────────────────────────────────────────────

const phoneTypes = ["primary", "mobile", "home", "work", "other"];
const emailTypes = ["primary", "personal", "work", "other"];

// ─── Local copies ─────────────────────────────────────────────────────────────

const localPhones = ref<Phone[]>(props.phones.map((p) => ({ ...p })));
const localEmails = ref<Email[]>(props.emails.map((e) => ({ ...e })));

watch(
  () => props.phones,
  (val) => {
    localPhones.value = val.map((p) => ({ ...p }));
  },
  { deep: true },
);

watch(
  () => props.emails,
  (val) => {
    localEmails.value = val.map((e) => ({ ...e }));
  },
  { deep: true },
);

// ─── Emit helpers ─────────────────────────────────────────────────────────────

function emitPhones() {
  emit(
    "update:phones",
    localPhones.value.map((p) => ({ ...p })),
  );
}

function emitEmails() {
  emit(
    "update:emails",
    localEmails.value.map((e) => ({ ...e })),
  );
}

// ─── Phone actions ────────────────────────────────────────────────────────────

function addPhone() {
  localPhones.value.push({ type: "primary", number: "" });
  emitPhones();
}

function removePhone(index: number) {
  localPhones.value.splice(index, 1);
  emitPhones();
}

// ─── Email actions ────────────────────────────────────────────────────────────

function addEmail() {
  localEmails.value.push({ type: "primary", email: "" });
  emitEmails();
}

function removeEmail(index: number) {
  localEmails.value.splice(index, 1);
  emitEmails();
}
</script>
