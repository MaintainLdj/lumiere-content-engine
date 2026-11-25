"""图片生成服务适配层。

通过 .env 的 IMAGE_PROVIDER 切换实现：
- mock : MockImageProvider（默认，不调真实API）
- ark  : 火山引擎 Seedream（OpenAI 兼容，doubao-seedream-5-0-flash）

节点代码统一用 get_image_provider() 拿实例，不关心具体实现。
"""

from app.services.image.base import ImageProvider
from app.services.image.factory import get_image_provider

__all__ = ["ImageProvider", "get_image_provider"]
