"""文章爬取入库脚本（一次性运行）。

完整流程：
    输入 URL → httpx 抓取网页 → BeautifulSoup 提取正文
    → LLM 清洗格式化（去广告/导航/推荐位）→ 切片 → Embedding → 存入知识库

运行方式（在 backend 目录下，先运行 python -m scripts.init_kb 建表）：
    python -m scripts.crawl_articles            # 爬取内置的 5 个 URL
    python -m scripts.crawl_articles url1 url2  # 爬取指定 URL

说明：
- 单个 URL 失败不影响其余 URL
- LLM_PROVIDER=mock 时跳过 LLM 清洗，直接用原始文本入库（方便先跑通链路）
"""

import asyncio
import sys

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.services.rag import get_rag_service
from app.services.rag.net import get_ssl_verify

# ===== 默认爬取目标（命令行传了 URL 就优先用传入的）=====
DEFAULT_URLS = [
    "https://mp.weixin.qq.com/s?__biz=MjM5ODMwNzQ0MA==&mid=2649978197&idx=2"
    "&sn=19b0bea63d79cced2a36fefdff579376"
    "&chksm=bfda6febb108a2f0773e34c2b51d21569980a1aea544f206d2e5de0dc9e5bc076d06f67106fc"
    "&scene=27",
    "https://news.sohu.com/a/897453629_119097",
    "https://caifuhao.eastmoney.com/news/20230704172830830521730",
    "https://baijiahao.baidu.com/s?id=1757718058128268880&wfr=spider&for=pc",
    "https://www.jiemian.com/article/9262609.html",
]

# 请求头：伪装成 Chrome 浏览器（很多网站会拒绝无 UA 的请求）
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# 常见正文容器选择器：按优先级从上往下尝试，谁先命中且文本够长就用谁
CONTENT_SELECTORS = [
    "#js_content",        # 微信公众号正文容器
    "#article-content",   # 部分站点
    ".article-content",   # 界面新闻 / 百家号常见
    ".article",           # 搜狐
    "#content",           # 通用
    "article",            # HTML5 语义标签
]

# 正文最短长度：低于这个值视为没抓到正文（抓到的是广告位/验证页等）
MIN_CONTENT_LEN = 200

# LLM 清洗时单次送入的最大字符数（超长文章分段清洗再拼接，
# 避免输出超过模型的 max_tokens 上限被截断）
CLEAN_CHUNK_CHARS = 2000

# 清洗提示词：让 LLM 只保留正文，不改写、不删减、不添加
CLEAN_PROMPT = """你是内容编辑。下面是从网页抓取的原始文本，可能混有广告、导航、推荐位等无关内容。
请清洗出文章正文，要求：
1. 只保留正文，去掉广告/导航/版权声明/推荐阅读/评论区等无关内容
2. 保持段落结构，输出 Markdown 格式
3. 不要改写、不要删减正文信息，不要添加原文没有的内容
4. 只输出正文本身，不要任何解释说明

原始文本：
{raw}"""


def extract_article(html: str) -> tuple[str, str]:
    """从 HTML 里提取 (标题, 正文文本)。

    提取策略：
    1. 标题：优先 meta og:title，其次 <title> 标签
    2. 正文：按 CONTENT_SELECTORS 优先级尝试；全部不中则
       降级取"全页文本量最大的 div 容器"（通用兜底，适配未知站点结构）
    """
    soup = BeautifulSoup(html, "lxml")

    # ---- 提取标题 ----
    title = ""
    og = soup.find("meta", property="og:title")
    if og and og.get("content"):
        title = og["content"].strip()
    elif soup.title and soup.title.string:
        title = soup.title.string.strip()

    # ---- 按选择器优先级提取正文 ----
    for sel in CONTENT_SELECTORS:
        node = soup.select_one(sel)
        if node:
            text = node.get_text("\n", strip=True)  # 块级元素间用换行分隔
            if len(text) >= MIN_CONTENT_LEN:
                return title, text

    # ---- 通用降级：取全页文本量最大的 div ----
    best, best_len = None, 0
    for div in soup.find_all("div"):
        t = div.get_text(strip=True)
        if len(t) > best_len:
            best, best_len = div, len(t)
    text = best.get_text("\n", strip=True) if best else ""
    return title, text


async def _chat_once(prompt: str) -> str:
    """直接用 httpx 调 LLM 完成一次对话（供清洗使用，绕过 langchain）。

    为什么不用 langchain 的 chat 模型：本机网络对阿里云系域名有 TLS 中间层拦截，
    需要自定义 httpx 客户端跳过证书验证，而 ChatAnthropic 不支持注入 http_client。
    按 LLM_PROVIDER 分两种协议：
    - bailian / anthropic → Anthropic messages 协议（百炼 token-plan / Claude 官方）
    - ark / openai / deepseek 等 → OpenAI chat completions 协议
    """
    provider = settings.LLM_PROVIDER.lower()
    verify = get_ssl_verify()

    if provider in ("bailian", "anthropic"):
        # ---- Anthropic messages 协议 ----
        # base_url 末尾不带 /v1 时补上（协议路径固定为 /v1/messages）
        base = settings.LLM_BASE_URL.rstrip("/")
        if not base.endswith("/v1"):
            base += "/v1"
        url = f"{base}/messages"
        payload = {
            "model": settings.LLM_MODEL,
            "max_tokens": 8192,  # anthropic 协议必填；给足清洗输出空间
            # glm-5.x 是推理模型，关闭 thinking 直接出答案（与主服务行为一致）
            "thinking": {"type": "disabled"},
            "messages": [{"role": "user", "content": prompt}],
        }
        # anthropic 协议用 x-api-key 头鉴权
        headers = {
            "x-api-key": settings.LLM_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
    else:
        # ---- OpenAI chat completions 协议（ark / openai / deepseek）----
        base = settings.LLM_BASE_URL.rstrip("/")
        url = f"{base}/chat/completions"
        payload = {
            "model": settings.LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
            "content-type": "application/json",
        }

    async with httpx.AsyncClient(timeout=120, verify=verify) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    # 两种协议的响应结构不同，分别提取文本
    if provider in ("bailian", "anthropic"):
        # Anthropic 响应：{"content": [{"type": "text", "text": "..."}]}
        parts = [
            block.get("text", "")
            for block in data.get("content", [])
            if block.get("type") == "text"
        ]
        return "".join(parts)
    # OpenAI 响应：{"choices": [{"message": {"content": "..."}}]}
    return data["choices"][0]["message"]["content"] or ""


async def clean_text(raw: str) -> str:
    """调 LLM 清洗正文（去广告/导航，输出 Markdown）；失败时降级用原文。

    长文会按 CLEAN_CHUNK_CHARS 分块逐段清洗再拼接，
    避免单次输出超过模型 max_tokens 被截断。
    """
    if settings.LLM_PROVIDER.lower() == "mock":
        return raw  # mock 模式：不做 LLM 清洗

    cleaned_parts: list[str] = []
    for i in range(0, len(raw), CLEAN_CHUNK_CHARS):
        piece = raw[i: i + CLEAN_CHUNK_CHARS]
        try:
            cleaned = (await _chat_once(CLEAN_PROMPT.format(raw=piece))).strip()
            # LLM 返回空（可能整块都是广告被清空）就保留原块，避免丢内容
            cleaned_parts.append(cleaned or piece)
        except Exception:
            # 单块清洗失败就用原始块，不中断整体入库
            cleaned_parts.append(piece)
    return "\n\n".join(cleaned_parts)


async def crawl(url: str) -> bool:
    """爬取单个 URL 并入库。成功返回 True，跳过/失败返回 False。"""
    rag = get_rag_service()

    # ===== 1. 抓取网页 =====
    # verify 按 .env 的 RAG_SSL_VERIFY 决定是否校验证书
    # （部分站点证书链不完整，本机网络也存在 TLS 拦截，需跳过校验）
    async with httpx.AsyncClient(timeout=30, verify=get_ssl_verify()) as client:
        # follow_redirects=True：遇到 301/302 自动跟随跳转
        resp = await client.get(url, headers=HEADERS, follow_redirects=True)
        resp.raise_for_status()  # 4xx/5xx 直接抛异常
        title, raw = extract_article(resp.text)

    # ===== 2. 正文有效性检查 =====
    if len(raw) < MIN_CONTENT_LEN:
        # 正文过短时带上 HTML 诊断信息，便于判断是验证页还是选择器没命中
        print(f"⚠️ 正文过短（{len(raw)} 字），可能是反爬/验证页，跳过：{url}")
        print(f"   [诊断] HTML 总长 {len(resp.text)}，开头片段：{resp.text[:120]!r}")
        return False

    # ===== 3. LLM 清洗格式化 =====
    cleaned = await clean_text(raw)

    # ===== 4. 入库（切片 → Embedding → 落库）=====
    doc_id = await rag.add_document(
        title=title or url,  # 标题取不到就用 URL 兜底
        content=cleaned,
        source_url=url,
    )
    print(f"✅ 已入库 doc_id={doc_id}《{title}》（{len(cleaned)} 字）：{url}")
    return True


async def main(urls: list[str]) -> None:
    """依次爬取所有 URL，单个失败不影响其余。"""
    ok, fail = 0, 0
    for url in urls:
        try:
            if await crawl(url):
                ok += 1
            else:
                fail += 1
        except Exception as exc:
            fail += 1
            print(f"❌ 爬取失败：{url}\n   原因：{exc}")

    print(f"\n===== 完成：成功 {ok} 篇，失败 {fail} 篇 =====")


if __name__ == "__main__":
    # 命令行传了 URL 就用传入的，否则用内置默认目标
    cli_urls = sys.argv[1:]
    asyncio.run(main(cli_urls if cli_urls else DEFAULT_URLS))
