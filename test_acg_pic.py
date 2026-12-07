from io import BytesIO
import unittest
from unittest.mock import Mock, patch

from PIL import Image
import acg_pic as acg
import pixiv_pic


class RandomImageTests(unittest.TestCase):
    @patch.object(acg, "_from_lolicon")
    @patch.object(acg, "_from_sakura", side_effect=ValueError("bad image"))
    def test_failed_download_uses_independent_fallback(self, sakura, lolicon):
        lolicon.return_value = (b"image", "random.png", "source")
        self.assertEqual(acg.get_acg_pic(), lolicon.return_value)
        lolicon.assert_called_once_with()

    @patch.object(acg, "_from_lolicon", side_effect=ValueError("offline"))
    @patch.object(acg, "_from_sakura", side_effect=ValueError("offline"))
    def test_both_providers_unavailable(self, sakura, lolicon):
        self.assertIsNone(acg.get_acg_pic())

    def test_image_bytes_are_checked_not_just_http_headers(self):
        output = BytesIO()
        Image.new("RGB", (16, 16)).save(output, "PNG")
        self.assertEqual(acg._validate_image(output.getvalue()), "png")
        with self.assertRaises(OSError):
            acg._validate_image(b"<html>not an image</html>")

    @patch.object(pixiv_pic.requests, "get")
    def test_random_lolicon_uses_safe_mode_and_proxy(self, get):
        get.return_value = Mock(json=Mock(return_value={"data": [
            {"r18": True, "urls": {"regular": "bad"}},
            {"r18": False, "urls": {"regular": "good"}},
        ]}))
        artwork, error = pixiv_pic.random_pixiv_pic()
        self.assertIsNone(error)
        self.assertEqual(artwork["urls"]["regular"], "good")
        self.assertEqual(get.call_args.kwargs["params"], {"r18": 0, "num": 1, "size": "regular"})
        self.assertEqual(get.call_args.kwargs["proxies"], pixiv_pic._PROXIES)


if __name__ == "__main__":
    unittest.main()
