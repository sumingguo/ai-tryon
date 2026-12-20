#!/bin/bash

# 鍒涘缓蹇呰鐨勭洰褰?
mkdir -p /var/log/supervisor /app/logs /app/static

echo "=========================================="
echo "AI-Tryon 鍚庣鏈嶅姟鍚姩涓?.."
echo "鐜: ${ENVIRONMENT:-dev}"
echo "Python 鐗堟湰: $(python --version)"
echo "鏃跺尯: $(date +%Z)"
echo "=========================================="

# 妫€鏌?Python 鐜
python --version
if [ $? -ne 0 ]; then
    echo "閿欒: Python 鐜寮傚父锛?
    exit 1
fi

# 妫€鏌ヤ緷璧?
echo "妫€鏌ヤ緷璧栧寘..."
pip list | grep fastapi
if [ $? -ne 0 ]; then
    echo "璀﹀憡: FastAPI 鏈畨瑁咃紝璇锋鏌?requirements.txt"
fi

# 妫€鏌ヤ富绋嬪簭鏂囦欢
if [ ! -f "/app/main.py" ]; then
    echo "閿欒: 鎵句笉鍒?main.py 鏂囦欢锛?
    exit 1
fi

echo "渚濊禆妫€鏌ュ畬鎴愶紝鍚姩 Supervisor..."

# 鍚姩 Supervisor
exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf
