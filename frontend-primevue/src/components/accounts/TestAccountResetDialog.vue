<template>
  <Dialog
    :visible="modelValue"
    header="Reset test account"
    modal
    :style="{ width: 'min(640px, calc(100vw - 2rem))' }"
    :closable="!busy"
    :close-on-escape="!busy"
    @update:visible="emit('update:modelValue', $event)"
  >
    <div class="flex flex-col gap-4">
      <Message severity="warn" :closable="false">
        For fake test data only. This permanently deletes the account, its legacy and rewrite quotes
        and issued policies, financial records, owned documents and files, and exclusive Members.
        This cannot be undone.
      </Message>
      <p class="text-sm text-surface-700 m-0">
        Shared Members, Google contacts, audit history, insurers and agreements are preserved.
        Unexpected references to other records will block the reset.
      </p>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <p v-if="busy" role="status" class="text-sm text-surface-500 m-0">
        {{ working ? "Applying test-account command..." : "Loading reset preview..." }}
      </p>
      <template v-if="state && !busy">
        <Message v-if="!state.enabled" severity="info" :closable="false">
          Reset is disabled. An administrator must enable testing.account_reset_enabled in System
          Settings before marking or deleting fake test data.
        </Message>
        <template v-else>
          <p v-if="!state.is_test_data" class="text-sm text-surface-700 m-0">
            First explicitly designate account {{ customerCode }} as fake test data. Marking it does
            not delete anything. You will review a separate deletion preview afterward.
          </p>
          <template v-if="state.preview">
            <h3 class="text-base font-semibold text-surface-900 m-0">
              {{ state.preview.account_name }} ({{ customerCode }})
            </h3>
            <dl class="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 m-0 text-sm text-surface-700">
              <template v-for="(count, table) in state.preview.counts" :key="table">
                <dt class="break-words">{{ table.replaceAll("_", " ") }}</dt>
                <dd class="m-0 text-right">{{ count }}</dd>
              </template>
              <dt>Files permanently removed</dt>
              <dd class="m-0 text-right">{{ state.preview.file_count }}</dd>
              <dt>Total file size</dt>
              <dd class="m-0 text-right">{{ state.preview.file_bytes.toLocaleString() }} bytes</dd>
            </dl>
            <p class="text-sm text-surface-700 m-0">
              Preserved shared Member IDs:
              {{ state.preview.preserved_member_ids.join(", ") || "None" }}
            </p>
          </template>
          <div class="flex flex-col gap-1">
            <label
              for="test-reset-code"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >
              Type account code {{ customerCode }} to confirm
            </label>
            <InputText
              id="test-reset-code"
              v-model="confirmation"
              autocomplete="off"
              class="w-full"
            />
          </div>
          <Button
            v-if="state.is_test_data"
            label="Remove test designation"
            severity="secondary"
            text
            :disabled="confirmation !== customerCode"
            @click="mark(false)"
          />
        </template>
      </template>
    </div>
    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        :disabled="busy"
        @click="emit('update:modelValue', false)"
      />
      <Button
        label="Reload preview"
        icon="pi pi-refresh"
        severity="secondary"
        :disabled="busy"
        @click="load"
      />
      <Button
        v-if="state?.enabled"
        :label="state.is_test_data ? 'Permanently delete test account' : 'Mark as fake test data'"
        icon="pi pi-trash"
        severity="danger"
        :loading="working"
        :disabled="busy || confirmation !== customerCode || (state.is_test_data && !state.preview)"
        @click="state.is_test_data ? remove() : mark(true)"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { isAxiosError } from "axios";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import {
  testAccountResetApi,
  type TestAccountResetState,
  type TestAccountResetResult,
} from "@/services/testAccountResetApi";

const props = defineProps<{ modelValue: boolean; customerCode: string }>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  marked: [state: Pick<TestAccountResetState, "is_test_data" | "version">];
  reset: [result: TestAccountResetResult];
}>();
const state = ref<TestAccountResetState | null>(null);
const confirmation = ref("");
const error = ref("");
const loading = ref(false);
const working = ref(false);
const busy = computed(() => loading.value || working.value);

function failure(cause: unknown) {
  error.value = isAxiosError<{ message?: string }>(cause)
    ? (cause.response?.data?.message ?? cause.message)
    : cause instanceof Error
      ? cause.message
      : "The command failed. Reload and review before trying again.";
  confirmation.value = "";
  state.value = null;
}

async function load() {
  confirmation.value = "";
  state.value = null;
  error.value = "";
  loading.value = true;
  try {
    state.value = await testAccountResetApi.inspect(props.customerCode);
  } catch (cause) {
    failure(cause);
  } finally {
    loading.value = false;
  }
}

async function mark(value: boolean) {
  if (!state.value?.enabled || confirmation.value !== props.customerCode || busy.value) return;
  working.value = true;
  try {
    const designation = await testAccountResetApi.mark(
      props.customerCode,
      state.value.version,
      confirmation.value,
      value,
    );
    emit("marked", designation);
    await load();
  } catch (cause) {
    failure(cause);
  } finally {
    working.value = false;
  }
}

async function remove() {
  if (
    !state.value?.enabled ||
    !state.value.is_test_data ||
    !state.value.preview ||
    confirmation.value !== props.customerCode ||
    busy.value
  )
    return;
  working.value = true;
  try {
    const result = await testAccountResetApi.reset(
      props.customerCode,
      state.value.preview,
      confirmation.value,
    );
    state.value = null;
    confirmation.value = "";
    emit("reset", result);
  } catch (cause) {
    failure(cause);
  } finally {
    working.value = false;
  }
}

watch(
  () => [props.modelValue, props.customerCode] as const,
  ([visible]) => {
    if (visible) void load();
  },
  { immediate: true },
);
</script>
