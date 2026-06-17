#!/bin/sh
# 容器入口：先启动 LibreOffice 持久监听进程（消除单次转换 8-12s 冷启动），
# 再启动 uvicorn。监听进程崩溃不影响 uvicorn；转换失败时 preview.py 会
# 自动回退到 `soffice --headless --convert-to` 一次性进程。

set -e

# 1) 启动 LibreOffice 监听进程（后台）
#    --headless        : 无界面
#    --accept=socket   : 监听 127.0.0.1:2002，供 UNO 桥客户端连接
#    --norestore ...    : 不弹恢复/欢迎/首次启动对话框
#    --nodefault        : 不创建空文档
echo "[entrypoint] starting soffice listener on 127.0.0.1:2002 ..."
# 关键：连接串里的分号对 shell 是元字符，必须整体单引号包住整个 --accept 参数，
# 否则被切分成 `--accept=socket,host=127.0.0.1,port=2002` + 孤立的 `urp` + ...
soffice --headless \
    --accept='socket,host=127.0.0.1,port=2002;urp;' \
    --norestore --nologo --nodefault --nofirststartwizard \
    --invisible &

# 2) 等监听就绪（最长 15s）
for i in $(seq 1 30); do
    if nc -z 127.0.0.1 2002 2>/dev/null; then
        echo "[entrypoint] soffice listener ready (after ${i}*0.5s)"
        break
    fi
    sleep 0.5
done

# 3) 启动应用
exec "$@"
