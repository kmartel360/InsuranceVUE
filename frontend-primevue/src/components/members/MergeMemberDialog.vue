<template>
  <Dialog
    v-model:visible="visibleModel"
    header="Merge Members"
    :style="{ width: 'min(96vw, 640px)' }"
    modal
    :closable="!merging"
    :close-on-escape="!merging"
    @hide="onHide"
  >
    <div class="space-y-4">
      <p class="text-sm text-surface-500 m-0">
        Pick which record survives. The other member's accounts, policy roles and links will be
        moved onto the survivor, then the duplicate record is permanently deleted.
      </p>

      <!-- Survivor selection -->
      <div class="grid grid-cols-2 gap-3">
        <button
          v-for="m in [memberA, memberB]"
          :key="m.id"
          type="button"
          :disabled="merging"
          class="text-left rounded-[2px] border-2 px-3 py-2.5 transition-colors cursor-pointer"
          :class="
            survivorId === m.id
              ? 'border-primary bg-primary/5!'
              : 'border-surface-200 hover:border-surface-300'
          "
          @click="survivorId = m.id"
        >
          <div class="flex items-center gap-2">
            <i
              class="pi text-base"
              :class="
                survivorId === m.id ? 'pi-check-circle text-primary' : 'pi-circle text-surface-300'
              "
            />
            <span class="text-sm font-semibold text-surface-900">{{ displayName(m) }}</span>
          </div>
          <p class="text-xs text-surface-400 m-0 mt-1 ml-6">
            {{ m.accounts.length }} account{{ m.accounts.length !== 1 ? "s" : "" }} linked
          </p>
        </button>
      </div>

      <div v-if="loadingPreview" class="flex justify-center py-8">
        <ProgressSpinner style="width: 32px; height: 32px" stroke-width="4" />
      </div>

      <Message v-else-if="previewError" severity="error" :closable="false">
        <p class="m-0">{{ previewError }}</p>
        <Button
          label="Reload preview"
          severity="secondary"
          size="small"
          class="mt-2"
          @click="loadPreview"
        />
      </Message>

      <template v-else-if="preview">
        <div class="space-y-3">
          <p class="text-sm text-surface-700 m-0">
            All distinct phone numbers, emails, and addresses will be kept. Only identical entries
            are combined.
          </p>
          <div v-for="group in preview.contact_merge" :key="group.field" class="space-y-2">
            <p class="text-sm font-semibold text-surface-900 m-0">
              {{ fieldLabel(group.field) }}: {{ group.entries.length }} to keep
            </p>
            <template v-if="group.requires_primary_choice">
              <p class="text-sm text-surface-700 m-0">
                Choose the primary entry. Both values will remain.
              </p>
              <label
                v-for="(entry, index) in group.entries"
                :key="index"
                :for="`primary-${group.field}-${index}`"
                class="flex items-start gap-2 text-sm text-surface-700 cursor-pointer"
              >
                <RadioButton
                  v-model="primaryChoices[group.field]"
                  :value="index"
                  :name="`primary-${group.field}`"
                  :input-id="`primary-${group.field}-${index}`"
                />
                <span class="break-words min-w-0">{{ contactLabel(entry) }}</span>
              </label>
            </template>
          </div>
        </div>

        <!-- Field conflicts -->
        <div v-if="preview.field_diffs.length" class="space-y-2">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
            Conflicting fields
          </p>
          <div
            v-for="diff in preview.field_diffs"
            :key="diff.field"
            class="rounded-[2px] border border-surface-200 px-3 py-2"
          >
            <p class="text-xs text-surface-500 m-0 mb-1.5">{{ fieldLabel(diff.field) }}</p>
            <div class="flex flex-col gap-1.5">
              <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
                <RadioButton
                  v-model="overrides[diff.field]"
                  :value="diff.survivor_value"
                  :input-id="`${diff.field}-survivor`"
                />
                <span
                  >{{ diff.survivor_value || "—"
                  }}<span class="text-xs text-surface-400 ml-1">(survivor)</span></span
                >
              </label>
              <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
                <RadioButton
                  v-model="overrides[diff.field]"
                  :value="diff.duplicate_value"
                  :input-id="`${diff.field}-duplicate`"
                />
                <span
                  >{{ diff.duplicate_value || "—"
                  }}<span class="text-xs text-surface-400 ml-1">(other record)</span></span
                >
              </label>
            </div>
          </div>
        </div>

        <!-- What will be moved -->
        <div class="space-y-2">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
            What will move to the survivor
          </p>
          <ul class="text-sm text-surface-700 m-0 pl-5 list-disc space-y-1">
            <li v-if="preview.duplicate_accounts.length">
              {{ preview.duplicate_accounts.length }} account link{{
                preview.duplicate_accounts.length !== 1 ? "s" : ""
              }}: {{ preview.duplicate_accounts.map((a) => a.name).join(", ") }}
            </li>
            <li v-if="preview.duplicate_policy_insured_count">
              {{ preview.duplicate_policy_insured_count }} named-insured role{{
                preview.duplicate_policy_insured_count !== 1 ? "s" : ""
              }}
            </li>
            <li v-if="preview.duplicate_policy_driver_count">
              {{ preview.duplicate_policy_driver_count }} driver role{{
                preview.duplicate_policy_driver_count !== 1 ? "s" : ""
              }}
            </li>
            <li v-if="preview.duplicate_has_google_contact && !preview.survivor_has_google_contact">
              Google Contact link
            </li>
            <li v-if="preview.duplicate_has_auto_profile && !preview.survivor_has_auto_profile">
              Auto driving profile
            </li>
            <li
              v-if="
                !preview.duplicate_accounts.length &&
                !preview.duplicate_policy_insured_count &&
                !preview.duplicate_policy_driver_count &&
                !(preview.duplicate_has_google_contact && !preview.survivor_has_google_contact) &&
                !(preview.duplicate_has_auto_profile && !preview.survivor_has_auto_profile)
              "
              class="text-surface-400"
            >
              Nothing else to move — the duplicate record will simply be deleted.
            </li>
          </ul>
        </div>

        <Message v-if="preview.overlapping_account_codes.length" severity="warn" :closable="false">
          Both records are actively linked to {{ preview.overlapping_account_codes.length }} of the
          same account{{ preview.overlapping_account_codes.length !== 1 ? "s" : "" }} ({{
            preview.overlapping_account_codes.join(", ")
          }}). The survivor's link will be kept active; the duplicate's link will be closed
          (end-dated) so history is preserved.
        </Message>
        <Message v-if="preview.role_collisions.length" severity="warn" :closable="false">
          <p class="m-0 mb-1">
            The duplicate holds a different policy role than the survivor on
            {{ preview.role_collisions.length }} polic{{
              preview.role_collisions.length !== 1 ? "ies" : "y"
            }}
            — these roles will be <strong>lost</strong>, not merged:
          </p>
          <ul class="m-0 pl-5 list-disc">
            <li v-for="rc in preview.role_collisions" :key="rc.policy_id">
              {{ rc.policy_number ?? `Policy #${rc.policy_id}` }}: duplicate's "{{
                rc.duplicate_role
              }}" role will be replaced by the survivor's "{{ rc.survivor_role }}" role
            </li>
          </ul>
        </Message>
        <Message
          v-if="preview.duplicate_has_google_contact && preview.survivor_has_google_contact"
          severity="info"
          :closable="false"
        >
          Both records are linked to a Google Contact. The survivor's preferred link will be kept;
          Google Contacts matched to the duplicate will be reassigned to the survivor.
        </Message>
        <Message
          v-if="preview.duplicate_has_auto_profile && preview.survivor_has_auto_profile"
          severity="info"
          :closable="false"
        >
          Both records have an auto driving profile — the survivor's will be kept.
        </Message>
      </template>
    </div>

    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        text
        :disabled="merging"
        @click="visibleModel = false"
      />
      <Button
        label="Merge"
        icon="pi pi-code-merge"
        severity="danger"
        :loading="merging"
        :disabled="loadingPreview || !preview || hasUnresolvedPrimaries"
        @click="confirmMerge"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import RadioButton from "primevue/radiobutton";
import Message from "primevue/message";
import ProgressSpinner from "primevue/progressspinner";
import { useToast } from "primevue/usetoast";
import {
  membersApi,
  type MergeCandidate,
  type MergePreview,
  type MergePrimaryChoices,
} from "@/services/membersApi";

const props = defineProps<{
  visible: boolean;
  memberA: MergeCandidate;
  memberB: MergeCandidate;
}>();

const emit = defineEmits<{
  (e: "update:visible", value: boolean): void;
  (e: "merged", survivorId: number): void;
}>();

const toast = useToast();

const visibleModel = ref(props.visible);
watch(
  () => props.visible,
  (v) => {
    visibleModel.value = v;
    if (v) {
      survivorId.value = props.memberA.id;
      loadPreview();
    }
  },
);
watch(visibleModel, (v) => emit("update:visible", v));

const survivorId = ref(props.memberA.id);
const preview = ref<MergePreview | null>(null);
const loadingPreview = ref(false);
const merging = ref(false);
const overrides = ref<Record<string, string | null>>({});
const primaryChoices = ref<MergePrimaryChoices>({});
const previewError = ref("");
let previewRequest = 0;
const hasUnresolvedPrimaries = computed(
  () =>
    preview.value?.contact_merge.some(
      (group) => group.requires_primary_choice && primaryChoices.value[group.field] === undefined,
    ) ?? false,
);

function displayName(m: MergeCandidate): string {
  if (m.member_type === "entity") return m.company_name ?? "(entity)";
  const parts = [m.first_name, m.last_name].filter(Boolean);
  return parts.join(" ") || "(unnamed)";
}

function fieldLabel(field: string): string {
  const labels: Record<string, string> = {
    company_name: "Company name",
    first_name: "First name",
    last_name: "Last name",
    dob: "Date of birth",
    notes: "Notes",
    phones: "Phone numbers",
    emails: "Email addresses",
    addresses: "Addresses",
  };
  return labels[field] ?? field;
}

function contactLabel(entry: Record<string, unknown>): string {
  return Object.entries(entry)
    .filter(([key, value]) => key !== "is_primary" && value !== null && value !== "")
    .map(([, value]) => (typeof value === "object" ? JSON.stringify(value) : String(value)))
    .join(" · ");
}

function duplicateId(): number {
  return survivorId.value === props.memberA.id ? props.memberB.id : props.memberA.id;
}

async function loadPreview() {
  const request = ++previewRequest;
  loadingPreview.value = true;
  preview.value = null;
  previewError.value = "";
  primaryChoices.value = {};
  try {
    const data = await membersApi.mergePreview(survivorId.value, duplicateId());
    if (request !== previewRequest) return;
    preview.value = data;
    overrides.value = {};
    for (const diff of data.field_diffs) {
      overrides.value[diff.field] = diff.survivor_value;
    }
  } catch {
    if (request !== previewRequest) return;
    previewError.value = "Could not load the merge preview. No changes were made.";
  } finally {
    if (request === previewRequest) loadingPreview.value = false;
  }
}

watch(survivorId, () => {
  if (visibleModel.value) loadPreview();
});

async function confirmMerge() {
  if (!preview.value || loadingPreview.value || merging.value || hasUnresolvedPrimaries.value)
    return;
  merging.value = true;
  try {
    await membersApi.merge(
      survivorId.value,
      duplicateId(),
      overrides.value,
      primaryChoices.value,
      preview.value.preview_token,
      preview.value.survivor.version,
      preview.value.duplicate.version,
    );
    toast.add({ severity: "success", summary: "Members merged", life: 3000 });
    emit("merged", survivorId.value);
    visibleModel.value = false;
  } catch (err: unknown) {
    const message =
      (err as { response?: { data?: { message?: string } } })?.response?.data?.message ??
      "Failed to merge members";
    toast.add({ severity: "error", summary: message, life: 4000 });
    await loadPreview();
  } finally {
    merging.value = false;
  }
}

function onHide() {
  previewRequest++;
  preview.value = null;
  loadingPreview.value = false;
}
</script>
