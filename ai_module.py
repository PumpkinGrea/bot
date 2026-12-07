# DeepSeek official Chat Completions API; text-only, per-session memory.
import threading
import time

import requests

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

chat_memory = {}
global_lock = threading.Lock()


def _reply_text(response: dict) -> str:
    """Read only the final answer, never reasoning_content."""
    choices = response.get("choices") or []
    reply = ((choices[0].get("message") or {}).get("content") or "") if choices else ""
    reply = reply.strip() if isinstance(reply, str) else ""
    if not reply:
        raise ValueError("DeepSeek 未返回最终答案")
    return reply


def ai_response(session_id, user_msg: str) -> str:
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

        messages = chat_memory[session_id].copy()
        messages.append({"role": "user", "content": user_msg})
        url = f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        }
        data = {
            "model": CHAT_MODEL,
            "messages": messages,
            "max_tokens": MAX_TOKENS,
            "temperature": 0.7,
            "thinking": {"type": "enabled"},
            "stream": False,
        }

        try:
            resp = requests.post(url, json=data, headers=headers, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            reply = _reply_text(resp.json())
            chat_memory[session_id].append({"role": "user", "content": user_msg})
            chat_memory[session_id].append({"role": "assistant", "content": reply})
            return reply
        except Exception as e:
            return f"对话服务请求失败：{e}"
