/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_SHARED_API_URL: string
  readonly VITE_API_BASE_URL: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

// Element Plus locale module declaration
declare module 'element-plus/dist/locale/zh-cn.mjs' {
  const zhCn: import('element-plus').Language
  export default zhCn
}
