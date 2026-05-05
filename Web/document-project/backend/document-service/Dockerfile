# Document Backend - Dockerfile

FROM python:3.10-slim

WORKDIR /app

# 安装系统依赖 + LibreOffice（用于 Word/PPT 转 PDF 预览）
RUN apt-get update && apt-get install -y \
    gcc \
    default-libmysqlclient-dev \
    pkg-config \
    libmagic1 \
    libreoffice-writer-nogui \
    libreoffice-impress-nogui \
    --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY ./app ./app

# 创建上传目录
RUN mkdir -p /app/uploads

# 创建用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8003

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
