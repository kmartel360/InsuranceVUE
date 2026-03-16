<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted, type Ref } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

interface SearchResult {
  customer_code: string
  name: string
  matching_policy?: string
  phone?: string
  city?: string
  province?: string
}

interface VTextField {
  focus: () => void
}

const router = useRouter()

const isOpen: Ref<boolean> = ref(false)
const searchQuery: Ref<string> = ref('')
const searchResults: Ref<SearchResult[]> = ref([])
const loading: Ref<boolean> = ref(false)
const selectedIndex: Ref<number> = ref(-1)
const searchInput: Ref<VTextField | null> = ref(null)

let searchTimeout: number | undefined = undefined

const searchClients = async (): Promise<void> => {
  if (!searchQuery.value || searchQuery.value.length < 2) {
    searchResults.value = []
    return
  }

  loading.value = true
  try {
    const response = await axios.get<SearchResult[]>('/api/clients/search', {
      params: {
        q: searchQuery.value,
        limit: 10
      }
    })
    searchResults.value = response.data
    selectedIndex.value = -1
  } catch (error) {
    console.error('Error searching clients:', error)
    searchResults.value = []
  } finally {
    loading.value = false
  }
}

watch(searchQuery, (): void => {
  if (searchTimeout) clearTimeout(searchTimeout)
  
  if (!searchQuery.value || searchQuery.value.length < 2) {
    searchResults.value = []
    isOpen.value = false
    return
  }

  searchTimeout = window.setTimeout(() => {
    searchClients()
    isOpen.value = true
  }, 300)
})

const selectClient = (client: SearchResult): void => {
  router.push(`/clients/${client.customer_code}`)
  closeSearch()
}

const openSearch = (): void => {
  isOpen.value = true
  setTimeout(() => {
    searchInput.value?.focus()
  }, 100)
}

const closeSearch = (): void => {
  isOpen.value = false
  searchQuery.value = ''
  searchResults.value = []
  selectedIndex.value = -1
}

const handleKeydown = (event: KeyboardEvent): void => {
  if (event.key === 'ArrowDown') {
    event.preventDefault()
    selectedIndex.value = Math.min(selectedIndex.value + 1, searchResults.value.length - 1)
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    selectedIndex.value = Math.max(selectedIndex.value - 1, -1)
  } else if (event.key === 'Enter' && selectedIndex.value >= 0 && selectedIndex.value < searchResults.value.length) {
    event.preventDefault()
    const result = searchResults.value[selectedIndex.value]
    if (result) {
      selectClient(result)
    }
  } else if (event.key === 'Escape') {
    closeSearch()
  }
}

// Keyboard shortcut (Cmd+K or Ctrl+K)
const handleGlobalKeydown = (event: KeyboardEvent): void => {
  if ((event.metaKey || event.ctrlKey) && event.key === 'k') {
    event.preventDefault()
    searchInput.value?.focus()
  }
}

onMounted(() => {
  document.addEventListener('keydown', handleGlobalKeydown)
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleGlobalKeydown)
})

defineExpose({ openSearch })
</script>

<template>
  <VMenu
    v-model="isOpen"
    :close-on-content-click="false"
    location="bottom"
    offset="8"
    max-width="600"
  >
    <template #activator="{ props }">
      <div class="global-search-wrapper">
        <VTextField
          ref="searchInput"
          v-model="searchQuery"
          v-bind="props"
          placeholder="Search clients..."
          prepend-inner-icon="lucide:search"
          density="compact"
          variant="solo"
          hide-details
          single-line
          class="global-search-input"
          @keydown="handleKeydown"
        >
          <template #append-inner>
            <div class="d-flex align-center gap-1">
              <VBtn
                v-if="searchQuery"
                icon
                size="x-small"
                variant="text"
                @click.stop="closeSearch"
              >
                <VIcon icon="lucide:x" size="16" />
              </VBtn>

            </div>
          </template>
        </VTextField>
      </div>
    </template>

    <VCard
      v-if="searchQuery && searchQuery.length >= 2"
      class="global-search-dropdown"
      elevation="8"
    >
      <!-- Loading -->
      <VProgressLinear
        v-if="loading"
        indeterminate
        color="primary"
      />

      <!-- Results -->
      <VList
        v-if="searchResults.length > 0"
        class="py-0"
        max-height="400"
        style="overflow-y: auto;"
      >
        <VListItem
          v-for="(client, idx) in searchResults"
          :key="client.customer_code"
          :class="{ 'v-list-item--active': idx === selectedIndex }"
          @click="selectClient(client)"
        >
          <template #prepend>
            <VAvatar
              color="primary"
              variant="tonal"
              size="40"
            >
              <VIcon icon="lucide:user" />
            </VAvatar>
          </template>

          <VListItemTitle class="font-weight-medium">
            {{ client.name }}
          </VListItemTitle>
          <VListItemSubtitle>
            <div class="d-flex flex-wrap gap-2 mt-1">
              <VChip
                size="x-small"
                variant="tonal"
                color="primary"
              >
                {{ client.customer_code }}
              </VChip>
              <VChip
                v-if="client.matching_policy"
                size="x-small"
                variant="tonal"
                color="success"
              >
                Policy: {{ client.matching_policy }}
              </VChip>
              <span v-if="client.phone" class="text-body-small">
                {{ client.phone }}
              </span>
              <span v-if="client.city || client.province" class="text-body-small">
                {{ client.city }}{{ client.province ? ', ' + client.province : '' }}
              </span>
            </div>
          </VListItemSubtitle>

          <template #append>
            <VIcon
              icon="lucide:arrow-right"
              size="20"
            />
          </template>
        </VListItem>
      </VList>

      <!-- No Results -->
      <div
        v-else-if="!loading"
        class="pa-6 text-center text-medium-emphasis"
      >
        <VIcon
          icon="lucide:search"
          size="32"
          class="mb-2"
        />
        <div class="text-body-medium">No clients found</div>
      </div>
    </VCard>
  </VMenu>
</template>

<style scoped>
.global-search-wrapper {
  position: relative;
}

.global-search-input {
  max-width: 600px;
  min-width: 250px;
}

/* Responsive adjustments for mobile */
@media (min-width: 960px) {
  .global-search-input {
    min-width: 600px;
  }
}

@media (max-width: 599px) {
  .global-search-input {
    min-width: 200px;
    max-width: calc(100vw - 100px);
  }
}

.global-search-dropdown {
  max-height: 400px;
  overflow: hidden;
}

.meta-key {
  display: inline-block;
  padding: 2px 4px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
  font-size: 11px;
  font-family: monospace;
  line-height: 1;
}

.v-list-item {
  cursor: pointer;
  transition: background-color 0.2s;
}

.v-list-item:hover,
.v-list-item--active {
  background-color: rgba(var(--v-theme-primary), 0.08);
}
</style>
