"""
Gündem Analizi — Telegram Sosyal Medya Dağıtım & Yedek Bildirim Modülü
- .env içindeki TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID üzerinden çalışır (kodda gizli anahtar tutulmaz).
- Her akşam hazır Konsept C 9:16 Reels videosunu + linksiz açıklamasını TikTok zamanlaması için gönderir.
- Meta Business Suite oturumu kapanırsa gündüz kartlarını + açıklamasını yedek olarak Telegram'a iletir.
"""

import json
import os
import re
import socket
import sys
from typing import Dict, List

import requests
import urllib3
from dotenv import load_dotenv

if sys.stdout and getattr(sys.stdout, "encoding", "") != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)


def _safe_err(err: Exception) -> str:
    return re.sub(r"bot[0-9]+:[A-Za-z0-9_-]+", "bot***", str(err))


def _tg_request(method: str, url: str, timeout: tuple = (15, 60), **kwargs):
    """IPv4 öncelikli ve 2 denemeli güvenli Telegram HTTP isteği."""
    orig_af = urllib3.util.connection.allowed_gai_family
    urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET
    last_exc = None
    try:
        for attempt in range(2):
            try:
                return requests.request(method, url, timeout=timeout, **kwargs)
            except Exception as e:
                last_exc = e
        raise last_exc
    finally:
        urllib3.util.connection.allowed_gai_family = orig_af


def _get_creds() -> tuple:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    return token, chat_id


def is_configured() -> bool:
    token, chat_id = _get_creds()
    return bool(token and chat_id)


def check_telegram_bot() -> dict:
    """Bot token'ını chat'e mesaj atmadan getMe ile doğrular."""
    token, chat_id = _get_creds()
    if not token or not chat_id:
        return {"ok": False, "error": "TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanımlı değil."}
    try:
        r = _tg_request("GET", f"https://api.telegram.org/bot{token}/getMe", timeout=(12, 15))
        data = r.json()
        if r.status_code == 200 and data.get("ok"):
            return {"ok": True, "username": data["result"].get("username", "")}
        return {"ok": False, "error": data}
    except Exception as e:
        return {"ok": False, "error": _safe_err(e)}


def send_text(text: str) -> dict:
    token, chat_id = _get_creds()
    if not token or not chat_id:
        return {"ok": False, "error": "Telegram ayarlı değil."}
    try:
        r = _tg_request(
            "POST",
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat_id, "text": (text or "")[:4000]},
            timeout=(15, 25),
        )
        return r.json()
    except Exception as e:
        return {"ok": False, "error": _safe_err(e)}


def send_cards_bundle(image_paths: List[str], caption: str, header_note: str = "") -> dict:
    """
    1-4 Konsept C haber/piyasa kartını ve linksiz kopyala-yapıştır açıklamasını Telegram'a iletir.
    """
    token, chat_id = _get_creds()
    if not token or not chat_id:
        return {"ok": False, "error": "Telegram ayarlı değil."}

    valid_paths = [p for p in (image_paths or []) if p and os.path.exists(p)]
    if not valid_paths:
        return {"ok": False, "error": "Gönderilecek görsel bulunamadı."}

    try:
        if len(valid_paths) == 1:
            with open(valid_paths[0], "rb") as f:
                r = _tg_request(
                    "POST",
                    f"https://api.telegram.org/bot{token}/sendPhoto",
                    data={"chat_id": chat_id, "caption": (header_note or "🖼️ Sosyal Medya Görseli")[:1000]},
                    files={"photo": f},
                    timeout=(15, 60),
                )
            res = r.json()
        else:
            media = []
            files = {}
            opened = []
            try:
                for idx, p in enumerate(valid_paths[:10]):
                    key = f"photo_{idx}"
                    fh = open(p, "rb")
                    opened.append(fh)
                    files[key] = fh
                    item = {"type": "photo", "media": f"attach://{key}"}
                    if idx == 0 and header_note:
                        item["caption"] = header_note[:1000]
                    media.append(item)
                r = _tg_request(
                    "POST",
                    f"https://api.telegram.org/bot{token}/sendMediaGroup",
                    data={"chat_id": chat_id, "media": json.dumps(media)},
                    files=files,
                    timeout=(15, 75),
                )
                res = r.json()
            finally:
                for fh in opened:
                    try:
                        fh.close()
                    except Exception:
                        pass

        if caption:
            send_text(caption)
        return {"ok": bool(res.get("ok")), "response": res}
    except Exception as e:
        return {"ok": False, "error": _safe_err(e)}


def send_reels_video(video_path: str, caption: str, header_note: str = "") -> dict:
    """
    Konsept C 9:16 telifsiz fon müzikli Reels .mp4 dosyasını TikTok zamanlaması için Telegram'a iletir.
    """
    token, chat_id = _get_creds()
    if not token or not chat_id:
        return {"ok": False, "error": "Telegram ayarlı değil."}
    if not video_path or not os.path.exists(video_path):
        return {"ok": False, "error": f"Video bulunamadı: {video_path}"}

    try:
        note = header_note or "🎬 Günün 9:16 TikTok / Reels Videosu (Konuşma sesi yok, telifsiz müzikli)\n👇 Aşağıdaki açıklamayı kopyalayıp TikTok'tan ertesi güne zamanlayabilirsiniz:"
        with open(video_path, "rb") as vf:
            r = _tg_request(
                "POST",
                f"https://api.telegram.org/bot{token}/sendVideo",
                data={
                    "chat_id": chat_id,
                    "caption": note[:1000],
                    "supports_streaming": "true",
                },
                files={"video": vf},
                timeout=(15, 120),
            )
        res = r.json()
        if caption:
            send_text(caption)
        return {"ok": bool(res.get("ok")), "response": res}
    except Exception as e:
        return {"ok": False, "error": _safe_err(e)}


if __name__ == "__main__":
    print("TELEGRAM_CHECK:", json.dumps(check_telegram_bot(), ensure_ascii=False))
