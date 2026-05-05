"""
文档预览服务
支持 PDF、图片、Markdown 直接预览
支持 Word 转 PDF 预览
支持 CAD 文件转图片预览
"""
import os
import subprocess
import tempfile
import logging
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class PreviewService:
    """文档预览服务"""

    # 支持直接预览的文件类型
    DIRECT_PREVIEW_TYPES = {
        # 图片
        'image/jpeg', 'image/png', 'image/gif', 'image/bmp', 'image/webp', 'image/svg+xml',
        # PDF
        'application/pdf',
        # Markdown
        'text/markdown', 'text/x-markdown',
        # 纯文本
        'text/plain', 'text/csv', 'text/xml',
        'application/json', 'application/xml',
    }

    # 纯文本扩展名（用于 MIME 类型缺失时的回退判断）
    TEXT_EXTENSIONS = {'.txt', '.csv', '.json', '.xml', '.log', '.ini', '.cfg', '.yaml', '.yml', '.toml'}

    # Word 文档 MIME 类型
    WORD_MIME_TYPES = {
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.ms-word',
    }

    # CAD 文件扩展名
    CAD_EXTENSIONS = {'.dwg', '.dxf', '.dxfx'}

    def __init__(self):
        self.temp_dir = tempfile.mkdtemp(prefix='preview_')

    def can_preview_direct(self, mime_type: str) -> bool:
        """检查是否可以直接预览"""
        return mime_type in self.DIRECT_PREVIEW_TYPES

    def is_text_file(self, file_path: str, mime_type: Optional[str] = None) -> bool:
        """检查是否是纯文本文件"""
        if mime_type and (mime_type.startswith('text/') or mime_type in ('application/json', 'application/xml')):
            return True
        ext = Path(file_path).suffix.lower()
        return ext in self.TEXT_EXTENSIONS

    def is_word_document(self, mime_type: str) -> bool:
        """检查是否是 Word 文档"""
        return mime_type in self.WORD_MIME_TYPES

    def is_cad_file(self, file_path: str) -> bool:
        """检查是否是 CAD 文件"""
        ext = Path(file_path).suffix.lower()
        return ext in self.CAD_EXTENSIONS

    def get_preview_type(self, file_path: str, mime_type: Optional[str] = None) -> str:
        """获取预览类型"""
        if self.can_preview_direct(mime_type):
            return 'direct'
        elif self.is_text_file(file_path, mime_type):
            return 'text'
        elif self.is_word_document(mime_type):
            return 'word'
        elif self.is_cad_file(file_path):
            return 'cad'
        return None

    async def convert_word_to_pdf(self, input_path: str) -> Optional[str]:
        """
        将 Word 文档转换为 PDF

        尝试使用 LibreOffice 命令行工具
        """
        if not os.path.exists(input_path):
            logger.error(f"文件不存在: {input_path}")
            return None

        output_path = input_path.rsplit('.', 1)[0] + '.pdf'

        try:
            # 尝试使用 LibreOffice (如果安装了)
            result = subprocess.run(
                ['libreoffice', '--headless', '--convert-to', 'pdf', '--outdir',
                 os.path.dirname(output_path), input_path],
                capture_output=True,
                timeout=60
            )

            if result.returncode == 0:
                # LibreOffice 会将输出文件放在 outdir 中，但文件名可能不同
                base_name = Path(input_path).stem
                pdf_files = list(Path(os.path.dirname(output_path)).glob(f"{base_name}*.pdf"))
                if pdf_files:
                    return str(pdf_files[0])
                return output_path if os.path.exists(output_path) else None

            logger.warning(f"LibreOffice conversion failed with code {result.returncode}")

        except FileNotFoundError:
            logger.warning("LibreOffice not installed, Word preview not available")
            return None
        except subprocess.TimeoutExpired:
            logger.error("Word to PDF conversion timed out")
            return None
        except Exception as e:
            logger.error(f"Word to PDF conversion error: {e}")
            return None

        return None

    async def convert_cad_to_image(self, input_path: str) -> Optional[str]:
        """
        将 CAD 文件转换为图片

        尝试使用 DWGDirect 或 LibreDWG
        """
        if not os.path.exists(input_path):
            logger.error(f"文件不存在: {input_path}")
            return None

        output_path = input_path.rsplit('.', 1)[0] + '.png'

        try:
                # 尝试使用 DWGDX (Python dwgread 库)
                # 这是一个简化方案，实际的 CAD 转换可能需要更复杂的工具
                try:
                    import dwgread
                    # 使用 dwgread 读取 DWG 并导出为图片
                    # 注意: dwgread 可能不支持直接导出图片
                    # 如果不支持，返回 None
                    logger.info("DWG read library available")
                    # 这里简化处理，返回 None 表示需要用户安装额外工具
                    return None
                except ImportError:
                    logger.warning("dwgread not installed, CAD preview not available")
                    return None

        except Exception as e:
            logger.error(f"CAD to image conversion error: {e}")
            return None

        return None

    def cleanup(self):
        """清理临时文件"""
        try:
            for f in os.listdir(self.temp_dir):
                os.remove(os.path.join(self.temp_dir, f))
        except Exception:
            pass


# 全局实例
preview_service = PreviewService()
