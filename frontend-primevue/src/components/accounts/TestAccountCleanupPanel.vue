<template>
  <section class="mb-4" aria-label="Test-account file cleanup">
    <Button
      label="Check pending test file cleanup"
      icon="pi pi-refresh"
      severity="secondary"
      size="small"
      :loading="loading"
      :disabled="busyId !== null"
      @click="load"
    />
    <Message v-if="error" severity="error" :closable="false" class="mt-3">{{ error }}</Message>
    <Message v-if="notice" severity="info" :closable="false" class="mt-3">{{ notice }}</Message>
    <div v-if="rows.length" class="mt-3">
      <p class="text-sm text-surface-700">
        These test accounts were deleted, but their file cleanup is unfinished. Retry cleanup, not
        account deletion. Changed files require manual review.
      </p>
      <ul class="list-none p-0 m-0 divide-y divide-surface-200">
        <li
          v-for="row in rows"
          :key="row.reset_id"
          class="flex flex-wrap items-center justify-between gap-3 py-3"
        >
          <div>
            <span class="text-sm font-semibold text-surface-900"
              >Account {{ row.customer_code }}</span
            >
            <p class="text-sm text-surface-500 m-0 break-all">Reset {{ row.reset_id }}</p>
          </div>
          <Button
            label="Retry file cleanup"
            severity="secondary"
            size="small"
            :loading="busyId === row.reset_id"
            :disabled="loading || busyId !== null"
            @click="retry(row.reset_id)"
          />
        </li>
      </ul>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { isAxiosError } from "axios";
import Button from "primevue/button";
import Message from "primevue/message";
import { testAccountResetApi, type PendingTestAccountReset } from "@/services/testAccountResetApi";

const rows = ref<PendingTestAccountReset[]>([]);
const loading = ref(false);
const busyId = ref<string | null>(null);
const error = ref("");
const notice = ref("");

function report(cause: unknown) {
  error.value = isAxiosError<{ message?: string }>(cause)
    ? (cause.response?.data?.message ?? cause.message)
    : cause instanceof Error
      ? cause.message
      : "Could not load or complete file cleanup. Retry later.";
}

async function load() {
  loading.value = true;
  error.value = "";
  notice.value = "";
  try {
    rows.value = await testAccountResetApi.pending();
    if (!rows.value.length) notice.value = "No pending test file cleanup.";
  } catch (cause) {
    report(cause);
  } finally {
    loading.value = false;
  }
}

async function retry(id: string) {
  busyId.value = id;
  error.value = "";
  notice.value = "";
  try {
    const result = await testAccountResetApi.retry(id);
    if (result.cleanup_pending) {
      error.value =
        "File cleanup is still pending. Check server logs and file permissions; changed files require manual review.";
    } else {
      rows.value = rows.value.filter((row) => row.reset_id !== id);
      notice.value = "File cleanup completed.";
    }
  } catch (cause) {
    report(cause);
  } finally {
    busyId.value = null;
  }
}

onMounted(load);
</script>
