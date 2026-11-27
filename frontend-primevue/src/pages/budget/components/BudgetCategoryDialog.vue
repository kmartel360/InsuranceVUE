<template>
  <Dialog
    :visible="visible"
    :header="budget ? 'Edit Budget Category' : 'Add Budget Category'"
    :style="{ width: '540px', maxWidth: '95vw' }"
    modal
    @update:visible="emit('update:visible', $event)"
  >
    <div class="space-y-4 pt-1">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Type
          </label>
          <div class="grid grid-cols-2 gap-2">
            <button
              v-for="t in ['expense', 'income'] as const"
              :key="t"
              type="button"
              class="rounded border px-3 py-2 text-sm font-semibold capitalize transition-colors cursor-pointer"
              :class="
                form.budget_type === t
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-surface-200 bg-surface-0 text-surface-600 hover:border-surface-300'
              "
              @click="onTypeChange(t)"
            >
              {{ t }}
            </button>
          </div>
        </div>
        <div>
          <label
            for="budget-category-name"
            class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >
            Category Name *
          </label>
          <InputText
            id="budget-category-name"
            v-model="form.category"
            class="w-full"
            size="small"
            :placeholder="form.budget_type === 'income' ? 'e.g. Commission Target, Salary' : 'e.g. Rent, Marketing'"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Group
          </label>
          <Select
            v-model="form.budget_group"
            :options="groupOptions"
            show-clear
            editable
            placeholder="Select or type group"
            class="w-full"
            size="small"
          />
        </div>
        <div>
          <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            {{ budget ? "Year" : "Monthly Baseline ($)" }}
          </label>
          <InputNumber
            v-if="!budget"
            v-model="form.initial_amount"
            class="w-full"
            :min="0"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            prefix="$"
            size="small"
          />
          <Select
            v-else
            v-model="form.year"
            :options="yearOptions"
            class="w-full"
            size="small"
            disabled
          />
          <p v-if="!budget" class="text-[11px] text-surface-400 m-0 mt-1">
            Applied to all 12 months in {{ form.year }}. You can tweak any month later.
          </p>
        </div>
      </div>

      <div>
        <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Notes / Description
        </label>
        <InputText
          v-model="form.description"
          class="w-full"
          size="small"
          placeholder="Optional note"
        />
      </div>

      <div
        v-if="form.budget_type === 'expense'"
        class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 space-y-3"
      >
        <div class="flex items-center justify-between gap-3">
          <div>
            <label for="budget-deductible" class="text-sm font-semibold text-surface-800 cursor-pointer">
              Tax Deductible (T2125)
            </label>
            <p class="text-xs text-surface-500 m-0">
              Included in your deductible YTD total and Tax Estimator import
            </p>
          </div>
          <ToggleSwitch v-model="form.is_deductible" input-id="budget-deductible" />
        </div>
        <div v-if="form.is_deductible">
          <label class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            T2125 Tax Category
          </label>
          <Select
            v-model="form.tax_category_id"
            :options="taxCategoryOptions"
            option-label="title"
            option-value="value"
            show-clear
            class="w-full"
            size="small"
            placeholder="Select tax category"
          />
        </div>
      </div>
    </div>

    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        text
        :disabled="saving"
        @click="emit('update:visible', false)"
      />
      <Button label="Save" icon="pi pi-check" :loading="saving" @click="submit" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import ToggleSwitch from "primevue/toggleswitch";
import {
  budgetApi,
  type Budget,
  type CreateBudgetRequest,
  type TaxCategoryOption,
  type UpdateBudgetRequest,
} from "@/services/budgetApi";
import { EXPENSE_GROUPS, INCOME_GROUPS } from "../budgetMath";

const props = defineProps<{
  visible: boolean;
  budget: Budget | null;
  defaultType: "income" | "expense";
  year: number;
  yearOptions: number[];
  taxCategoryOptions: TaxCategoryOption[];
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  saved: [];
}>();

const toast = useToast();
const saving = ref(false);

const form = ref({
  category: "",
  budget_type: "expense" as "income" | "expense",
  budget_group: null as string | null,
  description: "",
  initial_amount: 0,
  is_deductible: false,
  tax_category_id: null as number | null,
  year: props.year,
});

const groupOptions = computed(() =>
  form.value.budget_type === "income" ? [...INCOME_GROUPS] : [...EXPENSE_GROUPS],
);

watch(
  () => [props.visible, props.budget, props.defaultType, props.year] as const,
  ([visible]) => {
    if (!visible) return;
    if (props.budget) {
      form.value = {
        category: props.budget.category,
        budget_type: props.budget.budget_type ?? "expense",
        budget_group: props.budget.budget_group ?? null,
        description: props.budget.description ?? "",
        initial_amount: 0,
        is_deductible: props.budget.is_deductible,
        tax_category_id: props.budget.tax_category_id ?? null,
        year: props.budget.year,
      };
    } else {
      form.value = {
        category: "",
        budget_type: props.defaultType,
        budget_group: props.defaultType === "income" ? "Employment" : "Business",
        description: "",
        initial_amount: 0,
        is_deductible: false,
        tax_category_id: null,
        year: props.year,
      };
    }
  },
  { immediate: true },
);

function onTypeChange(next: "income" | "expense") {
  form.value.budget_type = next;
  if (next === "income") {
    form.value.is_deductible = false;
    form.value.tax_category_id = null;
  }
}

async function submit() {
  if (!form.value.category.trim()) {
    toast.add({
      severity: "warn",
      summary: "Category required",
      detail: "Enter a category name before saving.",
      life: 3000,
    });
    return;
  }

  saving.value = true;
  try {
    const taxCatId = form.value.is_deductible ? (form.value.tax_category_id ?? null) : null;
    const trimmedDesc = form.value.description.trim();
    const trimmedGroup = form.value.budget_group?.trim() || null;

    if (props.budget) {
      const payload: UpdateBudgetRequest = {
        category: form.value.category.trim(),
        budget_type: form.value.budget_type,
        budget_group: trimmedGroup,
        is_deductible: form.value.is_deductible,
        tax_category_id: taxCatId,
        ...(trimmedDesc ? { description: trimmedDesc } : { description: "" }),
      };
      await budgetApi.update(props.budget.id, payload);
    } else {
      const payload: CreateBudgetRequest = {
        category: form.value.category.trim(),
        budget_type: form.value.budget_type,
        budget_group: trimmedGroup,
        initial_amount: Number(form.value.initial_amount ?? 0),
        is_deductible: form.value.is_deductible,
        tax_category_id: taxCatId,
        year: form.value.year,
        ...(trimmedDesc ? { description: trimmedDesc } : {}),
      };
      await budgetApi.create(payload);
    }

    toast.add({
      severity: "success",
      summary: "Saved",
      detail: props.budget ? "Budget category updated." : "Budget category created.",
      life: 2500,
    });
    emit("update:visible", false);
    emit("saved");
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Could not save budget category.";
    toast.add({ severity: "error", summary: "Save failed", detail: msg, life: 4000 });
  } finally {
    saving.value = false;
  }
}
</script>
