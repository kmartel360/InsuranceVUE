<template>
  <Dialog
    :visible="visible"
    :header="editingContact ? 'Edit Contact' : 'New Contact'"
    modal
    :style="{ width: '480px', maxWidth: '95vw' }"
    @update:visible="emit('update:visible', $event)"
    @hide="resetForm"
  >
    <form @submit.prevent="submitForm" class="flex flex-col gap-4 pt-2">
      <!-- Name -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Name <span class="text-red-500">*</span>
        </label>
        <InputText
          v-model="form.name"
          placeholder="Full name or company name"
          :invalid="submitted && !form.name.trim()"
          class="w-full"
          maxlength="256"
        />
        <small v-if="submitted && !form.name.trim()" class="text-red-500">Name is required.</small>
      </div>

      <!-- Address 1 -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Address Line 1</label
        >
        <AddressAutocomplete v-model="form.address1" @address-selected="fillAddress" />
      </div>

      <!-- Address 2 -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Address Line 2</label
        >
        <InputText
          v-model="form.address2"
          placeholder="Suite, unit, etc."
          class="w-full"
          maxlength="512"
        />
      </div>

      <!-- City / Province row -->
      <div class="grid grid-cols-2 gap-3">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >City</label
          >
          <InputText v-model="form.city" placeholder="City" class="w-full" maxlength="128" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Province
            <span class="text-surface-400 text-xs font-normal normal-case tracking-normal"
              >(2 chars)</span
            >
          </label>
          <InputText
            v-model="form.province"
            placeholder="ON"
            class="w-full"
            maxlength="2"
            :invalid="submitted && (form.province?.length ?? 0) > 2"
          />
          <small v-if="submitted && (form.province?.length ?? 0) > 2" class="text-red-500">
            Max 2 characters.
          </small>
        </div>
      </div>

      <!-- Postal code -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Postal Code</label
        >
        <InputText v-model="form.postal_code" placeholder="A1B 2C3" class="w-full" maxlength="32" />
      </div>
    </form>

    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="emit('update:visible', false)" />
      <Button
        :label="editingContact ? 'Save Changes' : 'Create Contact'"
        icon="pi pi-check"
        :loading="saving"
        @click="submitForm"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Dialog from "primevue/dialog";
import {
  additionalInterestsApi,
  type AdditionalInterest,
  type AdditionalInterestPayload,
} from "@/services/contactsApi";
import AddressAutocomplete from "@/components/ui/AddressAutocomplete.vue";

const props = defineProps<{
  visible: boolean;
  editingContact?: AdditionalInterest | null;
}>();

const emit = defineEmits<{
  (e: "update:visible", val: boolean): void;
  (e: "saved", contact: AdditionalInterest): void;
}>();

const toast = useToast();
const saving = ref(false);
const submitted = ref(false);

const emptyForm = (): AdditionalInterestPayload => ({
  name: "",
  address1: null,
  address2: null,
  city: null,
  province: null,
  postal_code: null,
});

const form = ref<AdditionalInterestPayload>(emptyForm());

watch(
  () => props.visible,
  (val) => {
    if (val) {
      if (props.editingContact) {
        form.value = {
          name: props.editingContact.name,
          address1: props.editingContact.address1,
          address2: props.editingContact.address2,
          city: props.editingContact.city,
          province: props.editingContact.province,
          postal_code: props.editingContact.postal_code,
        };
      } else {
        form.value = emptyForm();
      }
      submitted.value = false;
    }
  },
);

function resetForm() {
  form.value = emptyForm();
  submitted.value = false;
}

function isFormValid() {
  return form.value.name.trim().length > 0 && (form.value.province?.length ?? 0) <= 2;
}

function fillAddress(d: { street: string; city: string; province: string; postalCode: string }) {
  form.value.address1 = d.street;
  form.value.city = d.city;
  form.value.province = d.province;
  form.value.postal_code = d.postalCode;
}

async function submitForm() {
  submitted.value = true;
  if (!isFormValid()) return;

  const payload: AdditionalInterestPayload = {
    name: form.value.name.trim(),
    address1: form.value.address1?.trim() || null,
    address2: form.value.address2?.trim() || null,
    city: form.value.city?.trim() || null,
    province: form.value.province?.trim().toUpperCase() || null,
    postal_code: form.value.postal_code?.trim() || null,
  };

  saving.value = true;
  try {
    let contact: AdditionalInterest;
    if (props.editingContact) {
      contact = await additionalInterestsApi.update(props.editingContact.id, payload);
      toast.add({ severity: "success", summary: "Saved", detail: "Contact updated.", life: 3000 });
    } else {
      contact = await additionalInterestsApi.create(payload);
      toast.add({ severity: "success", summary: "Created", detail: "Contact added.", life: 3000 });
    }
    emit("saved", contact);
    emit("update:visible", false);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to save contact.",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}
</script>
