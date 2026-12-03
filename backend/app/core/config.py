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

    # ===== RAG 知识库配置 =====
    # RAG 总开关：启用后 plan_topics / write_draft 前会先检索知识库注入参考；
    # 检索失败自动降级，不影响主流程
    RAG_ENABLED: bool = True
    # RAG provider: mock（默认，不调真实API，本地哈希伪向量）/ dashscope（百炼）
    RAG_PROVIDER: str = "mock"

    # Embedding 配置（百炼 DashScope 的 OpenAI 兼容接口）
    EMBEDDING_MODEL: str = "text-embedding-v4"
    EMBEDDING_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    EMBEDDING_API_KEY: str = ""     # 留空则复用 LLM_API_KEY（同一把百炼 key）
    EMBEDDING_DIM: int = 1024       # 向量维度，建表后不可改

    # 重排序配置（百炼 DashScope 原生 rerank API，非 OpenAI 兼容）
    RERANK_MODEL: str = "gte-rerank-v2"
    RERANK_BASE_URL: str = "https://dashscope.aliyuncs.com/api/v1"
    RERANK_API_KEY: str = ""       # 留空则复用 LLM_API_KEY

    # 检索与切片参数
    RAG_TOP_K: int = 5              # 最终注入 prompt 的片段数
    RAG_RECALL_K: int = 10          # 语义/关键词每路召回数
    RAG_CHUNK_SIZE: int = 500       # 每个切片的字符数
    RAG_CHUNK_OVERLAP: int = 50     # 相邻切片的重叠字符数

    # SSL 证书校验开关（影响 embedding / rerank / 爬虫清洗的 LLM 调用）
    # 当前本机网络对阿里云系域名（dashscope / token-plan）有 TLS 中间层拦截，
    # Python 侧证书验证必失败（浏览器因信任系统钥匙串里的拦截 CA 而正常），
    # 所以默认 False 跳过验证；更换安全网络环境后建议改回 True
    RAG_SSL_VERIFY: bool = False

    # ===== MCP 服务端口 =====
    # 三个 MCP Server（backend/mcp_servers/ 目录）启动时监听的端口
    MCP_IMAGE_PORT: int = 8001
    MCP_LLM_PORT: int = 8002
    MCP_RAG_PORT: int = 8003

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
