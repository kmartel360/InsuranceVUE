<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Message from "primevue/message";
import { googleCalendarApi } from "@/services/googleCalendarApi";
import { googleReauthVisible } from "@/utils/googleReauth";

const router = useRouter();
const connecting = ref(false);
const connectionError = ref("");

async function reconnect() {
  connecting.value = true;
  connectionError.value = "";
  try {
    const { data } = await googleCalendarApi.getAuthUrl();
    window.location.assign(data.auth_url);
  } catch (error) {
    console.error("Could not start Google reconnection", error);
    connectionError.value =
      "Could not open Google sign-in. Try again or reconnect in Integrations.";
  } finally {
    connecting.value = false;
  }
}

async function openIntegrations() {
  await router.push({ path: "/account-settings", query: { tab: "integrations" } });
  googleReauthVisible.value = false;
}
</script>

<template>
  <Dialog
    v-model:visible="googleReauthVisible"
    header="Reconnect your Google account"
    modal
    :draggable="false"
    :style="{ width: '480px', maxWidth: '95vw' }"
    @show="connectionError = ''"
  >
    <div class="flex items-start gap-3">
      <i class="pi pi-google text-primary text-xl mt-1" aria-hidden="true" />
      <div class="space-y-2">
        <p class="text-sm text-surface-700 m-0">
          Your Google connection has expired, been revoked, or needs additional permissions.
          Reconnect to resume Calendar and Contacts sync.
        </p>
        <p class="text-sm text-surface-700 m-0">
          You are still signed in to InsureManager. You can reconnect now or manage your connection
          in Account Settings.
        </p>
      </div>
    </div>
    <Message v-if="connectionError" severity="error" class="mt-4">{{ connectionError }}</Message>
    <template #footer>
      <div class="flex flex-wrap justify-end gap-2">
        <Button
          label="Not now"
          severity="secondary"
          text
          :disabled="connecting"
          @click="googleReauthVisible = false"
        />
        <Button
          label="Open Integrations"
          icon="pi pi-cog"
          severity="secondary"
          :disabled="connecting"
          @click="openIntegrations"
        />
        <Button
          label="Reconnect Google"
          icon="pi pi-google"
          :loading="connecting"
          @click="reconnect"
        />
      </div>
    </template>
  </Dialog>
</template>
