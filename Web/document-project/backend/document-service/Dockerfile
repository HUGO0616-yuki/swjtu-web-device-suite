# Document Backend - Dockerfile

FROM python:3.10-slim

WORKDIR /app

# 安装系统依赖 + LibreOffice（用于 Word/Excel/PPT 转 PDF 预览）
# 注：DWG 预览依赖 libredwg 的 dwg2dxf，但 Debian Trixie 源里没有 libredwg-tools；
# 如需 DWG 预览，需额外从源码编译 libredwg（见部署文档）。当前仅 DXF 可预览。
# python3-uno: 系统 python 的 UNO 绑定，供 /usr/local/bin/office_convert.py 调用
#   持久化的 soffice 监听进程，避免每次 `--convert-to` 都冷启动 8-12s。
# netcat-openbsd: entrypoint 用 nc 探测监听端口就绪。
RUN apt-get update && apt-get install -y \
    gcc \
    default-libmysqlclient-dev \
    pkg-config \
    libmagic1 \
    librsvg2-bin \
    libreoffice-writer-nogui \
    libreoffice-calc-nogui \
    libreoffice-impress-nogui \
    python3-uno \
    netcat-openbsd \
    --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# 编译 libredwg (DWG->SVG 预览所需): Debian 官方源(bookworm/trixie)均无 libredwg-tools，
# 用本地预下载的 release dist tarball (0.13.4, 自带 configure 无需 autogen; 服务器无法直连 github 大文件)。
# 产物 /usr/local/bin/dwg2SVG + dwg2dxf + libredwg 运行时库。
# DWG 渲染链路: dwg2SVG 生成 SVG -> rsvg-convert 栅格化为 PNG。
COPY libredwg-0.13.4.tar.gz /tmp/libredwg.tar.gz
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && cd /tmp && tar xzf libredwg.tar.gz \
    && cd libredwg-0.13.4 && ./configure && make -j"$(nproc)" && make install && ldconfig \
    && rm -rf /tmp/libredwg-0.13.4 /tmp/libredwg.tar.gz /var/lib/apt/lists/*

# 复制依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY ./app ./app

# 入口脚本（启动 soffice 监听 + uvicorn）与 UNO 桥接转换器
COPY scripts/entrypoint.sh /app/entrypoint.sh
COPY scripts/office_convert.py /usr/local/bin/office_convert.py
RUN chmod +x /app/entrypoint.sh /usr/local/bin/office_convert.py

# 创建上传目录
RUN mkdir -p /app/uploads

# 创建用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8003

# entrypoint 会先启动 soffice 监听进程，再 exec uvicorn
CMD ["/app/entrypoint.sh", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
