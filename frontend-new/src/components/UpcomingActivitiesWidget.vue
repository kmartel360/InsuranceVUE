<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import activitiesApi from '@/services/activitiesApi'
import { formatDate } from '@/utils/dateFormat'

const router = useRouter()

const upcomingActivities = ref([])
const loading = ref(false)

const priorityColor = priority => {
  const colors = {
    urgent: 'error',
    high: 'warning',
    medium: 'info',
    low: 'success',
  }
  return colors[priority] || 'default'
}

const activityTypeDisplay = type => {
  const types = {
    manual: 'Manual',
    policy_change: 'Policy Change',
    policy_renewal: 'Policy Renewal',
    policy_cancellation: 'Policy Cancellation',
    document_generated: 'Document Generated',
    document_uploaded: 'Document Uploaded',
    email_sent: 'Email Sent',
    certificate_issued: 'Certificate Issued',
    follow_up: 'Follow Up',
    call: 'Call',
    meeting: 'Meeting',
    note: 'Note',
  }
  return types[type] || type
}

const loadUpcomingActivities = async () => {
  loading.value = true
  try {
    const response = await activitiesApi.getUpcomingFollowUps()
    upcomingActivities.value = response.data.items.slice(0, 5) // Top 5
  } catch (error) {
    console.error('Error loading upcoming activities:', error)
  } finally {
    loading.value = false
  }
}

const viewActivity = activity => {
  router.push('/activities')
}

const viewClient = customerCode => {
  if (customerCode) {
    router.push(`/clients/${customerCode}`)
  }
}

onMounted(() => {
  loadUpcomingActivities()
})
</script>

<template>
  <VCard>
    <VCardTitle class="d-flex justify-space-between align-center">
      <div class="d-flex align-center gap-2">
        <VIcon icon="ri-alarm-warning-line" />
        <span>Upcoming Follow-ups</span>
      </div>
      <VBtn
        variant="text"
        size="small"
        append-icon="ri-arrow-right-line"
        @click="router.push('/activities')"
      >
        View All
      </VBtn>
    </VCardTitle>

    <VDivider />

    <VCardText v-if="loading" class="text-center py-8">
      <VProgressCircular indeterminate color="primary" />
    </VCardText>

    <VList v-else-if="upcomingActivities.length > 0" class="py-0">
      <VListItem
        v-for="(activity, index) in upcomingActivities"
        :key="activity.id"
        class="px-4"
        @click="viewActivity(activity)"
      >
        <template #prepend>
          <VChip
            :color="priorityColor(activity.priority)"
            size="x-small"
            class="me-2"
          >
            {{ activity.priority?.toUpperCase() }}
          </VChip>
        </template>

        <VListItemTitle class="text-body-2 font-weight-medium">
          {{ activity.title }}
        </VListItemTitle>

        <VListItemSubtitle class="text-caption">
          <span class="text-primary cursor-pointer" @click.stop="viewClient(activity.client_customer_code)">
            {{ activity.client_name || activity.client_customer_code }}
          </span>
          <span class="mx-1">•</span>
          <span>{{ activity.related_document_category || activityTypeDisplay(activity.activity_type) }}</span>
          <span v-if="activity.follow_up_date" class="mx-1">•</span>
          <span v-if="activity.follow_up_date" class="text-warning">
            {{ formatDate(activity.follow_up_date) }}
          </span>
        </VListItemSubtitle>

        <VDivider v-if="index < upcomingActivities.length - 1" class="mt-2" />
      </VListItem>
    </VList>

    <VCardText v-else class="text-center py-8 text-disabled">
      <VIcon icon="ri-check-double-line" size="48" class="mb-2" />
      <p class="text-body-2">No upcoming follow-ups</p>
    </VCardText>
  </VCard>
</template>

<style scoped>
.cursor-pointer {
  cursor: pointer;
}

.VListItem:hover {
  background-color: rgba(var(--v-theme-on-surface), 0.04);
}
</style>
