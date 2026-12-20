#!/bin/bash

# 创建必要的目录
mkdir -p /var/log/supervisor /app/logs /app/static

echo "=========================================="
echo "AI-Tryon 后端服务启动中..."
echo "环境: ${ENVIRONMENT:-dev}"
echo "Python 版本: $(python --version)"
echo "时区: $(date +%Z)"
echo "=========================================="

# 检查 Python 环境
python --version
if [ $? -ne 0 ]; then
    echo "错误: Python 环境异常！"
    exit 1
fi

# 检查依赖
echo "检查依赖包..."
pip list | grep fastapi
if [ $? -ne 0 ]; then
    echo "警告: FastAPI 未安装，请检查 requirements.txt"
fi

# 检查主程序文件
if [ ! -f "/app/main.py" ]; then
    echo "错误: 找不到 main.py 文件！"
    exit 1
fi

echo "依赖检查完成，启动 Supervisor..."

# 启动 Supervisor
exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf
