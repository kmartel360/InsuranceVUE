<template>
  <Dialog
    v-model:visible="internalVisible"
    :header="`Sync: ${contact?.display_name || '(no name)'}`"
    :style="{ width: '880px', maxWidth: '95vw' }"
    modal
    :draggable="false"
  >
    <!-- Loading -->
    <div v-if="loading" class="flex justify-center items-center py-16">
      <ProgressSpinner style="width: 36px; height: 36px" />
    </div>

    <div v-else-if="clientData" class="flex flex-col gap-5">
      <!-- Column header badges -->
      <div class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3">
        <div
          class="flex items-center gap-2.5 px-3 py-2.5 bg-surface-50 border border-surface-200 rounded-[2px]"
        >
          <i class="pi pi-database text-surface-500 text-base" />
          <div>
            <div class="text-xs font-semibold text-surface-700">App Client</div>
            <div class="text-xs text-surface-400">
              {{ clientData.customer_code }} · {{ clientData.customer_type }}
            </div>
          </div>
        </div>
        <div />
        <div
          class="flex items-center gap-2.5 px-3 py-2.5 bg-surface-50 border border-surface-300 rounded-[2px]"
        >
          <i class="pi pi-google text-surface-700 text-base" />
          <div>
            <div class="text-xs font-semibold text-surface-900">Google Contact</div>
            <div class="text-xs text-surface-500 truncate">{{ shortResourceName }}</div>
          </div>
        </div>
      </div>

      <!-- ── Name fields ──────────────────────────────────────────────────── -->
      <div class="flex flex-col gap-2.5">
        <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          {{ isCommercial ? "Company &amp; Contact Person" : "Name" }}
        </div>

        <!-- Commercial: Company Name ↔ Organization -->
        <div v-if="isCommercial" class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3 items-end">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Company Name</label
            >
            <InputText
              v-model="appForm.company_name"
              class="w-full"
              size="small"
              :class="diffClass(appForm.company_name, googleForm.organization)"
            />
          </div>
          <div class="flex flex-col gap-1 items-center pb-0.5">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy from Google'"
              @click="appForm.company_name = googleForm.organization"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy to Google'"
              @click="googleForm.organization = appForm.company_name"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Organization</label
            >
            <InputText
              v-model="googleForm.organization"
              class="w-full"
              size="small"
              :class="diffClass(appForm.company_name, googleForm.organization)"
            />
          </div>
        </div>

        <!-- First Name -->
        <div class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3 items-end">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >
              {{ isCommercial ? "Contact First Name" : "First Name" }}
            </label>
            <InputText
              v-model="appForm.first_name"
              class="w-full"
              size="small"
              :class="diffClass(appForm.first_name, googleForm.given_name)"
            />
          </div>
          <div class="flex flex-col gap-1 items-center pb-0.5">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy from Google'"
              @click="appForm.first_name = googleForm.given_name"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy to Google'"
              @click="googleForm.given_name = appForm.first_name"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >First Name (Given)</label
            >
            <InputText
              v-model="googleForm.given_name"
              class="w-full"
              size="small"
              :class="diffClass(appForm.first_name, googleForm.given_name)"
            />
          </div>
        </div>

        <!-- Last Name -->
        <div class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3 items-end">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >
              {{ isCommercial ? "Contact Last Name" : "Last Name" }}
            </label>
            <InputText
              v-model="appForm.last_name"
              class="w-full"
              size="small"
              :class="diffClass(appForm.last_name, googleForm.family_name)"
            />
          </div>
          <div class="flex flex-col gap-1 items-center pb-0.5">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy from Google'"
              @click="appForm.last_name = googleForm.family_name"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy to Google'"
              @click="googleForm.family_name = appForm.last_name"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Last Name (Family)</label
            >
            <InputText
              v-model="googleForm.family_name"
              class="w-full"
              size="small"
              :class="diffClass(appForm.last_name, googleForm.family_name)"
            />
          </div>
        </div>
      </div>

      <Divider class="my-0" />

      <!-- ── Emails ────────────────────────────────────────────────────────── -->
      <div class="flex flex-col gap-2.5">
        <div class="flex items-center justify-between">
          <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Emails</div>
          <div class="flex gap-1">
            <Button
              label="← Use Google"
              size="small"
              text
              severity="secondary"
              @click="copyGoogleEmailsToApp"
            />
            <Button
              label="Use App →"
              size="small"
              text
              severity="secondary"
              @click="copyAppEmailsToGoogle"
            />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <!-- App emails -->
          <div class="border border-surface-200 rounded-[2px] p-3 flex flex-col gap-2">
            <div class="text-xs font-semibold text-surface-400 uppercase tracking-wider">
              App Emails
            </div>
            <div v-for="(e, i) in appForm.emails" :key="i" class="flex gap-2 items-center">
              <InputText
                v-model="e.type"
                class="w-28 shrink-0"
                size="small"
                placeholder="personal"
              />
              <InputText
                v-model="e.email"
                class="flex-1"
                size="small"
                placeholder="email address"
              />
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="danger"
                @click="appForm.emails.splice(i, 1)"
              />
            </div>
            <Button
              label="Add Email"
              icon="pi pi-plus"
              text
              size="small"
              class="self-start"
              @click="appForm.emails.push({ type: 'personal', email: '' })"
            />
          </div>
          <!-- Google emails -->
          <div class="border border-surface-300 rounded-[2px] p-3 flex flex-col gap-2">
            <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
              Google Emails
            </div>
            <div v-for="(e, i) in googleForm.emails" :key="i" class="flex gap-2 items-center">
              <InputText
                v-model="e.type"
                class="w-28 shrink-0"
                size="small"
                placeholder="home/work"
              />
              <InputText
                v-model="e.value"
                class="flex-1"
                size="small"
                placeholder="email address"
              />
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="danger"
                @click="googleForm.emails.splice(i, 1)"
              />
            </div>
            <Button
              label="Add Email"
              icon="pi pi-plus"
              text
              size="small"
              class="self-start"
              @click="googleForm.emails.push({ type: 'home', value: '' })"
            />
          </div>
        </div>
      </div>

      <Divider class="my-0" />

      <!-- ── Phones ────────────────────────────────────────────────────────── -->
      <div class="flex flex-col gap-2.5">
        <div class="flex items-center justify-between">
          <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Phones</div>
          <div class="flex gap-1">
            <Button
              label="← Use Google"
              size="small"
              text
              severity="secondary"
              @click="copyGooglePhonesToApp"
            />
            <Button
              label="Use App →"
              size="small"
              text
              severity="secondary"
              @click="copyAppPhonesToGoogle"
            />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <!-- App phones -->
          <div class="border border-surface-200 rounded-[2px] p-3 flex flex-col gap-2">
            <div class="text-xs font-semibold text-surface-400 uppercase tracking-wider">
              App Phones
            </div>
            <div v-for="(p, i) in appForm.phones" :key="i" class="flex gap-2 items-center">
              <InputText v-model="p.type" class="w-28 shrink-0" size="small" placeholder="mobile" />
              <InputText
                v-model="p.number"
                class="flex-1"
                size="small"
                placeholder="phone number"
              />
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="danger"
                @click="appForm.phones.splice(i, 1)"
              />
            </div>
            <Button
              label="Add Phone"
              icon="pi pi-plus"
              text
              size="small"
              class="self-start"
              @click="appForm.phones.push({ type: 'mobile', number: '' })"
            />
          </div>
          <!-- Google phones -->
          <div class="border border-surface-300 rounded-[2px] p-3 flex flex-col gap-2">
            <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
              Google Phones
            </div>
            <div v-for="(p, i) in googleForm.phones" :key="i" class="flex gap-2 items-center">
              <InputText
                v-model="p.type"
                class="w-28 shrink-0"
                size="small"
                placeholder="mobile/home"
              />
              <InputText v-model="p.value" class="flex-1" size="small" placeholder="phone number" />
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="danger"
                @click="googleForm.phones.splice(i, 1)"
              />
            </div>
            <Button
              label="Add Phone"
              icon="pi pi-plus"
              text
              size="small"
              class="self-start"
              @click="googleForm.phones.push({ type: 'mobile', value: '' })"
            />
          </div>
        </div>
      </div>
    </div>

    <Divider class="my-0" />

    <!-- ── Date of Birth ───────────────────────────────────────────────── -->
    <div class="flex flex-col gap-2.5">
      <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
        Date of Birth
      </div>
      <div class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3 items-end">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >App DOB</label
          >
          <InputText
            v-model="appForm.dob"
            class="w-full"
            size="small"
            placeholder="YYYY-MM-DD"
            :class="diffClass(appForm.dob, googleForm.dob)"
          />
        </div>
        <div class="flex flex-col gap-1 items-center pb-0.5">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy from Google'"
            @click="appForm.dob = googleForm.dob"
          />
          <Button
            icon="pi pi-arrow-right"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy to Google'"
            @click="googleForm.dob = appForm.dob"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Google DOB</label
          >
          <InputText
            v-model="googleForm.dob"
            class="w-full"
            size="small"
            placeholder="YYYY-MM-DD"
            :class="diffClass(appForm.dob, googleForm.dob)"
          />
        </div>
      </div>
    </div>

    <Divider class="my-0" />
    <div class="flex flex-col gap-2.5 px-4 pb-2">
      <div class="flex items-center justify-between">
        <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Address</div>
        <div class="flex gap-1">
          <Button
            label="← Use Google"
            size="small"
            text
            severity="secondary"
            @click="copyGoogleAddressToApp"
          />
          <Button
            label="Use App →"
            size="small"
            text
            severity="secondary"
            @click="copyAppAddressToGoogle"
          />
        </div>
      </div>
      <!-- Street -->
      <div class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3 items-end">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Street Address</label
          >
          <InputText
            v-model="appForm.address1"
            class="w-full"
            size="small"
            :class="diffClass(appForm.address1, googleForm.address1)"
          />
        </div>
        <div class="flex flex-col gap-1 items-center pb-0.5">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy from Google'"
            @click="appForm.address1 = googleForm.address1"
          />
          <Button
            icon="pi pi-arrow-right"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy to Google'"
            @click="googleForm.address1 = appForm.address1"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Street Address</label
          >
          <InputText
            v-model="googleForm.address1"
            class="w-full"
            size="small"
            :class="diffClass(appForm.address1, googleForm.address1)"
          />
        </div>
      </div>
      <!-- City -->
      <div class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3 items-end">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >City</label
          >
          <InputText
            v-model="appForm.city"
            class="w-full"
            size="small"
            :class="diffClass(appForm.city, googleForm.city)"
          />
        </div>
        <div class="flex flex-col gap-1 items-center pb-0.5">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy from Google'"
            @click="appForm.city = googleForm.city"
          />
          <Button
            icon="pi pi-arrow-right"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy to Google'"
            @click="googleForm.city = appForm.city"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >City</label
          >
          <InputText
            v-model="googleForm.city"
            class="w-full"
            size="small"
            :class="diffClass(appForm.city, googleForm.city)"
          />
        </div>
      </div>
      <!-- Province + Postal -->
      <div class="grid grid-cols-1 md:grid-cols-[1fr_48px_1fr] gap-3 items-end">
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Province</label
            >
            <InputText
              v-model="appForm.province"
              class="w-full"
              size="small"
              :class="diffClass(appForm.province, googleForm.province)"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Postal Code</label
            >
            <InputText
              v-model="appForm.postal_code"
              class="w-full"
              size="small"
              :class="diffClass(appForm.postal_code, googleForm.postal_code)"
            />
          </div>
        </div>
        <div class="flex flex-col gap-1 items-center pb-0.5">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy prov/postal from Google'"
            @click="
              appForm.province = googleForm.province;
              appForm.postal_code = googleForm.postal_code;
            "
          />
          <Button
            icon="pi pi-arrow-right"
            text
            rounded
            size="small"
            v-tooltip.top="'Copy prov/postal to Google'"
            @click="
              googleForm.province = appForm.province;
              googleForm.postal_code = appForm.postal_code;
            "
          />
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Region / Province</label
            >
            <InputText
              v-model="googleForm.province"
              class="w-full"
              size="small"
              :class="diffClass(appForm.province, googleForm.province)"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Postal Code</label
            >
            <InputText
              v-model="googleForm.postal_code"
              class="w-full"
              size="small"
              :class="diffClass(appForm.postal_code, googleForm.postal_code)"
            />
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-between w-full">
        <Button label="Cancel" severity="secondary" outlined @click="close" :disabled="saving" />
        <div class="flex gap-2">
          <Button
            label="Update App Only"
            icon="pi pi-database"
            severity="secondary"
            outlined
            :loading="saving"
            :disabled="loading || !clientData"
            @click="save('app')"
          />
          <Button
            label="Update Google Only"
            icon="pi pi-sync"
            severity="info"
            outlined
            :loading="saving"
            :disabled="loading || !clientData"
            @click="save('google')"
          />
          <Button
            label="Sync Both"
            icon="pi pi-check"
            :loading="saving"
            :disabled="loading || !clientData"
            @click="save('both')"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import { isGoogleReauthError } from "@/utils/googleReauth";
import ProgressSpinner from "primevue/progressspinner";
import Divider from "primevue/divider";
import {
  googleContactsApi,
  type GoogleContact,
  type SyncUpdatePayload,
} from "@/services/googleContactsApi";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";

// ── Props / emits ─────────────────────────────────────────────────────────────
const props = defineProps<{
  modelValue: boolean;
  contact: GoogleContact | null /** Optional: override which client to load. Useful when a contact is linked
   *  to multiple clients (e.g. personal + business) and the caller knows which
   *  one to compare against. Defaults to contact.matched_client_id. */;
  customerCode?: string;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "synced", contact: GoogleContact): void;
}>();

const toast = useToast();

// ── Dialog visibility ─────────────────────────────────────────────────────────
const internalVisible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

// ── Data ──────────────────────────────────────────────────────────────────────
const loading = ref(false);
const saving = ref(false);
const clientData = ref<Account | null>(null);
const matchedMember = ref<AccountMember | null>(null);

const isCommercial = computed(() => clientData.value?.customer_type === "commercial");
const shortResourceName = computed(() => {
  const rn = props.contact?.google_resource_name ?? "";
  return rn.split("/").pop() ?? rn;
});

// ── Form state ────────────────────────────────────────────────────────────────
interface AppForm {
  first_name: string;
  last_name: string;
  company_name: string;
  contact: string;
  dob: string;
  emails: { type: string; email: string }[];
  phones: { type: string; number: string }[];
  address1: string;
  city: string;
  province: string;
  postal_code: string;
}

interface GoogleForm {
  given_name: string;
  family_name: string;
  organization: string;
  dob: string;
  emails: { value: string; type: string }[];
  phones: { value: string; type: string }[];
  address1: string;
  city: string;
  province: string;
  postal_code: string;
}

const appForm = ref<AppForm>({
  first_name: "",
  last_name: "",
  company_name: "",
  contact: "",
  dob: "",
  emails: [],
  phones: [],
  address1: "",
  city: "",
  province: "",
  postal_code: "",
});

const googleForm = ref<GoogleForm>({
  given_name: "",
  family_name: "",
  organization: "",
  dob: "",
  emails: [],
  phones: [],
  address1: "",
  city: "",
  province: "",
  postal_code: "",
});

// ── Watch for open ────────────────────────────────────────────────────────────
watch(
  () => props.modelValue,
  async (open) => {
    const code = props.customerCode ?? props.contact?.matched_client_id;
    if (open && code) {
      await fetchClientData();
    }
  },
);

async function fetchClientData() {
  const code = props.customerCode ?? props.contact?.matched_client_id;
  if (!code) return;
  loading.value = true;
  clientData.value = null;
  matchedMember.value = null;
  try {
    const [client, members] = await Promise.all([
      accountsApi.get(code),
      membersApi.listForAccount(code),
    ]);
    const memberId = props.contact?.matched_member_id;
    if (memberId) {
      matchedMember.value =
        members.find((m) => m.id === memberId) ?? (await membersApi.get(memberId));
    } else {
      // Mirror the backend's account_source_member for legacy Account-only links.
      const sourceMembers = members
        .filter(
          (m) => m.member_type === (client.customer_type === "commercial" ? "entity" : "insured"),
        )
        .sort((a, b) => a.id - b.id);
      matchedMember.value =
        sourceMembers.find((m) => m.is_primary) ??
        (client.customer_type === "commercial" ? (sourceMembers[0] ?? null) : null);
    }
    clientData.value = client;
    populateForms();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load client data",
      life: 3000,
    });
  } finally {
    loading.value = false;
  }
}

function populateForms() {
  const c = clientData.value;
  const g = props.contact;
  const m = matchedMember.value;
  if (!c || !g) return;

  // Use member data when available — covers both personal and commercial clients
  const usesMember = m != null;

  // Resolve address: prefer member's addresses array, then fall back to client root
  let address1 = c.address1 ?? "";
  let city = c.city ?? "";
  let province = c.province ?? "";
  let postal_code = c.postal_code ?? "";
  if (usesMember && m!.addresses?.length) {
    const addr = m!.addresses.find((a) => a.is_primary) ?? m!.addresses[0]!;
    address1 = addr.address1;
    city = addr.city;
    province = addr.province || "";
    postal_code = addr.postal_code;
  }

  appForm.value = {
    first_name: (usesMember ? m!.first_name : null) ?? "",
    last_name: (usesMember ? m!.last_name : null) ?? "",
    company_name: c.customer_type === "commercial" ? (c.name ?? "") : "",
    contact: c.contact ?? "",
    dob: (usesMember ? m!.dob : null) ? String(usesMember ? m!.dob : null) : "",
    emails: ((usesMember ? m!.emails : c.emails) || []).map((e) => ({
      type: e.type || "personal",
      email: e.email || "",
    })),
    phones: ((usesMember ? m!.phones : c.phones) || []).map((p) => ({
      type: p.type || "mobile",
      number: p.number || "",
    })),
    address1,
    city,
    province,
    postal_code,
  };

  googleForm.value = {
    given_name: g.given_name ?? "",
    family_name: g.family_name ?? "",
    organization: g.organization ?? "",
    dob: (g as any).google_dob ?? "",
    emails: (g.emails || []).map((e) => ({ value: e.value || "", type: e.type || "" })),
    phones: (g.phone_numbers || []).map((p) => ({ value: p.value || "", type: p.type || "" })),
    address1: g.google_address1 ?? "",
    city: g.google_city ?? "",
    province: g.google_province ?? "",
    postal_code: g.google_postal_code ?? "",
  };
}

// ── Diff highlighting ─────────────────────────────────────────────────────────
function norm(s: string | null | undefined): string {
  return (s ?? "").trim().toLowerCase();
}

function diffClass(a: string | null | undefined, b: string | null | undefined) {
  return norm(a) !== norm(b) ? "field-mismatch" : "";
}

// ── Array copy helpers ────────────────────────────────────────────────────────
function copyGoogleEmailsToApp() {
  appForm.value.emails = googleForm.value.emails.map((e) => ({
    type: e.type || "personal",
    email: e.value || "",
  }));
}

function copyAppEmailsToGoogle() {
  googleForm.value.emails = appForm.value.emails.map((e) => ({
    value: e.email || "",
    type: e.type || "home",
  }));
}

function copyGooglePhonesToApp() {
  appForm.value.phones = googleForm.value.phones.map((p) => ({
    type: p.type || "mobile",
    number: p.value || "",
  }));
}

function copyAppPhonesToGoogle() {
  googleForm.value.phones = appForm.value.phones.map((p) => ({
    value: p.number || "",
    type: p.type || "mobile",
  }));
}

function copyGoogleAddressToApp() {
  appForm.value.address1 = googleForm.value.address1;
  appForm.value.city = googleForm.value.city;
  appForm.value.province = googleForm.value.province;
  appForm.value.postal_code = googleForm.value.postal_code;
}
function copyAppAddressToGoogle() {
  googleForm.value.address1 = appForm.value.address1;
  googleForm.value.city = appForm.value.city;
  googleForm.value.province = appForm.value.province;
  googleForm.value.postal_code = appForm.value.postal_code;
}

// ── Save ──────────────────────────────────────────────────────────────────────
async function save(target: "app" | "google" | "both") {
  if (!props.contact) return;
  saving.value = true;
  try {
    const updateApp = target === "app" || target === "both";
    const version = matchedMember.value ? matchedMember.value.version : clientData.value?.version;
    if (updateApp && (!Number.isInteger(version) || !version || version < 1)) {
      throw new Error(
        "Missing loaded record version. Reopen the sync dialog to reload and review.",
      );
    }
    const payload: SyncUpdatePayload = {
      update_app: updateApp,
      update_google: target === "google" || target === "both",
      app: {
        ...(updateApp && version !== undefined
          ? matchedMember.value
            ? { member_version: version }
            : { account_version: version }
          : {}),
        first_name: appForm.value.first_name || null,
        last_name: appForm.value.last_name || null,
        company_name: appForm.value.company_name || null,
        contact: appForm.value.contact || null,
        dob: appForm.value.dob || null,
        emails: appForm.value.emails.filter((e) => e.email),
        phones: appForm.value.phones.filter((p) => p.number),
        address1: appForm.value.address1 || null,
        city: appForm.value.city || null,
        province: appForm.value.province || null,
        postal_code: appForm.value.postal_code || null,
      },
      google: {
        given_name: googleForm.value.given_name || null,
        family_name: googleForm.value.family_name || null,
        organization: googleForm.value.organization || null,
        emails: googleForm.value.emails.filter((e) => e.value),
        phones: googleForm.value.phones.filter((p) => p.value),
        address1: googleForm.value.address1 || null,
        city: googleForm.value.city || null,
        province: googleForm.value.province || null,
        postal_code: googleForm.value.postal_code || null,
      },
    };

    const r = await googleContactsApi.syncUpdate(props.contact.id, payload);
    const { app_updated, google_updated } = r.data.data;

    const detail =
      app_updated && google_updated
        ? "App client and Google contact updated"
        : app_updated
          ? "App client updated"
          : google_updated
            ? "Google contact updated"
            : "No changes were made";

    toast.add({ severity: "success", summary: "Synced", detail, life: 3000 });
    emit("synced", r.data.data.contact);
    close();
  } catch (err: unknown) {
    if (isGoogleReauthError(err)) return;
    const errData = (err as { response?: { data?: { error?: string; message?: string } } })
      ?.response?.data;
    toast.add({
      severity: "error",
      summary: "Save Failed",
      detail: errData?.message || (err instanceof Error ? err.message : "Failed to sync contact"),
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

function close() {
  emit("update:modelValue", false);
}
</script>
