"""RAG 知识库服务适配层。

模块组成：
- models.py    : ·kb_documents / kb_chunks 表模型
- embedding.py : 文本向量化（DashScope / Mock）
- reranker.py  : 重排序（DashScope gte-rerank-v2 / Mock）
- retriever.py : 混合检索器（向量 + 关键词 → RRF 融合 → rerank）
- service.py   : RAGService 编排（文档入库 / 混合检索）

上层统一用 get_rag_service() 拿实例：
    from app.services.rag import get_rag_service
"""

from app.services.rag.service import RAGService, get_rag_service

__all__ = ["RAGService", "get_rag_service"]
