"""Random all-ages Lolicon images with local QQ rehosting."""
from io import BytesIO
import logging

from PIL import Image

from pixiv_pic import download_pixiv_image, format_pixiv_caption, random_pixiv_pic

_log = logging.getLogger(__name__)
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
    """Fetch from Lolicon only, validating the actual downloaded image."""
    try:
        return _from_lolicon()
    except Exception as error:
        _log.warning("随机图源 Lolicon 失败：%s", type(error).__name__)
        return None
