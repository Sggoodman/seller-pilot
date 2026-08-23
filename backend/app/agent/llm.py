"""模型客户端封装：对话走智谱编码套餐网关（OpenAI Responses API），embedding 走本地 fastembed。"""

from collections.abc import Iterator
from functools import lru_cache

from openai import OpenAI

from app.config import settings


@lru_cache(maxsize=1)
def openai_client() -> OpenAI:
    if not settings.zai_api_key:
        raise RuntimeError("环境变量 ZAI_API_KEY 未设置")
    return OpenAI(api_key=settings.zai_api_key, base_url=settings.zai_base_url)


@lru_cache(maxsize=1)
def _embed_model():
    import os

    # 国内网络下 huggingface.co 直连易超时，默认走镜像（已被显式设置时不覆盖）
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # 镜像不代理 Xet 存储协议
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=settings.embedding_model)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量向量化（本地 ONNX 推理，无网络依赖）。"""
    if not texts:
        return []
    return [v.tolist() for v in _embed_model().embed(texts)]


def chat_stream(model: str | None = None, **kwargs) -> Iterator:
    """流式调用 Responses API，返回原始事件迭代器。"""
    return openai_client().responses.create(
        model=model or settings.zai_model,
        stream=True,
        **kwargs,
    )


def chat(**kwargs) -> str:
    """非流式调用，直接返回文本（日报等后台任务用）。"""
    resp = openai_client().responses.create(
        model=settings.zai_model,
        stream=False,
        **kwargs,
    )
    texts = [c.text for item in resp.output if item.type == "message"
             for c in item.content if c.type == "output_text"]
    return "".join(texts)
