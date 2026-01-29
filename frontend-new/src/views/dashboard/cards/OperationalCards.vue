<script setup>
defineOptions({
  inheritAttrs: false
})

const props = defineProps({
  cardId: String,
  recentTodos: Array,
  urgentTodos: Array,
  commercialApps: Array,
  dataIssues: Array,
  expiringCertificates: Array,
  missingDocuments: Array,
  complianceChecklist: Array,
  activityLog: Array,
  unreadMessages: Number,
  priorityColor: Function,
  formatDate: Function
})
</script>

<template>
  <div v-bind="$attrs">
  <!-- Pending Todos -->
  <template v-if="cardId === 'pending-todos'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Pending Todos</span>
      <VBtn size="small" variant="text" to="/todos">View All</VBtn>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="recentTodos.length" lines="two">
        <VListItem
          v-for="todo in recentTodos"
          :key="todo.id"
        >
          <VListItemTitle>{{ todo.task }}</VListItemTitle>
          <VListItemSubtitle>
            {{ todo.customer_code }}
          </VListItemSubtitle>
          <template #append>
            <VChip
              size="small"
              :color="priorityColor(todo.priority)"
            >
              {{ todo.priority }}
            </VChip>
          </template>
        </VListItem>
      </VList>
      <p
        v-else
        class="text-body-2 text-medium-emphasis"
      >
        No pending todos
      </p>
    </VCardText>
  </template>

  <!-- Urgent Todos -->
  <template v-else-if="cardId === 'urgent-todos'">
    <VCardTitle class="d-flex align-center">
      <VIcon icon="ri-alarm-warning-line" color="error" class="me-2" />
      Urgent Tasks
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="urgentTodos.length" density="compact">
        <VListItem
          v-for="todo in urgentTodos"
          :key="todo.id"
        >
          <VListItemTitle class="text-body-2">{{ todo.task }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ todo.customer_code }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <div v-else class="text-center py-4">
        <VIcon icon="ri-checkbox-circle-line" size="32" color="success" />
        <div class="text-caption mt-2">No urgent tasks</div>
      </div>
    </VCardText>
  </template>

  <!-- Commercial Applications -->
  <template v-else-if="cardId === 'commercial-apps'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Commercial Apps</span>
      <VChip size="small">{{ commercialApps.length }}</VChip>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="commercialApps.length" density="compact">
        <VListItem
          v-for="app in commercialApps"
          :key="app.id"
        >
          <VListItemTitle class="text-body-2">{{ app.business_name || 'Unnamed' }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ app.customer_code }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No applications</p>
    </VCardText>
  </template>

  <!-- Data Integrity -->
  <template v-else-if="cardId === 'data-integrity'">
    <VCardTitle class="d-flex align-center justify-space-between">
      <span>Data Quality</span>
      <VBtn size="small" variant="text" to="/data-integrity">View All</VBtn>
    </VCardTitle>
    <VDivider />
    <VCardText>
      <div v-if="dataIssues.length">
        <VAlert
          v-for="(issue, idx) in dataIssues"
          :key="idx"
          :type="issue.severity || 'warning'"
          variant="tonal"
          density="compact"
          class="mb-2"
        >
          {{ issue.policy_number }}: {{ issue.issue }}
        </VAlert>
      </div>
      <div v-else class="text-center py-4">
        <VIcon icon="ri-checkbox-circle-line" size="32" color="success" />
        <div class="text-caption mt-2">All good!</div>
      </div>
    </VCardText>
  </template>

  <!-- Expiring Certificates -->
  <template v-else-if="cardId === 'expiring-certificates'">
    <VCardTitle>Expiring Certificates</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="expiringCertificates.length" density="compact">
        <VListItem v-for="cert in expiringCertificates" :key="cert.id">
          <VListItemTitle class="text-body-2">{{ cert.client_name }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            Expires: {{ formatDate(cert.expiry_date) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No expiring certificates</p>
    </VCardText>
  </template>

  <!-- Missing Documents -->
  <template v-else-if="cardId === 'missing-documents'">
    <VCardTitle>Missing Documents</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="missingDocuments.length" density="compact">
        <VListItem v-for="policy in missingDocuments" :key="policy.id">
          <VListItemTitle class="text-body-2">{{ policy.policy_number }}</VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ policy.customer_code }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">All documents present</p>
    </VCardText>
  </template>

  <!-- Compliance Checklist -->
  <template v-else-if="cardId === 'compliance-checklist'">
    <VCardTitle>Compliance Checklist</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="complianceChecklist.length">
        <VListItem v-for="(item, idx) in complianceChecklist" :key="idx">
          <template #prepend>
            <VIcon
              :icon="item.status === 'completed' ? 'ri-checkbox-circle-line' : 'ri-checkbox-blank-circle-line'"
              :color="item.status === 'completed' ? 'success' : 'grey'"
            />
          </template>
          <VListItemTitle :class="{ 'text-decoration-line-through': item.status === 'completed' }">
            {{ item.task }}
          </VListItemTitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No items</p>
    </VCardText>
  </template>

  <!-- Activity Log -->
  <template v-else-if="cardId === 'activity-log'">
    <VCardTitle>Recent Activity</VCardTitle>
    <VDivider />
    <VCardText>
      <VList v-if="activityLog.length" density="compact">
        <VListItem v-for="(activity, idx) in activityLog" :key="idx">
          <template #prepend>
            <VIcon
              :icon="activity.type === 'client' ? 'ri-user-line' : activity.type === 'policy' ? 'ri-file-list-3-line' : 'ri-checkbox-line'"
              size="20"
            />
          </template>
          <VListItemTitle class="text-body-2">
            {{ activity.type === 'client' ? activity.data.name : activity.type === 'policy' ? activity.data.policy_number : activity.data.task }}
          </VListItemTitle>
          <VListItemSubtitle class="text-caption">
            {{ activity.action }} • {{ formatDate(activity.time) }}
          </VListItemSubtitle>
        </VListItem>
      </VList>
      <p v-else class="text-body-2 text-medium-emphasis">No recent activity</p>
    </VCardText>
  </template>

  <!-- Unread Messages -->
  <template v-else-if="cardId === 'unread-messages'">
    <VCardText class="text-center">
      <VIcon icon="ri-message-3-line" size="48" color="info" class="mb-3" />
      <div class="text-h3">{{ unreadMessages }}</div>
      <div class="text-body-2 text-medium-emphasis">Unread Messages</div>
    </VCardText>
  </template>
  </div>
</template>
