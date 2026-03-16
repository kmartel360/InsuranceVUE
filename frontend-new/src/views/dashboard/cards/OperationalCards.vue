<script setup lang="ts">
import { useRouter } from 'vue-router'

defineOptions({ inheritAttrs: false })

interface Props {
  cardId?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  recentActivities?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  overdueActivities?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  recentDocuments?: any[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  policyTransactions?: any[]
  priorityColor?: (priority: string) => string
  formatDate?: (date: string) => string
}

const props = defineProps<Props>()

const router = useRouter()

const navigateToClient = (customerCode: string) => {
  router.push(`/clients/${customerCode}`)
}

const fmtDate = (s?: string | null): string => props.formatDate?.(s ?? '') ?? ''
const priorityColorSafe = (p?: string | null): string => props.priorityColor?.(p ?? '') ?? ''
</script>

<template>
  <div v-bind="$attrs">
  <!-- Recent Activities -->
  <template v-if="cardId === 'recent-activities'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Recent Activities</span>
      <VBtn size="small" variant="text" to="/activities">View All</VBtn>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="recentActivities?.length" lines="two">
        <VListItem
          v-for="activity in recentActivities"
          :key="activity.id"
          class="cursor-pointer"
          @click="navigateToClient(activity.client_customer_code)"
        >
          <VListItemTitle>{{ activity.title }}</VListItemTitle>
          <VListItemSubtitle>
            {{ activity.client_customer_code }} · {{ activity.activity_type }}
          </VListItemSubtitle>
          <template #append>
            <VChip
              size="small"
              :color="priorityColorSafe(activity.priority)"
            >
              {{ activity.priority }}
            </VChip>
          </template>
        </VListItem>
      </VList>
      <p
        v-else
        class="text-body-medium text-medium-emphasis"
      >
        No open activities
      </p>
    </VCardText>
  </template>

  <!-- Overdue Activities -->
  <template v-else-if="cardId === 'overdue-activities'">
    <VCardTitle class="d-flex align-center">
      <VIcon icon="lucide:bell-ring" color="error" class="me-2" />
      Overdue Follow-ups
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="overdueActivities?.length" density="compact">
        <VListItem
          v-for="activity in overdueActivities"
          :key="activity.id"
          class="cursor-pointer"
          @click="navigateToClient(activity.client_customer_code)"
        >
          <VListItemTitle class="text-body-medium">{{ activity.title }}</VListItemTitle>
          <VListItemSubtitle class="text-body-small text-error">
            {{ activity.client_customer_code }} · Due {{ fmtDate(activity.follow_up_date) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <div v-else class="text-center py-4">
        <VIcon icon="lucide:check-circle" size="32" color="success" />
        <div class="text-body-small mt-2">No overdue follow-ups</div>
      </div>
    </VCardText>
  </template>

  <!-- Recent Documents -->
  <template v-else-if="cardId === 'recent-documents'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Recent Documents</span>
      <VBtn size="small" variant="text" to="/documents">View All</VBtn>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="recentDocuments?.length" lines="two">
        <VListItem v-for="doc in recentDocuments" :key="doc.id">
          <template #prepend>
            <VIcon icon="lucide:file-text" />
          </template>
          <VListItemTitle class="text-body-medium">{{ doc.file_name }}</VListItemTitle>
          <VListItemSubtitle class="text-body-small">
            {{ doc.customer_code }} • {{ fmtDate(doc.upload_date) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">No documents yet</p>
    </VCardText>
  </template>

  <!-- Recent Policy Transactions -->
  <template v-else-if="cardId === 'policy-transactions'">
    <VCardTitle>Recent Policy Transactions</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="policyTransactions?.length" lines="two">
        <VListItem 
          v-for="event in policyTransactions" 
          :key="event.id"
          class="cursor-pointer"
          @click="navigateToClient(event.customer_code)"
        >
          <template #prepend>
            <VIcon
              icon="lucide:history"
              size="20"
            />
          </template>
          <VListItemTitle class="text-body-medium">
            {{ event.policy_number }}
          </VListItemTitle>
          <VListItemSubtitle class="text-body-small">
            {{ event.event_type }} • {{ fmtDate(event.event_date) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-medium text-medium-emphasis">No recent transactions</p>
    </VCardText>
  </template>
  </div>
</template>
