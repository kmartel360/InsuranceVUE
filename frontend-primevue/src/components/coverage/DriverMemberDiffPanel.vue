<template>
  <div>
    <!-- Header -->
    <div class="flex items-center gap-2 mb-2">
      <span class="text-xs font-semibold text-surface-400 uppercase tracking-wider"
        >PDF vs. on file</span
      >
      <span
        v-if="hasDiffs"
        class="text-xs text-amber-600 bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded font-medium leading-none"
      >
        <i class="pi pi-exclamation-triangle mr-1 text-xs" />{{ diffCount }} discrepanc{{
          diffCount === 1 ? "y" : "ies"
        }}
      </span>
      <span v-else class="text-xs text-emerald-600 font-medium">
        <i class="pi pi-check-circle mr-1" />all fields match
      </span>
    </div>

    <!-- Per-field comparison -->
    <div class="flex flex-col gap-1.5">
      <template v-for="row in diffs" :key="row.field">
        <!-- Matching field: single muted row -->
        <div
          v-if="!row.differs"
          class="grid gap-x-3 text-xs items-center"
          style="grid-template-columns: 80px 1fr 1fr 60px"
        >
          <span class="text-surface-400">{{ row.label }}</span>
          <span class="text-surface-500">{{ row.pdf || "—" }}</span>
          <span class="text-surface-500">{{ row.member || "—" }}</span>
          <span class="text-emerald-600 text-[10px] font-medium">match</span>
        </div>

        <!-- Differing field: two clickable value pills -->
        <div v-else class="rounded-lg border border-amber-200 bg-amber-50/60 px-2.5 py-2">
          <span
            class="text-[10px] font-semibold text-amber-700 uppercase tracking-wider block mb-1.5"
            >{{ row.label }}</span
          >
          <div class="flex gap-2">
            <!-- PDF pill -->
            <button
              type="button"
              class="flex-1 flex flex-col items-start gap-0.5 rounded-md border px-2.5 py-1.5 text-left transition-colors"
              :class="
                fieldChoice(row.field) === 'pdf'
                  ? 'border-violet-400 bg-violet-50 ring-1 ring-violet-300'
                  : 'border-surface-200 bg-white hover:border-surface-300'
              "
              @click="setChoice(row.field, 'pdf')"
            >
              <span
                class="text-[10px] font-semibold uppercase tracking-wider"
                :class="fieldChoice(row.field) === 'pdf' ? 'text-violet-600' : 'text-surface-400'"
              >
                <i class="pi pi-file-pdf mr-0.5" />PDF
              </span>
              <span
                class="text-xs font-semibold"
                :class="fieldChoice(row.field) === 'pdf' ? 'text-violet-900' : 'text-surface-700'"
              >
                {{ row.pdf || "—" }}
              </span>
            </button>

            <!-- App pill -->
            <button
              type="button"
              class="flex-1 flex flex-col items-start gap-0.5 rounded-md border px-2.5 py-1.5 text-left transition-colors"
              :class="
                fieldChoice(row.field) === 'app'
                  ? 'border-emerald-400 bg-emerald-50 ring-1 ring-emerald-300'
                  : 'border-surface-200 bg-white hover:border-surface-300'
              "
              @click="setChoice(row.field, 'app')"
            >
              <span
                class="text-[10px] font-semibold uppercase tracking-wider"
                :class="fieldChoice(row.field) === 'app' ? 'text-emerald-700' : 'text-surface-400'"
              >
                <i class="pi pi-database mr-0.5" />On file
              </span>
              <span
                class="text-xs font-semibold"
                :class="fieldChoice(row.field) === 'app' ? 'text-emerald-900' : 'text-surface-700'"
              >
                {{ row.member || "—" }}
              </span>
            </button>
          </div>
          <p v-if="fieldChoice(row.field) === null" class="text-[10px] text-amber-600 mt-1 m-0">
            Click a value to keep it
          </p>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

export interface DiffRow {
  field: string; // 'first_name' | 'last_name' | 'dob'
  label: string;
  pdf: string | null;
  member: string | null;
  differs: boolean;
}

export type FieldChoices = Record<string, "pdf" | "app" | null>;

const props = defineProps<{
  diffs: DiffRow[];
  driverId: string;
  choices: FieldChoices;
}>();

const emit = defineEmits<{
  (e: "update:choices", val: FieldChoices): void;
}>();

const hasDiffs = computed(() => props.diffs.some((r) => r.differs));
const diffCount = computed(() => props.diffs.filter((r) => r.differs).length);

function fieldChoice(field: string): "pdf" | "app" | null {
  return props.choices[field] ?? null;
}

function setChoice(field: string, choice: "pdf" | "app") {
  const next = props.choices[field] === choice ? null : choice;
  emit("update:choices", { ...props.choices, [field]: next });
}
</script>
