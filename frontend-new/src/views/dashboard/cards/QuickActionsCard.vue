<script setup>
defineOptions({
  inheritAttrs: false
})
</script>

<template>
  <div v-bind="$attrs">
  <VCardTitle>Quick Actions</VCardTitle>
  <VDivider />
  <VCardText>
    <VRow>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VBtn
          block
          color="primary"
          to="/clients"
        >
          <VIcon
            start
            icon="ri-user-add-line"
          />
          Add Client
        </VBtn>
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VBtn
          block
          color="success"
          to="/policies"
        >
          <VIcon
            start
            icon="ri-file-add-line"
          />
          Add Policy
        </VBtn>
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VBtn
          block
          color="warning"
          to="/todos"
        >
          <VIcon
            start
            icon="ri-add-circle-line"
          />
          Add Todo
        </VBtn>
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VBtn
          block
          color="info"
          to="/clients"
        >
          <VIcon
            start
            icon="ri-search-line"
          />
          Search Clients
        </VBtn>
      </VCol>
    </VRow>
  </VCardText>
  </div>
</template>
