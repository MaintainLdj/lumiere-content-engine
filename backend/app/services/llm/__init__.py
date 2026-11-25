"""LLM 服务适配层。

通过 .env 的 LLM_PROVIDER 切换实现：
- mock   : MockLLMService（默认，不调真实 API）
- ark    : 火山引擎 Doubao（OpenAI 兼容）
- bailian: 百炼 GLM（OpenAI 兼容）

节点代码统一用 get_llm_provider() 拿实例，不关心具体实现。
"""

from app.services.llm.base import LLMProvider
from app.services.llm.factory import get_llm_provider

__all__ = ["LLMProvider", "get_llm_provider"]
