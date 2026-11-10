<template>
  <div v-if="compact" class="compact-form">
    <div
      class="compact-form-panels"
      :class="{ 'compact-form-panels--one': schema.compactColumns === 'one' }"
    >
      <div
        v-for="(lane, laneIndex) in compactLanes"
        :key="laneIndex"
        class="compact-form-lane"
        :class="`compact-form-lane--${lane.position}`"
      >
        <section
          v-for="(block, index) in lane.blocks"
          :key="`${block.group ?? 'ungrouped'}-${index}`"
          class="compact-form-panel"
          :style="block.group ? groupStyle(block.group) : undefined"
        >
          <h4 v-if="block.group && groupLabel(block.group)" class="compact-form-heading">
            {{ groupLabel(block.group) }}
          </h4>
          <div
            v-for="(field, idx) in block.fields"
            :key="fieldKey(field) || `${field.type}-${idx}`"
            class="compact-form-row"
            :class="{ 'compact-form-break': field.type === 'break' }"
          >
            <DynamicFormField
              :field="field"
              :value="getFieldValue(field)"
              :options="getFieldOptions(field)"
              :required="isFieldRequired(field)"
              :hint="fieldHint(field)"
              :calc-display="field.type === 'calculated' ? formatCalc(field) : undefined"
              compact
              @update:value="setFieldValue(field, $event)"
            />
          </div>
        </section>
      </div>
    </div>
  </div>
  <div v-else class="grid grid-cols-12 gap-4">
    <template
      v-for="(block, blockIdx) in renderBlocks"
      :key="
        block.group
          ? `g-${block.group}-${blockIdx}`
          : fieldKey(block.fields[0]) || `${block.fields[0].type}-${blockIdx}`
      "
    >
      <!-- Grouped block: colored background panel wrapping its fields -->
      <div
        v-if="block.group"
        class="col-span-12 rounded-lg p-4 grid grid-cols-12 gap-4 content-start"
        :style="groupStyle(block.group)"
      >
        <p
          v-if="groupLabel(block.group)"
          class="col-span-12 text-xs font-semibold uppercase tracking-wider m-0"
        >
          {{ groupLabel(block.group) }}
        </p>
        <div
          v-for="(field, idx) in block.fields"
          :key="fieldKey(field) || `${field.type}-${idx}`"
          :class="[fieldColClass(field), field.type === 'label' ? 'flex items-end' : '']"
        >
          <DynamicFormField
            :field="field"
            :value="getFieldValue(field)"
            :options="getFieldOptions(field)"
            :required="isFieldRequired(field)"
            :hint="fieldHint(field)"
            :calc-display="field.type === 'calculated' ? formatCalc(field) : undefined"
            @update:value="setFieldValue(field, $event)"
          />
        </div>
      </div>

      <!-- Ungrouped single field -->
      <div
        v-else
        :class="[
          fieldColClass(block.fields[0]),
          block.fields[0].type === 'label' ? 'flex items-end' : '',
        ]"
      >
        <DynamicFormField
          :field="block.fields[0]"
          :value="getFieldValue(block.fields[0])"
          :options="getFieldOptions(block.fields[0])"
          :required="isFieldRequired(block.fields[0])"
          :hint="fieldHint(block.fields[0])"
          :calc-display="
            block.fields[0].type === 'calculated' ? formatCalc(block.fields[0]) : undefined
          "
          @update:value="setFieldValue(block.fields[0], $event)"
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from "vue";
import type { FormField, FormComponent } from "@/services/commercialWizardApi";
import { evalFormula } from "./formulaEval";
import DynamicFormField from "./DynamicFormField.vue";
import { orderedCompactGroups } from "./compactGroupOrder";

// ─── Props / emits ──────────────────────────────────────────────────────────

const props = defineProps<{
  schema: FormComponent["field_schema"];
  modelValue: Record<string, any>;
  previewDevice?: "desktop" | "mobile";
}>();

const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>];
}>();
const compact = computed(() => props.schema.layout === "compact");

// ─── Field key — DB stores 'name', TypeScript type has 'key' ────────────────

function fieldKey(field: FormField): string {
  return field.key || (field as any).name || "";
}

// ─── Options normalization — DB may store plain strings e.g. ["AB","BC"] ────

function normalizeOptions(opts: any[]): { label: string; value: string }[] {
  return opts.map((opt) => {
    if (typeof opt === "string") return { label: opt, value: opt };
    if (opt.label !== undefined) return opt;
    if (opt.title !== undefined) return { label: opt.title, value: opt.value ?? opt.title };
    return { label: String(opt), value: String(opt) };
  });
}

// ─── Hint / helper text ───────────────────────────────────────────────────────

function fieldHint(field: FormField): string | undefined {
  return field.helper ?? (field as any).hint;
}

// ─── Grid column + offset classes ───────────────────────────────────────────
// All class names must be static strings — Tailwind v4 cannot detect interpolated names.

const SM: Record<number, string> = {
  1: "sm:col-span-1",
  2: "sm:col-span-2",
  3: "sm:col-span-3",
  4: "sm:col-span-4",
  5: "sm:col-span-5",
  6: "sm:col-span-6",
  7: "sm:col-span-7",
  8: "sm:col-span-8",
  9: "sm:col-span-9",
  10: "sm:col-span-10",
  11: "sm:col-span-11",
  12: "sm:col-span-12",
};
const MD: Record<number, string> = {
  1: "md:col-span-1",
  2: "md:col-span-2",
  3: "md:col-span-3",
  4: "md:col-span-4",
  5: "md:col-span-5",
  6: "md:col-span-6",
  7: "md:col-span-7",
  8: "md:col-span-8",
  9: "md:col-span-9",
  10: "md:col-span-10",
  11: "md:col-span-11",
  12: "md:col-span-12",
};
const LG: Record<number, string> = {
  1: "lg:col-span-1",
  2: "lg:col-span-2",
  3: "lg:col-span-3",
  4: "lg:col-span-4",
  5: "lg:col-span-5",
  6: "lg:col-span-6",
  7: "lg:col-span-7",
  8: "lg:col-span-8",
  9: "lg:col-span-9",
  10: "lg:col-span-10",
  11: "lg:col-span-11",
  12: "lg:col-span-12",
};
const OFFSET: Record<number, string> = {
  1: "col-start-1",
  2: "col-start-2",
  3: "col-start-3",
  4: "col-start-4",
  5: "col-start-5",
  6: "col-start-6",
  7: "col-start-7",
  8: "col-start-8",
  9: "col-start-9",
  10: "col-start-10",
  11: "col-start-11",
  12: "col-start-12",
};
const PREVIEW_SPAN: Record<number, string> = {
  1: "col-span-1",
  2: "col-span-2",
  3: "col-span-3",
  4: "col-span-4",
  5: "col-span-5",
  6: "col-span-6",
  7: "col-span-7",
  8: "col-span-8",
  9: "col-span-9",
  10: "col-span-10",
  11: "col-span-11",
  12: "col-span-12",
};

function fieldColClass(field: FormField): string {
  if (field.type === "break") return "[grid-column:1/-1] h-0 min-h-0 overflow-hidden p-0";
  if (field.type === "divider") return "[grid-column:1/-1]";
  const f = field as any;
  const md = field.md ?? field.width ?? f.cols ?? 12;
  const sm = f.sm as number | undefined;
  const lg = f.lg as number | undefined;
  const offset = f.offset as number | undefined;
  const parts: string[] = ["col-span-12"];
  if (props.previewDevice) {
    const span = props.previewDevice === "desktop" ? (lg ?? md) : 12;
    return [
      PREVIEW_SPAN[span] ?? "col-span-12",
      props.previewDevice === "desktop" && offset ? OFFSET[offset] : "",
    ]
      .filter(Boolean)
      .join(" ");
  }
  if (sm) parts.push(SM[sm] ?? "");
  if (md < 12 || sm || lg) parts.push(MD[md] ?? "");
  if (lg) parts.push(LG[lg] ?? "");
  if (offset) parts.push(OFFSET[offset] ?? "");
  return parts.filter(Boolean).join(" ");
}

// ─── Field visibility ────────────────────────────────────────────────────────

function isFieldVisible(field: FormField): boolean {
  const cond =
    field.conditional ??
    (field.visible_if
      ? { field: field.visible_if.field, value: String(field.visible_if.value), operator: "equals" }
      : undefined);
  if (!cond) return true;
  const controlValue = getValue(cond.field);
  const op = cond.operator ?? "equals";
  if (op === "equals") return String(controlValue) === String(cond.value);
  if (op === "not_equals") return String(controlValue) !== String(cond.value);
  if (op === "truthy") return !!controlValue && controlValue !== "No" && controlValue !== "no";
  if (op === "falsy") return !controlValue || controlValue === "No" || controlValue === "no";
  return true;
}

// ─── Required-if ────────────────────────────────────────────────────────────

function isFieldRequired(field: FormField): boolean {
  if (field.required) return true;
  const ri = field.required_if;
  if (!ri) return false;
  const controlValue = getValue(ri.field);
  const op = ri.operator ?? "equals";
  if (op === "equals") return String(controlValue) === String(ri.value);
  if (op === "truthy") return !!controlValue && controlValue !== "No";
  if (op === "falsy") return !controlValue || controlValue === "No";
  return false;
}

// ─── Dependent options ───────────────────────────────────────────────────────

function getFieldOptions(field: FormField): Array<{ label: string; value: string }> {
  const dep = field.dependent_options;
  if (dep?.control_field && dep?.map) {
    const ctrlVal = String(getValue(dep.control_field) ?? "");
    if (ctrlVal && dep.map[ctrlVal]) return normalizeOptions(dep.map[ctrlVal]);
  }
  return normalizeOptions(field.options ?? []);
}

const visibleFields = computed(() => (props.schema.fields ?? []).filter(isFieldVisible));

// ─── Render blocks — collapse consecutive fields sharing the same `group` ───
// tag into a single wrapper so they can be rendered inside one colored panel.
// Fields with no `group` (or a group that differs from its neighbor) each get
// their own single-field block, matching the original flat layout exactly.

interface RenderBlock {
  group?: string | undefined;
  fields: FormField[];
}

const renderBlocks = computed<RenderBlock[]>(() => {
  const blocks: RenderBlock[] = [];
  for (const field of visibleFields.value) {
    const g = field.group;
    const last = blocks[blocks.length - 1];
    if (last && last.group === g && (g || compact.value)) {
      last.fields.push(field);
    } else {
      blocks.push({ group: g, fields: [field] });
    }
  }
  return blocks;
});

function groupDef(groupKey: string) {
  return props.schema.groups?.find((group) => group.key === groupKey);
}

interface CompactLane {
  position: "flow" | "left" | "right" | "full";
  blocks: RenderBlock[];
}
const compactLanes = computed<CompactLane[]>(() => {
  const groups = orderedCompactGroups(props.schema.groups ?? [], props.schema.fields ?? []);
  const rank = new Map(groups.map((group, index) => [group.key, index]));
  const hasOrder = groups.some((group) => group.order !== undefined);
  const orderedBlocks = renderBlocks.value
    .filter((block) => block.group)
    .sort((a, b) => (rank.get(a.group!) ?? groups.length) - (rank.get(b.group!) ?? groups.length));
  let next = 0;
  const blocks = hasOrder
    ? renderBlocks.value.map((block) => (block.group ? orderedBlocks[next++]! : block))
    : renderBlocks.value;
  const explicitPlacement = blocks.some((block) => {
    const placement = block.group && groupDef(block.group)?.placement;
    return placement && placement !== "auto";
  });
  if (
    props.schema.compactColumns === "one" ||
    (props.schema.compactColumns !== "two" && !explicitPlacement)
  ) {
    return [{ position: "flow", blocks }];
  }
  const lanes: CompactLane[] = [];
  let left: CompactLane | undefined;
  let right: CompactLane | undefined;
  for (const block of blocks) {
    const placement = block.group ? groupDef(block.group)?.placement : "auto";
    if (placement === "full") {
      lanes.push({ position: "full", blocks: [block] });
      left = right = undefined;
      continue;
    }
    if (!left || !right) {
      left = { position: "left", blocks: [] };
      right = { position: "right", blocks: [] };
      lanes.push(left, right);
    }
    const target =
      placement === "left"
        ? left
        : placement === "right"
          ? right
          : left.blocks.length <= right.blocks.length
            ? left
            : right;
    target.blocks.push(block);
  }
  return lanes;
});

function groupStyle(groupKey: string): Record<string, string> {
  const g = groupDef(groupKey);
  if (!g) return {};
  const style: Record<string, string> = {};
  if (g.background) style.backgroundColor = g.background;
  if (g.borderColor) style.border = `1px solid ${g.borderColor}`;
  const background = g.background;
  if (compact.value && background && /^#[\da-f]{6}$/i.test(background)) {
    // Builder color inputs save six-digit hex; keep their labels readable in either theme.
    const channels = [1, 3, 5].map((offset) => {
      const value = Number.parseInt(background.slice(offset, offset + 2), 16) / 255;
      return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    const luminance = 0.2126 * channels[0]! + 0.7152 * channels[1]! + 0.0722 * channels[2]!;
    style["--compact-field-color"] =
      (luminance + 0.05) / 0.05 >= 1.05 / (luminance + 0.05) ? "#000000" : "#ffffff";
  }
  return style;
}

function groupLabel(groupKey: string): string | undefined {
  return groupDef(groupKey)?.label;
}

// ─── Value I/O ───────────────────────────────────────────────────────────────

function getValue(path: string): any {
  if (!path) return undefined;
  const parts = path.split(".");
  let val: any = props.modelValue;
  for (const part of parts) {
    if (val == null) return undefined;
    val = val[part];
  }
  return val;
}

/**
 * Get a field's current value, falling back to field.default when unset.
 * Auto-persists defaults into the model so they appear in form submissions.
 */
function getFieldValue(field: FormField): any {
  const val = getValue(fieldKey(field));
  if (val !== undefined) return val;
  const def = (field as any).default;
  if (def === undefined) return undefined;
  let resolved = def;
  if (field.type === "date" && def === "{{current_date}}") {
    resolved = new Date().toISOString().split("T")[0];
  }
  setValue(fieldKey(field), resolved);
  return resolved;
}

function setValue(path: string, value: any): void {
  if (!path) return;
  const parts = path.split(".");
  const updated = { ...props.modelValue };
  let cursor: any = updated;
  for (let i = 0; i < parts.length - 1; i++) {
    if (cursor[parts[i]] == null || typeof cursor[parts[i]] !== "object") {
      cursor[parts[i]] = {};
    } else {
      cursor[parts[i]] = { ...cursor[parts[i]] };
    }
    cursor = cursor[parts[i]];
  }
  cursor[parts[parts.length - 1]] = value;
  emit("update:modelValue", updated);
}

function setFieldValue(field: FormField, value: any): void {
  setValue(fieldKey(field), value);
}

// ─── Calculated fields ───────────────────────────────────────────────────────
// Write calculated field results into modelValue whenever source values change.
// Guard: only emit when the stored value actually differs to avoid infinite loops.
watch(
  () => props.modelValue,
  (newVal) => {
    const calcFields = (props.schema.fields ?? []).filter((f) => f.type === "calculated");
    if (!calcFields.length) return;
    let updated = { ...newVal };
    let changed = false;
    for (const field of calcFields) {
      const formula = (field as any).formula as string | undefined;
      if (!formula?.trim()) continue;
      const result = evalFormula(formula, updated);
      const key = fieldKey(field);
      if (result !== null && !isNaN(result) && updated[key] !== result) {
        updated[key] = result;
        changed = true;
      }
    }
    if (changed) emit("update:modelValue", updated);
  },
  { deep: true },
);

function formatCalc(field: FormField): string {
  const formula = (field as any).formula as string | undefined;
  if (!formula?.trim()) return "—";
  const result = evalFormula(formula, props.modelValue ?? {});
  if (result === null || isNaN(result)) return "Invalid formula";
  const prefix = (field as any).prefix ?? "";
  const suffix = (field as any).suffix ?? "";
  return `${prefix}${result.toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}${suffix}`;
}
</script>

<style scoped>
.compact-form {
  container-type: inline-size;
}
.compact-form-panels {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
  align-items: start;
}
.compact-form-panel {
  min-width: 0;
  border: 1px solid var(--p-content-border-color);
  border-radius: 6px;
  background: var(--p-content-background);
}
.compact-form-lane--flow {
  display: contents;
}
.compact-form-lane:not(.compact-form-lane--flow) {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
  min-width: 0;
}
.compact-form-lane:empty {
  display: none;
}
.compact-form-lane--full {
  grid-column: 1 / -1;
}
.compact-form-panel:only-child {
  grid-column: 1 / -1;
}
.compact-form-heading {
  margin: 0;
  padding: 0.6rem 0.65rem;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--compact-field-color, var(--p-text-color));
}
.compact-form-row {
  min-width: 0;
  padding: 0.4rem 0.65rem;
  border-bottom: 1px solid var(--p-content-border-color);
}
.compact-form-row:last-child {
  border-bottom: 0;
}
.compact-form-break {
  padding: 0;
  border: 0;
}
@container (min-width: 52rem) {
  .compact-form-panels:not(.compact-form-panels--one) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .compact-form-panels:not(.compact-form-panels--one) > .compact-form-lane:empty {
    display: flex;
  }
}
</style>
