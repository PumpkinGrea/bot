"""Random anime images with independent providers and local QQ rehosting."""
from io import BytesIO
import logging

import requests
from PIL import Image

from pixiv_pic import download_pixiv_image, format_pixiv_caption, random_pixiv_pic

_log = logging.getLogger(__name__)
_SAKURA_API = "https://www.dmoe.cc/random.php?return=json"
_HEADERS = {"User-Agent": "Mozilla/5.0"}
_MAX_BYTES = 10 * 1024 * 1024


def _validate_image(data: bytes) -> str:
    if not data or len(data) > _MAX_BYTES:
        raise ValueError("图片为空或超过 10 MB")
    with Image.open(BytesIO(data)) as image:
        extension = {"JPEG": "jpg", "PNG": "png"}.get(image.format)
        if not extension:
            raise ValueError("图片不是 JPEG 或 PNG")
        image.verify()
    return extension


def _from_sakura() -> tuple[bytes, str, str]:
    with requests.get(_SAKURA_API, headers=_HEADERS, timeout=15) as response:
        response.raise_for_status()
        payload = response.json()
    url = payload.get("imgurl")
    if str(payload.get("code")) != "200" or not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise ValueError("樱花接口未返回图片")
    data = bytearray()
    with requests.get(url, headers=_HEADERS, timeout=20, stream=True) as response:
        response.raise_for_status()
        for chunk in response.iter_content(64 * 1024):
            data.extend(chunk)
            if len(data) > _MAX_BYTES:
                raise ValueError("图片超过 10 MB")
    data = bytes(data)
    extension = _validate_image(data)
    return data, f"acg.{extension}", "信息来源：https://www.dmoe.cc/"


def _from_lolicon() -> tuple[bytes, str, str]:
    artwork, error = random_pixiv_pic()
    if not artwork:
        raise ValueError(error)
    result, error = download_pixiv_image(artwork["urls"]["regular"])
    if not result:
        raise ValueError(error)
    data, filename = result
    _validate_image(data)
    return data, filename, format_pixiv_caption(artwork)


def get_acg_pic() -> tuple[bytes, str, str] | None:
    """Try Sakura, then all-ages Lolicon; include download/format failures."""
    for name, provider in (("樱花", _from_sakura), ("Lolicon", _from_lolicon)):
        try:
            return provider()
        except Exception as error:
            _log.warning("随机图源 %s 失败，尝试备用源：%s", name, type(error).__name__)
    return None
