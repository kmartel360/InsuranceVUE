<template>
  <Dialog v-model:visible="visible" :style="{ width: 'min(96vw, 480px)' }" modal>
    <template #header>
      <span class="text-xl font-semibold">{{ dialogHeader }}</span>
    </template>

    <div class="flex flex-col gap-4">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
        <Select
          v-model="form.member_type"
          :options="memberTypeOptions"
          optionLabel="label"
          optionValue="value"
          class="w-full"
        />
      </div>

      <div v-if="isEntity" class="flex flex-col gap-1">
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

      <div v-if="!isEntity" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Relationship</label
        >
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

      <div v-if="!isEntity" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Date of Birth</label
        >
        <DatePicker v-model="form.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
      </div>

      <div v-if="!isEntity" class="flex items-center gap-2">
        <Checkbox v-model="form.is_primary" binary inputId="addMemberPrimary" />
        <label for="addMemberPrimary" class="text-sm text-surface-700 cursor-pointer"
          >Primary member</label
        >
      </div>

      <p class="text-xs text-surface-400 m-0">
        Contact info, addresses, and Google Contact sync can be added on the member's profile page
        after creation.
      </p>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="visible = false" />
      <Button
        label="Create"
        icon="pi pi-check"
        :loading="saving"
        :disabled="isEntity ? !form.company_name.trim() : !form.first_name.trim()"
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
import DatePicker from "primevue/datepicker";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Button from "primevue/button";
import { membersApi, type AccountMember, type MemberRelationshipType } from "@/services/membersApi";
import { formatLocalDate, parseLocalDate } from "@/utils/datetime";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  accountVersion: number;
  customerType: string | null;
  allMembers?: AccountMember[];
  relationshipTypes: MemberRelationshipType[];
  /** Pre-fill the new-member form (from MemberFinderDialog's "create new" step). */
  createSeed?: { first_name: string; last_name: string; dob: string | null } | null;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "saved", member: AccountMember): void;
}>();

const toast = useToast();
const saving = ref(false);

const emptyForm = () => ({
  member_type: "insured" as "insured" | "contact" | "entity",
  relationship: null as string | null,
  company_name: "",
  first_name: "",
  last_name: "",
  dob: null as Date | null,
  is_primary: false,
});

const form = ref(emptyForm());
const isEntity = computed(() => form.value.member_type === "entity");

const dialogHeader = computed(() => {
  if (form.value.member_type === "entity") return "Add Entity";
  if (form.value.member_type === "contact") {
    return props.customerType === "commercial" ? "Add Contact" : "Add Dependent";
  }
  return "Add Insured";
});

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
  props.relationshipTypes.map((relationship) => ({
    label: relationship.label,
    value: relationship.code,
  })),
);

function populateForNew() {
  const isCommercial = (props.customerType ?? "") === "commercial";
  const hasEntity = (props.allMembers ?? []).some((member) => member.member_type === "entity");
  const defaultType: "insured" | "contact" | "entity" = isCommercial
    ? hasEntity
      ? "contact"
      : "entity"
    : "insured";

  form.value = { ...emptyForm(), member_type: defaultType };
  if (props.createSeed) {
    form.value.first_name = props.createSeed.first_name;
    form.value.last_name = props.createSeed.last_name;
    form.value.dob = parseLocalDate(props.createSeed.dob);
  }
}

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (visibleNow) => {
    visible.value = visibleNow;
    if (visibleNow) populateForNew();
  },
);
watch(visible, (visibleNow) => emit("update:modelValue", visibleNow));

async function save() {
  if (isEntity.value ? !form.value.company_name.trim() : !form.value.first_name.trim()) return;
  saving.value = true;
  try {
    const payload = {
      member_type: form.value.member_type,
      relationship: isEntity.value ? null : form.value.relationship || null,
      company_name: isEntity.value ? form.value.company_name.trim() || null : null,
      first_name: isEntity.value ? null : form.value.first_name.trim() || null,
      last_name: isEntity.value ? null : form.value.last_name.trim() || null,
      dob: isEntity.value ? null : formatLocalDate(form.value.dob),
      is_primary: isEntity.value ? false : form.value.is_primary,
      account_version: props.accountVersion,
    };
    const result = await membersApi.linkToAccount(props.customerCode, payload);
    visible.value = false;
    toast.add({ severity: "success", summary: "Created", detail: "Member added", life: 2500 });
    emit("saved", result);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to create member",
      life: 3000,
    });
  } finally {
    saving.value = false;
  }
}
</script>
