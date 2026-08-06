<template>
  <Dialog
    v-model:visible="visible"
    :header="isEdit ? 'Edit Quote' : 'Add Quote'"
    :style="{ width: '560px', maxWidth: '96vw' }"
    modal
    @hide="reset"
  >
    <div class="space-y-4 pt-1">
      <!-- LOB -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Line of Business <span class="text-red-500">*</span>
        </label>
        <Select
          v-model="form.lob"
          :options="lobOptions"
          option-label="label"
          option-value="value"
          placeholder="Select LOB"
          class="w-full"
          :disabled="isEdit"
        />
      </div>

      <!-- X-Date + Current Insurer -->
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            X-Date (Current Expiry)
          </label>
          <DatePicker
            v-model="xDateObj"
            date-format="yy-mm-dd"
            placeholder="YYYY-MM-DD"
            class="w-full"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Current Insurer
          </label>
          <InputText v-model="form.current_insurer" class="w-full" placeholder="e.g. Intact" />
        </div>
      </div>

      <!-- Current Premium + Quoted Premium -->
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Current Premium
          </label>
          <InputNumber
            v-model="form.current_premium"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            prefix="$"
            placeholder="0.00"
            class="w-full"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Quoted Premium
          </label>
          <InputNumber
            v-model="form.quoted_premium"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            prefix="$"
            placeholder="0.00"
            class="w-full"
          />
        </div>
      </div>

      <!-- Status -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Quote Status
        </label>
        <Select
          v-model="form.status"
          :options="statusOptions"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>

      <!-- PDF Import (auto / home) -->
      <div
        v-if="form.lob === 'auto' || form.lob === 'home'"
        class="rounded-lg border-2 border-dashed transition-colors p-4 text-center"
        :class="
          isDragging ? 'border-primary bg-primary/[0.04]' : 'border-surface-300 bg-surface-50'
        "
        @dragover.prevent="isDragging = true"
        @dragleave.prevent="isDragging = false"
        @drop.prevent="onDrop"
      >
        <input
          ref="fileInputRef"
          type="file"
          accept=".pdf"
          class="hidden"
          @change="onFileInputChange"
        />
        <i class="pi pi-upload text-xl text-surface-400 mb-2 block" />
        <p class="text-sm text-surface-500 m-0 mb-2">
          <span v-if="isDragging" class="font-semibold text-primary">Drop the PDF here</span>
          <span v-else>Drag &amp; drop an Applied Systems PDF, or</span>
        </p>
        <Button
          v-if="!isDragging"
          label="Choose PDF"
          icon="pi pi-folder-open"
          severity="secondary"
          size="small"
          outlined
          :loading="importing"
          @click="fileInputRef?.click()"
        />
        <p v-if="importedFilename" class="text-xs text-emerald-600 font-semibold m-0 mt-2">
          <i class="pi pi-check-circle mr-1" />{{ importedFilename }}
        </p>
        <p v-else class="text-xs text-surface-400 m-0 mt-1">
          Fills vehicle/coverage details automatically
        </p>
      </div>

      <!-- Notes -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Notes
        </label>
        <Textarea
          v-model="form.notes"
          rows="2"
          class="w-full"
          placeholder="Optional notes about this quote…"
          auto-resize
        />
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" severity="secondary" size="small" text @click="visible = false" />
        <Button
          :label="isEdit ? 'Save Changes' : 'Add Quote'"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          :disabled="!form.lob"
          @click="save"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import {
  prospectsApi,
  type ProspectQuote,
  type ProspectQuoteInput,
  type QuoteLob,
  type QuoteStatus,
} from "@/services/prospectsApi";
import { api } from "@/services/api";

const props = defineProps<{
  modelValue: boolean;
  /** Pass null when creating a new prospect — the dialog emits a local
   *  (unsaved) quote object with a negative temp ID instead of calling the API. */
  prospectId: string | null;
  quote?: ProspectQuote | null;
}>();

const emit = defineEmits<{
  "update:modelValue": [val: boolean];
  saved: [quote: ProspectQuote];
}>();

const toast = useToast();

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => (visible.value = v),
);
watch(visible, (v) => emit("update:modelValue", v));

const isEdit = ref(false);
const saving = ref(false);
const importing = ref(false);
const isDragging = ref(false);
const importedFilename = ref<string | null>(null);
const fileInputRef = ref<HTMLInputElement | null>(null);
const xDateObj = ref<Date | null>(null);

const blankForm = (): ProspectQuoteInput => ({
  lob: "home",
  x_date: null,
  current_insurer: null,
  current_premium: null,
  quoted_premium: null,
  quote_date: null,
  quote_valid_until: null,
  status: "draft",
  notes: null,
  lob_data: {},
});

const form = ref<ProspectQuoteInput>(blankForm());

// Populate when editing
watch(
  () => props.quote,
  (q) => {
    if (q) {
      isEdit.value = true;
      form.value = {
        lob: q.lob as QuoteLob,
        x_date: q.x_date,
        current_insurer: q.current_insurer,
        current_premium: q.current_premium,
        quoted_premium: q.quoted_premium,
        quote_date: q.quote_date,
        quote_valid_until: q.quote_valid_until,
        status: q.status as QuoteStatus,
        notes: q.notes,
        lob_data: { ...q.lob_data },
      };
      if (q.x_date) {
        const [y, m, d] = q.x_date.split("-").map(Number);
        xDateObj.value = new Date(y, m - 1, d);
      } else {
        xDateObj.value = null;
      }
    } else {
      isEdit.value = false;
      form.value = blankForm();
      xDateObj.value = null;
    }
    importedFilename.value = null;
  },
  { immediate: true },
);

function reset() {
  form.value = blankForm();
  xDateObj.value = null;
  importedFilename.value = null;
  isEdit.value = false;
}

const lobOptions = [
  { label: "Home / Tenants / Condo", value: "home" },
  { label: "Auto", value: "auto" },
  { label: "Commercial", value: "commercial" },
  { label: "Life", value: "life" },
  { label: "Other", value: "other" },
];

const statusOptions = [
  { label: "Draft", value: "draft" },
  { label: "Presented", value: "presented" },
  { label: "Accepted", value: "accepted" },
  { label: "Declined", value: "declined" },
  { label: "Expired", value: "expired" },
];

// ── PDF Import ────────────────────────────────────────────────────────────────

function onFileInputChange(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (file) importPdf(file);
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
  importPdf(file);
}

async function importPdf(file: File) {
  importing.value = true;
  try {
    const fd = new FormData();
    fd.append("file", file);

    const { data } = await api.post("/auto-coverage/extract-pdf", fd, {
      headers: { "Content-Type": "multipart/form-data" },
    });

    if (data.success) {
      const extracted = data.data || {};
      if (form.value.lob === "auto") {
        form.value.lob_data = {
          ...form.value.lob_data,
          vehicles: extracted.vehicles || [],
          drivers: extracted.drivers || [],
          liability_limit: extracted.liability_limit,
          collision_deductible: extracted.collision_deductible,
          comp_deductible: extracted.comp_deductible,
        };
        if (extracted.insurer) form.value.current_insurer = extracted.insurer;
        if (extracted.expiry_date && !xDateObj.value) {
          const [y, m, d] = extracted.expiry_date.split("-").map(Number);
          xDateObj.value = new Date(y, m - 1, d);
        }
      }
      importedFilename.value = file.name;
      toast.add({
        severity: "success",
        summary: "Imported",
        detail: `Extracted data from ${file.name}`,
        life: 3000,
      });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Import Failed",
      detail: "Could not parse the PDF",
      life: 4000,
    });
  } finally {
    importing.value = false;
  }
}

// ── Save ─────────────────────────────────────────────────────────────────────

async function save() {
  if (!form.value.lob) return;

  const payload: ProspectQuoteInput = {
    ...form.value,
    x_date: xDateObj.value ? xDateObj.value.toISOString().slice(0, 10) : null,
  };

  // ── New-prospect mode: no prospectId yet — emit a local placeholder ───────
  if (props.prospectId === null) {
    const localQuote: ProspectQuote = {
      ...payload,
      // Negative temp ID signals "not yet saved to the DB"
      id: -Date.now(),
      prospect_id: "",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    emit("saved", localQuote);
    visible.value = false;
    return;
  }

  saving.value = true;
  try {
    let saved: ProspectQuote;
    if (isEdit.value && props.quote) {
      saved = await prospectsApi.updateQuote(props.prospectId, props.quote.id, payload);
    } else {
      saved = await prospectsApi.createQuote(props.prospectId, payload);
    }
    emit("saved", saved);
    visible.value = false;
    toast.add({
      severity: "success",
      summary: isEdit.value ? "Quote updated" : "Quote added",
      life: 2500,
    });
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to save quote", life: 3000 });
  } finally {
    saving.value = false;
  }
}
</script>
