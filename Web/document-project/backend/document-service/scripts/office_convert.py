#!/usr/bin/env python3
"""
LibreOffice UNO 桥接 PDF 转换器。

设计动机：每次 `soffice --headless --convert-to pdf` 都会冷启动一个新进程，
加载 user profile + UNO 运行时（约 8-12 秒）。在持久化的 soffice 监听进程上
通过 UNO 桥调用 loadComponentFromURL + storeToURL，单次转换 < 2s。

用法（由 preview.py 通过 subprocess.run 调用）：
    python3 /usr/local/bin/office_convert.py <input_path> <output_pdf_path>

依赖：
- 容器启动时已运行：soffice --headless --accept='socket,host=127.0.0.1,port=2002;urp;'
- python3-uno 已通过 apt 安装（uno.py 落到 /usr/lib/python3/dist-packages/）

注：本镜像 base 是 python:3.10-slim，python3-uno 装到系统 python 的 dist-packages，
不在 /usr/local/lib/python3.10/site-packages 默认搜索路径上。下方 _bootstrap_uno_path
会显式补上，确保 import uno 可用。
"""
import os
import sys


def _bootstrap_uno_path():
    """把系统 python3 的 dist-packages 与 LibreOffice program 目录加入 sys.path。"""
    candidates = [
        "/usr/lib/python3/dist-packages",
        "/usr/lib/libreoffice/program",
    ]
    for p in candidates:
        if os.path.isdir(p) and p not in sys.path:
            sys.path.insert(0, p)


_bootstrap_uno_path()

import uno  # noqa: E402
from com.sun.star.beans import PropertyValue  # noqa: E402
from com.sun.star.connection import NoConnectException  # noqa: E402


LISTENER_URL = "uno:socket,host=127.0.0.1,port=2002;urp;StarOffice.ComponentContext"
CONNECT_TIMEOUT_MS = 5000
RETRY_STEP_MS = 500


def _pv(name: str, value):
    p = PropertyValue()
    p.Name = name
    p.Value = value
    return p


def _resolve_listener(retries: int = 10):
    """连接到本地 soffice 监听进程。监听进程未就绪时短轮询重试。"""
    local_ctx = uno.getComponentContext()
    resolver = local_ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local_ctx
    )
    last_err = None
    for _ in range(retries):
        try:
            return resolver.resolve(LISTENER_URL)
        except NoConnectException as e:
            last_err = e
            import time
            time.sleep(RETRY_STEP_MS / 1000)
    raise RuntimeError(f"无法连接到 soffice 监听进程 (port 2002): {last_err}")


def convert(input_path: str, output_path: str) -> str:
    if not os.path.exists(input_path):
        raise FileNotFoundError(input_path)

    ctx = _resolve_listener()
    smgr = ctx.ServiceManager
    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)

    in_url = "file://" + os.path.abspath(input_path)
    out_url = "file://" + os.path.abspath(output_path)

    load_props = (_pv("Hidden", True), _pv("ReadOnly", True))
    doc = desktop.loadComponentFromURL(in_url, "_blank", 0, load_props)
    if doc is None:
        raise RuntimeError(f"LibreOffice 打开失败：{input_path}")

    try:
        # writer_pdf_Export 对所有 Office 类型 (Word/Excel/PPT) 都生效——
        # LibreOffice 会根据源文档类型选择内部渲染管线。
        store_props = (_pv("FilterName", "writer_pdf_Export"),)
        doc.storeToURL(out_url, store_props)
    finally:
        doc.close(True)

    if not os.path.exists(output_path):
        raise RuntimeError("storeToURL 完成但输出文件未生成")
    return output_path


def main():
    if len(sys.argv) != 3:
        print("usage: office_convert.py <input> <output.pdf>", file=sys.stderr)
        return 2
    try:
        convert(sys.argv[1], sys.argv[2])
        return 0
    except Exception as e:
        print(f"office_convert error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
