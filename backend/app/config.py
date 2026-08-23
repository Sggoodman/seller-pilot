"""运行期配置：从环境变量与 .env 读取。"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),  # 兼容从 backend/ 或仓库根运行
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 模型（智谱 OpenAI 兼容端点）
    zai_api_key: str = ""
    zai_base_url: str = "https://open.bigmodel.cn/api/v1"
    zai_model: str = "glm-5.3"

    # embedding：编码套餐网关不提供 /embeddings，演示用本地 fastembed（bge-small-zh-v1.5，384 维）
    embedding_model: str = "BAAI/bge-small-zh-v1.5"

    # 数据库与服务
    database_url: str = "postgresql+psycopg://sellerpilot:sellerpilot@localhost:5433/sellerpilot"
    port: int = 8000


settings = Settings()
