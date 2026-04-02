<template>
  <BaseRejectDialog
    :visible="visible"
    :document="document"
    @update:visible="emit('update:visible', $event)"
    @success="emit('success')"
  />
</template>

<script setup lang="ts">
import BaseRejectDialog from '@/components/RejectDialog.vue'

interface RejectTarget {
  id: number
  title: string
}

defineProps<{
  visible: boolean
  document: RejectTarget | null
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
  (e: 'success'): void
}>()
</script>
