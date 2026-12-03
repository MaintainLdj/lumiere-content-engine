"""网络相关公共工具（SSL 上下文构建）。

背景：本机网络环境对阿里云系域名（dashscope.aliyuncs.com /
token-plan.cn-beijing.maas.aliyuncs.com 等）存在 TLS 中间层拦截，
服务器返回的是拦截设备重新签发的证书 —— 浏览器因为信任系统钥匙串里
安装的拦截 CA 而正常访问，但 Python 只信任 certifi 公共 CA，验证必失败。

解决：通过 .env 的 RAG_SSL_VERIFY 开关控制是否校验证书：
- RAG_SSL_VERIFY=false（默认，适配当前网络环境）：跳过证书校验
- RAG_SSL_VERIFY=true（安全网络环境推荐）：使用默认严格验证

embedding / rerank / 爬虫清洗用的 LLM 调用统一走 get_ssl_verify()。
"""

from __future__ import annotations

import ssl

from app.core.config import settings


def get_ssl_verify() -> ssl.SSLContext | bool:
    """返回 httpx 客户端 verify 参数需要的值。

    - RAG_SSL_VERIFY=true  → True（严格验证，交给 certifi 证书库）
    - RAG_SSL_VERIFY=false → CERT_NONE 的 SSLContext（跳过校验）
    """
    if settings.RAG_SSL_VERIFY:
        return True
    # 跳过证书验证：不校验证书链、不校验域名
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx
