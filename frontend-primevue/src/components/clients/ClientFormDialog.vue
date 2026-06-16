<template>
  <Dialog
    v-model:visible="visible"
    :header="stepHeader"
    :style="{ width: 'min(96vw, 680px)' }"
    :modal="true"
    @hide="onHide"
  >
    <!-- Step indicator -->
    <div class="flex items-center gap-2 mb-5">
      <template v-for="(label, i) in ['Type', 'Member', 'Account']" :key="i">
        <div class="flex items-center gap-1.5">
          <div
            class="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold transition-colors"
            :class="
              step > i + 1
                ? 'bg-primary text-white'
                : step === i + 1
                  ? 'bg-primary text-white'
                  : 'bg-surface-100 text-surface-400'
            "
          >
            <i v-if="step > i + 1" class="pi pi-check text-xs" />
            <span v-else>{{ i + 1 }}</span>
          </div>
          <span
            class="text-xs font-medium"
            :class="step === i + 1 ? 'text-surface-900' : 'text-surface-400'"
          >{{ label }}</span>
        </div>
        <div v-if="i < 2" class="flex-1 h-px bg-surface-200" />
      </template>
    </div>

    <!-- STEP 1 - Account type -->
    <div v-if="step === 1" class="space-y-4">
      <p class="text-sm text-surface-500 m-0">What type of account is this?</p>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div
          v-for="t in (['personal', 'commercial'] as const)"
          :key="t"
          class="border rounded-xl p-5 cursor-pointer transition-all"
          :class="
            form.customer_type === t
              ? 'border-primary bg-primary/5 shadow-sm'
              : 'border-surface-200 hover:border-surface-300'
          "
          @click="form.customer_type = t"
        >
          <i
            :class="[
              'pi text-2xl block mb-2',
              t === 'personal' ? 'pi-user' : 'pi-building',
              form.customer_type === t ? 'text-primary' : 'text-surface-400',
            ]"
          />
          <p class="text-sm font-semibold m-0 capitalize" :class="form.customer_type === t ? 'text-primary' : 'text-surface-700'">
            {{ t }}
          </p>
          <p class="text-xs text-surface-400 m-0 mt-0.5">
            <template v-if="t === 'personal'">Individual / family</template>
            <template v-else>Business / corporation</template>
          </p>
        </div>
      </div>
    </div>

    <!-- STEP 2 - Member -->
    <div v-else-if="step === 2" class="space-y-4">

      <!-- Commercial entity name -->
      <div v-if="form.customer_type === 'commercial'" class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Company / Entity Name <span class="text-red-500">*</span>
        </label>
        <InputText v-model="entityName" class="w-full" placeholder="ABC Corp Ltd." />
      </div>

      <!-- Search vs create toggle -->
      <div v-if="form.customer_type !== 'commercial'" class="flex items-center gap-2 rounded-lg border border-surface-200 p-1">
        <button
          v-for="m in ['search', 'new'] as const"
          :key="m"
          class="flex-1 py-2 rounded-md text-sm font-medium transition-colors"
          :class="memberMode === m ? 'bg-primary text-white shadow-sm' : 'text-surface-500 hover:text-surface-700'"
          @click="memberMode = m"
        >
          <i :class="['pi mr-1.5', m === 'search' ? 'pi-search' : 'pi-user-plus']" />
          {{ m === 'search' ? 'Find existing member' : 'Create new member' }}
        </button>
      </div>

      <!-- SEARCH panel -->
      <div v-if="memberMode === 'search' && form.customer_type !== 'commercial'" class="space-y-3">
        <div class="flex gap-2">
          <InputText
            v-model="searchQuery"
            placeholder="Search by name, phone or email..."
            class="flex-1"
            @keyup.enter="runSearch"
          />
          <Button icon="pi pi-search" :loading="searchLoading" @click="runSearch" />
        </div>

        <div v-if="searchResults.length" class="space-y-1 max-h-64 overflow-y-auto pr-1">
          <div
            v-for="m in searchResults"
            :key="m.id"
            class="flex items-center justify-between rounded-lg border px-3 py-2.5 cursor-pointer transition-colors"
            :class="
              selectedExistingMember?.id === m.id
                ? 'border-primary bg-primary/5'
                : 'border-surface-200 hover:border-surface-300'
            "
            @click="selectExistingMember(m)"
          >
            <div class="min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0">
                {{ memberDisplayName(m) }}
              </p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">
                {{ m.client?.name ?? '' }}
                <span class="ml-1 capitalize">({{ m.client?.customer_type ?? '' }})</span>
                <span v-if="!m.client?.active" class="ml-1 text-orange-500">inactive account</span>
              </p>
            </div>
            <div class="flex items-center gap-2 ml-3 shrink-0">
              <Tag
                :value="m.member_type === 'insured' ? 'Insured' : 'Contact'"
                :severity="m.member_type === 'insured' ? 'info' : 'secondary'"
                class="text-xs!"
              />
              <i v-if="selectedExistingMember?.id === m.id" class="pi pi-check-circle text-primary" />
            </div>
          </div>
        </div>
        <p v-else-if="searchDone && !searchResults.length" class="text-sm text-surface-400 m-0 text-center py-3">
          No members found. Switch to "Create new member" to add them.
        </p>

        <div v-if="selectedExistingMember" class="rounded-lg bg-primary/5 border border-primary/20 px-3 py-2.5">
          <p class="text-xs font-semibold text-primary uppercase tracking-wider m-0">Selected</p>
          <p class="text-sm text-surface-900 m-0 mt-0.5">
            {{ memberDisplayName(selectedExistingMember) }}
            <span class="text-xs text-surface-400 ml-1">· from {{ selectedExistingMember.client?.name }}</span>
          </p>
          <p class="text-xs text-surface-400 m-0 mt-1">
            A new member record will be created on this account using their existing data.
          </p>
        </div>
      </div>

      <!-- CREATE NEW panel -->
      <div v-if="memberMode === 'new' || form.customer_type === 'commercial'" class="space-y-3">
        <div v-if="form.customer_type !== 'commercial'" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div class="space-y-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
              First Name <span class="text-red-500">*</span>
            </label>
            <InputText v-model="newMember.first_name" class="w-full" />
          </div>
          <div class="space-y-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name</label>
            <InputText v-model="newMember.last_name" class="w-full" />
          </div>
        </div>

        <div v-if="form.customer_type !== 'commercial'" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div class="space-y-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
            <DatePicker v-model="newMember.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
          </div>
          <div class="space-y-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Relationship</label>
            <Select
              v-model="newMember.relationship"
              :options="primaryRelationships"
              optionLabel="label"
              optionValue="value"
              placeholder="Select..."
              class="w-full"
              showClear
            />
          </div>
        </div>

        <!-- Second person -->
        <template v-if="form.customer_type !== 'commercial'">
          <div v-if="!showSecondPerson" class="pt-1">
            <Button
              label="Add second person (spouse / partner)"
              icon="pi pi-plus"
              text
              size="small"
              severity="secondary"
              @click="showSecondPerson = true"
            />
          </div>
          <div v-else class="rounded-lg border border-surface-200 p-3 space-y-3">
            <div class="flex items-center justify-between">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">Second Person</p>
              <Button icon="pi pi-times" text rounded size="small" severity="secondary" @click="showSecondPerson = false; resetSecond()" />
            </div>
            <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div class="space-y-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">First Name</label>
                <InputText v-model="secondMember.first_name" class="w-full" />
              </div>
              <div class="space-y-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name</label>
                <InputText v-model="secondMember.last_name" class="w-full" />
              </div>
            </div>
            <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div class="space-y-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
                <DatePicker v-model="secondMember.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
              </div>
              <div class="space-y-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Relationship</label>
                <Select
                  v-model="secondMember.relationship"
                  :options="secondPersonRelationships"
                  optionLabel="label"
                  optionValue="value"
                  class="w-full"
                />
              </div>
            </div>
          </div>
        </template>

        <!-- Google Contact option -->
        <div v-if="form.customer_type !== 'commercial'" class="rounded-lg border border-surface-100 bg-surface-50 p-3 space-y-2">
          <div class="flex items-center gap-2">
            <ToggleSwitch v-model="createGoogleContact" input-id="gc-toggle" />
            <label for="gc-toggle" class="text-sm text-surface-700 cursor-pointer flex items-center gap-1.5">
              <i class="pi pi-google text-primary text-xs" />
              Also create a Google Contact and link them
            </label>
          </div>
          <p v-if="createGoogleContact" class="text-xs text-surface-400 m-0">
            A Google Contact will be created and linked to this member after the account is saved.
          </p>
        </div>
      </div>
    </div>

    <!-- STEP 3 - Account details -->
    <div v-else-if="step === 3" class="space-y-4">
      <div class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Customer Code
        </label>
        <div class="flex gap-2">
          <InputText v-model="form.customer_code" placeholder="123456" class="flex-1 font-mono" maxlength="6" />
          <Button
            icon="pi pi-refresh"
            severity="secondary"
            :loading="codeLoading"
            v-tooltip.top="'Generate a new code'"
            @click="fetchCode"
          />
        </div>
        <p v-if="codeError" class="text-xs text-red-500 mt-1 m-0">{{ codeError }}</p>
      </div>

      <div class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Address</label>
        <AddressAutocomplete v-model="form.address1" @address-selected="fillAddress" />
        <InputText v-model="form.address2" placeholder="Apt / Suite (optional)" class="w-full mt-2" />
        <div class="grid grid-cols-1 gap-2 sm:grid-cols-3 mt-2">
          <InputText v-model="form.city" placeholder="City" class="w-full" />
          <Select v-model="form.province" :options="provinces" placeholder="Province" class="w-full" />
          <InputText v-model="form.postal_code" placeholder="Postal Code" class="w-full" />
        </div>
      </div>

      <div class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Phone Numbers</label>
        <div v-for="(p, i) in form.phones" :key="i" class="flex gap-2 mb-2">
          <Select v-model="p.type" :options="phoneTypes" class="w-28" />
          <InputText v-model="p.number" placeholder="Number" class="flex-1" />
          <Button icon="pi pi-times" text severity="danger" size="small" @click="form.phones.splice(i, 1)" />
        </div>
        <Button icon="pi pi-plus" label="Add phone" text size="small" severity="secondary" @click="addPhone" />
      </div>

      <div class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Email Addresses</label>
        <div v-for="(e, i) in form.emails" :key="i" class="flex gap-2 mb-2">
          <Select v-model="e.type" :options="emailTypes" class="w-28" />
          <InputText v-model="e.email" placeholder="Email" type="email" class="flex-1" />
          <Button icon="pi pi-times" text severity="danger" size="small" @click="form.emails.splice(i, 1)" />
        </div>
        <Button icon="pi pi-plus" label="Add email" text size="small" severity="secondary" @click="addEmail" />
      </div>

      <div class="space-y-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <Textarea v-model="form.notes" rows="2" class="w-full" placeholder="Internal notes..." />
      </div>

      <div class="flex items-center gap-3">
        <ToggleSwitch v-model="form.active" input-id="client-form-active" />
        <label for="client-form-active" class="text-sm text-surface-700 cursor-pointer">Client is active</label>
      </div>
    </div>

    <!-- Footer -->
    <template #footer>
      <Button
        v-if="step > 1"
        label="Back"
        icon="pi pi-arrow-left"
        severity="secondary"
        size="small"
        :disabled="saving"
        @click="step--"
      />
      <Button
        v-if="step < 3"
        label="Next"
        icon="pi pi-arrow-right"
        icon-pos="right"
        size="small"
        :disabled="!canAdvance"
        @click="advance"
      />
      <Button
        v-else
        label="Create Account"
        icon="pi pi-check"
        size="small"
        :loading="saving"
        @click="submit"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import ToggleSwitch from "primevue/toggleswitch";
import Tag from "primevue/tag";
import { useToast } from "primevue/usetoast";
import { clientsApi, type Client, type AccountMember, type PhoneEntry, type EmailEntry } from "@/services/clientsApi";
import { googleContactsApi } from "@/services/googleContactsApi";
import AddressAutocomplete from "@/components/ui/AddressAutocomplete.vue";

const props = defineProps<{
  modelValue: boolean;
  initialData?: Client | null;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "saved", client: Client): void;
}>();

const toast = useToast();
const saving = ref(false);
const step = ref(1);
const codeError = ref("");
const codeLoading = ref(false);

// Step 1 - form
interface FormData {
  customer_code: string;
  customer_type: "personal" | "commercial";
  contact: string;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  address1: string;
  address2: string;
  city: string;
  province: string;
  postal_code: string;
  active: boolean;
  notes: string;
}
function blankForm(): FormData {
  return {
    customer_code: "",
    customer_type: "personal",
    contact: "",
    phones: [],
    emails: [],
    address1: "",
    address2: "",
    city: "",
    province: "ON",
    postal_code: "",
    active: true,
    notes: "",
  };
}
const form = ref<FormData>(blankForm());
const entityName = ref("");

// Step 2 - member
type MemberMode = "search" | "new";
const memberMode = ref<MemberMode>("search");

type MemberWithClient = AccountMember & {
  client: { customer_code: string; name: string; customer_type: string | null; active: boolean } | null;
};

const searchQuery = ref("");
const searchLoading = ref(false);
const searchResults = ref<MemberWithClient[]>([]);
const searchDone = ref(false);
const selectedExistingMember = ref<MemberWithClient | null>(null);

interface MemberDraft {
  first_name: string;
  last_name: string;
  dob: Date | null;
  relationship: string | null;
}
function blankDraft(): MemberDraft {
  return { first_name: "", last_name: "", dob: null, relationship: null };
}
const newMember = ref<MemberDraft>(blankDraft());
const secondMember = ref<MemberDraft>(blankDraft());
const showSecondPerson = ref(false);
const createGoogleContact = ref(false);

const primaryRelationships = [
  { label: "Self", value: "self" },
  { label: "Primary Insured", value: "primary" },
];
const secondPersonRelationships = [
  { label: "Spouse / Partner", value: "spouse" },
  { label: "Dependent", value: "dependent" },
  { label: "Other", value: "other" },
];
const phoneTypes = ["mobile", "home", "work", "fax", "primary", "other"];
const emailTypes = ["personal", "work", "primary", "other"];
const provinces = ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"];

// Computed
const stepHeader = computed(() => {
  if (step.value === 1) return "New Account — Account Type";
  if (step.value === 2) return "New Account — Primary Member";
  return "New Account — Account Details";
});

const canAdvance = computed(() => {
  if (step.value === 1) return true;
  if (step.value === 2) {
    if (form.value.customer_type === "commercial") return entityName.value.trim().length > 0;
    if (memberMode.value === "search") return selectedExistingMember.value !== null;
    return newMember.value.first_name.trim().length > 0;
  }
  return true;
});

// Helpers
function memberDisplayName(m: AccountMember): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  const parts = [m.first_name, m.last_name].filter(Boolean);
  return parts.join(" ") || "(unnamed)";
}

async function runSearch() {
  if (searchQuery.value.trim().length < 2) return;
  searchLoading.value = true;
  searchDone.value = false;
  try {
    searchResults.value = await clientsApi.searchMembers({ q: searchQuery.value.trim(), type: "insured", limit: 20 });
  } catch {
    toast.add({ severity: "error", summary: "Search failed", detail: "Could not search members.", life: 3000 });
  } finally {
    searchLoading.value = false;
    searchDone.value = true;
  }
}

function selectExistingMember(m: MemberWithClient) {
  selectedExistingMember.value = selectedExistingMember.value?.id === m.id ? null : m;
}

async function advance() {
  if (step.value === 1 && form.value.customer_type !== "personal") {
    memberMode.value = "new";
  }
  step.value++;
  if (step.value === 3 && !form.value.customer_code) {
    await fetchCode();
  }
}

async function fetchCode() {
  codeLoading.value = true;
  codeError.value = "";
  try {
    form.value.customer_code = await clientsApi.generateCode();
  } catch {
    toast.add({ severity: "warn", summary: "Code", detail: "Could not auto-generate code. Enter one manually.", life: 3000 });
  } finally {
    codeLoading.value = false;
  }
}

function resetSecond() {
  secondMember.value = blankDraft();
}

function fillAddress(d: { street: string; city: string; province: string; postalCode: string }) {
  form.value.address1 = d.street;
  form.value.city = d.city;
  form.value.province = d.province;
  form.value.postal_code = d.postalCode;
}

function addPhone() { form.value.phones.push({ type: "mobile", number: "" }); }
function addEmail() { form.value.emails.push({ type: "personal", email: "" }); }

// v-model passthrough
const visible = ref(props.modelValue);
watch(() => props.modelValue, (v) => { visible.value = v; });
watch(visible, (v) => { emit("update:modelValue", v); });
watch(() => props.modelValue, (open) => {
  if (open) {
    step.value = 1;
    codeError.value = "";
    form.value = blankForm();
    entityName.value = "";
    memberMode.value = "search";
    searchQuery.value = "";
    searchResults.value = [];
    searchDone.value = false;
    selectedExistingMember.value = null;
    newMember.value = blankDraft();
    secondMember.value = blankDraft();
    showSecondPerson.value = false;
    createGoogleContact.value = false;
  }
});

function onHide() { emit("update:modelValue", false); }

// Submit
async function submit() {
  codeError.value = "";
  const f = form.value;

  if (!/^\d{6}$/.test(f.customer_code)) {
    codeError.value = "Customer code must be exactly 6 digits.";
    return;
  }

  saving.value = true;
  try {
    // Build display name
    let displayName: string;
    if (f.customer_type === "commercial") {
      displayName = entityName.value.trim();
    } else if (memberMode.value === "search" && selectedExistingMember.value) {
      displayName = memberDisplayName(selectedExistingMember.value);
    } else {
      const ln = newMember.value.last_name.trim();
      const fn = newMember.value.first_name.trim();
      displayName = ln ? `${ln}, ${fn}` : fn;
      if (showSecondPerson.value && (secondMember.value.first_name.trim() || secondMember.value.last_name.trim())) {
        const ln2 = secondMember.value.last_name.trim();
        const fn2 = secondMember.value.first_name.trim();
        if (ln2 && ln2 === ln) displayName += fn2 ? ` & ${fn2}` : "";
        else displayName += ln2 && fn2 ? ` & ${ln2}, ${fn2}` : ` & ${ln2 || fn2}`;
      }
    }

    // 1. Create Client record
    const saved = await clientsApi.create({
      customer_code: f.customer_code,
      customer_type: f.customer_type,
      name: displayName || f.customer_code,
      contact: f.contact || null,
      phones: f.phones,
      emails: f.emails,
      address: f.address1 || null,
      address1: f.address1 || null,
      address2: f.address2 || null,
      city: f.city || null,
      province: f.province || null,
      postal_code: f.postal_code || null,
      notes: f.notes || null,
      active: f.active,
    } as Parameters<typeof clientsApi.create>[0]);

    const addressEntry = f.address1.trim() ? [{
      type: "mailing" as const,
      is_primary: true,
      address1: f.address1.trim(),
      address2: f.address2.trim() || null,
      city: f.city.trim(),
      province: f.province,
      postal_code: f.postal_code.trim(),
    }] : [];

    // 2. Create member(s)
    if (f.customer_type === "commercial") {
      await clientsApi.createMember(saved.customer_code, {
        member_type: "entity",
        company_name: entityName.value.trim() || null,
        relationship: null,
        first_name: null,
        last_name: null,
        dob: null,
        phones: f.phones,
        emails: f.emails,
        addresses: addressEntry,
        is_primary: true,
        notes: f.notes.trim() || null,
      });
    } else if (memberMode.value === "search" && selectedExistingMember.value) {
      const src = selectedExistingMember.value;
      await clientsApi.createMember(saved.customer_code, {
        member_type: "insured",
        company_name: null,
        relationship: src.relationship ?? null,
        first_name: src.first_name ?? null,
        last_name: src.last_name ?? null,
        dob: src.dob ? String(src.dob) : null,
        phones: src.phones ?? [],
        emails: src.emails ?? [],
        addresses: src.addresses ?? [],
        is_primary: true,
        notes: src.notes ?? null,
      });
    } else {
      // New primary insured
      const primaryMember = await clientsApi.createMember(saved.customer_code, {
        member_type: "insured",
        company_name: null,
        relationship: newMember.value.relationship ?? "primary",
        first_name: newMember.value.first_name.trim() || null,
        last_name: newMember.value.last_name.trim() || null,
        dob: newMember.value.dob ? (newMember.value.dob as Date).toISOString().slice(0, 10) : null,
        phones: f.phones,
        emails: f.emails,
        addresses: addressEntry,
        is_primary: true,
        notes: f.notes.trim() || null,
      });

      // Optionally create Google Contact and link
      if (createGoogleContact.value) {
        try {
          await googleContactsApi.createAndLink({
            member_id: primaryMember.id,
            given_name: newMember.value.first_name.trim() || null,
            family_name: newMember.value.last_name.trim() || null,
            phones: f.phones.map((p) => ({ value: p.number, type: p.type })),
            emails: f.emails.map((e) => ({ value: e.email, type: e.type })),
          });
        } catch {
          toast.add({
            severity: "warn",
            summary: "Google Contact",
            detail: "Member created, but Google Contact could not be created. You can link it from the member card.",
            life: 5000,
          });
        }
      }

      // Second person
      if (showSecondPerson.value && secondMember.value.first_name.trim()) {
        await clientsApi.createMember(saved.customer_code, {
          member_type: "insured",
          company_name: null,
          relationship: secondMember.value.relationship ?? "spouse",
          first_name: secondMember.value.first_name.trim() || null,
          last_name: secondMember.value.last_name.trim() || null,
          dob: secondMember.value.dob ? (secondMember.value.dob as Date).toISOString().slice(0, 10) : null,
          phones: [],
          emails: [],
          addresses: [],
          is_primary: false,
          notes: null,
        });
      }
    }

    visible.value = false;
    toast.add({ severity: "success", summary: "Account Created", detail: `${saved.customer_code} - ${saved.name}`, life: 3000 });
    emit("saved", saved);
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data;
    const msg = detail?.error ?? "Failed to create account.";
    const sub = detail?.message;
    toast.add({ severity: "error", summary: "Error", detail: sub ? `${msg}: ${sub}` : msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}
</script>
