FROM python:3.11.9-slim

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Asia/Jakarta
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PIP_DEFAULT_TIMEOUT=180
ENV PIP_RETRIES=10

# 安装系统依赖
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        supervisor \
        tzdata \
        curl \
        wget \
        ca-certificates \
        netbase \
        gcc \
        g++ \
        make \
        libffi-dev \
        libssl-dev \
        python3-dev \
        build-essential \
        libpq-dev \
        pkg-config \
        libmariadb-dev \
        libjpeg-dev \
        zlib1g-dev \
        libfreetype6-dev \
        liblcms2-dev \
        libwebp-dev \
        libharfbuzz-dev \
        libfribidi-dev \
        libopenjp2-7-dev \
        libtiff5-dev \
        && \
    ln -fs /usr/share/zoneinfo/Asia/Jakarta /etc/localtime && \
    dpkg-reconfigure -f noninteractive tzdata && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# 创建应用目录和日志目录
RUN mkdir -p /app /var/log/supervisor /app/static /app/logs

# 设置工作目录
WORKDIR /app

# 升级 pip 和安装基础工具
RUN pip install --upgrade pip setuptools wheel --no-cache-dir

# 复制 requirements.txt 并安装依赖（使用官方 PyPI 源）
COPY FastapiAdmin/backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制配置文件
COPY config/supervisor/supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# 创建非 root 用户
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app /var/log/supervisor

# 暴露端口
EXPOSE 8001

# 切换到非 root 用户
USER appuser

# 启动命令（start.sh 会通过 volume 从宿主机挂载）
CMD ["/bin/bash", "/app/start.sh"]
