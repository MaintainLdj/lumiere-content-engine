from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ===== 数据库 =====
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/aicontent"

    # ===== LLM 配置 =====
    # provider: mock（默认，不调真实API）/ ark（火山）/ bailian（百炼）/ openai / deepseek
    LLM_PROVIDER: str = "mock"
    LLM_MODEL: str = ""
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""

    # ===== 图片生成配置 =====
    # provider: mock（默认，不调真实API）/ ark（火山 Seedream）
    IMAGE_PROVIDER: str = "mock"
    IMAGE_MODEL: str = ""               # doubao-seedream-5-0-flash-260915
    IMAGE_API_KEY: str = ""             # 火山 ark key
    IMAGE_BASE_URL: str = ""            # https://ark.cn-beijing.volces.com/api/v3
    IMAGE_SIZE: str = "2K"              # 1K / 1.5K / 2K
    IMAGE_OUTPUT_FORMAT: str = "png"    # png / jpeg
    IMAGE_WATERMARK: bool = True

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
