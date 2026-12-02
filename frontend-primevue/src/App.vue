<template>
  <RouterView />
  <ApiErrorDialog />
</template>

<script setup lang="ts">
import ApiErrorDialog from "@/components/ApiErrorDialog.vue";
</script>
