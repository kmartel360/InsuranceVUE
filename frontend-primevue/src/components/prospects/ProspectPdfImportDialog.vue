<template>
  <Dialog
    v-model:visible="visible"
    header="Import Prospect from PDF"
    :style="{ width: '580px', maxWidth: '96vw' }"
    modal
    @hide="reset"
  >
    <!-- ── Step 1: Drop zone ───────────────────────────────────────────── -->
    <div v-if="step === 'upload'" class="py-4">
      <div
        class="rounded-xl border-2 border-dashed transition-colors p-10 text-center cursor-pointer"
        :class="
          isDragging
            ? 'border-primary bg-primary/[0.04]'
            : 'border-surface-300 bg-surface-50 hover:border-primary/50'
        "
        @click="fileInputRef?.click()"
        @dragover.prevent="isDragging = true"
        @dragleave.prevent="isDragging = false"
        @drop.prevent="onDrop"
      >
        <input ref="fileInputRef" type="file" accept=".pdf" class="hidden" @change="onFileInput" />
        <i
          class="pi text-4xl mb-3 block transition-colors"
          :class="isDragging ? 'pi-cloud-upload text-primary' : 'pi-file-pdf text-surface-400'"
        />
        <p class="text-sm font-semibold text-surface-700 m-0">
          {{ isDragging ? "Drop it!" : "Drag & drop an Applied Systems auto PDF" }}
        </p>
        <p class="text-xs text-surface-400 m-0 mt-1">or click to browse</p>
      </div>
      <div
        v-if="extracting"
        class="flex items-center justify-center gap-2 mt-4 text-sm text-surface-500"
      >
        <i class="pi pi-spin pi-spinner" /> Extracting data from PDF…
      </div>
    </div>

    <!-- ── Step 2: Preview & edit ────────────────────────────────────────── -->
    <div v-else-if="step === 'preview'" class="space-y-4 pt-1">
      <p class="text-sm text-surface-500 m-0">
        Review the extracted information before creating the prospect. Fields left blank can be
        completed later.
      </p>

      <!-- Name -->
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >First Name</label
          >
          <InputText v-model="form.first_name" class="w-full" placeholder="First name" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Last Name</label
          >
          <InputText v-model="form.last_name" class="w-full" placeholder="Last name" />
        </div>
      </div>

      <!-- Address -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Address</label
        >
        <InputText v-model="form.address" class="w-full" placeholder="Street address" />
      </div>
      <div class="grid grid-cols-3 gap-3">
        <div class="col-span-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >City</label
          >
          <InputText v-model="form.city" class="w-full" placeholder="City" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Province</label
          >
          <InputText v-model="form.province" class="w-full" placeholder="ON" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Postal</label
          >
          <InputText v-model="form.postal_code" class="w-full" placeholder="A1A 1A1" />
        </div>
      </div>

      <!-- Phone / Email -->
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Phone</label
          >
          <InputText v-model="form.primary_phone" class="w-full" placeholder="(XXX)XXX-XXXX" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Email</label
          >
          <InputText
            v-model="form.email"
            class="w-full"
            placeholder="email@example.com"
            type="email"
          />
        </div>
      </div>

      <!-- Quote fields -->
      <div class="border-t border-surface-100 pt-4">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-3">
          Auto Quote
        </p>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Current Insurer</label
            >
            <InputText
              v-model="quote.current_insurer"
              class="w-full"
              placeholder="Current carrier"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Current Premium</label
            >
            <InputNumber
              v-model="quote.current_premium"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              placeholder="0.00"
              class="w-full"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Quoted Carrier</label
            >
            <InputText
              v-model="quote.quoted_carrier"
              class="w-full"
              placeholder="Quoting carrier"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Quoted Premium</label
            >
            <InputNumber
              v-model="quote.quoted_premium"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              placeholder="0.00"
              class="w-full"
            />
          </div>
          <div class="col-span-2">
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >
              X-Date (Current Policy Expiry / New Effective Date)
            </label>
            <DatePicker
              v-model="xDateObj"
              date-format="yy-mm-dd"
              placeholder="YYYY-MM-DD"
              class="w-full"
            />
          </div>
        </div>
      </div>

      <!-- Vehicles summary -->
      <div v-if="vehicles.length">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
          Vehicles ({{ vehicles.length }})
        </p>
        <div class="space-y-1.5">
          <div
            v-for="(v, i) in vehicles"
            :key="i"
            class="flex items-center gap-2 rounded-lg bg-surface-50 border border-surface-200 px-3 py-2"
          >
            <i class="pi pi-car text-surface-400 shrink-0" />
            <span class="text-sm text-surface-700">
              {{ [v.year, v.make, v.model].filter(Boolean).join(" ") || "Unknown vehicle" }}
            </span>
            <span v-if="v.vin" class="text-xs text-surface-400 ml-auto font-mono">{{ v.vin }}</span>
          </div>
        </div>
      </div>

      <!-- Drivers summary -->
      <div v-if="drivers.length">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
          Drivers ({{ drivers.length }})
        </p>
        <div class="flex flex-wrap gap-2">
          <span
            v-for="(d, i) in drivers"
            :key="i"
            class="text-xs bg-surface-100 text-surface-700 rounded-full px-2.5 py-1"
          >
            {{ [d.first_name, d.last_name].filter(Boolean).join(" ") || "Driver" }}
          </span>
        </div>
      </div>
    </div>

    <template #footer>
      <div v-if="step === 'preview'" class="flex justify-end gap-2">
        <Button label="Back" severity="secondary" size="small" text @click="step = 'upload'" />
        <Button
          label="Create Prospect"
          icon="pi pi-user-plus"
          size="small"
          :loading="saving"
          :disabled="!form.first_name && !form.last_name"
          @click="create"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import { prospectsApi } from "@/services/prospectsApi";
import { policiesApi } from "@/services/policiesApi";
import { commissionsApi } from "@/services/commissionsApi";

const emit = defineEmits<{ "update:modelValue": [val: boolean] }>();
const props = defineProps<{ modelValue: boolean }>();

const router = useRouter();
const toast = useToast();

const visible = ref(props.modelValue);
import { watch } from "vue";
watch(
  () => props.modelValue,
  (v) => (visible.value = v),
);
watch(visible, (v) => emit("update:modelValue", v));

type Step = "upload" | "preview";
const step = ref<Step>("upload");
const isDragging = ref(false);
const extracting = ref(false);
const saving = ref(false);
const fileInputRef = ref<HTMLInputElement | null>(null);

// Extracted data
const vehicles = ref<Record<string, unknown>[]>([]);
const drivers = ref<Record<string, unknown>[]>([]);

// Pre-filled form
const form = ref({
  first_name: "",
  last_name: "",
  address: "",
  city: "",
  province: "",
  postal_code: "",
  primary_phone: "",
  email: "",
});
const quote = ref<{
  current_insurer: string | null;
  current_premium: number | null;
  quoted_carrier: string | null;
  quoted_premium: number | null;
}>({
  current_insurer: null,
  current_premium: null,
  quoted_carrier: null,
  quoted_premium: null,
});
const xDateObj = ref<Date | null>(null);

function reset() {
  step.value = "upload";
  isDragging.value = false;
  extracting.value = false;
  vehicles.value = [];
  drivers.value = [];
  form.value = {
    first_name: "",
    last_name: "",
    address: "",
    city: "",
    province: "",
    postal_code: "",
    primary_phone: "",
    email: "",
  };
  quote.value = {
    current_insurer: null,
    current_premium: null,
    quoted_carrier: null,
    quoted_premium: null,
  };
  xDateObj.value = null;
}

// ── Drop / file input ─────────────────────────────────────────────────────────

function onFileInput(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (file) extractPdf(file);
  if (fileInputRef.value) fileInputRef.value.value = "";
}

function onDrop(event: DragEvent) {
  isDragging.value = false;
  const file = event.dataTransfer?.files?.[0];
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    toast.add({
      severity: "warn",
      summary: "Wrong file type",
      detail: "Please drop a PDF file",
      life: 3000,
    });
    return;
  }
  extractPdf(file);
}

// ── Extraction ────────────────────────────────────────────────────────────────

async function extractPdf(file: File) {
  extracting.value = true;
  try {
    const fd = new FormData();
    fd.append("file", file);
    const { data } = await api.post("/auto-coverage/extract-pdf", fd, {
      headers: { "Content-Type": "multipart/form-data" },
    });

    if (!data.success) throw new Error("Extraction failed");

    const extracted = data.data || {};
    vehicles.value = extracted.vehicles || [];
    drivers.value = extracted.drivers || [];

    // ── Prospect contact info from header page ────────────────────────────
    const info = extracted.prospect_info || {};
    form.value.first_name = info.first_name ?? "";
    form.value.last_name = info.last_name ?? "";
    form.value.address = info.address ?? "";
    form.value.city = info.city ?? "";
    form.value.province = info.province ?? "";
    form.value.postal_code = info.postal_code ?? "";
    form.value.primary_phone = info.phones?.[0]?.number ?? "";
    form.value.email = info.emails?.[0]?.email ?? "";

    // ── Current insurer from primary driver ───────────────────────────────
    type Driver = {
      first_name?: string;
      last_name?: string;
      relationship?: string;
      current_carrier?: string;
    };
    const primary =
      (drivers.value as Driver[]).find(
        (d) => !d.relationship || ["Self", "Applicant", "Insured"].includes(d.relationship),
      ) ?? (drivers.value as Driver[])[0];
    quote.value.current_insurer = primary?.current_carrier ?? null;

    // ── Quoted carrier & premium from rate-breakdown page ─────────────────
    const firstQuote = (extracted.quoted_premiums || [])[0] || {};
    quote.value.quoted_carrier = firstQuote.carrier ?? null;
    quote.value.quoted_premium = firstQuote.total_premium ?? null;
    if (firstQuote.effective_date && !xDateObj.value) {
      const [y, m, d] = (firstQuote.effective_date as string).split("-").map(Number);
      xDateObj.value = new Date(y, m - 1, d);
    }

    step.value = "preview";
  } catch {
    toast.add({
      severity: "error",
      summary: "Extraction Failed",
      detail: "Could not read the PDF",
      life: 4000,
    });
  } finally {
    extracting.value = false;
  }
}

// ── Create prospect + quote ───────────────────────────────────────────────────

async function create() {
  saving.value = true;
  try {
    // 1. Create prospect with full contact info
    const prospect = await prospectsApi.create({
      customer_type: "personal",
      first_name: form.value.first_name || null,
      last_name: form.value.last_name || null,
      address: form.value.address || null,
      city: form.value.city || null,
      province: form.value.province || null,
      postal_code: form.value.postal_code || null,
      phones: form.value.primary_phone ? [{ type: "home", number: form.value.primary_phone }] : [],
      emails: form.value.email ? [{ type: "home", email: form.value.email }] : [],
      status: "new",
      source: null,
    });

    // 2. Create auto quote (unissued PolicyTerm — start_date acts as the x-date)
    const lobs = await commissionsApi.getLinesOfBusiness();
    const autoLob = lobs.find((l) => l.name.toLowerCase().includes("auto"));
    const notesParts = [
      quote.value.current_insurer ? `Current insurer: ${quote.value.current_insurer}` : null,
      quote.value.current_premium != null ? `Current premium: $${quote.value.current_premium}` : null,
      quote.value.quoted_carrier ? `Quoted by ${quote.value.quoted_carrier}` : null,
    ].filter(Boolean);

    await policiesApi.create({
      client_customer_code: prospect.customer_code,
      policy_number: `QUOTE-${prospect.customer_code}`,
      line_of_business_id: autoLob?.id ?? null,
      start_date: xDateObj.value ? xDateObj.value.toISOString().slice(0, 10) : null,
      premium: quote.value.quoted_premium,
      notes: notesParts.length ? notesParts.join(" | ") : null,
    });

    toast.add({
      severity: "success",
      summary: "Prospect Created",
      detail: `${form.value.first_name} ${form.value.last_name} added with auto quote.`,
      life: 3000,
    });

    visible.value = false;
    router.push(`/accounts/${prospect.id}`);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to create prospect",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}
</script>
