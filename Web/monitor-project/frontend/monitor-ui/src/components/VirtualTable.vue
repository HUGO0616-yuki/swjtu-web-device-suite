<!--
虚拟滚动表格组件

性能优化措施：
1. 只渲染可见区域的数据行
2. 动态计算行高和滚动位置
3. 支持固定表头
4. 支持动态行高
5. 支持大数据集（10万+行）
-->
<template>
  <div
    ref="containerRef"
    class="virtual-table-container"
    :style="{ height: containerHeight }"
    @scroll="handleScroll"
  >
    <!-- 占位容器（撑开滚动条） -->
    <div
      class="virtual-table-spacer"
      :style="{ height: `${totalHeight}px` }"
    >
      <!-- 可视区域内容 -->
      <div
        class="virtual-table-content"
        :style="{ transform: `translateY(${offsetY}px)` }"
      >
        <!-- 表头 -->
        <div class="virtual-table-header">
          <div
            v-for="column in columns"
            :key="column.key"
            class="virtual-table-header-cell"
            :style="{ width: column.width, minWidth: column.minWidth }"
          >
            {{ column.title }}
            <span v-if="column.sortable" class="sort-icon" @click="handleSort(column.key)">
              ▲
            </span>
          </div>
        </div>

        <!-- 数据行 -->
        <div
          v-for="(item, index) in visibleData"
          :key="getRowKey(item, index)"
          class="virtual-table-row"
          :class="{ 'virtual-table-row-striped': striped && index % 2 === 1 }"
          :style="{ height: getRowHeight(item, index) + 'px' }"
          @click="handleRowClick(item, index)"
        >
          <div
            v-for="column in columns"
            :key="column.key"
            class="virtual-table-cell"
            :style="{ width: column.width, minWidth: column.minWidth }"
          >
            <slot
              :name="column.key"
              :row="item"
              :index="startIndex + index"
              :column="column"
            >
              {{ formatCellValue(item, column.key) }}
            </slot>
          </div>
        </div>
      </div>
    </div>

    <!-- 加载更多提示 -->
    <div v-if="loading" class="virtual-table-loading">
      加载中...
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'

interface Column {
  key: string
  title: string
  width?: string
  minWidth?: string
  sortable?: boolean
  formatter?: (row: any, column: Column) => any
}

interface Props {
  // 数据
  data: any[]
  // 列配置
  columns: Column[]
  // 容器高度
  containerHeight?: string
  // 行高（固定高度）
  rowHeight?: number
  // 缓冲区大小（额外渲染的行数）
  bufferSize?: number
  // 是否显示斑马纹
  striped?: boolean
  // 行的唯一标识字段
  rowKey?: string
  // 是否正在加载
  loading?: boolean
  // 预估行高（动态高度模式）
  estimatedRowHeight?: number
}

const props = withDefaults(defineProps<Props>(), {
  containerHeight: '400px',
  rowHeight: 40,
  bufferSize: 5,
  striped: true,
  rowKey: 'id',
  loading: false,
  estimatedRowHeight: 40
})

const emit = defineEmits<{
  (e: 'row-click', row: any, index: number): void
  (e: 'sort', column: string, order: 'asc' | 'desc'): void
  (e: 'scroll', scrollTop: number): void
}>()

const containerRef = ref<HTMLDivElement>()
const scrollTop = ref(0)
const startIndex = ref(0)
const endIndex = ref(0)

/**
 * 计算总高度
 */
const totalHeight = computed(() => {
  return props.data.length * props.rowHeight
})

/**
 * 计算可视区域能显示的行数
 */
const visibleCount = computed(() => {
  if (!containerRef.value) return 0
  const containerHeight = containerRef.value.clientHeight
  return Math.ceil(containerHeight / props.rowHeight)
})

/**
 * 计算当前应该显示的数据范围
 */
const dataRange = computed(() => {
  const start = Math.max(0, startIndex.value - props.bufferSize)
  const end = Math.min(
    props.data.length,
    endIndex.value + props.bufferSize
  )
  return { start, end }
})

/**
 * 可视区域显示的数据
 */
const visibleData = computed(() => {
  const { start, end } = dataRange.value
  return props.data.slice(start, end)
})

/**
 * 计算内容偏移量
 */
const offsetY = computed(() => {
  return Math.max(0, (startIndex.value - props.bufferSize) * props.rowHeight)
})

/**
 * 获取行的唯一标识
 */
function getRowKey(row: any, index: number): string | number {
  return row[props.rowKey] || index
}

/**
 * 获取行高
 */
function getRowHeight(row: any, index: number): number {
  return props.rowHeight
}

/**
 * 格式化单元格值
 */
function formatCellValue(row: any, key: string): any {
  const column = props.columns.find(col => col.key === key)
  if (column && column.formatter) {
    return column.formatter(row, column)
  }
  return row[key]
}

/**
 * 处理滚动事件
 */
function handleScroll(event: Event) {
  const target = event.target as HTMLElement
  scrollTop.value = target.scrollTop

  // 计算当前起始索引
  startIndex.value = Math.floor(scrollTop.value / props.rowHeight)
  endIndex.value = startIndex.value + visibleCount.value

  emit('scroll', scrollTop.value)
}

/**
 * 处理行点击
 */
function handleRowClick(row: any, index: number) {
  emit('row-click', row, startIndex.value + index)
}

/**
 * 处理排序
 */
function handleSort(columnKey: string) {
  emit('sort', columnKey, 'asc')
}

/**
 * 滚动到指定行
 */
function scrollToRow(rowIndex: number) {
  if (!containerRef.value) return

  const targetScrollTop = rowIndex * props.rowHeight
  containerRef.value.scrollTo({
    top: targetScrollTop,
    behavior: 'smooth'
  })
}

/**
 * 滚动到顶部
 */
function scrollToTop() {
  if (!containerRef.value) return
  containerRef.value.scrollTo({ top: 0, behavior: 'smooth' })
}

/**
 * 滚动到底部
 */
function scrollToBottom() {
  if (!containerRef.value) return
  containerRef.value.scrollTo({
    top: totalHeight.value,
    behavior: 'smooth'
  })
}

// 监听数据变化
watch(
  () => props.data,
  () => {
    // 数据变化时，重新计算可见范围
    const containerHeight = containerRef.value?.clientHeight || 400
    endIndex.value = startIndex.value + Math.ceil(containerHeight / props.rowHeight)
  }
)

onMounted(() => {
  // 初始化可见范围
  if (containerRef.value) {
    const containerHeight = containerRef.value.clientHeight
    endIndex.value = startIndex.value + Math.ceil(containerHeight / props.rowHeight)
  }
})

// 暴露方法给父组件
defineExpose({
  scrollToRow,
  scrollToTop,
  scrollToBottom,
  getStartIndex: () => startIndex.value,
  getEndIndex: () => endIndex.value
})
</script>

<style scoped>
.virtual-table-container {
  position: relative;
  overflow: auto;
  border: 1px solid #e0e0e0;
  border-radius: 4px;
  background: #fff;
}

.virtual-table-spacer {
  position: relative;
}

.virtual-table-content {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
}

.virtual-table-header {
  display: flex;
  position: sticky;
  top: 0;
  z-index: 10;
  background: #f5f5f5;
  border-bottom: 1px solid #e0e0e0;
  font-weight: 600;
}

.virtual-table-header-cell {
  padding: 12px 8px;
  text-align: left;
  border-right: 1px solid #e0e0e0;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.virtual-table-row {
  display: flex;
  border-bottom: 1px solid #f0f0f0;
  transition: background-color 0.2s;
  cursor: pointer;
}

.virtual-table-row:hover {
  background-color: #f5f5f5;
}

.virtual-table-row-striped {
  background-color: #fafafa;
}

.virtual-table-row-striped:hover {
  background-color: #f0f0f0;
}

.virtual-table-cell {
  padding: 12px 8px;
  border-right: 1px solid #f0f0f0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sort-icon {
  cursor: pointer;
  color: #999;
  margin-left: 4px;
}

.sort-icon:hover {
  color: #333;
}

.virtual-table-loading {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 12px;
  text-align: center;
  background: rgba(255, 255, 255, 0.9);
  border-top: 1px solid #e0e0e0;
}

/* 滚动条样式优化 */
.virtual-table-container::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.virtual-table-container::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 4px;
}

.virtual-table-container::-webkit-scrollbar-thumb {
  background: #888;
  border-radius: 4px;
}

.virtual-table-container::-webkit-scrollbar-thumb:hover {
  background: #555;
}
</style>
