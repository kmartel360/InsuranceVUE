<script setup lang="ts">
import { ref } from 'vue'

const test = ref('Template Management Works!')
</script>

<template>
  <VContainer>
    <h1>{{ test }}</h1>
    <VBtn @click="$router.push('/admin/template-management')">
      Back
    </VBtn>
  </VContainer>
</template>
