"""
Универсальный yt-dlp экстрактор для платформ, не требующих специальной обработки:
Vimeo, Dailymotion, Facebook, OK.ru, Twitch, Kick, Rumble, Coub, SoundCloud.
"""
import logging
from typing import Any, Dict, List, Optional

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from ..abstractions.service import AbstractExtractor

logger = logging.getLogger(__name__)


def _safe_str(x: Any, default: str = "") -> str:
    if x is None:
        return default
    s = str(x).strip()
    return s if s else default


def _safe_int(x: Any, default: int = 0) -> int:
    try:
        if x is None:
            return default
        return int(float(x))
    except Exception:
        return default


class GenericExtractor(AbstractExtractor):
    """
    Универсальный экстрактор медиа через yt-dlp.
    Работает для любой платформы, поддерживаемой yt-dlp:
    Vimeo, Dailymotion, Facebook, OK.ru, Twitch, Kick, Rumble, Coub, SoundCloud и др.
    """

    def __init__(
        self,
        service_name: str,
        cookie_path: Optional[str] = None,
        proxy: Optional[str] = None,
    ):
        self.service_name = service_name.upper()
        self.cookie_path = cookie_path
        self.proxy = proxy

    def extract_info(self, url: str):
        result = self._extract(url=url)
        return _ResultAdapter(result)

    # Платформы, для которых требуются cookies авторизации
    _AUTH_REQUIRED_HINT = {
        "INSTAGRAM": "Требуется авторизация Instagram.\nСкачивание доступно только для публичных постов и Reels.",
        "FACEBOOK": "Требуется авторизация Facebook.\nСкачивание работает только для публичных видео.",
        "TWITCH": "Контент Twitch недоступен.\nVOD и клипы поддерживаются, прямые трансляции — нет.",
    }

    def get_error_description(self, code: Any) -> str:
        svc = self.service_name
        code_str = _safe_str(code)

        if "LOGIN_REQUIRED" in code_str:
            return self._AUTH_REQUIRED_HINT.get(
                svc,
                f"Требуется авторизация {svc.title()}.\nПопробуйте другую ссылку или публичный контент."
            )
        if "PRIVATE_CONTENT" in code_str:
            return f"Контент {svc.title()} приватный или недоступен без авторизации."
        if "NO_MEDIA" in code_str:
            return f"Медиа не найдено. Проверьте ссылку — возможно контент удалён."
        if "EXTRACT_ERROR" in code_str:
            return f"Не удалось извлечь медиа с {svc.title()}. Попробуйте другую ссылку."
        return f"Ошибка {svc.title()}: {code_str}"

    def _extract(self, url: str) -> Dict[str, Any]:
        svc = self.service_name
        ydl_opts: Dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "extract_flat": False,
        }

        if self.cookie_path:
            ydl_opts["cookiefile"] = self.cookie_path
        if self.proxy:
            ydl_opts["proxy"] = self.proxy
        # Kick/Reddit: User-Agent снижает 403 и улучшает извлечение
        if svc in ("KICK", "REDDIT"):
            ydl_opts["http_headers"] = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            }

        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            if not info:
                return {
                    "status": "error",
                    "code": f"{svc}_NO_MEDIA",
                    "context": "yt-dlp не вернул данные",
                    "data": None,
                }

            # Плейлист — берём первый элемент
            if isinstance(info, dict) and info.get("entries"):
                entries = [e for e in info["entries"] if e]
                if not entries:
                    return {
                        "status": "error",
                        "code": f"{svc}_NO_MEDIA",
                        "context": "Пустой плейлист",
                        "data": None,
                    }
                info = entries[0]

            title = _safe_str(
                info.get("title") or info.get("description", "")[:50],
                default=f"{self.service_name} media",
            )
            author_name = _safe_str(
                info.get("uploader")
                or info.get("channel")
                or info.get("uploader_id")
                or info.get("creator"),
                default="Unknown",
            )

            # ---------- thumbnails ----------
            thumbnails: List[Dict[str, Any]] = []
            raw_thumbs = info.get("thumbnails") or []
            for i, t in enumerate(raw_thumbs):
                u = t.get("url")
                if not u:
                    continue
                thumbnails.append({
                    "id": f"thumb_{i}",
                    "url": u,
                    "width": t.get("width"),
                    "height": t.get("height"),
                    "name": f"Thumbnail_{i}",
                })
            if not thumbnails and info.get("thumbnail"):
                thumbnails.append({
                    "id": "thumb_0",
                    "url": info["thumbnail"],
                    "width": info.get("width"),
                    "height": info.get("height"),
                    "name": "Thumbnail_0",
                })

            # ---------- formats → videos / audios ----------
            formats = info.get("formats") or []
            videos: List[Dict[str, Any]] = []
            audios: List[Dict[str, Any]] = []

            for f in formats:
                if not f:
                    continue
                direct_url = f.get("url")
                if not direct_url:
                    continue

                fmt_id = _safe_str(f.get("format_id"), default="")
                ext = _safe_str(f.get("ext"), default="mp4")
                vcodec = f.get("vcodec")
                acodec = f.get("acodec")
                height = _safe_int(f.get("height"), 0)
                width = _safe_int(f.get("width"), 0)
                total_bitrate = _safe_int(f.get("tbr"), 0)
                language = _safe_str(f.get("language"), default="").lower()
                language_preference = _safe_int(f.get("language_preference"), 0)
                has_audio = bool(acodec and acodec != "none")

                # Видео: vcodec есть ИЛИ (Coub: html5-video-*, Kick: mp4 с height)
                is_video = bool(vcodec and vcodec != "none")
                if not is_video and (height or width) and ext in ("mp4", "webm"):
                    is_video = (
                        "video" in fmt_id.lower()
                        or (ext == "mp4" and not (acodec and acodec != "none"))
                    )
                if is_video:
                    vid = fmt_id or (f"{height}p" if height else "best")
                    videos.append({
                        "id": vid,
                        "name": vid,
                        "format_id": vid,
                        "ext": ext,
                        "url": direct_url,
                        "width": width or None,
                        "height": height or None,
                        "fps": f.get("fps"),
                        "tbr": f.get("tbr"),
                        "filesize": f.get("filesize") or f.get("filesize_approx"),
                        "has_audio": has_audio,
                        "language": language or None,
                        "language_preference": language_preference,
                        "total_bitrate": total_bitrate,
                    })
                elif acodec and acodec != "none":
                    aid = fmt_id or "bestaudio"
                    audios.append({
                        "id": aid,
                        "name": aid,
                        "format_id": aid,
                        "ext": ext,
                        "url": direct_url,
                        "abr": f.get("abr"),
                        "filesize": f.get("filesize") or f.get("filesize_approx"),
                        "language": language or None,
                        "language_preference": language_preference,
                        "total_bitrate": total_bitrate,
                    })

            # fallback: нет форматов, но есть прямой URL
            if not videos and info.get("url"):
                videos.append({
                    "id": "best",
                    "name": "best",
                    "format_id": "best",
                    "ext": _safe_str(info.get("ext"), default="mp4"),
                    "url": info["url"],
                    "width": info.get("width"),
                    "height": info.get("height"),
                    "has_audio": True,
                    "language": None,
                    "language_preference": 0,
                    "total_bitrate": 0,
                })

            # Для SoundCloud и аудио-платформ: если нет видео, возвращаем аудио
            images: List[Dict[str, Any]] = []
            if not videos and not audios and thumbnails:
                for i, t in enumerate(thumbnails):
                    images.append({
                        "id": f"image_{i}",
                        "url": t["url"],
                        "width": t.get("width"),
                        "height": t.get("height"),
                        "name": f"Photo_{i}",
                    })
                thumbnails = []

            if not videos and not images and not audios:
                return {
                    "status": "error",
                    "code": f"{svc}_NO_MEDIA",
                    "context": "Медиа не найдено",
                    "data": None,
                }

            # Страховка: id/name обязаны быть
            for i, v in enumerate(videos):
                v.setdefault("id", v.get("format_id") or f"video_{i}")
                v.setdefault("name", v.get("id"))
            for i, a in enumerate(audios):
                a.setdefault("id", a.get("format_id") or f"audio_{i}")
                a.setdefault("name", a.get("id"))

            data = {
                "url": url,
                "author_name": author_name,
                "title": title,
                "description": info.get("description"),
                "is_video": bool(videos),
                "is_image": bool(images),
                "videos": videos,
                "audios": audios,
                "images": images,
                "thumbnails": thumbnails,
            }

            logger.info(
                "%s extracted: %d videos, %d audios, %d images",
                svc, len(videos), len(audios), len(images),
            )
            return {"status": "success", "code": 0, "context": None, "data": data}

        except DownloadError as e:
            err = str(e)
            logger.warning("%sExtractor DownloadError: %s", svc, err)
            err_lower = err.lower()
            if "login" in err_lower or "private" in err_lower or "sign in" in err_lower:
                return {"status": "error", "code": f"{svc}_LOGIN_REQUIRED", "context": err, "data": None}
            if "private" in err_lower or "members only" in err_lower:
                return {"status": "error", "code": f"{svc}_PRIVATE_CONTENT", "context": err, "data": None}
            return {"status": "error", "code": f"{svc}_EXTRACT_ERROR", "context": err, "data": None}
        except Exception as e:
            logger.exception("%sExtractor Exception: %s", svc, e)
            return {"status": "error", "code": f"{svc}_UNEXPECTED_ERROR", "context": str(e), "data": None}


class _ResultAdapter:
    def __init__(self, d: Dict[str, Any]):
        self._d = d

    def to_dict(self) -> Dict[str, Any]:
        return self._d
