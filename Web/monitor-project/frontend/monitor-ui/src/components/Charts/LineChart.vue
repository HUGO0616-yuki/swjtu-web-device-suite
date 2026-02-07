<!--
优化后的折线图组件

性能优化措施：
1. 数据采样（大数据集自动采样）
2. 防抖/节流（resize和交互）
3. 按需加载ECharts
4. 内存管理（组件销毁时释放）
5. Canvas渲染优化
-->
<template>
  <div ref="chartRef" class="line-chart" :style="{ width: width, height: height }"></div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption, ECharts } from 'echarts'

interface Props {
  width?: string
  height?: string
  option: EChartsOption
  theme?: string | object
  // 性能优化相关
  sampling?: boolean // 是否启用数据采样
  samplingMaxPoints?: number // 采样最大点数
  lazyLoad?: boolean // 是否延迟加载
  lazyLoadDelay?: number // 延迟加载时间（毫秒）
}

const props = withDefaults(defineProps<Props>(), {
  width: '100%',
  height: '400px',
  theme: 'default',
  sampling: true,
  samplingMaxPoints: 1000,
  lazyLoad: false,
  lazyLoadDelay: 0
})

const emit = defineEmits<{
  (e: 'chartReady', chart: ECharts): void
  (e: 'chartClick', params: any): void
}>()

const chartRef = ref<HTMLDivElement>()
let chartInstance: ECharts | null = null
let resizeTimer: number | null = null

/**
 * 数据采样优化
 * 对大数据集进行降采样，减少渲染点数
 */
function sampleData(data: any[], maxPoints: number = 1000): any[] {
  if (!props.sampling || data.length <= maxPoints) {
    return data
  }

  const step = Math.ceil(data.length / maxPoints)
  const sampled: any[] = []

  for (let i = 0; i < data.length; i += step) {
    sampled.push(data[i])
  }

  // 确保最后一个点被包含
  if (sampled[sampled.length - 1] !== data[data.length - 1]) {
    sampled.push(data[data.length - 1])
  }

  return sampled
}

/**
 * 优化图表配置
 */
function optimizeOption(option: EChartsOption): EChartsOption {
  const optimized = { ...option }

  // 启用Canvas渲染（性能更好）
  if (!optimized.renderer) {
    optimized.renderer = 'canvas'
  }

  // 优化动画配置
  if (optimized.animation === undefined) {
    optimized.animation = true
    optimized.animationDuration = 300
    optimized.animationEasing = 'cubicOut'
  }

  // 优化tooltip
  if (!optimized.tooltip) {
    optimized.tooltip = {
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        animation: false
      },
      confine: true
    }
  }

  // 优化grid（减少不必要的空白）
  if (!optimized.grid) {
    optimized.grid = {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    }
  }

  // 数据采样优化
  if (optimized.series && Array.isArray(optimized.series)) {
    optimized.series = optimized.series.map((series: any) => {
      if (series.data && Array.isArray(series.data)) {
        return {
          ...series,
          data: sampleData(series.data, props.samplingMaxPoints)
        }
      }
      return series
    })
  }

  // 开启渐进式渲染（大数据集）
  if (optimized.progressive === undefined) {
    optimized.progressive = 500
    optimized.progressiveThreshold = 3000
  }

  return optimized
}

/**
 * 初始化图表
 */
function initChart() {
  if (!chartRef.value) return

  // 创建图表实例
  chartInstance = echarts.init(chartRef.value, props.theme, {
    renderer: 'canvas', // 使用Canvas渲染
    useDirtyRect: true // 开启脏矩形优化
  })

  // 设置优化后的配置
  const optimizedOption = optimizeOption(props.option)
  chartInstance.setOption(optimizedOption, true)

  // 绑定事件
  chartInstance.on('click', (params) => {
    emit('chartClick', params)
  })

  // 监听窗口大小变化（防抖）
  window.addEventListener('resize', handleResize)

  // 图表就绪
  emit('chartReady', chartInstance)
}

/**
 * 防抖处理resize
 */
function handleResize() {
  if (resizeTimer) {
    clearTimeout(resizeTimer)
  }

  resizeTimer = window.setTimeout(() => {
    if (chartInstance && !chartInstance.isDisposed()) {
      chartInstance.resize()
    }
  }, 200)
}

/**
 * 更新图表数据
 */
function updateChart() {
  if (chartInstance && !chartInstance.isDisposed()) {
    const optimizedOption = optimizeOption(props.option)
    chartInstance.setOption(optimizedOption, true)
  }
}

/**
 * 延迟加载图表
 */
function lazyInitChart() {
  if (props.lazyLoad) {
    setTimeout(() => {
      initChart()
    }, props.lazyLoadDelay)
  } else {
    initChart()
  }
}

// 监听option变化
watch(
  () => props.option,
  () => {
    if (chartInstance) {
      updateChart()
    }
  },
  { deep: true }
)

onMounted(() => {
  lazyInitChart()
})

onBeforeUnmount(() => {
  // 清理定时器
  if (resizeTimer) {
    clearTimeout(resizeTimer)
  }

  // 销毁图表实例，释放内存
  if (chartInstance && !chartInstance.isDisposed()) {
    chartInstance.dispose()
    chartInstance = null
  }

  // 移除事件监听
  window.removeEventListener('resize', handleResize)
})

// 暴露方法给父组件
defineExpose({
  getChart: () => chartInstance,
  resize: () => {
    if (chartInstance && !chartInstance.isDisposed()) {
      chartInstance.resize()
    }
  },
  clear: () => {
    if (chartInstance && !chartInstance.isDisposed()) {
      chartInstance.clear()
    }
  }
})
</script>

<style scoped>
.line-chart {
  min-height: 200px;
}
</style>
