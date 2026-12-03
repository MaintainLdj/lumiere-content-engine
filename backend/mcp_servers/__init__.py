"""MCP Server 包：把项目 AI 能力拆成三个标准 MCP 服务对外输出。

- image_server.py : 图片生成服务（端口 8001）
- llm_server.py   : LLM 服务（端口 8002）
- rag_server.py   : 知识库检索服务（端口 8003）

启动方式（在 backend 目录下）：
    .venv/bin/python -m mcp_servers.image_server
    .venv/bin/python -m mcp_servers.llm_server
    .venv/bin/python -m mcp_servers.rag_server

客户端通过 streamable-http 协议连接 http://localhost:<端口>/mcp。
"""
