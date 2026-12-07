import unittest
from io import BytesIO
from unittest.mock import Mock, patch
from PIL import Image

import ai_module as ai


class WebConversationTests(unittest.TestCase):
    def setUp(self):
        ai.chat_memory.clear()

    def tearDown(self):
        ai.chat_memory.clear()

    def response(self):
        return {"choices": [{"message": {
            "role": "assistant", "content": "最终答案", "reasoning_content": "隐藏思考",
            "server_tool_calls": [{"index": 0, "reasoning_content": "工具思考",
                                   "calls": [{"signature": "opaque", "kind": "read_link"}]}],
            "annotations": [
                {"type": "url_citation", "url_citation": {"url": "https://example.com/a", "title": "资料"}},
                {"type": "url_citation", "url_citation": {"url": "https://example.com/a", "title": "重复"}},
                {"type": "url_citation", "url_citation": {"url": "javascript:bad", "title": "无效"}},
            ],
        }}]}

    def test_reply_keeps_sources_and_hides_private_fields(self):
        text = ai._reply_text(self.response())
        self.assertEqual(text.count("https://example.com/a"), 1)
        self.assertNotIn("隐藏思考", text)
        self.assertNotIn("opaque", text)
        self.assertNotIn("javascript", text)

    @patch.object(ai.time, "sleep")
    @patch.object(ai, "DEEPSEEK_API_KEY", "test")
    @patch.object(ai.requests, "post")
    def test_followup_preserves_tool_history_and_low_effort(self, post, sleep):
        post.return_value = Mock(json=Mock(side_effect=[self.response(), self.response()]))
        ai.ai_response("session", "读网页")
        ai.ai_response("session", "继续解释")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["reasoning_effort"], "low")
        self.assertEqual(payload["tools"], ai.WEB_TOOLS)
        previous = payload["messages"][1]
        self.assertEqual(previous["content"], "最终答案")
        self.assertEqual(previous["reasoning_content"], "隐藏思考")
        self.assertEqual(previous["server_tool_calls"][0]["calls"][0]["signature"], "opaque")
        self.assertEqual(len(ai.chat_memory["session"]), 4)

    def test_http_200_error_is_not_an_answer(self):
        with self.assertRaises(ValueError):
            ai._reply_text({"error": {"message": "failed"}, "usage": {}})

    @patch.object(ai, "_image_data_url", return_value="data:image/jpeg;base64,test")
    def test_image_only_message_has_prompt(self, download):
        message = ai._user_message("", ["https://example.com/image.png"])
        self.assertEqual(message["content"][0]["type"], "text")
        self.assertTrue(message["content"][0]["text"])
        self.assertEqual(message["content"][1]["image_url"]["detail"], "high")
        with self.assertRaises(ValueError):
            ai._user_message("compare", ["url"] * 5)

    def test_old_images_removed_without_losing_question_text(self):
        messages = [
            {"role": "user", "content": [{"type": "text", "text": str(i)},
             {"type": "image_url", "image_url": {"url": str(i)}}]}
            for i in range(10)
        ]
        ai._trim_history_images(messages)
        images = [p for m in messages for p in m["content"] if p["type"] == "image_url"]
        self.assertEqual(len(images), 8)
        self.assertEqual(images[0]["image_url"]["url"], "2")
        self.assertEqual(messages[0]["content"][0]["text"], "0")

    @patch.object(ai.requests, "get")
    def test_image_download_normalizes_to_jpeg(self, get):
        stream = BytesIO()
        Image.new("RGBA", (64, 64), (255, 0, 0, 128)).save(stream, "PNG")
        response = Mock()
        response.iter_content.return_value = [stream.getvalue()]
        get.return_value.__enter__ = Mock(return_value=response)
        get.return_value.__exit__ = Mock(return_value=False)
        self.assertTrue(ai._image_data_url("https://example.com/a.png").startswith("data:image/jpeg;base64,"))


if __name__ == "__main__":
    unittest.main()
