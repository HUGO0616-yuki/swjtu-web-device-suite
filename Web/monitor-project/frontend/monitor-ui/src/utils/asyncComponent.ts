/**
 * 异步组件加载工具
 *
 * 实现组件级代码分割和懒加载
 * 支持加载状态、错误处理和超时控制
 */
import { defineAsyncComponent, type Component } from 'vue'

/**
 * 加载状态组件的属性
 */
interface LoadingComponentProps {
  error?: Error
  attempts: number
}

/**
 * 异步组件选项
 */
interface AsyncComponentOptions {
  /**
   * 加载中显示的组件
   */
  loadingComponent?: Component

  /**
   * 错误时显示的组件
   */
  errorComponent?: Component

  /**
   * 延迟显示加载组件的时间（毫秒）
   * 避免组件加载太快导致闪烁
   */
  delay?: number

  /**
   * 超时时间（毫秒）
   */
  timeout?: number

  /**
   * 重试次数
   */
  retries?: number

  /**
   * 是否在组件挂载时预加载
   */
  prefetch?: boolean
}

/**
 * 默认加载组件
 */
const DefaultLoadingComponent = {
  template: `
    <div class="async-component-loading">
      <div class="loading-spinner"></div>
      <p>加载中...</p>
    </div>
  `
}

/**
 * 默认错误组件
 */
const DefaultErrorComponent = {
  props: ['error'],
  template: `
    <div class="async-component-error">
      <p class="error-message">组件加载失败</p>
      <p v-if="error" class="error-detail">{{ error.message }}</p>
      <button @click="$emit('retry')" class="retry-button">重试</button>
    </div>
  `
}

/**
 * 创建异步组件
 *
 * @param loader 组件加载函数
 * @param options 异步组件选项
 * @returns Vue异步组件
 */
export function createAsyncComponent(
  loader: () => Promise<Component>,
  options: AsyncComponentOptions = {}
) {
  const {
    loadingComponent = DefaultLoadingComponent,
    errorComponent = DefaultErrorComponent,
    delay = 200,
    timeout = 10000,
    retries = 3
  } = options

  return defineAsyncComponent({
    loader,
    loadingComponent,
    errorComponent,
    delay,
    timeout,
    suspensible: false,
    onError(error, retry, fail, attempts) {
      if (attempts <= retries) {
        // 重试加载
        retry()
      } else {
        // 放弃加载
        fail(error)
      }
    }
  })
}

/**
 * 批量预加载组件
 *
 * @param loaders 组件加载函数数组
 */
export function preloadComponents(loaders: Array<() => Promise<Component>>) {
  loaders.forEach(loader => {
    // 在空闲时预加载组件
    if ('requestIdleCallback' in window) {
      (window as any).requestIdleCallback(() => {
        loader().catch(() => {
          // 预加载失败不影响主流程
        })
      })
    } else {
      // 降级方案：使用setTimeout
      setTimeout(() => {
        loader().catch(() => {
          // 预加载失败不影响主流程
        })
      }, 0)
    }
  })
}

/**
 * 创建带缓存的异步组件
 * 组件加载后会缓存，下次直接返回
 */
const componentCache = new Map<string, Component>()

export function createCachedAsyncComponent(
  key: string,
  loader: () => Promise<Component>,
  options: AsyncComponentOptions = {}
) {
  // 如果已缓存，直接返回缓存组件
  if (componentCache.has(key)) {
    return componentCache.get(key)!
  }

  // 创建新的异步组件
  const asyncComponent = createAsyncComponent(loader, options)
  componentCache.set(key, asyncComponent)

  return asyncComponent
}

/**
 * 清除组件缓存
 */
export function clearComponentCache(key?: string) {
  if (key) {
    componentCache.delete(key)
  } else {
    componentCache.clear()
  }
}

/**
 * 创建ECharts异步组件（带重试和错误处理）
 */
export function createEChartsAsyncComponent(
  loader: () => Promise<Component>,
  options: AsyncComponentOptions = {}
) {
  return createAsyncComponent(loader, {
    ...options,
    timeout: 15000, // ECharts组件可能需要更长的加载时间
    delay: 300 // 增加延迟，避免闪烁
  })
}

/**
 * 路由级代码分割配置
 * 将大型页面组件分割成更小的chunk
 */
export const routeComponents = {
  // 懒加载Dashboard组件
  Dashboard: () => import('@/views/Dashboard/index.vue'),

  // 懒加载Devices相关组件
  Devices: () => import('@/views/Devices/index.vue'),
  DeviceMap: () => import('@/views/Devices/Map.vue'),

  // 懒加载Processes组件
  Processes: () => import('@/views/Processes/index.vue'),

  // 懒加载数据查看组件
  Data: () => import('@/views/Data/index.vue'),

  // 懒加载告警管理组件
  Alerts: () => import('@/views/Alerts/index.vue'),

  // 懒加载登录组件
  Login: () => import('@/views/Login/index.vue')
}

/**
 * 业务组件懒加载配置
 * 将常用的业务组件按需加载
 */
export const businessComponents = {
  // 表格组件
  DataTable: () => import('@/components/DataTable/index.vue'),

  // 图表组件
  LineChart: () => import('@/components/Charts/LineChart.vue'),
  BarChart: () => import('@/components/Charts/BarChart.vue'),
  PieChart: () => import('@/components/Charts/PieChart.vue'),
  GaugeChart: () => import('@/components/Charts/GaugeChart.vue'),

  // 表单组件
  SearchForm: () => import('@/components/SearchForm/index.vue'),

  // 对话框组件
  ConfirmDialog: () => import('@/components/ConfirmDialog/index.vue')
}

/**
 * 预加载关键组件
 * 在应用启动后预加载可能用到的组件
 */
export function preloadKeyComponents() {
  const keyComponents = [
    // 预加载Dashboard（首页）
    routeComponents.Dashboard,

    // 预加载设备列表（最常用）
    routeComponents.Devices
  ]

  preloadComponents(keyComponents)
}

export default {
  createAsyncComponent,
  createCachedAsyncComponent,
  createEChartsAsyncComponent,
  preloadComponents,
  clearComponentCache,
  preloadKeyComponents,
  routeComponents,
  businessComponents
}
