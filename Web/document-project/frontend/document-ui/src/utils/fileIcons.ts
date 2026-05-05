/**
 * 文件类型图标映射
 * 根据文件扩展名返回对应的 Element Plus 图标名称和颜色
 */

interface FileIconInfo {
  icon: string
  color: string
  label: string
}

const extensionMap: Record<string, FileIconInfo> = {
  // PDF
  '.pdf': { icon: 'Document', color: '#e74c3c', label: 'PDF' },
  // Word
  '.doc': { icon: 'Document', color: '#2980b9', label: 'Word' },
  '.docx': { icon: 'Document', color: '#2980b9', label: 'Word' },
  // Excel
  '.xls': { icon: 'Grid', color: '#27ae60', label: 'Excel' },
  '.xlsx': { icon: 'Grid', color: '#27ae60', label: 'Excel' },
  // PPT
  '.ppt': { icon: 'DataBoard', color: '#e67e22', label: 'PPT' },
  '.pptx': { icon: 'DataBoard', color: '#e67e22', label: 'PPT' },
  // 图片
  '.png': { icon: 'Picture', color: '#e67e22', label: '图片' },
  '.jpg': { icon: 'Picture', color: '#e67e22', label: '图片' },
  '.jpeg': { icon: 'Picture', color: '#e67e22', label: '图片' },
  '.gif': { icon: 'Picture', color: '#e67e22', label: '图片' },
  '.svg': { icon: 'Picture', color: '#e67e22', label: '图片' },
  '.bmp': { icon: 'Picture', color: '#e67e22', label: '图片' },
  '.webp': { icon: 'Picture', color: '#e67e22', label: '图片' },
  // 视频
  '.mp4': { icon: 'VideoPlay', color: '#8e44ad', label: '视频' },
  '.mov': { icon: 'VideoPlay', color: '#8e44ad', label: '视频' },
  '.avi': { icon: 'VideoPlay', color: '#8e44ad', label: '视频' },
  '.mkv': { icon: 'VideoPlay', color: '#8e44ad', label: '视频' },
  // 音频
  '.mp3': { icon: 'Headset', color: '#1abc9c', label: '音频' },
  '.wav': { icon: 'Headset', color: '#1abc9c', label: '音频' },
  // 压缩包
  '.zip': { icon: 'Files', color: '#9b59b6', label: '压缩包' },
  '.rar': { icon: 'Files', color: '#9b59b6', label: '压缩包' },
  '.7z': { icon: 'Files', color: '#9b59b6', label: '压缩包' },
  '.tar': { icon: 'Files', color: '#9b59b6', label: '压缩包' },
  '.gz': { icon: 'Files', color: '#9b59b6', label: '压缩包' },
  // CAD/工程
  '.dwg': { icon: 'Cpu', color: '#34495e', label: 'CAD' },
  '.dxf': { icon: 'Cpu', color: '#34495e', label: 'CAD' },
  '.step': { icon: 'Cpu', color: '#34495e', label: 'CAD' },
  '.stp': { icon: 'Cpu', color: '#34495e', label: 'CAD' },
  // 文本
  '.txt': { icon: 'Notebook', color: '#7f8c8d', label: '文本' },
  '.md': { icon: 'Notebook', color: '#7f8c8d', label: 'Markdown' },
  '.csv': { icon: 'Grid', color: '#27ae60', label: 'CSV' },
  '.json': { icon: 'Document', color: '#7f8c8d', label: 'JSON' },
  '.xml': { icon: 'Document', color: '#7f8c8d', label: 'XML' },
}

const defaultIcon: FileIconInfo = { icon: 'Document', color: '#95a5a6', label: '文件' }

export function getFileIcon(fileName: string): FileIconInfo {
  if (!fileName) return defaultIcon
  const ext = fileName.toLowerCase().substring(fileName.lastIndexOf('.'))
  return extensionMap[ext] || defaultIcon
}

export function getFileTypeLabel(fileName: string): string {
  return getFileIcon(fileName).label
}

export function getFileTypeColor(fileName: string): string {
  return getFileIcon(fileName).color
}
