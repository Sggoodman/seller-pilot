FROM python:3.12-slim

# ghcr.io 在国内网络不可达，uv 改经 pip 安装；依赖走清华 PyPI 镜像
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
ENV UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
RUN uv sync --frozen --no-dev

COPY . .
# fastembed 模型下载走 HF 镜像（Xet 协议禁用）
ENV HF_ENDPOINT=https://hf-mirror.com HF_HUB_DISABLE_XET=1

EXPOSE 8000
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
