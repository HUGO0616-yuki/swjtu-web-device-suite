<template>
  <el-tree-select
    v-model="selectedId"
    :data="treeNodes"
    :props="treeProps"
    :placeholder="placeholder"
    check-strictly
    clearable
    filterable
    :render-after-expand="false"
    :loading="loading"
    :disabled="disabled"
    @change="handleChange"
  />
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { getFolderTree, type Folder } from '@/api/folders'

interface Props {
  modelValue?: number | null
  projectId?: number
  placeholder?: string
  treeData?: Folder[]
  disabled?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: null,
  projectId: undefined,
  placeholder: '选择文件夹',
  treeData: () => [],
  disabled: false
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: number | null): void
  (e: 'select', folder: Folder | null): void
}>()

const loading = ref(false)
const loadedFolders = ref<Folder[]>([])
const selectedId = ref<number | null>(props.modelValue ?? null)

const treeProps = {
  label: 'name',
  value: 'id',
  children: 'children'
} as const

const treeNodes = computed(() => {
  return props.treeData.length > 0 ? props.treeData : loadedFolders.value
})

const findFolderById = (folders: Folder[], id: number | null): Folder | null => {
  if (id == null) return null

  for (const folder of folders) {
    if (folder.id === id) return folder
    if (folder.children?.length) {
      const matched = findFolderById(folder.children, id)
      if (matched) return matched
    }
  }

  return null
}

const loadFolders = async () => {
  if (!props.projectId || props.treeData.length > 0) {
    loadedFolders.value = props.treeData
    return
  }

  loading.value = true
  try {
    const data = await getFolderTree(props.projectId)
    loadedFolders.value = data.folders || []
  } catch (error) {
    console.error('Failed to load folder tree:', error)
    loadedFolders.value = []
  } finally {
    loading.value = false
  }
}

const handleChange = (value: number | null) => {
  selectedId.value = value
  emit('update:modelValue', value)
  emit('select', findFolderById(treeNodes.value, value))
}

watch(
  () => props.modelValue,
  (value) => {
    selectedId.value = value ?? null
  }
)

watch(
  () => props.treeData,
  (value) => {
    if (value.length > 0) {
      loadedFolders.value = value
    }
  },
  { deep: true }
)

watch(
  () => props.projectId,
  () => {
    selectedId.value = props.modelValue ?? null
    loadFolders()
  }
)

onMounted(loadFolders)
</script>
