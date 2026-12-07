# DeepSeek official Chat Completions API with images and per-session memory.
import base64
import threading
import time
from copy import deepcopy
from io import BytesIO
from urllib.parse import urlsplit

import requests
from PIL import Image, ImageOps

try:
    from config_secret import DEEPSEEK_API_KEY
except ImportError:
    DEEPSEEK_API_KEY = ""


DEEPSEEK_BASE_URL = "https://api.deepseek.com"
# Official stable alias (currently DeepSeek V4.1 Flash).
CHAT_MODEL = "deepseek-flash"
# This budget covers hidden thinking and final text.
# The bot only sends text blocks to QQ, so leave enough room for both.
MAX_TOKENS = 8192
REQUEST_TIMEOUT = 180
COOLDOWN = 1.2
REASONING_EFFORT = "low"
WEB_TOOLS = [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}]
MAX_IMAGES = 4
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_HISTORY_IMAGES = 8

chat_memory = {}
global_lock = threading.Lock()


def _image_data_url(url: str) -> str:
    """Download QQ's temporary image once; retain compact pixels for followups."""
    with requests.get(url, stream=True, timeout=30) as response:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_content(64 * 1024):
            data.extend(chunk)
            if len(data) > MAX_IMAGE_BYTES:
                raise ValueError("单张图片不能超过 10 MB")
    with Image.open(BytesIO(data)) as source:
        if source.format not in ("JPEG", "PNG", "GIF", "WEBP"):
            raise ValueError("请使用 JPG、PNG、GIF 或 WebP 图片")
        if source.width * source.height > 25_000_000:
            raise ValueError("图片分辨率过大，请压缩后发送")
        frame = ImageOps.exif_transpose(source).convert("RGBA")
        frame.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        image = Image.new("RGB", frame.size, "white")
        image.paste(frame, mask=frame.getchannel("A"))
        output = BytesIO()
        image.save(output, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def _user_message(text: str, image_urls: list[str]) -> dict:
    if not image_urls:
        return {"role": "user", "content": text}
    if len(image_urls) > MAX_IMAGES:
        raise ValueError("一次最多发送 4 张图片，请分开发送")
    content = [{"type": "text", "text": text.strip() or "请描述这些图片中的主要内容。"}]
    for url in image_urls:
        content.append({"type": "image_url", "image_url": {"url": _image_data_url(url), "detail": "high"}})
    return {"role": "user", "content": content}


def _trim_history_images(messages):
    """Retain the latest eight images, keeping older question/answer text."""
    remaining = MAX_HISTORY_IMAGES
    for message in reversed(messages):
        content = message.get("content")
        if message.get("role") != "user" or not isinstance(content, list):
            continue
        kept = []
        for part in reversed(content):
            if part.get("type") == "image_url":
                if remaining:
                    remaining -= 1
                else:
                    kept.append({"type": "text", "text": "[较早图片已从上下文移除]"})
                    continue
            kept.append(part)
        message["content"] = list(reversed(kept))


def _reply_text(response: dict) -> str:
    """Read only the final answer, never reasoning_content."""
    message = _assistant_message(response)
    reply = message.get("content") or ""
    reply = reply.strip() if isinstance(reply, str) else ""
    if not reply:
        raise ValueError("DeepSeek 未返回最终答案")
    sources = []
    seen = set()
    for annotation in message.get("annotations") or []:
        if not isinstance(annotation, dict) or annotation.get("type") != "url_citation":
            continue
        citation = annotation.get("url_citation") or {}
        url = citation.get("url")
        if not isinstance(url, str) or any(c.isspace() for c in url):
            continue
        try:
            parsed = urlsplit(url)
        except ValueError:
            continue
        if parsed.scheme not in ("http", "https") or not parsed.netloc or url in seen:
            continue
        seen.add(url)
        title = " ".join(str(citation.get("title") or "参考资料").split())
        sources.append(f"{len(sources) + 1}. {title}\n{url}")
    if sources:
        reply += "\n\n参考来源：\n" + "\n".join(sources)
    return reply


def _assistant_message(response: dict) -> dict:
    """Keep provider history fields intact; never expose them in QQ text."""
    if response.get("error"):
        raise ValueError("DeepSeek 生成未完成，请稍后再试")
    choices = response.get("choices") or []
    if not choices or not isinstance(choices[0].get("message"), dict):
        raise ValueError("DeepSeek 未返回最终答案")
    message = choices[0]["message"]
    # Tool-enabled turns require reasoning_content and server_tool_calls on
    # subsequent requests, including read-link signatures. Presentation-only
    # source lists are appended to QQ text, not to the model's history.
    result = {"role": "assistant", "content": message.get("content")}
    for key in ("reasoning_content", "server_tool_calls", "annotations"):
        if key in message:
            result[key] = deepcopy(message[key])
    return result


def ai_response(session_id, user_msg: str, image_urls: list[str] | None = None) -> str:
    """Generate one text reply and preserve independent per-session context."""
    with global_lock:
        time.sleep(COOLDOWN)

        if user_msg.strip() in ["清空", "清空对话", "重置", "忘记"]:
            chat_memory.pop(session_id, None)
            return "已清空本次对话记录。"

        if not DEEPSEEK_API_KEY:
            return "对话服务尚未配置，请检查 API Key。"

        if session_id not in chat_memory:
            chat_memory[session_id] = []

        try:
            user_message = _user_message(user_msg, image_urls or [])
        except (requests.RequestException, OSError, ValueError, Image.DecompressionBombError) as error:
            if isinstance(error, ValueError):
                return f"图片处理失败：{error}"
            return "图片读取失败，请重新发送图片后再试。"
        messages = deepcopy(chat_memory[session_id])
        messages.append(user_message)
        _trim_history_images(messages)
        url = f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        }
        data = {
            "model": CHAT_MODEL,
            "messages": messages,
            "max_tokens": MAX_TOKENS,
            "thinking": {"type": "enabled"},
            "reasoning_effort": REASONING_EFFORT,
            "tools": WEB_TOOLS,
            "stream": False,
        }

        try:
            resp = requests.post(url, json=data, headers=headers, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            result = resp.json()
            reply = _reply_text(result)
            messages.append(_assistant_message(result))
            chat_memory[session_id] = messages
            return reply
        except Exception as e:
            return f"对话服务请求失败：{e}"
