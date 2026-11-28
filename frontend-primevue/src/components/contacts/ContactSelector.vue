<template>
  <div class="relative">
    <!-- Search input row -->
    <div class="flex gap-2">
      <div class="relative flex-1">
        <InputText
          v-model="query"
          :placeholder="placeholder"
          class="w-full pr-8"
          size="small"
          autocomplete="off"
          @input="onInput"
          @focus="onFocus"
          @keydown.escape="closeSuggestions"
          @keydown.down.prevent="moveDown"
          @keydown.up.prevent="moveUp"
          @keydown.enter.prevent="selectHighlighted"
        />
        <button
          v-if="modelValue"
          class="absolute right-2 top-1/2 -translate-y-1/2 text-surface-400 hover:text-surface-700 transition-colors"
          type="button"
          @click="clear"
        >
          <i class="pi pi-times text-xs" />
        </button>
        <i
          v-else-if="loading"
          class="pi pi-spin pi-spinner absolute right-2 top-1/2 -translate-y-1/2 text-surface-400 text-xs"
        />
      </div>
      <Button
        v-tooltip.top="'Add new contact'"
        icon="pi pi-plus"
        severity="secondary"
        size="small"
        :outlined="true"
        @click="openNewForm"
      />
    </div>

    <div
      v-if="modelValue && showFullAddress"
      class="mt-1.5 flex items-start gap-2 rounded border border-surface-200 bg-surface-50 px-3 py-2 text-sm"
      aria-live="polite"
    >
      <i class="pi pi-check-circle mt-0.5 shrink-0 text-emerald-700" aria-hidden="true" />
      <div class="min-w-0 [overflow-wrap:anywhere]">
        <p class="m-0 font-semibold text-surface-900">{{ modelValue.name }}</p>
        <p v-for="(line, index) in addressLines" :key="index" class="m-0 text-surface-700">
          {{ line }}
        </p>
        <p v-if="!addressLines.length" class="m-0 text-surface-700">No address on file</p>
      </div>
    </div>
    <div
      v-else-if="modelValue"
      class="mt-1.5 flex items-center gap-1.5 rounded-[2px] border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300"
    >
      <i class="pi pi-check-circle text-emerald-600 dark:text-emerald-400" />
      <span class="font-semibold">{{ modelValue.name }}</span>
      <span v-if="modelValue.city" class="text-emerald-600 dark:text-emerald-400"
        >· {{ modelValue.city }}</span
      >
    </div>

    <!-- Suggestions dropdown -->
    <div
      v-if="showSuggestions && suggestions.length > 0"
      class="absolute z-50 mt-1 w-full bg-surface-0 border border-surface-200 rounded-[2px] shadow-lg overflow-hidden"
    >
      <ul class="max-h-48 overflow-y-auto py-1">
        <li
          v-for="(contact, i) in suggestions"
          :key="contact.id"
          class="px-3 py-2 cursor-pointer transition-colors"
          :class="highlighted === i ? 'bg-primary/[0.08]' : 'hover:bg-surface-50'"
          @mousedown.prevent="selectContact(contact)"
        >
          <p class="m-0 text-sm font-semibold text-surface-900">{{ contact.name }}</p>
          <p class="m-0 text-xs text-surface-500">
            {{
              [contact.address1, contact.city, contact.province].filter(Boolean).join(", ") ||
              "No address on file"
            }}
          </p>
        </li>
      </ul>
    </div>

    <!-- No results hint -->
    <div
      v-else-if="showSuggestions && query.length >= 2 && !loading"
      class="absolute z-50 mt-1 w-full bg-surface-0 border border-surface-200 rounded-[2px] shadow-lg px-3 py-2.5"
    >
      <p class="m-0 text-sm text-surface-500">No contacts found for "{{ query }}".</p>
      <button
        class="mt-1.5 text-xs text-primary font-semibold hover:underline"
        type="button"
        @click="openNewForm"
      >
        + Create "{{ query }}" as a new contact
      </button>
    </div>
  </div>

  <!-- New Contact inline form dialog -->
  <Dialog
    v-model:visible="showNewForm"
    header="New Contact"
    :style="{ width: '480px', maxWidth: '96vw' }"
    modal
    @hide="resetNewForm"
  >
    <div class="space-y-4 p-1">
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Name <span class="text-red-500">*</span>
        </label>
        <InputText
          v-model="newContact.name"
          class="w-full"
          size="small"
          placeholder="Full name or company name"
        />
      </div>

      <div class="grid grid-cols-2 gap-3">
        <div class="col-span-2">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Address
          </label>
          <InputText
            v-model="newContact.address1"
            class="w-full"
            size="small"
            placeholder="Street address"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            City
          </label>
          <InputText v-model="newContact.city" class="w-full" size="small" />
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Province
          </label>
          <InputText
            v-model="newContact.province"
            class="w-full"
            size="small"
            maxlength="2"
            placeholder="e.g. ON"
          />
        </div>
        <div class="col-span-2">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Postal Code
          </label>
          <InputText
            v-model="newContact.postal_code"
            class="w-full"
            size="small"
            placeholder="e.g. A1B 2C3"
          />
        </div>
      </div>

      <p v-if="newFormError" class="text-xs text-red-500 m-0 flex items-center gap-1">
        <i class="pi pi-exclamation-circle" />
        {{ newFormError }}
      </p>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          text
          @click="showNewForm = false"
        />
        <Button
          label="Create & Select"
          icon="pi pi-check"
          size="small"
          :loading="savingNew"
          :disabled="!newContact.name.trim() || savingNew"
          @click="saveNewContact"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import InputText from "primevue/inputtext";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import { useToast } from "primevue/usetoast";
import { additionalInterestsApi, type AdditionalInterest } from "@/services/contactsApi";
import { api } from "@/services/api";

// ─── Props / Emits ────────────────────────────────────────────────────────────

interface Props {
  placeholder?: string;
  showFullAddress?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
  placeholder: "Search contacts...",
});

const modelValue = defineModel<AdditionalInterest | null>({ default: null });
const addressLines = computed(() => {
  const contact = modelValue.value;
  if (!contact) return [];
  const region = [contact.province?.trim(), contact.postal_code?.trim()].filter(Boolean).join(" ");
  const locality = [contact.city?.trim(), region].filter(Boolean).join(", ");
  return [contact.address1?.trim(), contact.address2?.trim(), locality].filter(Boolean);
});

// ─── State ────────────────────────────────────────────────────────────────────

const toast = useToast();
const query = ref("");
const suggestions = ref<AdditionalInterest[]>([]);
const showSuggestions = ref(false);
const loading = ref(false);
const highlighted = ref(-1);

// New contact form
const showNewForm = ref(false);
const savingNew = ref(false);
const newFormError = ref("");
const newContact = ref({
  name: "",
  address1: "",
  address2: "",
  city: "",
  province: "",
  postal_code: "",
});

// Debounce timer
let searchTimer: ReturnType<typeof setTimeout> | null = null;

// ─── Watchers ────────────────────────────────────────────────────────────────

watch(modelValue, (val) => {
  if (val) {
    query.value = val.name;
  }
});

// ─── Methods ─────────────────────────────────────────────────────────────────

function onInput() {
  // Clear selection when user types after selecting
  if (modelValue.value && query.value !== modelValue.value.name) {
    modelValue.value = null;
  }

  if (searchTimer) clearTimeout(searchTimer);

  if (query.value.trim().length < 2) {
    suggestions.value = [];
    showSuggestions.value = false;
    return;
  }

  loading.value = true;
  searchTimer = setTimeout(async () => {
    try {
      const res = await api.get("/additional-interests", {
        params: { search: query.value.trim(), per_page: 20 },
      });
      const raw = (res.data as any).data ?? res.data;
      suggestions.value = Array.isArray(raw) ? raw : [];
      showSuggestions.value = true;
      highlighted.value = -1;
    } catch {
      suggestions.value = [];
    } finally {
      loading.value = false;
    }
  }, 300);
}

function onFocus() {
  if (suggestions.value.length > 0 && query.value.length >= 2) {
    showSuggestions.value = true;
  }
}

function closeSuggestions() {
  showSuggestions.value = false;
  highlighted.value = -1;
}

function moveDown() {
  if (!showSuggestions.value) return;
  highlighted.value = Math.min(highlighted.value + 1, suggestions.value.length - 1);
}

function moveUp() {
  if (!showSuggestions.value) return;
  highlighted.value = Math.max(highlighted.value - 1, 0);
}

function selectHighlighted() {
  if (highlighted.value >= 0 && suggestions.value[highlighted.value]) {
    selectContact(suggestions.value[highlighted.value]);
  }
}

function selectContact(contact: AdditionalInterest) {
  modelValue.value = contact;
  query.value = contact.name;
  showSuggestions.value = false;
  suggestions.value = [];
}

function clear() {
  modelValue.value = null;
  query.value = "";
  suggestions.value = [];
  showSuggestions.value = false;
}

function openNewForm() {
  // Pre-fill name from current query text
  newContact.value.name = query.value;
  showNewForm.value = true;
  showSuggestions.value = false;
}

async function saveNewContact() {
  if (!newContact.value.name.trim()) {
    newFormError.value = "Name is required.";
    return;
  }
  newFormError.value = "";
  savingNew.value = true;
  try {
    const created = await additionalInterestsApi.create({
      name: newContact.value.name.trim(),
      address1: newContact.value.address1.trim() || null,
      address2: newContact.value.address2.trim() || null,
      city: newContact.value.city.trim() || null,
      province: newContact.value.province.trim().toUpperCase() || null,
      postal_code: newContact.value.postal_code.trim() || null,
    });
    selectContact(created);
    showNewForm.value = false;
    toast.add({
      severity: "success",
      summary: "Created",
      detail: `${created.name} has been added.`,
      life: 3000,
    });
  } catch {
    newFormError.value = "Failed to create contact. Please try again.";
  } finally {
    savingNew.value = false;
  }
}

function resetNewForm() {
  newContact.value = {
    name: "",
    address1: "",
    address2: "",
    city: "",
    province: "",
    postal_code: "",
  };
  newFormError.value = "";
}
</script>
