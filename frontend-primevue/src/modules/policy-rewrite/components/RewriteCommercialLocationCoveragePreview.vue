<script setup lang="ts">
import Message from "primevue/message";
import { defaultCommercialLocationCoverages } from "@/services/policyRewriteApi";
import RewriteCommercialLocationCoverages from "./RewriteCommercialLocationCoverages.vue";

const preview = defaultCommercialLocationCoverages();
</script>

<template>
  <div class="space-y-4">
    <Message severity="info" :closable="false">
      Layout preview only. Location Details is not available yet, so these controls are read-only
      and no location coverage answers are saved.
    </Message>
    <RewriteCommercialLocationCoverages :model-value="preview" readonly />
  </div>
</template>
