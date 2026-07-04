<template>
  <div class="p-6 max-w-3xl mx-auto">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button icon="pi pi-arrow-left" text rounded @click="router.back()" />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">
          {{ isEdit ? "Edit Prospect" : "New Prospect" }}
        </h2>
        <p v-if="isEdit && prospect" class="text-sm text-surface-500 m-0 mt-0.5">
          {{ prospect.display_name }}
        </p>
      </div>
    </div>

    <div v-if="pageLoading" class="flex items-center justify-center py-20">
      <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
    </div>

    <template v-else>
      <!-- Won badge -->
      <div
        v-if="prospect?.converted_client_code"
        class="mb-5 p-4 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center gap-3"
      >
        <i class="pi pi-check-circle text-emerald-600 text-xl" />
        <div>
          <p class="text-sm font-semibold text-emerald-800 m-0">Converted to client</p>
          <RouterLink
            :to="`/clients/${prospect.converted_client_code}`"
            class="text-sm text-emerald-700 hover:underline"
          >
            View client {{ prospect.converted_client_code }}
          </RouterLink>
        </div>
      </div>

      <!-- Form -->
      <div class="space-y-5">
        <!-- Pipeline -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Pipeline</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 gap-4">
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Status</label
                >
                <Select
                  v-model="form.status"
                  :options="statusOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Source</label
                >
                <Select
                  v-model="form.source"
                  :options="sourceOptions"
                  option-label="label"
                  option-value="value"
                  placeholder="Select source"
                  show-clear
                  class="w-full"
                />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Follow-up Date</label
                >
                <DatePicker
                  v-model="followUpDate"
                  date-format="yy-mm-dd"
                  placeholder="YYYY-MM-DD"
                  class="w-full"
                />
              </div>
              <div class="col-span-2 flex items-center justify-between gap-3 rounded-lg border border-surface-200 bg-surface-50 px-3 py-2.5">
                <div>
                  <p class="text-sm font-semibold text-surface-900 m-0">Do Not Solicit</p>
                  <p class="text-xs text-surface-500 m-0">Excluded from all automated marketing emails</p>
                </div>
                <ToggleSwitch v-model="form.do_not_solicit" />
              </div>
            </div>
          </template>
        </Card>

        <!-- Identity -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Identity</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 gap-4">
              <div class="col-span-2">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Type</label
                >
                <div class="flex gap-4">
                  <label class="flex items-center gap-2 cursor-pointer text-sm text-surface-700">
                    <RadioButton
                      v-model="form.customer_type"
                      value="personal"
                      input-id="type_personal"
                    />
                    Personal
                  </label>
                  <label class="flex items-center gap-2 cursor-pointer text-sm text-surface-700">
                    <RadioButton
                      v-model="form.customer_type"
                      value="commercial"
                      input-id="type_commercial"
                    />
                    Commercial
                  </label>
                </div>
              </div>

              <template v-if="form.customer_type === 'personal'">
                <div>
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >First Name</label
                  >
                  <InputText v-model="form.first_name" class="w-full" placeholder="First name" />
                </div>
                <div>
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >Last Name</label
                  >
                  <InputText v-model="form.last_name" class="w-full" placeholder="Last name" />
                </div>
              </template>

              <template v-else>
                <div class="col-span-2">
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >Company Name</label
                  >
                  <InputText
                    v-model="form.company_name"
                    class="w-full"
                    placeholder="Company name"
                  />
                </div>
                <div>
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >Contact First Name</label
                  >
                  <InputText v-model="form.first_name" class="w-full" placeholder="First name" />
                </div>
                <div>
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >Contact Last Name</label
                  >
                  <InputText v-model="form.last_name" class="w-full" placeholder="Last name" />
                </div>
              </template>
            </div>
          </template>
        </Card>

        <!-- Contact -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Contact</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 gap-4">
              <!-- Phones -->
              <div class="col-span-2">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Phone Numbers</label
                >
                <div v-for="(ph, i) in form.phones" :key="i" class="flex gap-2 mb-2">
                  <Select
                    v-model="ph.type"
                    :options="phoneTypes"
                    option-label="label"
                    option-value="value"
                    class="w-32"
                  />
                  <InputText v-model="ph.number" class="flex-1" placeholder="Phone number" />
                  <Button
                    icon="pi pi-times"
                    text
                    rounded
                    severity="danger"
                    size="small"
                    @click="removePhone(i)"
                  />
                </div>
                <Button label="Add phone" icon="pi pi-plus" text size="small" @click="addPhone" />
              </div>

              <!-- Emails -->
              <div class="col-span-2">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Email Addresses</label
                >
                <div v-for="(em, i) in form.emails" :key="i" class="flex gap-2 mb-2">
                  <Select
                    v-model="em.type"
                    :options="emailTypes"
                    option-label="label"
                    option-value="value"
                    class="w-32"
                  />
                  <InputText
                    v-model="em.email"
                    class="flex-1"
                    placeholder="Email address"
                    type="email"
                  />
                  <Button
                    icon="pi pi-times"
                    text
                    rounded
                    severity="danger"
                    size="small"
                    @click="removeEmail(i)"
                  />
                </div>
                <Button label="Add email" icon="pi pi-plus" text size="small" @click="addEmail" />
              </div>
            </div>
          </template>
        </Card>

        <!-- Address -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Address</span
            >
          </template>
          <template #content>
            <div class="grid grid-cols-2 gap-4">
              <div class="col-span-2">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Street Address</label
                >
                <AddressAutocomplete v-model="form.address" @address-selected="fillAddress" />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >City</label
                >
                <InputText v-model="form.city" class="w-full" placeholder="City" />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Province</label
                >
                <Select
                  v-model="form.province"
                  :options="provinces"
                  option-label="label"
                  option-value="value"
                  placeholder="Province"
                  show-clear
                  class="w-full"
                />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Postal Code</label
                >
                <InputText v-model="form.postal_code" class="w-full" placeholder="A1A 1A1" />
              </div>
            </div>
          </template>
        </Card>

        <!-- Quotes -->
        <Card>
          <template #title>
            <div class="flex items-center justify-between w-full">
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Quotes</span>
              <Button label="Add Quote" icon="pi pi-plus" size="small" severity="secondary" outlined @click="openAddQuote" />
            </div>
          </template>
          <template #content>
            <div v-if="quotes.length === 0" class="text-center py-6 text-surface-400">
              <i class="pi pi-file-edit text-2xl mb-2 block opacity-40" />
              <p class="text-sm m-0">No quotes yet — click Add Quote to start.</p>
              <p v-if="!isEdit" class="text-xs text-surface-400 m-0 mt-1">
                Quotes will be saved when you create the prospect.
              </p>
            </div>
            <div v-else class="divide-y divide-surface-100">
              <div
                v-for="q in quotes"
                :key="q.id"
                class="flex items-start justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div class="min-w-0">
                  <div class="flex items-center gap-2 mb-0.5">
                    <Tag :value="q.lob.toUpperCase()" severity="secondary" class="!text-[10px] !py-0" />
                    <Tag
                      :value="q.status"
                      :severity="quoteStatusSeverity(q.status)"
                      class="!text-[10px] !py-0 capitalize"
                    />
                    <!-- Negative ID = pending local quote, not yet saved -->
                    <Tag
                      v-if="q.id < 0"
                      value="Pending"
                      severity="warn"
                      class="!text-[10px] !py-0"
                      v-tooltip.top="'Will be saved when prospect is created'"
                    />
                    <span v-if="q.x_date" class="text-xs text-surface-500">
                      X-date:
                      <span :class="daysUntil(q.x_date) !== null && daysUntil(q.x_date)! <= 30 ? 'text-orange-600 font-semibold' : 'text-surface-700'">
                        {{ q.x_date }} <span v-if="daysUntil(q.x_date) !== null">({{ daysUntil(q.x_date) }}d)</span>
                      </span>
                    </span>
                  </div>
                  <p class="text-sm text-surface-700 m-0">
                    <span v-if="q.current_insurer">{{ q.current_insurer }}</span>
                    <span v-if="q.current_premium" class="ml-2 text-surface-500">Current: ${{ q.current_premium.toFixed(2) }}</span>
                    <span v-if="q.quoted_premium" class="ml-2 font-semibold text-primary">Quoted: ${{ q.quoted_premium.toFixed(2) }}</span>
                  </p>
                  <p v-if="q.notes" class="text-xs text-surface-400 m-0 mt-0.5 line-clamp-1">{{ q.notes }}</p>
                </div>
                <div class="flex items-center gap-0.5 shrink-0">
                  <Button icon="pi pi-pencil" text rounded size="small" severity="secondary" v-tooltip.top="'Edit'" @click="editQuote(q)" />
                  <Button icon="pi pi-trash" text rounded size="small" severity="danger" v-tooltip.top="'Delete'" @click="deleteQuote(q)" />
                </div>
              </div>
            </div>
          </template>
        </Card>

        <!-- Notes -->
        <Card>
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Notes</span
            >
          </template>
          <template #content>
            <Textarea
              v-model="form.notes"
              rows="4"
              class="w-full"
              placeholder="Additional notes about this prospect…"
            />
          </template>
        </Card>
      </div>

      <!-- Convert button (top right) -->
      <div v-if="isEdit && !prospect?.converted_client_code" class="flex items-center justify-end gap-3 mt-6">
        <Button label="Cancel" severity="secondary" @click="router.back()" />
        <Button
          label="Convert to Client"
          icon="pi pi-user-check"
          severity="success"
          outlined
          @click="showConvertDialog = true"
        />
        <Button
          :label="isEdit ? 'Save Changes' : 'Create Prospect'"
          icon="pi pi-check"
          :loading="saving"
          @click="save"
        />
      </div>
      <div v-else class="flex items-center justify-end gap-3 mt-6">
        <Button label="Cancel" severity="secondary" @click="router.back()" />
        <Button
          :label="isEdit ? 'Save Changes' : 'Create Prospect'"
          icon="pi pi-check"
          :loading="saving"
          @click="save"
        />
      </div>
    </template>
  </div>

  <!-- Quote Dialog -->
  <ProspectQuoteDialog
    v-model="showQuoteDialog"
    :prospect-id="isEdit ? id! : null"
    :quote="editingQuote"
    @saved="onQuoteSaved"
  />

  <!-- Convert to Client Dialog -->
  <Dialog
    v-model:visible="showConvertDialog"
    header="Convert to Client"
    :style="{ width: '500px' }"
    modal
  >
    <div class="space-y-4">
      <p class="text-sm text-surface-700 m-0">
        This will create a new client account from this prospect's details.
      </p>

      <div v-if="quotes.length > 0">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
          Select quotes to carry forward as policy quotes:
        </p>
        <div class="space-y-2">
          <label
            v-for="q in quotes"
            :key="q.id"
            class="flex items-center gap-3 p-3 rounded-lg border border-surface-200 cursor-pointer hover:bg-surface-50"
          >
            <Checkbox v-model="selectedQuoteIds" :value="q.id" :binary="false" />
            <div class="min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0">
                {{ q.lob.toUpperCase() }}
                <span v-if="q.current_insurer" class="font-normal text-surface-500"> · {{ q.current_insurer }}</span>
              </p>
              <p class="text-xs text-surface-500 m-0">
                <span v-if="q.x_date">X-date: {{ q.x_date }} · </span>
                <span v-if="q.quoted_premium">Quoted: ${{ q.quoted_premium.toFixed(2) }}</span>
              </p>
            </div>
          </label>
        </div>
      </div>

      <Message v-if="selectedQuoteIds.length > 0" severity="info" :closable="false" class="text-sm">
        {{ selectedQuoteIds.length }} quote(s) will be created as policy quotes on the new account.
      </Message>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" severity="secondary" text @click="showConvertDialog = false" />
        <Button
          label="Convert"
          icon="pi pi-user-check"
          :loading="converting"
          @click="doConvert"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import RadioButton from "primevue/radiobutton";
import Textarea from "primevue/textarea";
import ToggleSwitch from "primevue/toggleswitch";
import Checkbox from "primevue/checkbox";
import Card from "primevue/card";
import Dialog from "primevue/dialog";
import Message from "primevue/message";
import Tag from "primevue/tag";
import { prospectsApi, type Prospect, type ProspectInput, type ProspectQuote } from "@/services/prospectsApi";
import AddressAutocomplete from "@/components/ui/AddressAutocomplete.vue";
import ProspectQuoteDialog from "@/components/prospects/ProspectQuoteDialog.vue";

const router = useRouter();
const route = useRoute();
const toast = useToast();
const confirm = useConfirm();

const id = computed(() => (route.params.id ? Number(route.params.id) : null));
const isEdit = computed(() => id.value !== null);

// ─── State ────────────────────────────────────────────────────────────────────

const pageLoading = ref(false);
const saving = ref(false);
const converting = ref(false);
const prospect = ref<Prospect | null>(null);
const quotes = ref<ProspectQuote[]>([]);
const showQuoteDialog = ref(false);
const editingQuote = ref<ProspectQuote | null>(null);
const showConvertDialog = ref(false);
const selectedQuoteIds = ref<number[]>([]);

// DatePicker works with Date objects
const followUpDate = ref<Date | null>(null);

const form = ref<ProspectInput>({
  customer_type: "personal",
  status: "new",
  source: null,
  first_name: "",
  last_name: "",
  company_name: "",
  phones: [],
  emails: [],
  address: "",
  city: "",
  province: null,
  postal_code: "",
  estimated_annual_premium: null,
  do_not_solicit: false,
  notes: "",
  lines_of_business_interest: [],
  brokerage_id: null,
  branch_id: null,
  assigned_user_id: null,
});

// ─── Options ──────────────────────────────────────────────────────────────────

const statusOptions = [
  { label: "New", value: "new" },
  { label: "Contacted", value: "contacted" },
  { label: "Quoted", value: "quoted" },
  { label: "Won", value: "won" },
  { label: "Lost", value: "lost" },
];

const sourceOptions = [
  { label: "Referral", value: "referral" },
  { label: "Cold call", value: "cold_call" },
  { label: "Web", value: "web" },
  { label: "Walk-in", value: "walk_in" },
  { label: "Other", value: "other" },
];

const phoneTypes = [
  { label: "Mobile", value: "mobile" },
  { label: "Home", value: "home" },
  { label: "Work", value: "work" },
  { label: "Other", value: "other" },
];

const emailTypes = [
  { label: "Personal", value: "personal" },
  { label: "Work", value: "work" },
  { label: "Other", value: "other" },
];

const provinces = [
  { label: "Ontario", value: "ON" },
  { label: "Quebec", value: "QC" },
  { label: "British Columbia", value: "BC" },
  { label: "Alberta", value: "AB" },
  { label: "Manitoba", value: "MB" },
  { label: "Saskatchewan", value: "SK" },
  { label: "Nova Scotia", value: "NS" },
  { label: "New Brunswick", value: "NB" },
  { label: "PEI", value: "PE" },
  { label: "Newfoundland", value: "NL" },
  { label: "Yukon", value: "YT" },
  { label: "NWT", value: "NT" },
  { label: "Nunavut", value: "NU" },
];

// ─── Phone / Email helpers ────────────────────────────────────────────────────

function addPhone() {
  form.value.phones!.push({ type: "mobile", number: "" });
}
function removePhone(i: number) {
  form.value.phones!.splice(i, 1);
}
function addEmail() {
  form.value.emails!.push({ type: "personal", email: "" });
}
function removeEmail(i: number) {
  form.value.emails!.splice(i, 1);
}

// ─── Load existing ────────────────────────────────────────────────────────────

async function loadProspect() {
  if (!isEdit.value) return;
  pageLoading.value = true;
  try {
    const p = await prospectsApi.get(id.value!);
    prospect.value = p;
    form.value = {
      customer_type: p.customer_type,
      status: p.status,
      source: p.source ?? null,
      first_name: p.first_name ?? "",
      last_name: p.last_name ?? "",
      company_name: p.company_name ?? "",
      phones: p.phones ? [...p.phones] : [],
      emails: p.emails ? [...p.emails] : [],
      address: p.address ?? "",
      city: p.city ?? "",
      province: p.province ?? null,
      postal_code: p.postal_code ?? "",
      estimated_annual_premium: p.estimated_annual_premium ?? null,
      do_not_solicit: p.do_not_solicit ?? false,
      notes: p.notes ?? "",
      lines_of_business_interest: p.lines_of_business_interest ?? [],
      brokerage_id: p.brokerage_id,
      branch_id: p.branch_id,
      assigned_user_id: p.assigned_user_id,
    };
    if (p.follow_up_date) {
      const [y, m, d] = p.follow_up_date.split("-").map(Number);
      followUpDate.value = new Date(y, m - 1, d);
    }
    quotes.value = p.quotes ?? [];
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load prospect",
      life: 3000,
    });
  } finally {
    pageLoading.value = false;
  }
}

// ─── Quote helpers ────────────────────────────────────────────────────────────

function openAddQuote() {
  editingQuote.value = null;
  showQuoteDialog.value = true;
}

function editQuote(q: ProspectQuote) {
  editingQuote.value = q;
  showQuoteDialog.value = true;
}

function onQuoteSaved(q: ProspectQuote) {
  const idx = quotes.value.findIndex((x) => x.id === q.id);
  if (idx >= 0) quotes.value.splice(idx, 1, q);
  else quotes.value.push(q);
}

function deleteQuote(q: ProspectQuote) {
  // Negative ID = pending local quote — remove without API call
  if (q.id < 0) {
    quotes.value = quotes.value.filter((x) => x.id !== q.id);
    return;
  }
  confirm.require({
    message: `Delete the ${q.lob.toUpperCase()} quote?`,
    header: "Delete Quote",
    icon: "pi pi-exclamation-triangle",
    acceptProps: { severity: "danger" },
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    accept: async () => {
      await prospectsApi.deleteQuote(id.value!, q.id);
      quotes.value = quotes.value.filter((x) => x.id !== q.id);
      toast.add({ severity: "success", summary: "Deleted", life: 2000 });
    },
  });
}

function daysUntil(xDate: string | null): number | null {
  if (!xDate) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const d = new Date(xDate);
  return Math.round((d.getTime() - today.getTime()) / 86_400_000);
}

function quoteStatusSeverity(status: string): "success" | "warn" | "danger" | "secondary" {
  if (status === "accepted") return "success";
  if (status === "presented") return "warn";
  if (status === "declined" || status === "expired") return "danger";
  return "secondary";
}

// ─── Convert to Client ────────────────────────────────────────────────────────

async function doConvert() {
  converting.value = true;
  try {
    const result = await prospectsApi.convert(id.value!, {
      quote_ids: selectedQuoteIds.value,
    });
    toast.add({
      severity: "success",
      summary: "Converted",
      detail: `New client ${result.customer_code} created${result.seeded_policies.length ? ` with ${result.seeded_policies.length} policy quote(s)` : ""}.`,
      life: 5000,
    });
    showConvertDialog.value = false;
    router.push(`/clients/${result.customer_code}`);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Conversion failed", life: 4000 });
  } finally {
    converting.value = false;
  }
}

// ─── Address autocomplete ────────────────────────────────────────────────────

function fillAddress(d: { street: string; city: string; province: string; postalCode: string }) {
  form.value.address = d.street;
  form.value.city = d.city;
  form.value.province = d.province;
  form.value.postal_code = d.postalCode;
}

// ─── Save ─────────────────────────────────────────────────────────────────────

async function save() {
  // Basic validation
  const hasName =
    (form.value.company_name || "").trim() ||
    (form.value.first_name || "").trim() ||
    (form.value.last_name || "").trim();
  if (!hasName) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Please enter a name or company name",
      life: 3000,
    });
    return;
  }

  const payload: ProspectInput = {
    ...form.value,
    follow_up_date: followUpDate.value ? followUpDate.value.toISOString().slice(0, 10) : null,
  };

  saving.value = true;
  try {
    if (isEdit.value) {
      await prospectsApi.update(id.value!, payload);
      toast.add({ severity: "success", summary: "Saved", detail: "Prospect updated", life: 2000 });
    } else {
      const created = await prospectsApi.create(payload);
      // Flush any quotes that were added before the prospect existed
      const pending = quotes.value.filter((q) => q.id < 0);
      for (const q of pending) {
        await prospectsApi.createQuote(created.id, {
          lob: q.lob,
          x_date: q.x_date,
          current_insurer: q.current_insurer,
          current_premium: q.current_premium,
          quoted_premium: q.quoted_premium,
          quote_date: q.quote_date,
          quote_valid_until: q.quote_valid_until,
          status: q.status,
          notes: q.notes,
          lob_data: q.lob_data ?? {},
        });
      }
      toast.add({
        severity: "success",
        summary: "Created",
        detail: pending.length
          ? `Prospect added with ${pending.length} quote(s)`
          : "Prospect added to pipeline",
        life: 2000,
      });
      router.replace(`/prospects/${created.id}/edit`);
    }
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Save failed", life: 3000 });
  } finally {
    saving.value = false;
  }
}

// ─── Init ─────────────────────────────────────────────────────────────────────

onMounted(loadProspect);
</script>
