<template>
  <Dialog
    v-model:visible="visible"
    :header="isNew ? 'New Client' : `Edit Client — ${initialData?.customer_code}`"
    :style="{ width: '680px' }"
    :modal="true"
    @hide="onHide"
  >
    <div class="space-y-5 pt-1">
      <!-- Customer type toggle -->
      <div class="flex gap-3">
        <div
          v-for="t in ['personal', 'commercial'] as const"
          :key="t"
          class="flex-1 border rounded-lg p-3 cursor-pointer transition-colors"
          :class="
            form.customer_type === t
              ? 'border-primary bg-primary/5 text-primary'
              : 'border-surface-200 text-surface-500 hover:border-surface-300'
          "
          @click="form.customer_type = t"
        >
          <i :class="['pi mr-2', t === 'personal' ? 'pi-user' : 'pi-building']" />
          <span class="capitalize font-medium text-sm">{{ t }}</span>
        </div>
      </div>

      <!-- Customer code (new client only) -->
      <div v-if="isNew">
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Customer Code <span class="text-red-500">*</span>
          <span class="ml-1 font-normal normal-case text-surface-400">(6 digits)</span>
        </label>
        <InputText
          v-model="form.customer_code"
          placeholder="123456"
          class="w-full"
          size="small"
          maxlength="6"
        />
        <p v-if="codeError" class="text-xs text-red-500 mt-1 m-0">{{ codeError }}</p>
      </div>

      <!-- ── NEW CLIENT: member-based person entry ─────────────────────── -->
      <template v-if="isNew">
        <!-- Personal: primary person + optional second person -->
        <template v-if="form.customer_type === 'personal'">
          <!-- Primary person -->
          <div class="rounded-lg border border-surface-200 p-3 space-y-3">
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
              Primary Insured
            </p>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >First Name <span class="text-red-500">*</span></label
                >
                <InputText v-model="member1.first_name" class="w-full" size="small" />
              </div>
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Last Name</label
                >
                <InputText v-model="member1.last_name" class="w-full" size="small" />
              </div>
            </div>
            <div>
              <label
                class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Date of Birth</label
              >
              <DatePicker
                v-model="member1.dob"
                dateFormat="yy-mm-dd"
                class="w-full"
                size="small"
                showButtonBar
              />
            </div>
          </div>

          <!-- Second person toggle -->
          <div v-if="!showMember2" class="flex">
            <Button
              label="Add Second Person"
              icon="pi pi-plus"
              text
              size="small"
              severity="secondary"
              @click="showMember2 = true"
            />
          </div>

          <div v-else class="rounded-lg border border-surface-200 p-3 space-y-3">
            <div class="flex items-center justify-between">
              <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                Second Person
              </p>
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="secondary"
                @click="
                  showMember2 = false;
                  resetMember2();
                "
              />
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >First Name</label
                >
                <InputText v-model="member2.first_name" class="w-full" size="small" />
              </div>
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Last Name</label
                >
                <InputText v-model="member2.last_name" class="w-full" size="small" />
              </div>
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Date of Birth</label
                >
                <DatePicker
                  v-model="member2.dob"
                  dateFormat="yy-mm-dd"
                  class="w-full"
                  size="small"
                  showButtonBar
                />
              </div>
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Relationship</label
                >
                <Select
                  v-model="member2.relationship"
                  :options="secondPersonRelationships"
                  optionLabel="label"
                  optionValue="value"
                  class="w-full"
                  size="small"
                />
              </div>
            </div>
          </div>
        </template>

        <!-- Commercial: company + optional primary contact -->
        <template v-else>
          <div>
            <label
              class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >
              Company Name <span class="text-red-500">*</span>
            </label>
            <InputText v-model="form.company_name" class="w-full" size="small" />
          </div>

          <div class="rounded-lg border border-surface-200 p-3 space-y-3">
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
              Additional Person
              <span class="font-normal text-surface-400 normal-case">(optional)</span>
            </p>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >First Name</label
                >
                <InputText v-model="member1.first_name" class="w-full" size="small" />
              </div>
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Last Name</label
                >
                <InputText v-model="member1.last_name" class="w-full" size="small" />
              </div>
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Type</label
                >
                <div class="flex gap-2">
                  <div
                    v-for="t in ['insured', 'contact'] as const"
                    :key="t"
                    class="flex-1 border rounded-lg px-3 py-1.5 cursor-pointer text-center transition-colors"
                    :class="
                      member1.member_type === t
                        ? 'border-primary bg-primary/5 text-primary'
                        : 'border-surface-200 text-surface-500 hover:border-surface-300'
                    "
                    @click="member1.member_type = t"
                  >
                    <span class="capitalize text-xs font-medium">{{ t }}</span>
                  </div>
                </div>
              </div>
              <div>
                <label
                  class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Role</label
                >
                <Select
                  v-model="member1.relationship"
                  :options="commercialRoles"
                  optionLabel="label"
                  optionValue="value"
                  placeholder="Select…"
                  class="w-full"
                  size="small"
                  showClear
                />
              </div>
            </div>
          </div>
        </template>
      </template>

      <!-- ── EDIT CLIENT: name fields ── -->
      <template v-else>
        <template v-if="form.customer_type === 'personal'">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label
                class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >First Name</label
              >
              <InputText v-model="form.first_name" class="w-full" size="small" />
            </div>
            <div>
              <label
                class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Last Name</label
              >
              <InputText v-model="form.last_name" class="w-full" size="small" />
            </div>
          </div>
        </template>
        <template v-else>
          <div class="grid grid-cols-2 gap-3">
            <div class="col-span-2">
              <label
                class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >
                Company Name <span class="text-red-500">*</span>
              </label>
              <InputText v-model="form.company_name" class="w-full" size="small" />
            </div>
            <div class="col-span-2">
              <label
                class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Contact Person</label
              >
              <InputText v-model="form.contact" class="w-full" size="small" />
            </div>
          </div>
        </template>
      </template>

      <!-- Phones -->
      <div>
        <div class="flex items-center justify-between mb-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Phone Numbers</label
          >
          <Button
            icon="pi pi-plus"
            label="Add"
            size="small"
            text
            severity="secondary"
            @click="addPhone"
          />
        </div>
        <div v-for="(p, i) in form.phones" :key="i" class="flex gap-2 mb-2">
          <Select v-model="p.type" :options="phoneTypes" class="w-28" size="small" />
          <InputText v-model="p.number" placeholder="Number" class="flex-1" size="small" />
          <Button
            icon="pi pi-times"
            size="small"
            text
            severity="danger"
            @click="form.phones.splice(i, 1)"
          />
        </div>
        <p v-if="!form.phones.length" class="text-sm text-surface-400 m-0">No phone numbers.</p>
      </div>

      <!-- Emails -->
      <div>
        <div class="flex items-center justify-between mb-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Email Addresses</label
          >
          <Button
            icon="pi pi-plus"
            label="Add"
            size="small"
            text
            severity="secondary"
            @click="addEmail"
          />
        </div>
        <div v-for="(e, i) in form.emails" :key="i" class="flex gap-2 mb-2">
          <Select v-model="e.type" :options="emailTypes" class="w-28" size="small" />
          <InputText
            v-model="e.email"
            placeholder="Email"
            type="email"
            class="flex-1"
            size="small"
          />
          <Button
            icon="pi pi-times"
            size="small"
            text
            severity="danger"
            @click="form.emails.splice(i, 1)"
          />
        </div>
        <p v-if="!form.emails.length" class="text-sm text-surface-400 m-0">No email addresses.</p>
      </div>

      <!-- Address -->
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2"
          >Address</label
        >
        <div class="space-y-2">
          <AddressAutocomplete
            v-model="form.address1"
            size="small"
            @address-selected="fillAddress"
          />
          <InputText
            v-model="form.address2"
            placeholder="Apt / Suite / Unit (optional)"
            class="w-full"
            size="small"
          />
          <div class="grid grid-cols-3 gap-2">
            <InputText v-model="form.city" placeholder="City" class="w-full" size="small" />
            <Select
              v-model="form.province"
              :options="provinces"
              placeholder="Province"
              class="w-full"
              size="small"
            />
            <InputText
              v-model="form.postal_code"
              placeholder="Postal Code"
              class="w-full"
              size="small"
            />
          </div>
        </div>
      </div>

      <!-- Notes -->
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2"
          >Notes</label
        >
        <Textarea
          v-model="form.notes"
          rows="3"
          class="w-full"
          size="small"
          placeholder="Internal notes about this client..."
        />
      </div>

      <!-- Active toggle -->
      <div class="flex items-center gap-3">
        <ToggleSwitch v-model="form.active" input-id="client-form-active" />
        <label for="client-form-active" class="text-sm text-surface-700 cursor-pointer"
          >Client is active</label
        >
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" @click="visible = false" />
      <Button
        :label="isNew ? 'Create Client' : 'Save Changes'"
        icon="pi pi-check"
        size="small"
        :loading="saving"
        @click="submit"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import ToggleSwitch from "primevue/toggleswitch";
import { useToast } from "primevue/usetoast";
import {
  clientsApi,
  type Client,
  type PhoneEntry,
  type EmailEntry,
  type AccountMember,
} from "@/services/clientsApi";
import AddressAutocomplete from "@/components/ui/AddressAutocomplete.vue";

// ─── Props / emits ───────────────────────────────────────────────────────────

const props = defineProps<{
  modelValue: boolean;
  initialData?: Client | null;
  entityMember?: AccountMember | null; // provided in edit mode for commercial
  primaryMember?: AccountMember | null; // primary insured provided in edit mode for personal
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "saved", client: Client): void;
}>();

// ─── State ───────────────────────────────────────────────────────────────────

const toast = useToast();
const saving = ref(false);
const codeError = ref("");
const isNew = ref(!props.initialData);

interface FormData {
  customer_code: string;
  customer_type: "personal" | "commercial";
  first_name: string;
  last_name: string;
  company_name: string;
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

interface MemberDraft {
  first_name: string;
  last_name: string;
  dob: Date | null;
  relationship: string | null;
  member_type: "insured" | "contact";
}

function blankMember(): MemberDraft {
  return { first_name: "", last_name: "", dob: null, relationship: null, member_type: "insured" };
}

const member1 = ref<MemberDraft>(blankMember());
const member2 = ref<MemberDraft>(blankMember());
const showMember2 = ref(false);

function resetMember2() {
  member2.value = blankMember();
}

// ─── Constants ───────────────────────────────────────────────────────────────

const phoneTypes = ["mobile", "home", "work", "fax", "primary", "other"];
const emailTypes = ["personal", "work", "primary", "other"];
const provinces = ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"];

const secondPersonRelationships = [
  { label: "Spouse / Partner", value: "spouse" },
  { label: "Dependent", value: "dependent" },
  { label: "Other", value: "other" },
];

const commercialRoles = [
  { label: "Owner / Principal", value: "owner" },
  { label: "Director", value: "director" },
  { label: "Accountant / Comptroller", value: "accountant" },
  { label: "Employee", value: "employee" },
  { label: "Other", value: "other" },
];

// ─── Form init ───────────────────────────────────────────────────────────────

function blankForm(): FormData {
  return {
    customer_code: "",
    customer_type: "personal",
    first_name: "",
    last_name: "",
    company_name: "",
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

function fromClient(c: Client): FormData {
  const em = props.entityMember; // entity member for commercial clients
  const pm = props.primaryMember; // primary insured for personal clients
  // Source member for contact info: entity for commercial, primary insured for personal
  const sm = c.customer_type === "commercial" ? em : pm;

  let phones: PhoneEntry[] = [];
  if (sm?.phones?.length) phones = JSON.parse(JSON.stringify(sm.phones)) as PhoneEntry[];
  else if (c.phones?.length) phones = JSON.parse(JSON.stringify(c.phones)) as PhoneEntry[];
  else if (c.phone?.trim()) phones = [{ type: "primary", number: c.phone.trim() }];

  let emails: EmailEntry[] = [];
  if (sm?.emails?.length) emails = JSON.parse(JSON.stringify(sm.emails)) as EmailEntry[];
  else if (c.emails?.length) emails = JSON.parse(JSON.stringify(c.emails)) as EmailEntry[];
  else if (c.email?.trim()) emails = [{ type: "primary", email: c.email.trim() }];

  // Address: prefer source member's primary address
  let address1 = c.address1 ?? c.address ?? "";
  let address2 = c.address2 ?? "";
  let city = c.city ?? "";
  let province = c.province ?? "ON";
  let postal_code = c.postal_code ?? "";
  if (sm?.addresses?.length) {
    const addr = sm.addresses.find((a) => a.is_primary) ?? sm.addresses[0]!;
    address1 = addr.address1;
    address2 = addr.address2 ?? "";
    city = addr.city;
    province = addr.province || "ON";
    postal_code = addr.postal_code;
  }

  return {
    customer_code: c.customer_code,
    customer_type: (c.customer_type as "personal" | "commercial") ?? "personal",
    // For personal clients, prefer primary member's name fields if available
    first_name: pm?.first_name ?? c.first_name ?? "",
    last_name: pm?.last_name ?? c.last_name ?? "",
    company_name: em?.company_name ?? c.company_name ?? "",
    contact: c.contact ?? "",
    phones,
    emails,
    address1,
    address2,
    city,
    province,
    postal_code,
    active: c.active ?? true,
    notes: sm?.notes ?? c.notes ?? "",
  };
}

const form = ref<FormData>(props.initialData ? fromClient(props.initialData) : blankForm());

watch(
  () => [props.modelValue, props.initialData] as const,
  ([open, data]) => {
    if (open) {
      isNew.value = !data;
      codeError.value = "";
      form.value = data ? fromClient(data) : blankForm();
      member1.value = blankMember();
      member2.value = blankMember();
      showMember2.value = false;
    }
  },
);

// ─── v-model passthrough ────────────────────────────────────────────────────

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
  },
);
watch(visible, (v) => {
  emit("update:modelValue", v);
});
function onHide() {
  emit("update:modelValue", false);
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function addPhone() {
  form.value.phones.push({ type: "mobile", number: "" });
}
function addEmail() {
  form.value.emails.push({ type: "personal", email: "" });
}

function buildDisplayName(f: FormData, m1: MemberDraft, m2: MemberDraft | null): string {
  if (f.customer_type === "commercial") return f.company_name.trim();

  // For new clients, derive name from member drafts
  if (isNew.value) {
    const ln1 = m1.last_name.trim();
    const fn1 = m1.first_name.trim();
    if (!fn1 && !ln1) return f.customer_code;
    let name = ln1 && fn1 ? `${ln1}, ${fn1}` : ln1 || fn1;
    if (m2 && (m2.first_name.trim() || m2.last_name.trim())) {
      const ln2 = m2.last_name.trim();
      const fn2 = m2.first_name.trim();
      if (ln2 && ln2 === ln1) {
        name += fn2 ? ` & ${fn2}` : "";
      } else {
        name += ln2 && fn2 ? ` & ${ln2}, ${fn2}` : ` & ${ln2 || fn2}`;
      }
    }
    return name;
  }

  // Edit mode: derive from primary person name fields
  const ln1 = f.last_name.trim();
  const fn1 = f.first_name.trim();
  if (!ln1 && !fn1) return "";
  return ln1 && fn1 ? `${ln1}, ${fn1}` : ln1 || fn1;
}

function fillAddress(d: { street: string; city: string; province: string; postalCode: string }) {
  form.value.address1 = d.street;
  form.value.city = d.city;
  form.value.province = d.province;
  form.value.postal_code = d.postalCode;
}

// ─── Submit ──────────────────────────────────────────────────────────────────

async function submit() {
  codeError.value = "";
  const f = form.value;

  if (isNew.value) {
    if (!/^\d{6}$/.test(f.customer_code)) {
      codeError.value = "Customer code must be exactly 6 digits.";
      return;
    }
    if (f.customer_type === "commercial" && !f.company_name.trim()) {
      toast.add({
        severity: "warn",
        summary: "Required",
        detail: "Company name is required.",
        life: 3500,
      });
      return;
    }
    if (f.customer_type === "personal" && !member1.value.first_name.trim()) {
      toast.add({
        severity: "warn",
        summary: "Required",
        detail: "Primary insured first name is required.",
        life: 3500,
      });
      return;
    }
  }

  saving.value = true;
  try {
    const m2 = showMember2.value ? member2.value : null;
    const displayName = buildDisplayName(f, member1.value, m2);

    const payload = {
      customer_code: f.customer_code,
      customer_type: f.customer_type,
      name: displayName || f.customer_code,
      // Name fields — write from member drafts on create, from form fields on edit
      first_name: isNew.value ? member1.value.first_name || null : f.first_name || null,
      last_name: isNew.value ? member1.value.last_name || null : f.last_name || null,
      first_name_2: isNew.value ? m2?.first_name || null : undefined,
      last_name_2: isNew.value ? m2?.last_name || null : undefined,
      company_name: f.company_name || null,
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
    } as Partial<Client> & { customer_code: string; phones: PhoneEntry[]; emails: EmailEntry[] };

    let saved: Client;
    if (isNew.value) {
      saved = await clientsApi.create(payload);

      // Create members after client
      const membersToCreate: Array<{
        draft: MemberDraft;
        isPrimary: boolean;
        relationship: string | null;
      }> = [];

      if (f.customer_type === "personal") {
        if (member1.value.first_name.trim()) {
          membersToCreate.push({ draft: member1.value, isPrimary: true, relationship: "primary" });
        }
        if (m2 && m2.first_name.trim()) {
          membersToCreate.push({
            draft: m2,
            isPrimary: false,
            relationship: m2.relationship ?? "spouse",
          });
        }
      } else {
        // Commercial: always create entity member; create contact person if name entered
        await clientsApi.createMember(saved.customer_code, {
          member_type: "entity",
          company_name: f.company_name.trim() || null,
          relationship: null,
          first_name: null,
          last_name: null,
          dob: null,
          phones: f.phones,
          emails: f.emails,
          addresses: f.address1.trim()
            ? [
                {
                  type: "mailing" as const,
                  is_primary: true,
                  address1: f.address1.trim(),
                  address2: f.address2.trim() || null,
                  city: f.city.trim(),
                  province: f.province,
                  postal_code: f.postal_code.trim(),
                },
              ]
            : [],
          is_primary: true,
          notes: f.notes.trim() || null,
        });
        if (member1.value.first_name.trim()) {
          await clientsApi.createMember(saved.customer_code, {
            member_type: member1.value.member_type,
            company_name: null,
            relationship: member1.value.relationship ?? "owner",
            first_name: member1.value.first_name.trim() || null,
            last_name: member1.value.last_name.trim() || null,
            dob: null,
            phones: [],
            emails: [],
            addresses: [],
            is_primary: false,
            notes: null,
          });
        }
      }

      for (const { draft, isPrimary, relationship } of membersToCreate) {
        await clientsApi.createMember(saved.customer_code, {
          member_type: "insured",
          company_name: null,
          relationship,
          first_name: draft.first_name.trim() || null,
          last_name: draft.last_name.trim() || null,
          dob: draft.dob ? draft.dob.toISOString().slice(0, 10) : null,
          // Primary insured owns the account-level phones/emails/address
          phones: isPrimary ? f.phones : [],
          emails: isPrimary ? f.emails : [],
          addresses:
            isPrimary && f.address1.trim()
              ? [
                  {
                    type: "mailing" as const,
                    is_primary: true,
                    address1: f.address1.trim(),
                    address2: f.address2.trim() || null,
                    city: f.city.trim(),
                    province: f.province,
                    postal_code: f.postal_code.trim(),
                  },
                ]
              : [],
          is_primary: isPrimary,
          notes: isPrimary ? f.notes.trim() || null : null,
        });
      }
    } else {
      saved = await clientsApi.update(f.customer_code, payload);
      // For personal: keep primary insured member in sync with name/phones/emails/address
      if (f.customer_type === "personal" && props.primaryMember) {
        await clientsApi.updateMember(f.customer_code, props.primaryMember.id, {
          first_name: f.first_name.trim() || null,
          last_name: f.last_name.trim() || null,
          phones: f.phones,
          emails: f.emails,
          addresses: f.address1.trim()
            ? [
                {
                  type: "mailing" as const,
                  is_primary: true,
                  address1: f.address1.trim(),
                  address2: f.address2.trim() || null,
                  city: f.city.trim(),
                  province: f.province,
                  postal_code: f.postal_code.trim(),
                },
              ]
            : [],
        });
      }
      // For commercial: update entity member if it exists, otherwise create it (migration miss / legacy client)
      if (f.customer_type === "commercial") {
        const entityPayload = {
          member_type: "entity" as const,
          company_name: f.company_name.trim() || null,
          relationship: null,
          first_name: null,
          last_name: null,
          dob: null,
          phones: f.phones,
          emails: f.emails,
          addresses: f.address1.trim()
            ? [
                {
                  type: "mailing" as const,
                  is_primary: true,
                  address1: f.address1.trim(),
                  address2: f.address2.trim() || null,
                  city: f.city.trim(),
                  province: f.province,
                  postal_code: f.postal_code.trim(),
                },
              ]
            : [],
          is_primary: true,
          notes: f.notes.trim() || null,
        };
        if (props.entityMember) {
          await clientsApi.updateMember(f.customer_code, props.entityMember.id, entityPayload);
        } else {
          await clientsApi.createMember(f.customer_code, entityPayload);
        }
      }
    }

    visible.value = false;
    toast.add({
      severity: "success",
      summary: isNew.value ? "Client Created" : "Saved",
      detail: isNew.value
        ? `Client ${saved.customer_code} created.`
        : "Client updated successfully.",
      life: 3000,
    });
    emit("saved", saved);
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    const msg =
      detail?.error ?? (isNew.value ? "Failed to create client." : "Failed to save client.");
    const sub = detail?.message;
    toast.add({
      severity: "error",
      summary: "Error",
      detail: sub ? `${msg}: ${sub}` : msg,
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
}
</script>
