<template>
  <Dialog v-model:visible="visibleModel" :style="{ width: 'min(96vw, 420px)' }" modal>
    <template #header>
      <div class="flex items-center gap-2">
        <span class="text-xl font-semibold">Edit Role</span>
        <Tag value="This account only" severity="secondary" class="text-xs!" />
      </div>
    </template>

    <div v-if="member" class="flex flex-col gap-4">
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

      <div v-if="form.member_type !== 'entity'" class="flex flex-col gap-1">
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

      <div v-if="form.member_type !== 'entity'" class="flex items-center gap-2">
        <Checkbox v-model="form.is_primary" binary inputId="linkEditPrimary" />
        <label for="linkEditPrimary" class="text-sm text-surface-700 cursor-pointer"
          >Primary member</label
        >
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="visibleModel = false" />
      <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Tag from "primevue/tag";
import Button from "primevue/button";
import { membersApi, type AccountMember, type MemberRelationshipType } from "@/services/membersApi";

const props = defineProps<{
  visible: boolean;
  member: AccountMember | null;
  customerCode: string;
  customerType: string | null;
  relationshipTypes: MemberRelationshipType[];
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
  member_type: "insured" as "insured" | "contact" | "entity",
  relationship: null as string | null,
  is_primary: false,
});

watch(
  () => props.visible,
  (visibleNow) => {
    if (visibleNow && props.member) {
      form.value = {
        member_type: props.member.member_type,
        relationship: props.member.relationship,
        is_primary: props.member.is_primary,
      };
    }
  },
);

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

async function save() {
  if (!props.member) return;
  const accountVersion = props.member.account_version;
  if (accountVersion == null) {
    toast.add({
      severity: "error",
      summary: "Account version unavailable",
      detail: "Reload the account before changing this member's role.",
      life: 4000,
    });
    return;
  }
  saving.value = true;
  try {
    const result = await membersApi.updateOnAccount(props.customerCode, props.member.id, {
      member_type: form.value.member_type,
      relationship: form.value.member_type === "entity" ? null : form.value.relationship || null,
      is_primary: form.value.member_type === "entity" ? false : form.value.is_primary,
    }, {
      account_version: accountVersion,
    });
    toast.add({ severity: "success", summary: "Saved", detail: "Role updated", life: 2500 });
    emit("saved", result);
    visibleModel.value = false;
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to update role", life: 3000 });
  } finally {
    saving.value = false;
  }
}
</script>
