"""自定义业务异常与上游 SDK 错误翻译。

把 openai / anthropic SDK 的原始异常翻译成用户可读的中文提示，
API 层统一捕获 WorkflowServiceError 转成 HTTP 502 返回给前端。
"""

from __future__ import annotations

import anthropic
import openai


class WorkflowServiceError(Exception):
    """LLM / 图片上游服务调用失败（message 为用户可读的中文原因）。"""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _format(action: str, reason: str) -> str:
    return f"{action}失败 —— {reason}"


def translate_openai_error(exc: Exception, action: str) -> WorkflowServiceError:
    """把 openai SDK 异常翻译成中文提示（火山/百炼/OpenAI/DeepSeek 通用）。

    判断顺序必须从具体异常到父类，否则会被父类分支提前命中。
    """
    if isinstance(exc, openai.AuthenticationError):
        reason = "API Key 无效或已失效"
    elif isinstance(exc, openai.PermissionDeniedError):
        reason = "没有该模型的访问权限"
    elif isinstance(exc, openai.NotFoundError):
        reason = "模型不存在或模型名错误"
    elif isinstance(exc, openai.RateLimitError):
        reason = "调用频率超限或 token/余额不足"
    elif isinstance(exc, openai.APITimeoutError):
        reason = "调用超时，请稍后重试"
    elif isinstance(exc, openai.APIConnectionError):
        reason = "无法连接到模型服务（网络问题）"
    elif isinstance(exc, openai.APIStatusError):
        reason = f"上游返回错误 {exc.status_code}: {exc.message}"
    else:
        reason = f"未知错误: {exc}"
    return WorkflowServiceError(_format(action, reason))


def translate_anthropic_error(exc: Exception, action: str) -> WorkflowServiceError:
    """把 anthropic SDK 异常翻译成中文提示（百炼 token-plan / Claude 通用）。"""
    if isinstance(exc, anthropic.AuthenticationError):
        reason = "API Key 无效或已失效"
    elif isinstance(exc, anthropic.PermissionDeniedError):
        reason = "没有该模型的访问权限"
    elif isinstance(exc, anthropic.NotFoundError):
        reason = "模型不存在或模型名错误"
    elif isinstance(exc, anthropic.RateLimitError):
        reason = "调用频率超限或 token/余额不足"
    elif isinstance(exc, anthropic.APITimeoutError):
        reason = "调用超时，请稍后重试"
    elif isinstance(exc, anthropic.APIConnectionError):
        reason = "无法连接到模型服务（网络问题）"
    elif isinstance(exc, anthropic.APIStatusError):
        reason = f"上游返回错误 {exc.status_code}: {exc.message}"
    else:
        reason = f"未知错误: {exc}"
    return WorkflowServiceError(_format(action, reason))
