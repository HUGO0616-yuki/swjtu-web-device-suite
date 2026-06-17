"""
文档预览服务
支持 PDF、图片、Markdown 直接预览
支持 Word 转 PDF 预览
支持 CAD 文件转图片预览
"""
import asyncio
import os
import subprocess
import tempfile
import logging
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# 全局并发闸门：单次 CAD/Office 转换最长可阻塞 worker 数分钟，
# 不加限制时并发 3+ 个预览请求会把整个 document-service 卡死。
# Semaphore(2) 允许最多 2 个转换同时执行，其余请求排队等待；
# 配合 asyncio.to_thread 把阻塞调用推出事件循环，不影响其他 HTTP 请求。
_CONVERSION_SEMAPHORE = asyncio.Semaphore(2)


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

    # Office 文档 MIME 类型（Word / Excel / PowerPoint）——统一通过 LibreOffice 转 PDF
    OFFICE_MIME_TYPES = {
        # Word
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.ms-word',
        # Excel
        'application/vnd.ms-excel',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'application/vnd.ms-excel.sheet.macroEnabled.12',
        # PowerPoint
        'application/vnd.ms-powerpoint',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'application/vnd.ms-powerpoint.presentation.macroEnabled.12',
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

    def is_office_document(self, mime_type: str) -> bool:
        """检查是否是 Office 文档（Word/Excel/PowerPoint），可经 LibreOffice 转 PDF"""
        return mime_type in self.OFFICE_MIME_TYPES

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
        elif self.is_office_document(mime_type):
            return 'office'
        elif self.is_cad_file(file_path):
            return 'cad'
        return None

    async def convert_office_to_pdf(self, input_path: str) -> Optional[str]:
        """
        将 Office 文档（Word/Excel/PowerPoint）转换为 PDF

        使用 LibreOffice 命令行工具（headless）。
        实际 subprocess.run 是阻塞调用，包在 asyncio.to_thread 里推出事件循环，
        并通过 _CONVERSION_SEMAPHORE 限制并发，防止 worker 被多个慢转换打满。
        """
        if not os.path.exists(input_path):
            logger.error(f"文件不存在: {input_path}")
            return None
        async with _CONVERSION_SEMAPHORE:
            return await asyncio.to_thread(self._convert_office_to_pdf_sync, input_path)

    def _convert_office_to_pdf_sync(self, input_path: str) -> Optional[str]:
        """LibreOffice 转 PDF 的同步实现（在线程池中调用）。

        优先用 UNO 桥接（连持久化 soffice 监听进程，< 2s/次）；
        失败时回退到 `soffice --convert-to`（冷启动 8-12s，但容器外调试场景兜底）。
        """
        output_path = input_path.rsplit('.', 1)[0] + '.pdf'

        # 1) UNO 桥接快路径：调用 /usr/local/bin/office_convert.py（系统 python3）
        try:
            result = subprocess.run(
                ['python3', '/usr/local/bin/office_convert.py', input_path, output_path],
                capture_output=True,
                timeout=60,
            )
            if result.returncode == 0 and os.path.exists(output_path):
                logger.info(f"Office->PDF via UNO bridge: {input_path}")
                return output_path
            stderr = result.stderr.decode('utf-8', errors='replace') if result.stderr else ''
            logger.warning(f"UNO 桥接失败，回退到 soffice --convert-to: {stderr.strip()[:200]}")
        except FileNotFoundError:
            logger.warning("office_convert.py 或 python3 不存在，回退到 soffice --convert-to")
        except subprocess.TimeoutExpired:
            logger.warning("UNO 桥接超时，回退到 soffice --convert-to")

        # 2) 回退：一次性 soffice 进程（冷启动）
        try:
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
            logger.warning("LibreOffice not installed, Office preview not available")
            return None
        except subprocess.TimeoutExpired:
            logger.error("Office to PDF conversion timed out")
            return None
        except Exception as e:
            logger.error(f"Office to PDF conversion error: {e}")
            return None

        return None

    async def convert_cad_to_image(self, input_path: str) -> Optional[str]:
        """
        将 CAD 文件（DWG/DXF）转换为 PNG 图片。

        链路：
        - DWG：优先用 libredwg dwg2SVG + rsvg-convert 直出 PNG (绕开 ezdxf 对
          libredwg DXF 的严格校验失败问题)。失败时回退到 dwg2dxf + ezdxf。
        - DXF：直接用 ezdxf + matplotlib 渲染为 PNG。

        实际 subprocess.run 是阻塞调用，包在 asyncio.to_thread 里推出事件循环，
        并通过 _CONVERSION_SEMAPHORE 限制并发，防止 worker 被多个慢转换打满。

        返回 PNG 临时文件路径；失败返回 None。
        """
        if not os.path.exists(input_path):
            logger.error(f"文件不存在: {input_path}")
            return None
        async with _CONVERSION_SEMAPHORE:
            return await asyncio.to_thread(self._convert_cad_to_image_sync, input_path)

    def _convert_cad_to_image_sync(self, input_path: str) -> Optional[str]:
        """CAD 转 PNG 的同步实现（在线程池中调用）。"""
        ext = Path(input_path).suffix.lower()
        output_path = os.path.join(self.temp_dir, Path(input_path).stem + '.png')

        try:
            # DWG：优先 dwg2GFX 直出 PNG
            if ext == '.dwg':
                if self._render_dwg_to_png_via_libredwg(input_path, output_path):
                    logger.info(f"CAD 转换成功 (dwg2SVG+rsvg-convert): {input_path} -> {output_path}")
                    return output_path
                logger.warning("dwg2SVG/rsvg-convert 不可用或失败，回退到 dwg2dxf + ezdxf 链路")
                # 回退：DWG → DXF → ezdxf
                dxf_path = os.path.join(self.temp_dir, Path(input_path).stem + '.dxf')
                result = subprocess.run(
                    ['dwg2dxf', '-o', dxf_path, input_path],
                    capture_output=True,
                    timeout=120,
                )
                if result.returncode != 0 or not os.path.exists(dxf_path):
                    stderr = result.stderr.decode('utf-8', errors='replace') if result.stderr else ''
                    logger.warning(f"dwg2dxf 转换失败 [code={result.returncode}]: {stderr.strip()}")
                    return None
                if not self._render_dxf_to_png(dxf_path, output_path):
                    return None
                if not os.path.exists(output_path):
                    logger.error("CAD 渲染未生成 PNG 文件")
                    return None
                logger.info(f"CAD 转换成功 (DWG 回退链路): {input_path} -> {output_path}")
                return output_path

            if ext == '.dxf':
                if not self._render_dxf_to_png(input_path, output_path):
                    return None
                if not os.path.exists(output_path):
                    logger.error("CAD 渲染未生成 PNG 文件")
                    return None
                logger.info(f"CAD 转换成功 (DXF): {input_path} -> {output_path}")
                return output_path

            logger.warning(f"不支持的 CAD 扩展名: {ext}")
            return None

        except subprocess.TimeoutExpired:
            logger.error("CAD 转换超时")
            return None
        except Exception as e:
            logger.error(f"CAD to image conversion error: {e}", exc_info=True)
            return None

    @classmethod
    def _render_dwg_to_png_via_libredwg(cls, dwg_path: str, png_path: str) -> bool:
        """
        通过 libredwg dwg2SVG + rsvg-convert 把 DWG 渲染为 PNG。

        链路：DWG -(dwg2SVG stdout)-> SVG -(rsvg-convert)-> PNG
        - dwg2SVG: libredwg 自带，输出矢量 SVG。
        - rsvg-convert: librsvg2-bin 提供，把大尺寸 SVG 栅格化为定宽 PNG。
        - 任一前置依赖缺失或失败时返回 False，由上层回退到 dwg2dxf+ezdxf。
        """
        # 依赖探测：dwg2SVG 和 rsvg-convert 都必须存在
        for tool in ('dwg2SVG', 'rsvg-convert'):
            probe = subprocess.run(['which', tool], capture_output=True, timeout=5)
            if probe.returncode != 0:
                logger.info(f"{tool} 未安装，跳过 DWG->SVG->PNG 链路")
                return False

        svg_path = png_path + '.svg'
        try:
            # 1) dwg2SVG: 把 DWG 渲染为 SVG (写 stdout，stderr 单独捕获)
            with open(svg_path, 'wb') as svg_f:
                proc = subprocess.run(
                    ['dwg2SVG', dwg_path],
                    stdout=svg_f,
                    stderr=subprocess.PIPE,
                    timeout=180,
                )
            if proc.returncode != 0 or not os.path.exists(svg_path) or os.path.getsize(svg_path) == 0:
                stderr = proc.stderr.decode('utf-8', errors='replace') if proc.stderr else ''
                logger.warning(f"dwg2SVG 失败 [code={proc.returncode}]: {stderr[:200]}")
                return False

            # dwg2SVG 输出的 SVG 常含非法 XML 字符 (控制字节)，rsvg-convert 会
            # 报 xmlParseCharError。原地清洗掉 XML 1.0 不允许的控制字符。
            if not cls._sanitize_xml_inplace(svg_path):
                return False

            # 损坏探测：libredwg 解析坐标系损坏的 DWG（典型为 PDF 转 CAD 的产物）
            # 会输出量级荒谬的 viewBox/width/height（如 1e20 1e20 -2e20 -2e20）。
            # 这类 SVG 即使能栅格化也只会得到空白/全黑 PNG，且 rsvg-convert 在
            # 极端尺寸下可能 OOM。提前识别并返回 False，让上层走 dwg2dxf+ezdxf 回退。
            if not cls._validate_svg_geometry(svg_path):
                logger.warning("dwg2SVG 输出 SVG 几何量级异常，疑似 DWG 坐标系损坏")
                return False

            # 2) rsvg-convert: 栅格化 SVG -> PNG (限定最大宽度 2000px，避免超大 PNG)
            result = subprocess.run(
                ['rsvg-convert', '-w', '2000', '-f', 'png', '-o', png_path, svg_path],
                capture_output=True,
                timeout=180,
            )
            if result.returncode == 0 and os.path.exists(png_path) and os.path.getsize(png_path) > 0:
                return True
            stderr = result.stderr.decode('utf-8', errors='replace') if result.stderr else ''
            logger.warning(f"rsvg-convert 失败 [code={result.returncode}]: {stderr[:200]}")
            return False
        except subprocess.TimeoutExpired:
            logger.warning("dwg2SVG/rsvg-convert 超时")
            return False
        except Exception as e:
            logger.warning(f"DWG->SVG->PNG 异常: {e}")
            return False
        finally:
            try:
                if os.path.exists(svg_path):
                    os.remove(svg_path)
            except Exception:
                pass

    @staticmethod
    def _sanitize_xml_inplace(xml_path: str) -> bool:
        """
        原地清洗 libredwg dwg2SVG 输出 SVG 中的非法 XML 内容。

        XML 1.0 仅允许 \\x09 \\x0A \\x0D 及 \\x20+。libredwg 既会写裸控制字节，
        也会写 \&#x1; 这种指向控制字符的字符引用，二者都让 rsvg-convert/libxml
        报 xmlParseCharError。同时移除裸字节与非法字符引用。
        """
        import re
        raw_invalid = re.compile(rb'[\x00-\x08\x0b\x0c\x0e-\x1f]')
        ref_pattern = re.compile(rb'&#(x?)([0-9A-Fa-f]+);')

        def _ref_repl(m: "re.Match[bytes]") -> bytes:
            base = 16 if m.group(1) == b'x' else 10
            try:
                code = int(m.group(2), base)
            except ValueError:
                return m.group(0)
            allowed = (code in (0x9, 0xA, 0xD)
                       or 0x20 <= code <= 0xD7FF
                       or 0xE000 <= code <= 0xFFFD
                       or 0x10000 <= code <= 0x10FFFF)
            return m.group(0) if allowed else b''

        try:
            with open(xml_path, 'rb') as f:
                data = f.read()
            data, n_refs = ref_pattern.subn(_ref_repl, data)
            data, n_raw = raw_invalid.subn(b'', data)
            total = n_refs + n_raw
            if total == 0:
                return True
            with open(xml_path, 'wb') as f:
                f.write(data)
            logger.info(f"SVG 消毒: 移除 {n_refs} 处非法字符引用 + {n_raw} 个裸控制字节")
            return True
        except Exception as e:
            logger.warning(f"SVG 消毒失败: {e}")
            return False

    @staticmethod
    def _validate_svg_geometry(svg_path: str) -> bool:
        """
        检查 dwg2SVG 输出 SVG 的几何参数是否处于合理范围。

        libredwg 解析坐标系损坏的 DWG 时可能输出 viewBox/width/height 量级
        荒谬（如 1e20 1e20 -2e20 -2e20），导致后续 rsvg-convert 生成空白或
        OOM。允许的坐标量级上限取 1e10（即便以 mm 为单位，也覆盖 1 万 km
        量级的工程图）。同时拒绝完全缺失几何头的情况（dwg2SVG 正常输出必带）。
        """
        import re
        try:
            with open(svg_path, 'rb') as f:
                head = f.read(8192)  # viewBox/width/height 总在 SVG 根元素附近
        except Exception as e:
            logger.warning(f"读取 SVG 头部失败: {e}")
            return False

        try:
            text = head.decode('utf-8', errors='replace')
        except Exception:
            return False

        candidates: list[str] = []
        m = re.search(r'viewBox="([^"]+)"', text)
        if m:
            candidates.append(m.group(1))
        for attr in ('width', 'height'):
            m = re.search(rf'{attr}="([^"]+)"', text)
            if m:
                candidates.append(m.group(1))

        if not candidates:
            return False

        threshold = 1e10
        num_token = re.compile(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?')
        for raw in candidates:
            for tok in raw.replace(',', ' ').split():
                m = num_token.match(tok)
                if not m:
                    continue
                try:
                    num = float(m.group(0))
                except ValueError:
                    continue
                if abs(num) > threshold:
                    return False
        return True

    @staticmethod
    def _sanitize_dxf(dxf_path: str) -> str:
        """
        清理 libredwg dwg2dxf 生成的非标准 DXF 文本。

        已知问题：dwg2dxf 在某些 DWG 上会输出截断/越界的 \\U+xxxxxxxx Unicode
        转义（如 '\\U+3fa\\x05'），导致 ezdxf.readfile 与 ezdxf.recover.readfile
        均抛 ValueError: invalid literal for int() with base 16。

        方案：以字节扫描，把所有未跟上 8 位 hex 的 \\U+ 替换成 \\U+00000000，
        保留其余内容不变。落盘到临时文件返回新路径；若无可修复项则返回原路径。
        """
        import re
        bad_unicode = re.compile(rb'\\U\+(?=[0-9A-Fa-f]{0,7}(?![0-9A-Fa-f]))')
        with open(dxf_path, 'rb') as f:
            data = f.read()
        fixed, n = bad_unicode.subn(rb'\\U+00000000', data)
        if n == 0:
            return dxf_path
        sanitized_path = dxf_path + '.sanitized.dxf'
        with open(sanitized_path, 'wb') as f:
            f.write(fixed)
        logger.info(f"DXF 文本消毒完成: 修复 {n} 处非法 \\U+ 转义 -> {sanitized_path}")
        return sanitized_path

    @classmethod
    def _render_dxf_to_png(cls, dxf_path: str, png_path: str) -> bool:
        """用 ezdxf + matplotlib(Agg) 将 DXF 渲染为 PNG。成功返回 True。"""
        try:
            import matplotlib
            matplotlib.use('Agg')  # 无显示环境必需
            import matplotlib.pyplot as plt
            import ezdxf
            from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
            from ezdxf.addons.drawing import RenderContext, Frontend
        except ImportError as e:
            logger.warning(f"ezdxf/matplotlib 未安装，CAD 预览不可用: {e}")
            return False

        sanitized = cls._sanitize_dxf(dxf_path)
        try:
            try:
                doc = ezdxf.readfile(sanitized)
            except ezdxf.DXFStructureError:
                # libredwg 生成的 DXF 可能含非标准结构 (如 sort handle)，
                # 用 ezdxf.recover 模式容错读取修复。
                from ezdxf import recover
                _r = recover.readfile(sanitized)
                doc = _r[0] if isinstance(_r, tuple) else _r
                logger.info("DXF 结构异常，已用 ezdxf.recover 模式加载")
            msp = doc.modelspace()
            fig = plt.figure()
            ax = fig.add_axes([0, 0, 1, 1])
            ctx = RenderContext(doc)
            backend = MatplotlibBackend(ax)
            Frontend(ctx, backend).draw_layout(msp, finalize=True)
            fig.savefig(png_path, dpi=150)
            plt.close(fig)
            return True
        except Exception as e:
            logger.error(f"ezdxf 渲染 DXF 失败: {e}", exc_info=True)
            try:
                plt.close('all')
            except Exception:
                pass
            return False

    def cleanup(self):
        """清理临时文件"""
        try:
            for f in os.listdir(self.temp_dir):
                os.remove(os.path.join(self.temp_dir, f))
        except Exception:
            pass


# 全局实例
preview_service = PreviewService()
