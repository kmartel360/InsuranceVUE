<template>
  <Dialog
    v-model:visible="isVisible"
    header="Close Activity"
    :style="{ width: '500px', maxWidth: '95vw' }"
    modal
    :closable="!saving"
    @hide="reset"
  >
    <div v-if="activity" class="space-y-4 pt-1">
      <!-- Activity summary -->
      <div class="p-3 rounded-[2px] bg-surface-50 border border-surface-200">
        <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-0.5">Activity</p>
        <p class="text-sm font-semibold text-surface-900 m-0">{{ activity.title }}</p>
        <p v-if="activity.client_name" class="text-xs text-surface-500 m-0 mt-0.5">
          {{ activity.client_name }}
        </p>
      </div>

      <!-- Closing note -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Closing Note
          <span class="text-xs text-surface-400 font-normal normal-case ml-1">(optional)</span>
        </label>
        <Textarea
          v-model="closingNote"
          rows="4"
          class="w-full"
          placeholder="Describe the outcome or resolution…"
          :disabled="saving"
          autofocus
        />
      </div>

      <!-- Who + when -->
      <div class="flex items-center gap-5 text-xs text-surface-500">
        <span><i class="pi pi-user mr-1" />{{ auth.user?.username ?? "Unknown" }}</span>
        <span><i class="pi pi-calendar mr-1" />{{ todayLabel }}</span>
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" :disabled="saving" @click="isVisible = false" />
      <Button label="Close Activity" icon="pi pi-check" :loading="saving" @click="confirm" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import { activitiesApi } from "@/services/activitiesApi";
import { useAuthStore } from "@/stores/auth";
import { fmtDate } from "@/utils/datetime";

export interface CloseActivityTarget {
  id: number;
  title: string;
  client_name?: string | null;
}

const props = defineProps<{
  visible: boolean;
  activity: CloseActivityTarget | null;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  closed: [id: number];
}>();

const auth = useAuthStore();
const toast = useToast();

const closingNote = ref("");
const saving = ref(false);

const isVisible = computed({
  get: () => props.visible,
  set: (v) => emit("update:visible", v),
});

const todayLabel = computed(() => fmtDate(new Date().toISOString()));

function reset() {
  closingNote.value = "";
  saving.value = false;
}

async function confirm() {
  if (!props.activity) return;
  saving.value = true;
  try {
    const trimmedNote = closingNote.value.trim();
    await activitiesApi.update(props.activity.id, {
      status: "closed",
      ...(trimmedNote ? { notes: trimmedNote } : {}),
    });
    toast.add({ severity: "success", summary: "Activity closed", life: 2500 });
    emit("closed", props.activity.id);
    isVisible.value = false;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to close activity",
      life: 3000,
    });
  } finally {
    saving.value = false;
  }
}
</script>
