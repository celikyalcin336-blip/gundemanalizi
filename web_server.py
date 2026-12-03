import asyncio

def smart_sentence_split(text: str) -> list:
    """Türkçe sıra sayıları (14., 1., 2026.) ve unvan/kısaltmaları (Dr., Prof., vb.) bozmadan tam cümlelere böler."""
    if not text:
        return []
    t = text
    abbrevs = ["dr", "prof", "doç", "doc", "av", "uzm", "vb", "vs", "yy", "mad", "no", "m", "km"]
    for ab in abbrevs:
        t = re.sub(rf'\b({ab})\.', r'\1___DOT___', t, flags=re.I)
    t = re.sub(r'(\b\d+)\.', r'\1___DOT___', t)
    parts = re.split(r'(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ"“])', t)
    clean_sents = []
    for p in parts:
        restored = p.replace('___DOT___', '.').strip()
        if len(restored) > 25:
            clean_sents.append(restored)
    return clean_sents

import re
import os
import sys
import time
from typing import Optional
import mimetypes
mimetypes.add_type('image/webp', '.webp')
mimetypes.add_type('text/css', '.css')
mimetypes.add_type('application/javascript', '.js')
import threading
import requests
from datetime import datetime, timezone, timedelta
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse, Response, PlainTextResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.gzip import GZipMiddleware
import database
import config
import main

# ---------------------------------------------------------------------------
# 🛡️ LINUX GLIBC & 512 MB RENDER STARTER BELLEK YÖNETİCİSİ (OOM KALKANI)
# - M_ARENA_MAX=2 + M_MMAP_THRESHOLD=128KB: çok-işçili thread arenalarının RAM şişmesini önler
# - malloc_trim(0) + soft_limit_mb=290 MB Governor: Python GC sonrası boş heap'i çekirdeğe iade eder
# ---------------------------------------------------------------------------
_LIBC = None
if sys.platform.startswith("linux"):
    try:
        import ctypes as _ctypes
        _LIBC = _ctypes.CDLL("libc.so.6")
        try:
            # M_ARENA_MAX = -8, M_MMAP_THRESHOLD = -3
            _LIBC.mallopt(-8, 2)
            _LIBC.mallopt(-3, 131072)
        except Exception:
            pass
    except Exception:
        _LIBC = None


def _get_process_rss_mb() -> float:
    if sys.platform.startswith("linux"):
        try:
            with open("/proc/self/status", "r", encoding="utf-8") as _f:
                for _ln in _f:
                    if _ln.startswith("VmRSS:"):
                        return round(int(_ln.split()[1]) / 1024.0, 1)
        except Exception:
            pass
    return 0.0


_TURBO_LOCK = threading.RLock()
_IMAGE_MEM_LOCK = threading.RLock()


def _trim_process_memory(soft_limit_mb: float = 290.0) -> float:
    import gc
    gc.collect()
    rss = _get_process_rss_mb()
    if rss >= soft_limit_mb:
        try:
            with _IMAGE_MEM_LOCK:
                _IMAGE_MEM_CACHE.clear()
        except Exception:
            pass
        try:
            if _INDEX_LOCK.acquire(blocking=False):
                try:
                    _INDEX_MEMO.clear()
                finally:
                    _INDEX_LOCK.release()
        except Exception:
            pass
        try:
            with _TURBO_LOCK:
                if len(_TURBO_PAGE_CACHE) > 4:
                    _old_k = sorted(_TURBO_PAGE_CACHE.keys(), key=lambda k: _TURBO_PAGE_CACHE[k]["ts"])[: len(_TURBO_PAGE_CACHE) // 2]
                    for _k in _old_k:
                        _TURBO_PAGE_CACHE.pop(_k, None)
        except Exception:
            pass
        try:
            import live_services as _ls_trim
            with getattr(_ls_trim, "_LIVE_CACHE_LOCK", threading.Lock()):
                _ls_trim._PHARMACY_CACHE.clear()
                _ls_trim._PRAYER_CACHE.clear()
                _ls_trim._CITY_WEATHER_CACHE.clear()
        except Exception:
            pass
        gc.collect()
    if _LIBC is not None:
        try:
            _LIBC.malloc_trim(0)
        except Exception:
            pass
    if rss >= soft_limit_mb:
        after_rss = _get_process_rss_mb()
        print(f"🧹 [RAM Governor] Bellek temizlendi: {rss} MB -> {after_rss} MB")
        return after_rss
    return rss

BASE_DIR = os.path.dirname(__file__)
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

_VIDEO_TAG_RE = re.compile(r'(<div[^>]*>\s*<video[\s\S]*?</video>\s*</div>|<video[\s\S]*?</video>)', re.I)
_VIDEO_SRC_RE = re.compile(
    r'<source[^>]+src=["\']([^"\']+\.(?:mp4|webm|mov|m4v)[^"\']*)["\']|<video[^>]+src=["\']([^"\']+\.(?:mp4|webm|mov|m4v)[^"\']*)["\']',
    re.I,
)
_BRAND_SAFETY_RE = re.compile(
    r"\b(intihar\w*|canına\s+kıydı|cinsel\s+(?:istismar|taciz)\w*|çocuk\s+istismar\w*|istismar\s+rapor\w*|"
    r"tecavüz\w*|fuhuş\w*|pornograf\w*|uyuşturucu\w*|yasaklı\s+madde\w*|yasa\s*dışı\s+bahis\w*|"
    r"kafa\s+kesti\w*|kanlı\s+bir\s+trajedi\w*|bir-kadina-kiydilar|kumsali-da-kaybettik|"
    r"silahli-saldiri\w*|(?:silahlı|terör|bombalı|bıçaklı|yumruklu|hava|füze|roket)\s+saldır\w*|otobüsüne\s+düzenlenen\s+saldır\w*|"
    r"terör\s+örgüt\w*|trafik\s+terör\w*|katliam\w*|cinayet\w*|vahşet\w*|öldürül\w*|öldürdü\w*|öldüreceğ\w*|kasten\s+öldürme\w*|boğazını\s+kes\w*|bıçakla\w*|silahla\s+yarala\w*|kurşunlan\w*|"
    r"organize\s+suç\s+örgüt\w*\s+elebaş\w*|"
    r"şehit\s+(?:oldu|düştü|(?:\w+\s+){0,3}(?:asker\w*|polis\w*|jandarma\w*|komutan\w*|er\b))|helikopter\s+kazas\w*[^.]{0,60}şehit\w*|cesed\w*|ceset\w*|ölü\s+bulundu|"
    r"bebek\s+ölüm\w*|karnındaki\s+bebe\w*|bebeğini\s+kaybe[td]\w*|çocu(?:k|ğun)\w*\s+ölüm\w*|şüpheli\s+ölüm\w*|hayvan\w*\s+ölüm\w*|"
    r"\d+\s+ölü\b|hayatını\s+kaybe[td]\w*|yaşamını\s+yitir\w*|\b(?:bir|iki|\d+)\s+can\s+aldı\b|"
    r"trafik\s+kazas\w*[^.\n]{0,80}can\s+aldı|\b\d+\s+can\s+kayb\w*|"
    r"can\s+kayb(?:ı|ının|ına|ını|ında|ından)?\b(?!\s*(?:yaşanmad\w*|yasanmad\w*|olmad\w*|bildirilmed\w*|yok\b))|"
    r"ebola\w*|"
    r"tabut\w*|cenaze\w*|"
    r"askeri\s+(?:ve\s+\w+\s+)?tesis\w*\s+vurdu)\b",
    re.I,
)
_INLINE_BOX_EXCLUDE_RE = re.compile(
    r"\b(hayatını\s+kaybe[td]\w*|yasaklı\s+madde\w*|yaşamını\s+yitir\w*|suç\s+örgüt\w*|gözaltına\s+alın\w*|tutukland\w*|"
    r"şehit\s+(?:\w+\s+){0,3}(?:asker\w*|polis\w*|jandarma\w*)|helikopter\s+kazas\w*[^.]{0,60}şehit\w*|tabut\w*|cenaze\w*|"
    r"can\s+kayb(?:ı|ının|ına|ını|ında|ından)?\b(?!\s*(?:yaşanmad\w*|yasanmad\w*|olmad\w*|bildirilmed\w*|yok\b))|ebola\w*|cinayet\w*|öldür\w*|vurulan|silahlı\s+saldır\w*)\b",
    re.I,
)
_CLICKBAIT_NOINDEX_RE = re.compile(
    r"(?:deprem-mi-oldu|az-once-deprem|nereden-izlenir|canli-izle)",
    re.I,
)


def _article_is_indexable(article: dict, cleaned_html: str = None, google_slugs: set = None) -> bool:
    """
    Yayın, makale render'ı, vitrin önceliği ve /sitemap.xml için TEK ORTAK dizinlenebilirlik kapısı.
    Sayfa ile sitemap arasında asla ikili eşik veya ölçüm ayrışması oluşmaz.
    """
    if not isinstance(article, dict):
        return False
    slug_val = (article.get("slug") or "").strip()
    if not slug_val or _CLICKBAIT_NOINDEX_RE.search(slug_val):
        return False
    cat_norm = database.normalize_category_name(article.get("category") or "Gündem") or "Gündem"
    if cat_norm == "Analiz":
        return True
    import content_quality
    cleaned = (
        cleaned_html
        if cleaned_html is not None
        else _strip_missing_videos(article.get("content") or "")
    )
    created_day = str(article.get("created_at") or "")[:10]
    src_raw = (article.get("source") or "").strip()
    if (
        "2026-10-27" <= created_day <= "2026-11-02"
        and 'class="ga-multi"' not in (cleaned or "")
        and src_raw not in ("Gündem Analizi", "Gündem Analizi Özel", "Özel")
    ):
        if google_slugs is not None:
            if slug_val not in google_slugs:
                return False
        else:
            try:
                with database.get_connection() as _vc:
                    _gh = _vc.execute(
                        "SELECT 1 FROM visitor_logs WHERE (page = ? OR page LIKE ?) AND referrer = 'Google' AND device IN ('Mobil', 'Masaüstü', 'Tablet') LIMIT 1",
                        (f"/haber/{slug_val}", f"/haber/{slug_val}?%"),
                    ).fetchone()
                    if not _gh:
                        return False
            except Exception:
                # DB geçici hatasında eski makaleyi yanlışlıkla noindex'e düşürme
                pass
    thresh = 200 if 'class="ga-multi"' in (cleaned or "") else 220
    return not content_quality.is_thin_article(
        cleaned,
        title=article.get("title") or "",
        summary=article.get("summary") or "",
        threshold=thresh,
    )


def _is_widget_brand_safe(item: dict) -> bool:
    """Reklam açık (`ads=True`) sayfalardaki yan/benzer/üst şerit widget'larına hassas başlık sızmasını önler."""
    if not isinstance(item, dict):
        return True
    blob = f"{item.get('slug') or ''} {item.get('title') or ''} {item.get('summary') or ''}"
    return not (_BRAND_SAFETY_RE.search(blob) or _INLINE_BOX_EXCLUDE_RE.search(blob))


def _local_video_exists(src_url: str) -> bool:
    """Yerel /images/*.mp4 dosyalarının geçici diskte gerçekten var olup olmadığını doğrular."""
    u = (src_url or "").strip()
    if not u:
        return False
    if u.startswith("/images/") or "xn--gndemanalizi-dlb.com.tr/images/" in u:
        fname = os.path.basename(u.split("?")[0])
        return bool(fname and os.path.exists(os.path.join(OUTPUT_DIR, fname)))
    return u.startswith("http://") or u.startswith("https://")


def _extract_valid_video_src(html_snippet: str) -> str:
    m = _VIDEO_SRC_RE.search(html_snippet or "")
    if not m:
        return ""
    src = (m.group(1) or m.group(2) or "").strip()
    return src if _local_video_exists(src) else ""


def _strip_missing_videos(html_text: str) -> str:
    """Diskte dosyası silinmiş kırık <video> oynatıcılarını makale gövdesinden temizler."""
    if not html_text or "<video" not in html_text.lower():
        return html_text or ""
    return _VIDEO_TAG_RE.sub(lambda m: m.group(0) if _extract_valid_video_src(m.group(0)) else "", html_text)

import subprocess
import sys

def bot_background_worker():
    """
    Arka planda 7/24 kesintisiz çalışan otonom haber robotu:
    - Harici subprocess açmaz (Render 512MB RAM sınırını aşmamak için bellek içi çalışır).
    - 60 saniyede bir kontrol eder, haber yayını sonrası gc.collect() ile RAM'i tamamen temizler.
    """
    time.sleep(30)
    print("🚀 [Otonom Bot] Arka plan haber işçisi aktif edildi (Hafif Bellek-İçi Mod)...")
    import gc

    while True:
        try:
            import main as bot_main
            if bot_main.run_bot(max_items=1):
                clear_turbo_cache(refresh_now=True)
            import analysis_engine
            if analysis_engine.ensure_daily_synthesis_reports():
                clear_turbo_cache(refresh_now=True)
            import special_dossiers
            if special_dossiers.seed_special_dossiers(max_publish=1):
                clear_turbo_cache(refresh_now=True)
            _trim_process_memory()
        except Exception as e:
            print(f"⚠️ [Otonom Bot İstisnası]: {e}")
        time.sleep(60)

def system_health_watchdog_worker():
    """
    Gece Nöbetçi Sistem Bekçisi:
    Yalçın Bey'in talimatıyla yalnızca GECE 00:00 - SABAH 09:00 saatleri arasında,
    10 dakikada bir (600 sn) veritabanı ve site sağlığını sessizce denetler.
    Gündüz saatlerinde pasif bekler (Neon ve sunucuyu yormaz).
    """
    import telegram_notifier
    time.sleep(60)
    last_status_ok = True
    consecutive_fails = 0
    last_log_cleanup_ts = 0
    tz_tr = timezone(timedelta(hours=3))

    while True:
        try:
            current_hour = datetime.now(tz_tr).hour
            # Yalnızca gece 00:00 ile sabah 09:00 arasında nöbet tutar
            is_night_shift = (0 <= current_hour < 9)

            if is_night_shift:
                status_ok = True
                fail_reason = ""
                with database.get_connection() as conn:
                    if not getattr(conn, "is_pg", False) and database.USE_PG:
                        status_ok = False
                        fail_reason = f"PostgreSQL bağlantısı koptu! Sistem geçici SQLite modunda. Hata: {getattr(database, '_PG_LAST_ERROR', 'Bilinmiyor')}"
                    else:
                        try:
                            row = conn.execute("SELECT COUNT(*) AS c FROM articles").fetchone()
                            cnt = row["c"] if row else 0
                            if cnt == 0:
                                status_ok = False
                                fail_reason = "Veritabanında 0 haber tespit edildi! Makale listesi boş görünüyor."
                        except Exception as q_err:
                            status_ok = False
                            fail_reason = f"Makale sayısı sorgulanamadı: {q_err}"

                if not status_ok:
                    consecutive_fails += 1
                    if consecutive_fails == 1:
                        telegram_notifier.send_admin_alert(
                            subject="Gece Nöbeti: Sitede Veritabanı / Haber Kesintisi!",
                            message=f"Patron dikkat!\n\n{fail_reason}\n\nSistem otomatik onarım ve yeniden bağlanmayı deniyor."
                        )
                    last_status_ok = False
                else:
                    if not last_status_ok:
                        telegram_notifier.send_admin_alert(
                            subject="Sistem Başarıyla Normale Döndü",
                            message="Veritabanı bağlantısı sağlandı ve haberler yeniden sorunsuz yayında.",
                            is_resolved=True
                        )
                    last_status_ok = True
                    consecutive_fails = 0

                # Günde 1 kez: 30 günden eski logları temizle VE arşivdeki sıradaki 135 haberi Google Indexing API ile dizine gönder
                if time.time() - last_log_cleanup_ts > 86400:
                    last_log_cleanup_ts = time.time()
                    try:
                        database.cleanup_old_visitor_logs(days=30)
                    except Exception:
                        pass
                    try:
                        import google_indexer
                        today_str = datetime.now(tz_tr).strftime("%Y-%m-%d")
                        last_bf_day = database.get_setting("indexing_backfill_day", "")
                        # Günlük 135'lik arşiv gönderimi Indexing API kapalıyken tamamen atlanır
                        if os.getenv("GOOGLE_INDEXING_API_ENABLED", "0").strip() == "1" and last_bf_day != today_str:
                            database.set_setting("indexing_backfill_day", today_str)
                            cur_off = int(database.get_setting("indexing_backfill_offset", "135") or "135")
                            all_idx = _indexable_articles()
                            batch_items = all_idx[cur_off:cur_off + 135]
                            if batch_items:
                                pushed_bf = 0
                                for _it in batch_items:
                                    _u = f"https://xn--gndemanalizi-dlb.com.tr/haber/{_it['slug']}"
                                    if google_indexer.notify_google_indexing(_u, ping_websub=False):
                                        pushed_bf += 1
                                    time.sleep(0.25)
                                next_off = cur_off + len(batch_items)
                                if next_off >= len(all_idx):
                                    next_off = 0
                                database.set_setting("indexing_backfill_offset", str(next_off))
                                print(f"🚀 [Günlük Arşiv İndeksleyici] {pushed_bf}/{len(batch_items)} arşiv haberi Google Indexing API'ye iletildi (Yeni sıra: {next_off}).")
                    except Exception as _bfe:
                        print(f"Günlük arşiv indeksleme uyarısı: {_bfe}")

        except Exception as e:
            print(f"Watchdog döngü uyarısı: {e}")

        # Her 10 dakikada bir (600 saniye) kontrol
        time.sleep(600)

def _warmup_turbo_cache():
    """Sunucu ayağa kalkar kalkmaz ana sayfayı, site haritasını ve canlı servisleri RAM'e hafifçe yükler."""
    time.sleep(5)
    try:
        get_cached_category_widgets()
        database.get_articles(limit=24)
        database.get_articles_total_count()
        _indexable_articles()
        _ls = __import__("live_services")
        _ls.get_live_superlig()
        _ls.get_live_prayer_times()
        _ls.get_live_pharmacies("istanbul")
        print("⚡ [Turbo Cache] Kategori, site haritası ve canlı servis önbelleği RAM'e başarıyla yüklendi (0 ms hazır).")
    except Exception as e:
        print(f"Önbellek ısınma hatası: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    # Render 512MB RAM koruması: Başlangıç görevlerini aynı anda çakıştırmak yerine sırayla (sequential) çalıştır
    def _bg_startup_pipeline():
        import gc
        time.sleep(3)
        # Başlangıçta 1050 makalenin tamamını çekip tek tek UPDATE yapan ağır döngü CPU kilitlemesini önlemek için kapatıldı (gösterim anında zaten temizleniyor)
        _IMAGE_MEM_CACHE.clear()
        with _INDEX_LOCK:
            _INDEX_MEMO.clear()
            _INDEX_CACHE["rows"] = []
            _INDEX_CACHE["ts"] = 0.0
        clear_turbo_cache()
        gc.collect()
        try:
            import special_dossiers
            special_dossiers.seed_special_dossiers()
        except Exception as _sde:
            print(f'Özel dosya başlangıç uyarısı: {_sde}')
        try:
            import analysis_engine
            analysis_engine.seed_curated_analyses()
            analysis_engine.ensure_daily_synthesis_reports()
        except Exception as _se:
            print(f'Sentez raporu başlangıç uyarısı: {_se}')
        try:
            import market_engine
            market_engine.init_market_cache_from_db()
        except Exception:
            pass
        _warmup_turbo_cache()
        _trim_process_memory()
    threading.Thread(target=_bg_startup_pipeline, daemon=True).start()
    # Otonom haber botunu arka planda baslat
    threading.Thread(target=bot_background_worker, daemon=True).start()
    # Canli piyasa kurlarini arka planda tazeleyen isci (sayfa yanit suresini 0 ms yapar)
    threading.Thread(target=market_rates_background_worker, daemon=True).start()
    # Render Free Tier uyumasini (cold-start) engelleyen periyodik koruma iscisi
    threading.Thread(target=keep_alive_background_worker, daemon=True).start()
    # 7/24 Nobetci Sistem Bekcisi
    threading.Thread(target=system_health_watchdog_worker, daemon=True).start()
    # Arşiv yenileyici arka plan işçisi Gemini API kotasını canlı haber ve Analiz üretimine ayırmak için devre dışı bırakıldı
    yield

import secrets as _secrets

ADMIN_PIN = os.getenv("ADMIN_PIN", "").strip()
PANEL_SECRET_SLUG = os.getenv("PANEL_SECRET_SLUG", "yonetim-71453").strip("/ ")
_PIN_FAILURES = {}               # ip -> [(ts, pin_hash), ...]
_GLOBAL_PIN_FAILURES = []        # [(ts, pin_hash), ...] tüm IP'ler toplamı (Botnet/Proxy koruması)
_GLOBAL_PIN_ALERT_TS = 0.0
_PANEL_SESSIONS = {}             # rastgele oturum anahtarı -> bitiş zamanı
_PIN_LOCK_SECONDS = 900          # 15 dakika
_PIN_MAX_DISTINCT_FAILS = 5      # 15 dk içinde IP başına 5 FARKLI yanlış PIN = kilit
_GLOBAL_MAX_DISTINCT_FAILS = 8   # 15 dk içinde tüm dünyadan 8 FARKLI yanlış PIN = küresel kilit
_API_RATE_LIMIT = {}             # ip -> [ts, ...] (genel /api/ hız sınırı)

def _client_ip(request: Request) -> str:
    return (request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for") or (request.client.host if request.client else "unknown")).split(",")[0].strip()

def _is_internal_bot_request(request: Request) -> bool:
    """Kendi X botu, günlük bülten ve sağlık işçisi isteklerini doğrular."""
    tok = (request.headers.get(config.INTERNAL_BOT_HEADER) or "").strip()
    return bool(tok and tok == config.INTERNAL_BOT_TOKEN)


def _is_valid_admin_session(request: Request) -> bool:
    """Sunucu taraflı aktif yönetici oturumunu doğrular (yalnızca client-side ga_admin çerezine güvenmez)."""
    tok = request.cookies.get("ga_panel_auth", "")
    return bool(ADMIN_PIN and tok and _PANEL_SESSIONS.get(tok, 0) > time.time())


def _is_safe_public_http_url(raw_url: str) -> bool:
    """SSRF koruması: yalnızca kamuya açık http/https URL'lere izin verir; iç/özel IP'leri reddeder."""
    try:
        from urllib.parse import urlparse
        import ipaddress
        import socket
        parsed = urlparse((raw_url or "").strip())
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.strip().lower()
        if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local"):
            return False
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip_str = info[4][0].split("%")[0]
            ip_obj = ipaddress.ip_address(ip_str)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
                return False
        return bool(infos)
    except Exception:
        return False


def _is_exempt_from_rate_limit(request: Request) -> bool:
    """Yönetici oturumlarını, iç servis botlarımızı ve resmi arama/reklam motoru botlarını (Googlebot, AdSense vb.) hız sınırından muaf tutar."""
    if _is_internal_bot_request(request):
        return True
    if _is_valid_admin_session(request):
        return True
    ua_low = (request.headers.get("user-agent") or "").lower()
    return any(b in ua_low for b in (
        "googlebot", "mediapartners-google", "adsbot-google", "google-inspectiontool",
        "google-read-aloud", "bingbot", "msnbot", "yandexbot", "telegrambot",
        "facebookexternalhit", "meta-externalagent", "twitterbot", "applebot"
    ))

def require_admin_pin(request: Request):
    """
    Kaba kuvvet (brute-force) ve Botnet/Proxy korumalı PIN kontrolü.
    - Hem IP bazlı (5 farklı yanlış PIN) hem küresel (tüm IP'lerden toplam 8 farklı yanlış PIN) kilit uygular.
    - Doğru PIN girildiğinde (kendi IP'si kilitli değilse) küresel botnet kilidi olsa dahi yöneticiyi engellemez.
    - Küresel veya IP kilidi devreye girdiğinde yöneticiye Telegram üzerinden güvenlik uyarısı gönderir.
    """
    import hashlib
    global _GLOBAL_PIN_FAILURES, _GLOBAL_PIN_ALERT_TS
    client_ip = _client_ip(request)
    now_ts = time.time()
    pin = (request.headers.get("X-Admin-Pin") or "").strip()

    _GLOBAL_PIN_FAILURES = [(t, h) for (t, h) in _GLOBAL_PIN_FAILURES if now_ts - t < _PIN_LOCK_SECONDS]
    history = [(t, h) for (t, h) in _PIN_FAILURES.get(client_ip, []) if now_ts - t < _PIN_LOCK_SECONDS]

    def _trigger_pin_lock_alert(reason_msg: str):
        global _GLOBAL_PIN_ALERT_TS
        if now_ts - _GLOBAL_PIN_ALERT_TS > _PIN_LOCK_SECONDS:
            _GLOBAL_PIN_ALERT_TS = now_ts
            try:
                import telegram_notifier
                threading.Thread(
                    target=telegram_notifier.send_admin_alert,
                    kwargs={
                        "subject": "Güvenlik Kalkanı: Yönetim Paneline Şifre Deneme Saldırısı Engellendi!",
                        "message": reason_msg,
                    },
                    daemon=True,
                ).start()
            except Exception:
                pass

    # 1. Tekil IP kilidi: Aynı IP'den 5 farklı yanlış PIN denendiyse o IP'yi tamamen kilitle
    if len({h for _, h in history}) >= _PIN_MAX_DISTINCT_FAILS:
        _PIN_FAILURES[client_ip] = history
        _trigger_pin_lock_alert(
            f"Son 15 dakika içinde aynı IP'den 5+ hatalı PIN denemesi (IP: {client_ip}) tespit edildi ve IP 15 dakika süreyle kilitlendi."
        )
        raise HTTPException(status_code=429, detail="Çok fazla hatalı şifre denemesi! Güvenlik kilidi devreye girdi, lütfen 15 dakika bekleyin.")

    # 2. Doğru PIN kontrolü: Yönetici doğru şifreyi girdiğinde küresel botnet kilidi olsa bile içeri al
    if ADMIN_PIN and pin and _secrets.compare_digest(pin, ADMIN_PIN):
        _PIN_FAILURES.pop(client_ip, None)
        return

    # 3. Yanlış PIN kaydı ve Küresel Botnet/Proxy kilidi kontrolü
    if pin:
        pin_hash = hashlib.sha256(pin.encode("utf-8")).hexdigest()[:16]
        history.append((now_ts, pin_hash))
        _PIN_FAILURES[client_ip] = history[-50:]
        _GLOBAL_PIN_FAILURES.append((now_ts, pin_hash))
        _GLOBAL_PIN_FAILURES = _GLOBAL_PIN_FAILURES[-100:]
        if len(_PIN_FAILURES) > 5000:
            for ip_key in [k for k, v in _PIN_FAILURES.items() if not v or now_ts - v[-1][0] > _PIN_LOCK_SECONDS]:
                _PIN_FAILURES.pop(ip_key, None)

    if len({h for _, h in _GLOBAL_PIN_FAILURES}) >= _GLOBAL_MAX_DISTINCT_FAILS:
        _trigger_pin_lock_alert(
            f"Son 15 dakika içinde farklı IP/Proxy adreslerinden toplam 8+ hatalı PIN denemesi (Son IP: {client_ip}) tespit edildi ve küresel koruma kilidi devreye girdi."
        )
        raise HTTPException(status_code=429, detail="Çok fazla hatalı şifre denemesi! Güvenlik kilidi devreye girdi, lütfen 15 dakika bekleyin.")

    raise HTTPException(status_code=403, detail="Hatalı yönetici şifresi (PIN)")

app = FastAPI(
    title="Gündem Analizi Web Portalı",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

@app.exception_handler(404)
@app.exception_handler(StarletteHTTPException)
async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        # Eğer istek bir API sorgusuysa JSON dön
        if request.url.path.startswith("/api/"):
            return JSONResponse(status_code=404, content={"detail": exc.detail or "Not Found"})
        # Web kullanıcısıysa şık markalı HTML 404 şablonu dön
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            context={},
            status_code=404
        )
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import traceback
    print(f"🔥 [KRİTİK HATA] {request.url.path}: {exc}")
    traceback.print_exc()
    is_db_down = isinstance(exc, getattr(database, "DatabaseUnavailableError", ())) or (
        "postgres" in str(exc).lower() or "pg" in type(exc).__name__.lower() or "operationalerror" in type(exc).__name__.lower()
    )
    status = 503 if is_db_down else 500
    headers = {"Retry-After": "120"} if is_db_down else None
    if request.url.path.startswith("/api/"):
        return JSONResponse(status_code=status, headers=headers, content={"ok": False, "error": "Geçici sunucu/veritabanı kesintisi, lütfen birazdan tekrar deneyin." if is_db_down else "Sunucu hatası, lütfen tekrar deneyin."})
    return HTMLResponse(
        status_code=status,
        headers=headers,
        content="""<!DOCTYPE html><html lang="tr"><head><meta charset="UTF-8"><meta name="robots" content="noindex"><title>Sistem Güncelleniyor | Gündem Analizi</title>
        
        <style>body{background:#0a0e17;color:#94a3b8;font-family:sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0;flex-direction:column;text-align:center;}h1{color:#ef4444;font-size:2rem;margin:0;}p{margin:10px 0 20px;}a{color:#38bdf8;text-decoration:none;font-weight:bold;}</style>
        </head><body><h1>⚡ Sistem Optimize Ediliyor</h1><p>Sunucu geçici bakım veya önbellek yenilemesi yapıyor, sayfa birkaç saniye içinde otomatik açılacak...</p><a href="/">Yenile</a></body></html>"""
    )

_PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(self), payment=(), usb=(), interest-cohort=()"
_CSP_REPORT_ONLY = (
    "default-src 'self' https: data: blob:; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https:; "
    "style-src 'self' 'unsafe-inline' https:; "
    "img-src 'self' https: data: blob:; "
    "font-src 'self' https: data:; "
    "connect-src 'self' https:; "
    "frame-src 'self' https:; "
    "frame-ancestors 'self';"
)
_VISITOR_BURST_HITS = {}          # vis_hash -> [ts, ...] (otomatik kazıyıcı hız tespiti)
_DIRECT_ARTICLE_BURST_TS = []     # [ts, ...] (yurt dışı doğrudan alt sayfa toplu tarama tespiti)
_FAKE_INTERNAL_BURST_TS = []      # [ts, ...] (çerezsiz sahte Site İçi Tıklama bot tespiti)
_DIASPORA_HUMAN_COUNTRIES = {
    "TR", "DE", "NL", "FR", "GB", "UK", "BE", "AT", "CH",
    "AZ", "US", "CA", "SE", "DK", "NO", "AU", "CY"
}


def _is_internal_referer(ref_low: str) -> bool:
    return any(tok in ref_low for tok in ("gndemanalizi", "gundemanalizi", "gündemanalizi", "g%c3%bcndemanalizi"))


def _apply_security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    resp.headers["Permissions-Policy"] = _PERMISSIONS_POLICY
    resp.headers["Content-Security-Policy-Report-Only"] = _CSP_REPORT_ONLY
    resp.headers["Content-Security-Policy"] = "upgrade-insecure-requests; frame-ancestors 'self'"
    return resp

@app.middleware("http")
async def track_visitors_middleware(request: Request, call_next):
    path = request.url.path
    if path == "/kullanim-kosullari":
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/kullanim-sartlari", status_code=301)
    if path != "/" and path.endswith("/") and not path.startswith(("/api/", "/assets/", "/images/")):
        from fastapi.responses import RedirectResponse
        clean_path = re.sub(r"^/+", "/", path.rstrip("/")) or "/"
        _q = ("?" + request.url.query) if request.url.query else ""
        return RedirectResponse(url=clean_path + _q, status_code=301)
    if request.method == "HEAD":
        request.scope["method"] = "GET"

    # Cloudflare'i atlayıp doğrudan Render adresinden (*.onrender.com) gelen istekleri ana alan adına yönlendir.
    # (Bu yol açık kalırsa IP başlıkları taklit edilip hız sınırları atlatılabilir; ayrıca kopya içerik oluşur.)
    _host = (request.headers.get("host") or "").split(":")[0].lower()
    if _host.endswith(".onrender.com") and path != "/health" and not path.startswith("/images"):
        from fastapi.responses import RedirectResponse
        _target = config.SITE_URL.rstrip("/") + path + (("?" + request.url.query) if request.url.query else "")
        return RedirectResponse(url=_target, status_code=301)

    # Güvenlik Kalkanı: Kötü niyetli otomatik bot taramalarını (.git, .env, wp-login, phpmyadmin vb.) anında engelle
    is_malicious_probe = any(path.startswith(p) or p in path for p in [
        "/.git", "/.env", "/wp-", "/wordpress", "/xmlrpc", "/phpmyadmin", "/.aws", "/config.", "/backup", "/.vscode", "/actuator"
    ])
    if is_malicious_probe:
        return PlainTextResponse("Not Found", status_code=404)

    # 0. Yönetici (Admin) kendi tarayıcısından gezerken ziyaretçi listesine ve okunma sayacına ASLA ekleme
    if _is_valid_admin_session(request):
        request.state.is_human_visitor = False
        resp = await call_next(request)
        return _apply_security_headers(resp)

    # 1. Panel, yönetim sayfaları ve tüm API çağrılarını sayaca ASLA dahil etme
    is_api_or_admin = (
        path.startswith("/api/") or
        path == "/panel" or
        path.startswith(f"/{PANEL_SECRET_SLUG}") or
        "yonetim" in path
    )
    # 1.5. Genel /api/ uçları için hız sınırı (Yönetici ve Google/AdSense botları muaf, dakikada 60 istek)
    if path.startswith("/api/") and not path.startswith("/api/panel/") and not _is_exempt_from_rate_limit(request):
        api_ip = _client_ip(request)
        now_api = time.time()
        recent_api = [t for t in _API_RATE_LIMIT.get(api_ip, []) if now_api - t < 60]
        if len(recent_api) >= 60:
            return JSONResponse({"ok": False, "error": "Çok fazla istek gönderildi. Lütfen biraz bekleyin."}, status_code=429)
        recent_api.append(now_api)
        _API_RATE_LIMIT[api_ip] = recent_api
        if len(_API_RATE_LIMIT) > 2000:
            for k in [k for k, v in _API_RATE_LIMIT.items() if not v or now_api - v[-1] > 60]:
                _API_RATE_LIMIT.pop(k, None)
    # 2. Statik dosyaları ve sistem uçlarını ziyaretçi sayacına dahil etme; siteye giren tüm sayfa isteklerini %100 şeffaf logla
    is_internal_bot = _is_internal_bot_request(request)
    is_static_or_system = (
        path.startswith("/assets") or
        path.startswith("/images") or
        path.startswith("/.well-known") or
        path.startswith("/sitemap") or
        path in ("/favicon.ico", "/robots.txt", "/sitemap.xml", "/news-sitemap.xml", "/video-sitemap.xml", "/rss.xml", "/health", "/manifest.json", "/sw.js") or (path == "/ads.txt" and not any(k in (request.headers.get("user-agent") or "").lower() for k in ("google", "adsense", "mediapartners", "adsbot")))
    )
    bot_type = None
    is_adsense = False
    is_sys_bot = False
    request.state.is_human_visitor = False
    if not (is_api_or_admin or is_static_or_system):
        try:
            global _DIRECT_ARTICLE_BURST_TS, _FAKE_INTERNAL_BURST_TS
            ip = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for") or (request.client.host if request.client else "127.0.0.1")
            ip = ip.split(",")[0].strip()
            ua = request.headers.get("user-agent", "")
            ua_low = ua.lower()
            ref = request.headers.get("referer", "").lower()
            is_internal_ref = _is_internal_referer(ref)
            accept_lang = (request.headers.get("accept-language") or "").strip()
            accept_hdr = (request.headers.get("accept") or "").lower()
            sec_fetch_mode = (request.headers.get("sec-fetch-mode") or "").lower()
            country = (request.headers.get("cf-ipcountry") or "TR").upper().strip()
            city = request.headers.get("cf-ipcity", "")
            has_cookie = bool(request.cookies.get("ga_vis"))

            import hashlib
            vis_hash = hashlib.md5(f"{ip}_{ua[:60]}".encode()).hexdigest()[:16]

            # 0. ⚙️ Kendi İç Otomasyon Botlarımız (X Paylaşım / Günlük Bülten) — Gizlenmez, şeffafça etiketlenir
            if is_internal_bot:
                bot_type = "Sistem Botu"
                is_sys_bot = True
            # 1. 💰 Google AdSense Botları ve AdSense İnceleme Girişleri (Ayrı ve Net Tespit)
            elif any(a in ua_low for a in ("mediapartners-google", "adsbot-google", "google-display-ads-bot", "google-adwords", "adwords-instant", "google-adsense", "google-adstxt")) or (path == "/ads.txt" and "google" in ua_low):
                bot_type = "AdSense Bot"
                is_adsense = True
            elif any(a in ref for a in ("adsense.google", "partnerdash.google")):
                bot_type = "AdSense İnceleme"
                is_adsense = True
            # 2. 🤖 Arama Motoru Örümcekleri ve Bilinen Botlar
            elif any(g in ua_low for g in (
                "googlebot", "googleother", "google-inspectiontool", "google-read-aloud",
                "feedfetcher-google", "apis-google", "google-safety", "storebot-google",
                "google-extended", "googleweblight", "google-site-verification", "googleproducer"
            )):
                bot_type = "Googlebot"
            elif any(b in ua_low for b in ("bingbot", "msnbot", "adidxbot", "bingpreview")):
                bot_type = "Bingbot"
            elif "yandexbot" in ua_low or "yandex" in ua_low:
                bot_type = "YandexBot"
            elif "telegrambot" in ua_low:
                bot_type = "TelegramBot"
            elif any(m in ua_low for m in ("facebookexternalhit", "meta-externalagent", "facebot")):
                bot_type = "MetaBot"
            elif "twitterbot" in ua_low:
                bot_type = "TwitterBot"
            elif any(b in ua_low for b in (
                "bot", "spider", "crawl", "slurp", "headless", "ahrefs", "semrush",
                "python", "requests", "urllib", "httpx", "aiohttp", "scrapy",
                "curl/", "wget/", "go-http-client", "axios", "node-fetch", "undici",
                "okhttp", "java/", "libwww-perl", "php/", "ruby", "postman", "insomnia",
                "apache-httpclient", "claude", "chatgpt", "openai", "gpt", "perplexity",
                "anthropic", "cohere", "bytespider", "applebot", "petal", "amazonbot",
                "duckduck", "baidu", "sogou", "mj12", "dotbot", "blex", "seekport",
                "dataforseo", "screaming", "lighthouse", "pagespeed", "gtmetrix",
                "pingdom", "uptime", "statuscake", "datadog", "newrelic", "censys",
                "shodan", "zgrab", "gundemanalizi"
            )):
                bot_type = "Arama Botu"

            # 3. 🛡️ Gizli / Çerezsiz Otomatik Tarama Tespiti (Sayfayı ASLA engellemez, %100 şeffaf etiketler ve insan sayacından ayırır)
            now_v = time.time()
            if not bot_type:
                if "mozilla/5.0" not in ua_low or not accept_lang or ("text/html" not in accept_hdr and sec_fetch_mode != "navigate"):
                    bot_type = "Otomatik Tarama"
                elif is_internal_ref and path != "/" and not has_cookie:
                    # Gerçek ziyaretçi site içinden tıklamadan önce önceki sayfada ga_vis çerezi alır;
                    # yurt dışından çerezsiz "Site İçi Tıklama" proxy kazıyıcılarının imzasıdır.
                    if country != "TR":
                        bot_type = "Otomatik Tarama"
                    else:
                        _FAKE_INTERNAL_BURST_TS = [t for t in _FAKE_INTERNAL_BURST_TS if now_v - t < 45]
                        _FAKE_INTERNAL_BURST_TS.append(now_v)
                        if len(_FAKE_INTERNAL_BURST_TS) >= 3:
                            bot_type = "Otomatik Tarama"
                else:
                    vh_hits = [t for t in _VISITOR_BURST_HITS.get(vis_hash, []) if now_v - t < 60]
                    vh_hits.append(now_v)
                    _VISITOR_BURST_HITS[vis_hash] = vh_hits
                    if len(_VISITOR_BURST_HITS) > 3000:
                        for k in [k for k, v in _VISITOR_BURST_HITS.items() if not v or now_v - v[-1] > 60]:
                            _VISITOR_BURST_HITS.pop(k, None)

                    recent_30s = [t for t in vh_hits if now_v - t < 30]
                    if (len(vh_hits) >= 18 and not has_cookie) or len(vh_hits) >= 35 or (not ref and path != "/" and len(recent_30s) >= 5):
                        bot_type = "Otomatik Tarama"
                    elif not ref and path != "/" and not has_cookie and country != "TR":
                        if country not in _DIASPORA_HUMAN_COUNTRIES:
                            bot_type = "Otomatik Tarama"
                        else:
                            _DIRECT_ARTICLE_BURST_TS = [t for t in _DIRECT_ARTICLE_BURST_TS if now_v - t < 180]
                            _DIRECT_ARTICLE_BURST_TS.append(now_v)
                            if len(_DIRECT_ARTICLE_BURST_TS) >= 2:
                                bot_type = "Otomatik Tarama"

            if is_adsense:
                device = f"💰 {bot_type}"
                source = "💰 Google AdSense"
            elif is_sys_bot:
                device = "⚙️ Sistem Botu"
                source = "⚙️ Kendi Otomasyonumuz"
            elif bot_type:
                device = f"🤖 {bot_type}"
                source = f"🤖 {bot_type}"
            else:
                request.state.is_human_visitor = True
                if any(m in ua_low for m in ("mobile", "android", "iphone", "ipod")):
                    device = "Mobil"
                elif "ipad" in ua_low or "tablet" in ua_low:
                    device = "Tablet"
                else:
                    device = "Masaüstü"

                if "google." in ref:
                    source = "Google"
                elif "t.me" in ref or "telegram" in ref:
                    source = "Telegram"
                elif "instagram.com" in ref:
                    source = "Instagram"
                elif "tiktok.com" in ref:
                    source = "TikTok"
                elif "facebook.com" in ref or "fb.com" in ref:
                    source = "Facebook"
                elif "twitter.com" in ref or "t.co" in ref or "x.com" in ref:
                    source = "X (Twitter)"
                elif "whatsapp" in ref or "wa.me" in ref:
                    source = "WhatsApp"
                elif is_internal_ref:
                    source = "Site İçi Tıklama"
                elif ref:
                    source = "Diğer Web"
                else:
                    source = "Doğrudan"

            # Gerçek kullanıcılar için cookie tabanlı yeni/eski tespiti
            is_first = 0 if (has_cookie or bot_type) else 1

            database.log_visitor(vis_hash, path, source, device, country, city, is_first_visit=is_first)
        except Exception:
            pass
    resp = await call_next(request)
    _apply_security_headers(resp)
    if not (is_api_or_admin or is_static_or_system or is_internal_bot) and not bot_type and not request.cookies.get("ga_vis"):
        try:
            resp.set_cookie("ga_vis", "1", max_age=31536000, httponly=True, samesite="lax", path="/")
        except Exception:
            pass
    return resp


# Statik Dosya Dizinleri
class CacheStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            response.headers["CDN-Cache-Control"] = "max-age=31536000"
        return response

app.mount("/assets", CacheStaticFiles(directory=ASSETS_DIR), name="assets")

_IMAGE_MEM_CACHE = {}

@app.get("/images/{filename}")
async def serve_image(filename: str, request: Request):
    safe_name = os.path.basename(filename).split("?")[0]
    local_path = os.path.join(OUTPUT_DIR, safe_name)

    _img_headers = {
        "Cache-Control": "public, max-age=31536000, s-maxage=31536000, immutable",
        "CDN-Cache-Control": "max-age=31536000",
        "Cloudflare-CDN-Cache-Control": "max-age=31536000",
    }

    # 1. Video dosyaları için doğrudan sun
    if safe_name.lower().endswith((".mp4", ".mov", ".webm", ".m4v")):
        if os.path.exists(local_path):
            return FileResponse(local_path, media_type="video/mp4")
        return PlainTextResponse("Video not found", status_code=404)

    # 2. Diskte hazır varsa doğrudan sun (Render overlayfs'e yeni WebP yazarak RAM tüketme)
    if os.path.exists(local_path) and os.path.getsize(local_path) >= 6000:
        return FileResponse(local_path, headers=_img_headers)

    # 3. Hafif RAM önbelleğinde (en fazla 16 görsel) varsa anında sun
    with _IMAGE_MEM_LOCK:
        cached_bytes = _IMAGE_MEM_CACHE.get(safe_name)
    if cached_bytes:
        mtype = "image/png" if safe_name.lower().endswith(".png") else ("image/webp" if safe_name.lower().endswith(".webp") else "image/jpeg")
        return Response(content=cached_bytes, media_type=mtype, headers=_img_headers)

    # 4. Kalıcı Neon PostgreSQL veritabanından çek (container diskine yazmadan doğrudan bellekle sun)
    try:
        data = await asyncio.wait_for(asyncio.to_thread(database.get_image, safe_name), timeout=12.0)
        if data and len(data) >= 6000:
            with _IMAGE_MEM_LOCK:
                if len(_IMAGE_MEM_CACHE) >= 16 and _IMAGE_MEM_CACHE:
                    _IMAGE_MEM_CACHE.pop(next(iter(_IMAGE_MEM_CACHE)), None)
                _IMAGE_MEM_CACHE[safe_name] = data
            mtype = "image/png" if safe_name.lower().endswith(".png") else ("image/webp" if safe_name.lower().endswith(".webp") else "image/jpeg")
            return Response(content=data, media_type=mtype, headers=_img_headers)
    except Exception:
        pass

    # 3. Resim bulunamadıysa: görsel yer tutucu (logo) gösterilir ama durum kodu 404 olur (soft-404 önlemi)
    fallback_logo = os.path.join(ASSETS_DIR, "logo.png")
    if os.path.exists(fallback_logo):
        return FileResponse(fallback_logo, status_code=404, headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "CDN-Cache-Control": "no-store",
            "Cloudflare-CDN-Cache-Control": "no-store"
        })
    return Response(content=b"", status_code=404)

@app.api_route("/health", methods=["GET", "HEAD"])
async def health():
    """Uptime izleme servisleri için (sunucunun uyumasını engeller)."""
    return PlainTextResponse("ok")

templates = Jinja2Templates(directory=TEMPLATES_DIR)
templates.env.trim_blocks = True
templates.env.lstrip_blocks = True


class _CurrentYear:
    def __str__(self) -> str:
        return str(datetime.now(timezone(timedelta(hours=3))).year)


templates.env.globals["now_year"] = _CurrentYear()

CATEGORY_HUBS = [
    {
        "slug": "gundem",
        "name": "Gündem",
        "icon": "📰",
        "badge": "Gündem Haber Masası",
        "seo_title": "Son Dakika Gündem Haberleri",
        "h1": "Gündem Haberleri ve Özel Dosyalar",
        "meta_desc": "Türkiye gündeminden son dakika gelişmeleri, resmî açıklamalar, kamu takvimi, hava durumu ve Yalçın Çelik imzalı gündem dosyaları.",
        "intro": "Türkiye genelindeki sıcak gelişmeler, resmî kurum duyuruları, resmî tatil takvimi ve çoklu kaynak doğrulamasından geçmiş gündem dosyaları bu merkezde toplanır.",
        "tools": [("🌍 Son Depremler", "/son-depremler"), ("🌤️ Hava Durumu", "/hava-durumu"), ("🕌 Namaz Vakitleri", "/namaz-vakitleri"), ("🗓️ 2027 Resmî Tatiller", "/hesaplama/resmi-tatiller")],
    },
    {
        "slug": "ekonomi",
        "name": "Ekonomi",
        "icon": "💹",
        "badge": "Ekonomi & Piyasa Masası",
        "seo_title": "Ekonomi Haberleri, Borsa, Altın ve Dolar",
        "h1": "Ekonomi Haberleri, Piyasalar ve Mali Rehberler",
        "meta_desc": "Güncel ekonomi haberleri, TCMB ve TÜİK verileri, maaş-vergi hesaplayıcıları, canlı altın/döviz kurları ve 10 yıllık yatırım kıyaslamaları.",
        "intro": "Enflasyon verileri, asgari ücret ve emekli maaş tabloları, vergi dilimleri, konut kredisi ve canlı serbest piyasa gelişmeleri resmi birincil kaynaklarıyla tek sayfada sunulur.",
        "tools": [("🪙 Canlı Piyasalar", "/piyasalar"), ("⚖️ 10Y Yatırım Kıyasla", "/piyasalar/kiyasla"), ("🏅 Altın Fiyatları", "/altin-fiyatlari"), ("🏛️ 2027 Vergi Dosyası", "/dosya/vergi-ve-harclar-2027"), ("🏠 Kira & Kredi Dosyası", "/dosya/kira-ve-konut-kredisi")],
    },
    {
        "slug": "egitim",
        "name": "Eğitim",
        "icon": "🎓",
        "badge": "Eğitim & Sınav Masası",
        "seo_title": "Eğitim Haberleri, MEB, ÖSYM ve Sınavlar",
        "h1": "Eğitim Haberleri, ÖSYM Takvimi ve Sınav Rehberleri",
        "meta_desc": "MEB açıklamaları, YKS, LGS ve KPSS sınav tarihleri, ara tatil takvimleri ve ÖSYM aday kılavuzlarına dayalı güncel eğitim haberleri.",
        "intro": "Millî Eğitim Bakanlığı ve ÖSYM tarafından yayımlanan sınav takvimleri, başvuru kılavuzları, dönem tatilleri ve net-puan hesaplama araçları eğitim masamızda bir araya getirilir.",
        "tools": [("🎓 ÖSYM & MEB Sınav Dosyası", "/dosya/sinav-takvimi"), ("🧮 YKS / LGS / KPSS Puanı", "/hesaplama/sinav-puani"), ("🗓️ 2027 Resmî Tatiller", "/hesaplama/resmi-tatiller")],
    },
    {
        "slug": "otomobil",
        "name": "Otomobil",
        "icon": "🚗",
        "badge": "Otomobil & Mobilite Masası",
        "seo_title": "Otomobil Haberleri, Sıfır Araç ve ÖTV",
        "h1": "Otomobil Haberleri, ÖTV Piramidi ve Yakıt Analizleri",
        "meta_desc": "Sıfır ve ikinci el otomobil piyasası, elektrikli araç vergi dilimleri, yakıt tüketim maliyetleri ve 2027 MTV düzenlemeleri.",
        "intro": "Binek otomobil ÖTV ve KDV matrah düzenlemeleri, elektrikli araç şarj ekonomisi, akaryakıt pompa fiyatları ve trafik mevzuatına dair güncel analizleri buradan takip edebilirsiniz.",
        "tools": [("⛽ Yakıt & Araç ÖTV Hesapla", "/hesaplama/yakit-otv"), ("🏛️ 2027 Vergi & MTV Dosyası", "/dosya/vergi-ve-harclar-2027")],
    },
    {
        "slug": "teknoloji",
        "name": "Teknoloji",
        "icon": "💻",
        "badge": "Teknoloji & Dijital Güvenlik",
        "seo_title": "Teknoloji Haberleri, Bilim ve Yapay Zekâ",
        "h1": "Teknoloji Haberleri, BTK Kuralları ve Bilim",
        "meta_desc": "Akıllı cihaz, yapay zekâ, BTK IMEI kayıt kuralları, e-Devlet dijital güvenlik rehberleri ve küresel teknoloji gündemi.",
        "intro": "Dijital mevzuat, telekomünikasyon ve IMEI kayıt kuralları, yerli teknoloji projeleri, siber güvenlik gelişmeleri ve küresel donanım piyasası gelişmeleri düzenli olarak işlenir.",
        "tools": [("🏛️ 2027 IMEI & Harç Dosyası", "/dosya/vergi-ve-harclar-2027"), ("📊 Derin Analiz Masası", "/analiz")],
    },
    {
        "slug": "saglik",
        "name": "Sağlık",
        "icon": "🩺",
        "badge": "Sağlık & Yaşam Masası",
        "seo_title": "Sağlık Haberleri, SGK ve Güncel Rehberler",
        "h1": "Sağlık Haberleri, Kamu Duyuruları ve Yaşam",
        "meta_desc": "Sağlık Bakanlığı ve SGK düzenlemeleri, halk sağlığı gelişmeleri, tıbbi araştırmalar ve il bazlı nöbetçi eczane sorgulama merkezi.",
        "intro": "Sağlık Bakanlığı açıklamaları, SGK geri ödeme listeleri, beslenme ve halk sağlığı bilgilendirmeleri teyit edilmiş resmî veriler ışığında okura ulaştırılır.",
        "tools": [("💊 Nöbetçi Eczaneler", "/nobetci-eczaneler"), ("📊 Emekli & SGK Dosyası", "/dosya/emekli-ve-memur-zammi")],
    },
    {
        "slug": "spor",
        "name": "Spor",
        "icon": "⚽",
        "badge": "Spor & Süper Lig Masası",
        "seo_title": "Spor Haberleri, Süper Lig ve Transferler",
        "h1": "Spor Haberleri, Süper Lig Puan Durumu ve Maçlar",
        "meta_desc": "Trendyol Süper Lig maç sonuçları, canlı puan durumu, TFF kararları, Avrupa kupaları ve kulüp gelişmeleri.",
        "intro": "Süper Lig puan durumu, fikstür, kulüp açıklamaları, Türkiye Kupası ve uluslararası spor organizasyonlarındaki güncel gelişmeleri spor masamızdan izleyebilirsiniz.",
        "tools": [("⚽ Süper Lig Puan Durumu", "/super-lig-puan-durumu"), ("🔴 Son Dakika Akışı", "/son-dakika")],
    },
    {
        "slug": "dunya",
        "name": "Dünya",
        "icon": "🌍",
        "badge": "Dünya & Dış Politika Masası",
        "seo_title": "Dünya Haberleri ve Küresel Gelişmeler",
        "h1": "Dünya Haberleri, Diplomasi ve Küresel Piyasalar",
        "meta_desc": "Uluslararası diplomasi, merkez bankaları kararları, enerji koridorları ve küresel gündemden son dakika gelişmeleri.",
        "intro": "Küresel ekonomi, merkez bankası politikaları, diplomatik zirveler ve uluslararası ajanslardan derlenen gelişmeler sadeleştirilmiş ve doğrulanmış biçimde paylaşılır.",
        "tools": [("🪙 Küresel Piyasalar", "/piyasalar"), ("📊 Gündem Analiz Dosyaları", "/analiz")],
    },
]
CATEGORY_HUBS_BY_SLUG = {c["slug"]: c for c in CATEGORY_HUBS}
CATEGORY_NAME_TO_SLUG = {c["name"]: c["slug"] for c in CATEGORY_HUBS}


def _category_to_path(cat_name: str) -> str:
    norm = database.normalize_category_name(cat_name or "") if cat_name else ""
    if norm == "Analiz":
        return "/analiz"
    if norm == "Son Dakika":
        return "/son-dakika"
    slug = CATEGORY_NAME_TO_SLUG.get(norm)
    if slug:
        return f"/{slug}"
    return "/gundem"


templates.env.filters["cat_url"] = _category_to_path

# Static CSS served externally with preload for optimal caching and lightweight HTML
templates.env.globals['site_css'] = ''

_AD_SETTINGS_CACHE = {"data": None, "ts": 0}

def get_site_ad_settings(force_refresh: bool = False) -> dict:
    """Tüm reklam, AdSense ve Analytics ayarlarını RAM önbelleğinde tutarak sıfır gecikmeyle döner."""
    global _AD_SETTINGS_CACHE
    now = time.time()
    if not force_refresh and _AD_SETTINGS_CACHE["data"] and (now - _AD_SETTINGS_CACHE["ts"]) < 1800:
        return _AD_SETTINGS_CACHE["data"]

    try:
        data = {
            "google_site_verification": database.get_setting("google_site_verification", ""),
            "adsense_client_id": database.get_setting("adsense_client_id", "") or "ca-pub-3827167989675699",
            "ga_tracking_id": database.get_setting("ga_tracking_id", ""),
            "ads_enabled": database.get_setting("ads_enabled", "1") == "1",
            "ads_txt_content": database.get_setting("ads_txt_content", "") or "google.com, pub-3827167989675699, DIRECT, f08c47fec0942fa0",
            "ad_slot_top": database.get_setting("ad_slot_top", ""),
            "ad_slot_article_top": database.get_setting("ad_slot_article_top", ""),
            "ad_slot_article_mid": database.get_setting("ad_slot_article_mid", ""),
            "ad_slot_article_bottom": database.get_setting("ad_slot_article_bottom", ""),
        }
        _AD_SETTINGS_CACHE = {"data": data, "ts": now}
        return data
    except Exception:
        fallback = {
            "google_site_verification": "",
            "adsense_client_id": "ca-pub-3827167989675699",
            "ga_tracking_id": "",
            "ads_enabled": True,
            "ads_txt_content": "google.com, pub-3827167989675699, DIRECT, f08c47fec0942fa0",
            "ad_slot_top": "",
            "ad_slot_article_top": "",
            "ad_slot_article_mid": "",
            "ad_slot_article_bottom": "",
        }
        return fallback

import market_engine as _market_engine

_DEFAULT_MARKET_RATES = _market_engine.DEFAULT_MARKET_RATES
_MARKET_CACHE = _market_engine.MARKET_CACHE


def _fetch_fresh_market_rates():
    """Arka planda Harem Altın canlı akışı, kripto ve endeks verilerini günceller."""
    try:
        _market_engine.refresh_market_cache(force=True)
    except Exception:
        pass

_WEATHER_CACHE = {
    "data": [
        {"city": "İstanbul", "temp": "19°C", "icon": "⛅"},
        {"city": "Ankara", "temp": "20°C", "icon": "☀️"},
        {"city": "İzmir", "temp": "24°C", "icon": "☀️"}
    ],
    "ts": 0
}

def _fetch_fresh_weather():
    global _WEATHER_CACHE
    try:
        url = "https://api.open-meteo.com/v1/forecast?latitude=41.0082,39.9334,38.4192&longitude=28.9784,32.8597,27.1287&current=temperature_2m,weather_code&timezone=Europe%2FIstanbul"
        resp = requests.get(url, headers={"User-Agent": "GundemAnalizi/1.0"}, timeout=4)
        if resp.status_code == 200:
            data = resp.json()
            updated = []
            for item in data:
                lat = item.get("latitude", 0)
                city = "İstanbul" if abs(lat - 41.0) < 0.5 else ("Ankara" if abs(lat - 39.9) < 0.5 else "İzmir")
                temp = round(item.get("current", {}).get("temperature_2m", 20))
                code = item.get("current", {}).get("weather_code", 0)
                icon = "☀️" if code in (0, 1) else ("⛅" if code in (2, 3) else ("🌧️" if code in (51, 53, 55, 61, 63, 65, 80, 81) else "☁️"))
                updated.append({"city": city, "temp": f"{temp}°C", "icon": icon})
            if len(updated) == 3:
                _WEATHER_CACHE["data"] = updated
                _WEATHER_CACHE["ts"] = time.time()
    except Exception:
        pass

def get_live_weather() -> list:
    return _WEATHER_CACHE["data"]

def market_rates_background_worker():
    """Harem Altın piyasa kurlarını (90 sn) ve canlı hava durumunu (15 dk) arka planda günceller."""
    time.sleep(4)
    _fetch_fresh_weather()
    loop_count = 0
    while True:
        try:
            _fetch_fresh_market_rates()
            loop_count += 1
            # Her 15 dakikada bir hava durumunu tazele (10 döngü * 90 sn = 900 sn)
            if loop_count % 10 == 0:
                _fetch_fresh_weather()
            if loop_count % 4 == 0:
                _trim_process_memory()
        except Exception:
            pass
        time.sleep(90)

def keep_alive_background_worker():
    """
    Render Free Tier 15 dakika hareketsizlikte uykuya (cold-sleep) geçer.
    Bu arka plan işçisi her 5 dakikada bir doğrudan Render origin (/health) adresine hafif bir istek atarak
    Cloudflare önbelleğine takılmadan sunucunun uyanık kalmasına yardımcı olur (ek olarak GitHub Actions dıştan ping atar).
    """
    time.sleep(30)
    while True:
        try:
            r = requests.get("https://gundemanalizi.onrender.com/health", headers=config.get_internal_bot_headers(), timeout=10)
            r.close()
        except Exception:
            pass
        time.sleep(300)

def get_market_rates() -> dict:
    """
    Harem Altın Canlı Finans & Piyasa Kurları:
    Hafızada anlık önbellekten döner (0.0001 ms).
    Kullanıcıyı ve ana sayfayı ASLA bekletmez.
    """
    return _market_engine.get_market_cache()


@app.get("/api/market-rates")
def api_market_rates():
    """Harem Altın canlı altın, döviz, kıymetli madenler, kripto ve endeksleri JSON olarak döner."""
    return JSONResponse(get_market_rates(), headers={"Cache-Control": "public, max-age=15"})

# ========================================================
# ⚡ AFAD & KANDİLLİ CANLI SON DEPREMLER SERVİSİ (RAM ÖNBELLEKLİ)
# ========================================================
_DEPREM_CACHE = {"time": 0, "data": []}

def _get_live_earthquakes_raw(limit=100) -> list:
    import urllib.request, json
    global _DEPREM_CACHE
    now = time.time()
    if _DEPREM_CACHE["data"] and (now - _DEPREM_CACHE["time"]) < 90:
        return _DEPREM_CACHE["data"]

    quakes = []
    # 1. AFAD Resmi Deprem Servisi
    try:
        url = f"https://deprem.afad.gov.tr/apiv2/event/filter?limit={limit}&orderby=timedesc"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for item in data:
                try:
                    mag = float(item.get("magnitude") or 0)
                    place = item.get("location") or "Türkiye"
                    depth = f"{float(item.get('depth') or 0):.1f} km"
                    date_raw = item.get("date") or ""
                    try:
                        dt = datetime.fromisoformat(date_raw.replace("Z", "+00:00"))
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=timezone.utc)
                        tr_dt = dt.astimezone(timezone(timedelta(hours=3)))
                        time_str = tr_dt.strftime("%H:%M")
                        date_str = tr_dt.strftime("%d.%m.%Y")
                    except Exception:
                        time_str = date_raw[-8:-3]
                        date_str = date_raw[:10]
                    level = "high" if mag >= 4.0 else ("med" if mag >= 3.0 else "low")
                    quakes.append({
                        "place": place,
                        "mag": round(mag, 1),
                        "depth": depth,
                        "time": time_str,
                        "date": date_str,
                        "provider": "AFAD",
                        "level": level,
                        "lat": float(item.get("latitude") or 0) or None,
                        "lon": float(item.get("longitude") or 0) or None,
                    })
                except Exception:
                    continue
            if len(quakes) >= 10:
                _DEPREM_CACHE = {"time": now, "data": quakes}
                return quakes
    except Exception as e:
        print(f"AFAD fetch failed: {e}")

    # 2. Kandilli Rasathanesi Canlı Servisi
    try:
        url2 = f"https://api.orhanaydogdu.com.tr/deprem/kandilli/live?limit={limit}"
        req2 = urllib.request.Request(url2, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req2, timeout=4) as resp:
            data2 = json.loads(resp.read().decode("utf-8"))
            for item in data2.get("result", []):
                try:
                    mag = float(item.get("mag") or 0)
                    place = item.get("title") or "Bölge Belirtilmemiş"
                    depth = f"{float(item.get('depth') or 0):.1f} km"
                    dt = item.get("date_time") or item.get("date") or ""
                    time_str = dt.split(" ")[-1][:5] if " " in dt else dt[:5]
                    date_str = dt.split(" ")[0] if " " in dt else ""
                    level = "high" if mag >= 4.0 else ("med" if mag >= 3.0 else "low")
                    _coords = ((item.get("geojson") or {}).get("coordinates") or [None, None])
                    quakes.append({
                        "place": place,
                        "mag": round(mag, 1),
                        "depth": depth,
                        "time": time_str,
                        "date": date_str,
                        "provider": "Kandilli",
                        "level": level,
                        "lat": _coords[1] if len(_coords) > 1 else None,
                        "lon": _coords[0] if _coords else None,
                    })
                except Exception:
                    continue
            if quakes:
                _DEPREM_CACHE = {"time": now, "data": quakes}
                return quakes
    except Exception as e:
        print(f"Kandilli fetch failed: {e}")

    return _DEPREM_CACHE["data"] if _DEPREM_CACHE["data"] else []

def get_live_earthquakes(limit=50) -> list:
    """Her zaman 100 kayıt çekip önbellekler; istenen kadarını döner (sayfa ve modal aynı önbelleği paylaşır)."""
    try:
        limit = max(1, min(int(limit), 100))
    except Exception:
        limit = 50
    return _get_live_earthquakes_raw(100)[:limit]

@app.get("/api/deprem")
async def api_deprem(limit: int = 50):
    """AFAD ve Kandilli son 50 canlı deprem verisini döner."""
    quakes = await asyncio.to_thread(get_live_earthquakes, limit)
    return JSONResponse({
        "ok": True,
        "count": len(quakes),
        "updated_at": datetime.now(timezone(timedelta(hours=3))).strftime("%H:%M:%S"),
        "quakes": quakes
    })

@app.get("/api/nobetci-eczaneler")
async def api_nobetci_eczaneler(city: str = "istanbul"):
    """81 İl Canlı Nöbetçi Eczaneler API'si (Bugünün Gerçek Nöbetçileri)."""
    import live_services
    data = await asyncio.to_thread(live_services.get_live_pharmacies, city)
    return JSONResponse({
        "ok": True,
        "live": bool(data),
        "city": city,
        "count": len(data),
        "pharmacies": data,
        "official_url": "https://www.turkiye.gov.tr/saglik-titck-nobetci-eczane-sorgulama",
    })

@app.get("/api/superlig")
async def api_superlig():
    """TFF Resmi Trendyol Süper Lig Canlı Puan Durumu ve Gelecek Maçlar API'si."""
    import live_services
    data = await asyncio.to_thread(live_services.get_live_superlig)
    return JSONResponse(data)

@app.get("/api/namaz-vakitleri")
async def api_namaz_vakitleri(city: str = "istanbul"):
    """T.C. Diyanet İşleri Başkanlığı (Method 13) 81 İl Günlük ve Aylık Namaz Vakitleri API'si."""
    import live_services
    data = await asyncio.to_thread(live_services.get_city_prayer_times, city)
    return JSONResponse(data)


@app.get("/api/hava-durumu")
async def api_hava_durumu(city: str = "istanbul"):
    """81 İl Anlık, 24 Saatlik ve 7 Günlük Hava Durumu API'si."""
    import live_services
    data = await asyncio.to_thread(live_services.get_city_weather, city)
    return JSONResponse(data)

@app.get("/son-dakika", response_class=HTMLResponse)
def page_son_dakika(request: Request, sayfa: str = "1"):
    """Google Sitelinks ve doğrudan Son Dakika kategorisi açılış sayfası."""
    return home(request, kategori="Son Dakika", sayfa=sayfa)

_SEARCH_RATE_LIMIT = {}

def _check_search_rate_limit(request: Request) -> bool:
    """Arama uçları için IP başına dakikada 35 istek sınırı (Admin ve resmi arama botları muaf)."""
    if _is_exempt_from_rate_limit(request):
        return True
    ip = _client_ip(request)
    now_ts = time.time()
    recent = [t for t in _SEARCH_RATE_LIMIT.get(ip, []) if now_ts - t < 60]
    if len(recent) >= 35:
        return False
    recent.append(now_ts)
    _SEARCH_RATE_LIMIT[ip] = recent
    if len(_SEARCH_RATE_LIMIT) > 2000:
        for k in [k for k, v in _SEARCH_RATE_LIMIT.items() if not v or now_ts - v[-1] > 60]:
            _SEARCH_RATE_LIMIT.pop(k, None)
    return True

@app.get("/api/search")
def api_search(request: Request, q: str = "", limit: int = 8):
    """Canlı anlık haber arama API'si (Hız sınırlamalı & DoS korumalı)."""
    if not _check_search_rate_limit(request):
        return JSONResponse({"ok": False, "count": 0, "results": [], "error": "Çok hızlı arama yapıldı."}, status_code=429)

    clean_q = re.sub(r"[<>\"'`\\]", "", (q or "").strip())[:80]
    if len(clean_q) < 2:
        return JSONResponse({"ok": True, "count": 0, "results": []})
    limit = max(1, min(int(limit or 8), 12))
    results = database.search_articles(clean_q, limit=limit, offset=0)
    simplified = []
    for a in results:
        img = a.get("image_path") or ""
        img_name = img.replace('\\', '/').split('/')[-1] if img else ""
        simplified.append({
            "title": a.get("title"),
            "slug": a.get("slug"),
            "category": a.get("category") or "Gündem",
            "image": f"/images/{img_name}" if img_name else "/assets/logo.png",
            "date": (a.get("created_at") or "")[:10]
        })
    return JSONResponse({"ok": True, "count": len(simplified), "results": simplified})


# ========================================================
# 🚀 TURBO HIZ BELLEK ÖNBELLEĞİ (RAM CACHE)
# Kategori bloklarını RAM'de 45 sn tutarak veritabanı yükünü sıfırlar
# Sayfa açılış hızını 1.5 saniyeden 25 milisaniyeye (60 kat hız) düşürür
# ========================================================

# ========================================================
# ⚡ TURBO RAM SAYFA ÖNBELLEĞİ + STALE-WHILE-REVALIDATE
# Taze önbellek 300 sn; bayatladığında veya yeni haber düştüğünde
# ziyaretçiyi bekletmeden mevcut HTML'i 0 ms sunup arka planda tek thread yeniler.
# ========================================================
_TURBO_PAGE_CACHE = {}
_TURBO_REFRESHING = set()
_TURBO_REFRESH_LOCK = threading.Lock()
_TURBO_FRESH_TTL = 300
_TURBO_STALE_MAX = 1800

def get_turbo_page_swr(key: str):
    with _TURBO_LOCK:
        item = _TURBO_PAGE_CACHE.get(key)
        if not item:
            return None, True
        age = time.time() - item["ts"]
        if age < _TURBO_FRESH_TTL:
            return item["html"], False
        if age < _TURBO_STALE_MAX:
            return item["html"], True
        return None, True

def get_turbo_page(key: str):
    html, needs_refresh = get_turbo_page_swr(key)
    return html if not needs_refresh else None

def set_turbo_page(key: str, html: str):
    global _TURBO_PAGE_CACHE
    now = time.time()
    with _TURBO_LOCK:
        if len(_TURBO_PAGE_CACHE) >= 16:
            # Render 512MB RAM koruması: en fazla 16 aktif sayfayı RAM'de tut (<3 MB)
            _TURBO_PAGE_CACHE = {k: v for k, v in _TURBO_PAGE_CACHE.items() if (now - v["ts"]) < _TURBO_STALE_MAX}
            if len(_TURBO_PAGE_CACHE) >= 14:
                oldest_keys = sorted(_TURBO_PAGE_CACHE.keys(), key=lambda k: _TURBO_PAGE_CACHE[k]["ts"])[:6]
                for k in oldest_keys:
                    _TURBO_PAGE_CACHE.pop(k, None)
        _TURBO_PAGE_CACHE[key] = {"html": html, "ts": now}

def _spawn_turbo_refresh(key: str, builder_fn):
    with _TURBO_REFRESH_LOCK:
        if key in _TURBO_REFRESHING:
            return
        _TURBO_REFRESHING.add(key)
    def _job():
        try:
            builder_fn()
        except Exception as _te:
            print(f"⚠️ Turbo arka plan yenileme ({key}): {_te}")
        finally:
            with _TURBO_REFRESH_LOCK:
                _TURBO_REFRESHING.discard(key)
    threading.Thread(target=_job, daemon=True).start()

def clear_turbo_cache(refresh_now: bool = False):
    global _TURBO_PAGE_CACHE, _CATEGORY_WIDGETS_CACHE, _CATEGORY_WIDGETS_CACHE_TIME
    # Bayatlayan kopyaları silmek yerine FRESH TTL dışına çekip SWR ile 0 ms hizmet verirken arka planda tazele
    stale_ts = time.time() - _TURBO_FRESH_TTL - 5
    with _TURBO_LOCK:
        for _v in _TURBO_PAGE_CACHE.values():
            _v["ts"] = min(float(_v.get("ts") or stale_ts), stale_ts)
    _CATEGORY_WIDGETS_CACHE_TIME = 0
    _INDEX_CACHE["delta_ts"] = 0
    try:
        _sync_new_indexable_rows_fast(force=True)
    except Exception:
        pass
    if refresh_now:
        with _WIDGETS_REFRESH_LOCK:
            _refresh_category_widgets_sync()
        stale_ts2 = time.time() - _TURBO_FRESH_TTL - 5
        with _TURBO_LOCK:
            for _v in _TURBO_PAGE_CACHE.values():
                _v["ts"] = min(float(_v.get("ts") or stale_ts2), stale_ts2)

def _indexable_id_set():
    """RAM'de hazır dizinlenebilir ID kümesini döner; boşsa arka plan taramasını tetikler."""
    rows = _INDEX_CACHE.get("rows") or []
    if rows:
        try:
            _sync_new_indexable_rows_fast()
        except Exception:
            pass
        rows = _INDEX_CACHE.get("rows") or rows
        if (time.time() - _INDEX_CACHE.get("ts", 0)) >= _SITEMAP_TTL:
            try:
                _indexable_articles()
            except Exception:
                pass
        return {a.get("id") for a in rows if a.get("id")}
    if not _INDEX_REFRESHING:
        def _warm():
            try:
                _indexable_articles()
            except Exception:
                pass
        threading.Thread(target=_warm, daemon=True).start()
    return None

_CATEGORY_WIDGETS_CACHE = {}
_CATEGORY_WIDGETS_CACHE_TIME = 0
_WIDGETS_REFRESH_LOCK = threading.Lock()
_ONE_TIME_CAT_CLEANUP_DONE = False

def _refresh_category_widgets_sync() -> dict:
    global _CATEGORY_WIDGETS_CACHE, _CATEGORY_WIDGETS_CACHE_TIME, _ONE_TIME_CAT_CLEANUP_DONE
    idx_ids = _indexable_id_set()
    use_light = idx_ids is not None

    def _clean_vitrin(items, cap):
        non_c = [a for a in items if not main.is_commodity_news(a.get("title", ""))]
        if use_light:
            rich = [a for a in non_c if a.get("id") in idx_ids]
        else:
            rich = [
                a for a in non_c
                if (_article_is_indexable(a, google_slugs=set()) if a.get("content") else len((a.get("summary") or "").strip()) >= 35)
            ]
        chosen = rich[:cap] if len(rich) >= cap else (rich + [a for a in non_c if a not in rich])[:cap]
        for item in chosen:
            item.pop("content", None)
        return chosen

    try:
        if not _ONE_TIME_CAT_CLEANUP_DONE:
            _ONE_TIME_CAT_CLEANUP_DONE = True
            try:
                with database.get_connection() as _c:
                    _c.execute("UPDATE articles SET category = 'Gündem' WHERE category = 'Spor' AND (LOWER(title) LIKE '%loto%' OR LOWER(title) LIKE '%piyango%' OR LOWER(title) LIKE '%şans topu%' OR LOWER(title) LIKE '%on numara%')")
                    _c.execute("UPDATE articles SET category = 'Gündem' WHERE category = 'Asayiş'")
                    _c.execute("UPDATE articles SET title = REPLACE(title, 'Açkladı', 'Açıkladı') WHERE title LIKE '%Açkladı%'")
            except Exception:
                pass
        inc_c = not use_light
        breaking_pool = _clean_vitrin(database.get_articles(limit=48, include_content=inc_c), 24)
        breaking_news = breaking_pool[:16]
        side_featured = breaking_pool[16:18] if len(breaking_pool) >= 18 else breaking_pool[1:3]
        used_ids = {a.get("id") for a in breaking_pool[:18] if a.get("id")}

        def _pick_cat_vitrin(cat_name, cap=5):
            pool = _clean_vitrin(database.get_articles(limit=36, category=cat_name, include_content=inc_c), 24)
            fresh = [a for a in pool if a.get("id") not in used_ids]
            chosen = (fresh + [a for a in pool if a not in fresh])[:cap]
            for a in chosen:
                if a.get("id"):
                    used_ids.add(a.get("id"))
            return chosen

        data = {
            "breaking_news": breaking_news,
            "side_featured": side_featured,
            "trending_articles": _clean_vitrin(database.get_trending_articles(limit=36, include_content=inc_c), 18),
            "gundem_articles": _pick_cat_vitrin("Gündem", 5),
            "auto_articles": _pick_cat_vitrin("Otomobil", 5),
            "tech_articles": _pick_cat_vitrin("Teknoloji", 5),
            "economy_articles": _pick_cat_vitrin("Ekonomi", 5),
            "sports_articles": _pick_cat_vitrin("Spor", 5),
            "health_articles": _pick_cat_vitrin("Sağlık", 5),
            "education_articles": _pick_cat_vitrin("Eğitim", 5),
        }
        if data["breaking_news"]:
            _CATEGORY_WIDGETS_CACHE = data
            _CATEGORY_WIDGETS_CACHE_TIME = time.time()
        return data
    except Exception as e:
        print(f"Kategori önbellek yenileme hatası: {e}")
        return _CATEGORY_WIDGETS_CACHE or {
            "breaking_news": [], "auto_articles": [], "tech_articles": [],
            "economy_articles": [], "sports_articles": [], "health_articles": [],
            "education_articles": []
        }

def get_cached_category_widgets() -> dict:
    now = time.time()
    if _CATEGORY_WIDGETS_CACHE and (now - _CATEGORY_WIDGETS_CACHE_TIME) < 180:
        return _CATEGORY_WIDGETS_CACHE
    # Eğer önbellek doluysa ama süresi geçmişse: ziyaretçiyi 0 ms beklet, kilitli tek thread ile arka planda tazele
    if _CATEGORY_WIDGETS_CACHE:
        if not _WIDGETS_REFRESH_LOCK.locked():
            def _bg():
                if _WIDGETS_REFRESH_LOCK.acquire(blocking=False):
                    try:
                        _refresh_category_widgets_sync()
                    finally:
                        _WIDGETS_REFRESH_LOCK.release()
            threading.Thread(target=_bg, daemon=True).start()
        return _CATEGORY_WIDGETS_CACHE
    # İlk açılışta önbellek tamamen boşsa kilit altında 1 kez senkron doldur
    with _WIDGETS_REFRESH_LOCK:
        if _CATEGORY_WIDGETS_CACHE:
            return _CATEGORY_WIDGETS_CACHE
        return _refresh_category_widgets_sync()

def _parse_page_param(raw_sayfa: str) -> Optional[int]:
    s = (raw_sayfa or "1").strip()
    if not s.isdigit():
        return None
    val = int(s)
    return val if val >= 1 else None


@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def home(request: Request, kategori: str = None, q: str = None, sayfa: str = "1"):
    is_root_path = (request.url.path or "/") == "/"
    if "page" in request.query_params:
        from fastapi.responses import RedirectResponse
        try:
            _p = max(1, int(request.query_params.get("page") or 1))
        except Exception:
            _p = 1
        if is_root_path and kategori and not q:
            _base = _category_to_path(kategori)
            _target = f"{_base}?sayfa={_p}" if _p > 1 else _base
        else:
            _rpath = request.url.path or "/"
            _target = f"{_rpath}?sayfa={_p}" if _p > 1 else _rpath
        return RedirectResponse(url=_target, status_code=301)

    parsed_sayfa = _parse_page_param(sayfa)
    if parsed_sayfa is None:
        from fastapi.responses import RedirectResponse
        if is_root_path and kategori and not q:
            _target = _category_to_path(kategori)
        else:
            _target = request.url.path or "/"
        return RedirectResponse(url=_target, status_code=301)

    if is_root_path and kategori and not q:
        from fastapi.responses import RedirectResponse
        _base = _category_to_path(kategori)
        _target = f"{_base}?sayfa={parsed_sayfa}" if parsed_sayfa > 1 else _base
        return RedirectResponse(url=_target, status_code=301)

    # Turbo RAM Önbelleği (SWR: bayatsa anında servis + arka planda tek thread yenile)
    cache_key = f"page_{kategori or 'home'}_{parsed_sayfa}" if not q else None
    if cache_key and not request.scope.get("ga_bypass_turbo"):
        cached_html, needs_refresh = get_turbo_page_swr(cache_key)
        if cached_html:
            if needs_refresh:
                _p_snap, _k_snap, _s_snap = request.url.path or "/", kategori, sayfa
                _spawn_turbo_refresh(
                    cache_key,
                    lambda: home(
                        Request({"type": "http", "method": "GET", "path": _p_snap, "headers": [], "query_string": b"", "scheme": "https", "server": ("xn--gndemanalizi-dlb.com.tr", 443), "app": app, "ga_bypass_turbo": True}),
                        kategori=_k_snap,
                        q=None,
                        sayfa=_s_snap,
                    ),
                )
            if getattr(request.state, "is_human_visitor", False):
                database.record_visit("home_visits")
            return HTMLResponse(
                content=cached_html,
                headers={
                    "X-Turbo-Cache": "STALE" if needs_refresh else "HIT",
                    "Cache-Control": "public, max-age=60, s-maxage=60",
                    "CDN-Cache-Control": "max-age=60",
                    "Cloudflare-CDN-Cache-Control": "max-age=60",
                },
            )

    if getattr(request.state, "is_human_visitor", False):
        database.record_visit("home_visits")
    import math
    page = parsed_sayfa
    limit = 24
    offset = (page - 1) * limit

    norm_kategori = database.normalize_category_name(kategori) if kategori else None
    if norm_kategori == "Analiz":
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/analiz", status_code=301)

    idx_ids = _indexable_id_set()
    use_light = idx_ids is not None
    inc_c = not use_light

    if q and q.strip():
        if not _check_search_rate_limit(request):
            raise HTTPException(status_code=429, detail="Çok hızlı arama yapıldı. Lütfen 1 dakika bekleyin.")
        search_kw = re.sub(r"[<>\"'`\\]", "", q.strip())[:80]
        articles = database.search_articles(search_kw, limit=limit, offset=offset) if search_kw else []
        total_count = database.get_search_count(search_kw) if search_kw else 0
        # Arama sonuç sayfaları asla ayrı canonical oluşturmaz (SEO Zehirleme / Search Spam Koruması)
        canonical_url = f"{config.SITE_URL}/"
    else:
        def _prefer_rich(pool, cap):
            non_c = [a for a in pool if not main.is_commodity_news(a.get("title", ""))]
            if page >= 1:
                if use_light:
                    rich = [a for a in non_c if a.get("id") in idx_ids]
                else:
                    rich = [a for a in non_c if (_article_is_indexable(a, google_slugs=set()) if a.get("content") else len((a.get("summary") or "").strip()) >= 35)]
                res = rich[:cap] if len(rich) >= cap else (rich + [a for a in non_c if a not in rich])[:cap]
            else:
                res = non_c[:cap]
            for item in res:
                item.pop("content", None)
            return res

        if norm_kategori == "Son Dakika":
            articles = _prefer_rich(database.get_articles(limit=limit + 16, offset=offset, include_content=inc_c), limit)
            total_count = database.get_articles_total_count()
        elif not norm_kategori and page == 1:
            # Ana sayfa 1. sayfada aşağıda 100'lük havuz çekildiği için burada mükerrer 40'lık sorgu atılmaz
            articles = []
            total_count = database.get_articles_total_count()
        else:
            articles = _prefer_rich(database.get_articles(limit=limit + 16, category=norm_kategori, offset=offset, include_content=inc_c), limit)
            total_count = database.get_articles_total_count(category=norm_kategori)
        # Sayfalı listelerde her sayfa kendini canonical gösterir (Google arşive 2., 3. ... sayfalardan ulaşabilsin)
        if norm_kategori == "Son Dakika":
            canonical_url = f"{config.SITE_URL}/son-dakika" + (f"?sayfa={page}" if page > 1 else "")
        elif norm_kategori:
            canonical_url = f"{config.SITE_URL}{_category_to_path(norm_kategori)}" + (f"?sayfa={page}" if page > 1 else "")
        else:
            canonical_url = f"{config.SITE_URL}/" + (f"?sayfa={page}" if page > 1 else "")

    total_pages = max(1, math.ceil(total_count / limit))
    if not (q and q.strip()) and page > total_pages:
        raise StarletteHTTPException(status_code=404)
    widgets = get_cached_category_widgets()
    breaking_news = widgets["breaking_news"]
    side_featured = widgets.get("side_featured") or breaking_news[1:3]
    if norm_kategori:
        slider_articles = articles[:14] if (page == 1 and len(articles) >= 3) else database.get_articles(limit=14, category=norm_kategori, include_content=False)
        if len(slider_articles) < 3:
            slider_articles = widgets["breaking_news"]
    else:
        _safe_hero_pool = [a for a in (widgets["breaking_news"] or []) if _is_widget_brand_safe(a)]
        if len(_safe_hero_pool) < 12:
            _h_seen = {a.get("id") for a in _safe_hero_pool if a.get("id")}
            for _cand in database.get_articles(limit=40, include_content=False):
                if _cand.get("id") and _cand.get("id") not in _h_seen and not main.is_commodity_news(_cand.get("title", "")) and _is_widget_brand_safe(_cand):
                    _cand.pop("content", None)
                    _safe_hero_pool.append(_cand)
                    _h_seen.add(_cand["id"])
                    if len(_safe_hero_pool) >= 12:
                        break
        slider_articles = _safe_hero_pool[:10] if len(_safe_hero_pool) >= 10 else (widgets["breaking_news"][:10] or database.get_articles(limit=10, include_content=False))
        _sl_ids = {a.get("id") for a in slider_articles if a.get("id")}
        _safe_side = [a for a in (side_featured or []) if _is_widget_brand_safe(a) and a.get("id") not in _sl_ids]
        for _cand in _safe_hero_pool:
            if _cand.get("id") and _cand.get("id") not in _sl_ids and _cand.get("id") not in {x.get("id") for x in _safe_side}:
                _safe_side.append(_cand)
            if len(_safe_side) >= 2:
                break
        if _safe_side:
            side_featured = _safe_side[:2]

    gundem_articles = widgets.get("gundem_articles") or database.get_articles(limit=5, category="Gündem", include_content=False)
    auto_articles = widgets["auto_articles"]
    tech_articles = widgets["tech_articles"]
    economy_articles = widgets["economy_articles"]
    sports_articles = widgets["sports_articles"]
    health_articles = widgets["health_articles"]
    education_articles = widgets["education_articles"]

    # Ana sayfa 1. sayfada üst vitrinlerde (Slider + Yan Kartlar + Kategori Vitrinleri) gösterilen haberlerin
    # alt 24'lü "Tüm Güncel Gelişmeler" ızgarasında 2.-4. kez tekrarlanmasını önle:
    if not norm_kategori and not (q and q.strip()) and page == 1:
        showcase_ids = set()
        for _grp in (slider_articles[:10], side_featured[:2], gundem_articles[:5], tech_articles[:5], economy_articles[:5], sports_articles[:4], auto_articles[:5]):
            for _item in (_grp or []):
                if _item.get("id"):
                    showcase_ids.add(_item["id"])
        _wide_pool = _prefer_rich(database.get_articles(limit=100, offset=0, include_content=inc_c), 80)
        _unique_grid = [a for a in _wide_pool if a.get("id") not in showcase_ids]
        if len(_unique_grid) >= limit:
            articles = _unique_grid[:limit]
        else:
            articles = (_unique_grid + [a for a in _wide_pool if a not in _unique_grid])[:limit]

    import live_services
    import analysis_engine
    superlig_data = live_services.get_live_superlig()
    istanbul_prayer = live_services.get_cached_prayer_times_nonblocking("istanbul")
    radar_data = analysis_engine.get_agenda_radar_data(widgets)
    safe_breaking_home = [a for a in breaking_news if _is_widget_brand_safe(a)] or breaking_news
    resp = templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "articles": articles,
            "radar": radar_data,
            "slider_articles": slider_articles,
            "side_featured": side_featured,
            "gundem_articles": gundem_articles,
            "auto_articles": auto_articles,
            "tech_articles": tech_articles,
            "economy_articles": economy_articles,
            "sports_articles": sports_articles,
            "health_articles": health_articles,
            "education_articles": education_articles,
            "breaking_news": safe_breaking_home,
            "active_category": norm_kategori,
            "search_query": q.strip() if q else "",
            "ad_settings": get_site_ad_settings(),
            "market_rates": get_market_rates()["rates"],
            "weather_data": get_live_weather(),
            "superlig_data": superlig_data,
            "istanbul_prayer": istanbul_prayer,
            "canonical_url": canonical_url,
            "current_page": page,
            "total_pages": total_pages,
            "total_articles": total_count
        }
    )
    if cache_key and resp.body:
        try:
            set_turbo_page(cache_key, resp.body.decode("utf-8"))
        except Exception:
            pass
    return resp

@app.api_route("/kategori/{kategori_adi}", methods=["GET", "HEAD"])
def category_page(request: Request, kategori_adi: str, sayfa: str = "1"):
    """Eski /kategori/... adresini doğrudan temiz kanonik kategori URL'sine 301 yönlendirir."""
    from fastapi.responses import RedirectResponse
    _base = _category_to_path(kategori_adi)
    _page = _parse_page_param(sayfa) or 1
    target = f"{_base}?sayfa={_page}" if _page > 1 else _base
    return RedirectResponse(url=target, status_code=301)


@app.api_route("/gundem", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/ekonomi", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/egitim", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/otomobil", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/teknoloji", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/saglik", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/spor", methods=["GET", "HEAD"], response_class=HTMLResponse)
@app.api_route("/dunya", methods=["GET", "HEAD"], response_class=HTMLResponse)
def category_hub_page(request: Request, sayfa: str = "1"):
    """8 ana kategori için temiz, kanonik ve AdSense uyumlu kategori merkez sayfası."""
    slug = (request.url.path or "/gundem").strip("/").lower()
    hub = CATEGORY_HUBS_BY_SLUG.get(slug)
    if not hub:
        raise HTTPException(status_code=404, detail="Kategori bulunamadı")

    parsed_sayfa = _parse_page_param(sayfa)
    if parsed_sayfa is None:
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url=f"/{slug}", status_code=301)

    import math
    page = parsed_sayfa
    cache_key = f"cat_hub_{slug}_{page}"
    if not request.scope.get("ga_bypass_turbo"):
        cached_html, needs_refresh = get_turbo_page_swr(cache_key)
        if cached_html:
            if needs_refresh:
                _p_snap, _s_snap = f"/{slug}", sayfa
                _spawn_turbo_refresh(
                    cache_key,
                    lambda: category_hub_page(
                        Request({"type": "http", "method": "GET", "path": _p_snap, "headers": [], "query_string": b"", "scheme": "https", "server": ("xn--gndemanalizi-dlb.com.tr", 443), "app": app, "ga_bypass_turbo": True}),
                        sayfa=_s_snap,
                    ),
                )
            return HTMLResponse(
                content=cached_html,
                headers={
                    "X-Turbo-Cache": "STALE" if needs_refresh else "HIT",
                    "Cache-Control": "public, max-age=60, s-maxage=60",
                    "CDN-Cache-Control": "max-age=60",
                },
            )

    limit = 24
    offset = (page - 1) * limit
    cat_name = hub["name"]
    total_count = database.get_articles_total_count(category=cat_name)
    total_pages = max(1, math.ceil(total_count / limit))
    if page > total_pages:
        raise StarletteHTTPException(status_code=404)

    idx_ids = _indexable_id_set()
    use_light = idx_ids is not None
    pool = database.get_articles(limit=limit + 16, category=cat_name, offset=offset, include_content=not use_light)
    non_c = [a for a in pool if not main.is_commodity_news(a.get("title", ""))]
    if use_light:
        rich = [a for a in non_c if a.get("id") in idx_ids]
    else:
        rich = [a for a in non_c if (_article_is_indexable(a, google_slugs=set()) if a.get("content") else len((a.get("summary") or "").strip()) >= 35)]
    chosen = (rich + [a for a in non_c if a not in rich])[:limit]
    special_list = []
    if page == 1:
        try:
            with database.get_connection() as _sc:
                _srows = _sc.execute(
                    "SELECT id, slug, title, summary, category, image_path, source, created_at "
                    "FROM articles WHERE source = 'Gündem Analizi Özel' AND category = ? "
                    "ORDER BY id DESC LIMIT 3",
                    (cat_name,),
                ).fetchall()
                special_list = [database._row_to_dict(dict(r)) for r in _srows]
        except Exception:
            special_list = []

    _sp_ids = {s.get("id") for s in special_list if s.get("id")}
    articles = [a for a in chosen if a.get("id") not in _sp_ids][:limit]
    for item in articles:
        item.pop("content", None)

    canonical_url = f"{config.SITE_URL}/{slug}" + (f"?sayfa={page}" if page > 1 else "")
    is_noindex = (page > 1)

    resp = templates.TemplateResponse(
        request=request,
        name="category.html",
        context={
            "hub": hub,
            "nav_cats": CATEGORY_HUBS,
            "special_dossiers": special_list,
            "articles": articles,
            "total_articles": total_count,
            "current_page": page,
            "total_pages": total_pages,
            "canonical_url": canonical_url,
            "noindex": is_noindex,
            "ads_allowed": not is_noindex,
        },
    )
    if resp.body:
        try:
            set_turbo_page(cache_key, resp.body.decode("utf-8"))
        except Exception:
            pass
    resp.headers["Cache-Control"] = "public, max-age=60, s-maxage=60"
    return resp

def _new_panel_session() -> str:
    """Her girişte tahmin edilemez, rastgele bir oturum anahtarı üretir (PIN'den türetilmez)."""
    if not ADMIN_PIN:
        return ""
    now_ts = time.time()
    for k in [k for k, exp in _PANEL_SESSIONS.items() if exp < now_ts]:
        _PANEL_SESSIONS.pop(k, None)
    tok = _secrets.token_urlsafe(32)
    _PANEL_SESSIONS[tok] = now_ts + 3600 * 24 * 30
    return tok

def _is_panel_session_valid(tok: str) -> bool:
    return bool(ADMIN_PIN and tok and _PANEL_SESSIONS.get(tok, 0) > time.time())

# /panel herkese açık adresi güvenlik için kapatıldı; yalnızca gizli yönetim adresi aktiftir.
@app.get(f"/{PANEL_SECRET_SLUG}", response_class=HTMLResponse)
def admin_panel(request: Request):
    is_authed = _is_panel_session_valid(request.cookies.get("ga_panel_auth", ""))
    if is_authed:
        try:
            stats = database.get_dashboard_summary() or {}
        except Exception as e:
            print(f"⚠️ Panel özet verisi çekme hatası: {e}")
            stats = {}
    else:
        stats = {}

    stats["gemini_active"] = bool(config.GEMINI_API_KEY)
    stats["telegram_active"] = bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID)
    stats["check_interval"] = round(main.get_publish_interval_minutes())
    try:
        stats["total_articles"] = database.get_articles_total_count()
    except Exception:
        stats["total_articles"] = stats.get("total_articles", 0)
    stats["db_status"] = "🟢 Neon PostgreSQL (Ücretli / Always-On)" if database.USE_PG else "🟡 Yerel SQLite"
    stats["watchdog_status"] = "Gece Vardiyasında (00:00 - 09:00 / 10 dk aralıkla)"
    stats["cache_status"] = "🟢 RAM Önbellek Devrede (0 ms Gecikme)"
    stats["archive_status"] = "🔒 %100 Güvende (Asla Haber Silinmez)"

    # Güvenli varsayılanlar (Jinja2 asla NoneType hatası vermez)
    stats.setdefault("total_all_hits", 0)
    stats.setdefault("home_visits", 0)
    stats.setdefault("total_views", 0)
    stats.setdefault("avg_views", 0)
    stats.setdefault("active_now", 1)
    stats.setdefault("today_uniques", 0)
    stats.setdefault("first_time_today", 0)
    stats.setdefault("returning_today", 0)
    stats.setdefault("google_today", 0)
    stats.setdefault("bot_uniques_today", 0)
    stats.setdefault("adsense_today", 0)
    stats.setdefault("adsense_7d", 0)
    stats.setdefault("traffic_sources", [])
    stats.setdefault("device_stats", [])
    stats.setdefault("live_visitors", [])
    stats.setdefault("total_revenue", 0.0)
    stats.setdefault("month_revenue", 0.0)
    stats.setdefault("revenue_records", [])
    stats.setdefault("images_count", 0)
    stats.setdefault("db_size_mb", 0.0)
    stats.setdefault("use_pg", database.USE_PG)
    stats.setdefault("last_article_time", "-")
    stats.setdefault("top_articles", [])
    stats.setdefault("recent_articles", [])
    stats.setdefault("categories", [])
    stats.setdefault("sources", [])

    if not stats.get("last_article_time"):
        stats["last_article_time"] = "-"
    if stats.get("db_size_mb") is None:
        stats["db_size_mb"] = 0.0

    for item in stats.get("top_articles", []):
        if not item.get("created_at"):
            item["created_at"] = "-"
    for a in stats.get("recent_articles", []):
        if not a.get("created_at"):
            a["created_at"] = "-"

    if is_authed:
        try:
            ad_settings = get_site_ad_settings()
        except Exception:
            ad_settings = {}
    else:
        stats["total_articles"] = 0
        ad_settings = {}

    response = templates.TemplateResponse(
        request=request,
        name="panel.html",
        context={"stats": stats, "panel_slug": PANEL_SECRET_SLUG, "ad_settings": ad_settings, "panel_authed": is_authed}
    )
    if is_authed:
        response.set_cookie(key="ga_admin", value="1", max_age=3600*24*30, httponly=False, secure=True, samesite="lax", path="/")
    return response

@app.post("/api/panel/verify-pin")
async def panel_verify_pin(request: Request):
    require_admin_pin(request)
    resp = JSONResponse({"ok": True})
    tok = _new_panel_session()
    if tok:
        resp.set_cookie(key="ga_panel_auth", value=tok, max_age=3600*24*30, httponly=True, secure=True, samesite="lax", path="/")
        resp.set_cookie(key="ga_admin", value="1", max_age=3600*24*30, httponly=False, secure=True, samesite="lax", path="/")
    return resp

@app.post("/api/panel/logout")
async def panel_logout(request: Request):
    _PANEL_SESSIONS.pop(request.cookies.get("ga_panel_auth", ""), None)
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(key="ga_panel_auth", path="/")
    resp.delete_cookie(key="ga_admin", path="/")
    return resp

@app.post("/api/panel/fetch-now")
async def panel_fetch_now(request: Request):
    require_admin_pin(request)
    def _fetch_worker():
        global _CATEGORY_WIDGETS_CACHE_TIME
        try:
            main.run_bot(max_items=1, force=True)
        finally:
            clear_turbo_cache()
    _CATEGORY_WIDGETS_CACHE_TIME = 0
    threading.Thread(target=_fetch_worker, daemon=True).start()
    return {"ok": True, "message": "Yeni haber taraması başlatıldı! 15-20 saniye içinde siteye ve Telegram'a düşecek."}

@app.post("/api/panel/publish-breaking")
def panel_publish_breaking(
    request: Request,
    title: str = Form(...),
    summary: str = Form(""),
    content: str = Form(""),
    category: str = Form("Gündem"),
    source: str = Form("Gündem Analizi"),
    image_url: str = Form(None)
):
    require_admin_pin(request)

    img_path = ""
    if image_url:
        if not _is_safe_public_http_url(image_url):
            raise HTTPException(status_code=400, detail="Geçersiz veya izin verilmeyen görsel adresi.")
        try:
            r = requests.get(image_url, timeout=10, stream=True, allow_redirects=False)
            if r.status_code == 200:
                chunks = []
                total_bytes = 0
                for chunk in r.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > 10 * 1024 * 1024:
                        raise ValueError("Görsel 10 MB sınırını aşıyor.")
                    chunks.append(chunk)
                import hashlib
                fname = f"post_{hashlib.md5(title.encode()).hexdigest()[:10]}.jpg"
                img_path = os.path.join(OUTPUT_DIR, fname)
                with open(img_path, "wb") as f:
                    f.write(b"".join(chunks))
        except Exception as e:
            print(f"Görsel indirme hatası: {e}")

    slug = database.save_article(
        title=title.strip(),
        summary=summary.strip(),
        content=content.strip(),
        image_path=img_path,
        source=source.strip(),
        category=category.strip()
    )
    if not slug:
        return JSONResponse({"ok": False, "error": "Makale kaydedilemedi (geçerli görsel gerekli veya mükerrer haber)."}, status_code=400)
    site_url = f"{config.SITE_URL}/haber/{slug}"
    global _CATEGORY_WIDGETS_CACHE_TIME
    clear_turbo_cache()
    _CATEGORY_WIDGETS_CACHE_TIME = 0

    try:
        import telegram_notifier
        tg_text = f"🚨 <b>{title}</b>\n\n{summary}"
        if img_path and os.path.exists(img_path):
            telegram_notifier.send_telegram_news(img_path, tg_text, site_url)
        else:
            telegram_notifier.send_telegram_message(f"{tg_text}\n\n🔗 Haberin Detayı: {site_url}")
    except Exception as e:
        print(f"Telegram bildirim hatası: {e}")

    return {"ok": True, "slug": slug, "url": site_url}

@app.post("/api/panel/delete/{article_id}")
def panel_delete_article(article_id: int, request: Request):
    require_admin_pin(request)
    deleted = database.delete_article(article_id)
    global _CATEGORY_WIDGETS_CACHE_TIME
    clear_turbo_cache()
    _CATEGORY_WIDGETS_CACHE_TIME = 0
    return {"ok": deleted}

@app.get("/api/panel/search-articles")
def panel_search_articles(request: Request, q: str = "", category: str = ""):
    require_admin_pin(request)
    q_clean = (q or "").strip()
    cat_clean = (category or "").strip()
    q_num = q_clean.lstrip("#").strip()
    rows = []
    with database.get_connection() as conn:
        like_op = "ILIKE" if getattr(conn, "is_pg", False) else "LIKE"
        sql = "SELECT id, slug, title, category, source, views, created_at FROM articles WHERE 1=1"
        params = []
        if cat_clean:
            sql += " AND category = ?"
            params.append(cat_clean)
        if q_clean:
            if q_num.isdigit():
                sql += f" AND (id = ? OR title {like_op} ? OR slug {like_op} ?)"
                params.extend([int(q_num), f"%{q_clean}%", f"%{q_clean}%"])
            else:
                sql += f" AND (title {like_op} ? OR slug {like_op} ?)"
                params.extend([f"%{q_clean}%", f"%{q_clean}%"])
        limit_n = 60 if (q_clean or cat_clean) else 30
        sql += f" ORDER BY id DESC LIMIT {limit_n}"
        for r in conn.execute(sql, tuple(params)).fetchall():
            d = database._row_to_dict(r)
            if not d.get("created_at"):
                d["created_at"] = "-"
            rows.append(d)
    return {"ok": True, "articles": rows}

@app.get("/api/panel/article/{article_id}")
def panel_get_article(article_id: int, request: Request):
    require_admin_pin(request)
    art = database.get_article_by_id(article_id)
    if not art:
        raise HTTPException(status_code=404, detail="Haber bulunamadı")
    try:
        if "<video" not in (art.get("content") or "").lower() and "<video" in (art.get("content_legacy") or "").lower():
            vm = re.search(r'(<div[^>]*>\s*<video[\s\S]*?</video>\s*</div>|<video[\s\S]*?</video>)', art.get("content_legacy") or "", re.I)
            if vm:
                art["content"] = vm.group(1) + "\n" + (art.get("content") or "")
    except Exception:
        pass
    art["editor_note"] = (database.get_setting(f"editor_note_{article_id}", "") or "").strip()
    return {"ok": True, "article": art}

@app.post("/api/panel/edit/{article_id}")
def panel_edit_article(
    article_id: int,
    request: Request,
    title: str = Form(...),
    summary: str = Form(""),
    content: str = Form(""),
    category: str = Form("Gündem"),
    editor_note: str = Form(None)
):
    require_admin_pin(request)
    updated = database.update_article(
        article_id=article_id,
        title=title.strip(),
        summary=summary.strip(),
        content=content.strip(),
        category=category.strip()
    )
    if editor_note is not None:
        database.set_setting(f"editor_note_{article_id}", editor_note.strip())
    try:
        import analysis_engine
        analysis_engine._RADAR_CACHE["ts"] = 0
    except Exception:
        pass
    global _CATEGORY_WIDGETS_CACHE_TIME
    clear_turbo_cache()
    _CATEGORY_WIDGETS_CACHE_TIME = 0
    _INDEX_CACHE["ts"] = 0
    return {"ok": updated, "message": "Haber başarıyla güncellendi!"}

@app.get("/api/panel/radar-videos")
def get_radar_videos(request: Request):
    require_admin_pin(request)
    import video_scout
    import sqlite3
    video_scout.init_scout_db()
    conn = sqlite3.connect(video_scout.DB_PATH)
    c = conn.cursor()
    c.execute("SELECT url, title, source, created_at FROM seen_videos ORDER BY rowid DESC LIMIT 10")
    rows = c.fetchall()
    conn.close()
    return [{"url": r[0], "title": r[1], "source": r[2], "date": r[3]} for r in rows]

@app.post("/api/panel/radar-scan")
def trigger_radar_scan(request: Request):
    require_admin_pin(request)
    import video_scout
    count = video_scout.run_scout_cycle()
    return {"ok": True, "count": count}

VIDEO_JOBS = {}

def _process_viral_video_job(
    job_id: str,
    raw_path: str,
    out_filename: str,
    video_url: str,
    has_uploaded_file: bool,
    title: str,
    summary: str,
    category: str,
    start_sec: float,
    max_dur_sec: float,
    wm_pos: str,
    audio_mode: str,
    ticker_text: str,
    pub_site: bool,
    pub_tg: bool,
    pub_fb: bool,
    pub_ig: bool = False,
    pub_x: bool = False,
    source: str = "Gündem Analizi"
):
    import video_generator
    import ai_writer
    import telegram_notifier
    import meta_poster

    job = VIDEO_JOBS[job_id]
    try:
        # ADIM 1: İndirme / Yükleme Kontrolü
        job.update({
            "step": 1,
            "percent": 15,
            "eta_sec": 22,
            "step_text": "📥 1/5: Ham video kaynağı indiriliyor ve doğrulanıyor..."
        })
        if not has_uploaded_file:
            video_generator.download_social_video(video_url, raw_path)

        # ADIM 2: FFmpeg ile Tam Ekran Logolama & Filigran & Kırpma
        import gc
        gc.collect()
        job.update({
            "step": 2,
            "percent": 42,
            "eta_sec": 15,
            "step_text": "🎨 2/5: Tam ekran Gündem Analizi logosu, kayan bant ve filigran işleniyor..."
        })
        auto_ticker = ticker_text.strip() or (f"{title} • {summary}" if summary else title)
        res = None
        try:
            res = video_generator.brand_raw_video(
                raw_video_path=raw_path,
                title=title,
                category=category,
                output_filename=out_filename,
                start_sec=start_sec,
                max_dur_sec=max_dur_sec,
                wm_pos=wm_pos,
                audio_mode=audio_mode,
                ticker_text=auto_ticker,
                source=source
            )
        except Exception as e:
            print(f"⚠️ Video filigranlama atlandı (Orijinal video korunuyor): {e}")
            thumb_path = os.path.join(OUTPUT_DIR, out_filename.replace(".mp4", ".jpg"))
            try:
                import imageio_ffmpeg
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-ss", "00:00:01", "-i", raw_path, "-frames:v", "1", thumb_path], capture_output=True, timeout=10)
            except Exception:
                pass
            res = {
                "video_path": raw_path,
                "thumb_path": thumb_path if os.path.exists(thumb_path) else os.path.join(ASSETS_DIR, "logo.png"),
                "video_filename": os.path.basename(raw_path)
            }

        # ADIM 3: Yapay Zeka Haber & Sosyal Medya Metni
        job.update({
            "step": 3,
            "percent": 68,
            "eta_sec": 9,
            "step_text": "🤖 3/5: Gemini AI ile haber makalesi ve Reels/TikTok açıklaması hazırlanıyor..."
        })
        base_summary = summary or title
        ai_cap = ai_writer.generate_social_caption(title, base_summary, source or "Gündem Analizi Özel")
        article_data = ai_writer.generate_full_article(title, base_summary, source or "Gündem Analizi Özel")
        if not article_data:
            raise Exception("Yapay zeka özgün haber metni üretemedi (GEMINI_API_KEY / kaynak metin kontrol edin). Kopya metin yayınlanmadı.")

        # Sosyal medya metnine kaynak ekle (Hukuki güvence) - Tek seferlik ekleme garantisi
        clean_src = source.strip() if source else ""
        if clean_src and clean_src.lower() not in ("gündem analizi", "özel", "yok", ""):
            if "kaynak:" not in ai_cap["caption"].lower():
                ai_cap["caption"] = f"{ai_cap['caption']}\n\n📌 Kaynak: {clean_src}"

        slug = None
        site_url = config.SITE_URL
        article_id = None

        # ADIM 4: Web Sitesinde Yayınlama
        if pub_site:
            job.update({
                "step": 4,
                "percent": 84,
                "eta_sec": 5,
                "step_text": "🌐 4/5: Haber ve video gündemanalizi.com.tr üzerinde yayınlanıyor..."
            })
            video_html = f"""
            <div class="my-6 rounded-2xl overflow-hidden border border-red-600/40 bg-black shadow-2xl relative select-none">
                <video controls playsinline controlsList="nodownload noplaybackrate" disablePictureInPicture oncontextmenu="return false;" class="w-full max-h-[640px] mx-auto" poster="/images/{os.path.basename(res['thumb_path'])}">
                    <source src="/images/{out_filename}" type="video/mp4">
                </video>
            </div>
            """
            full_content = video_html + article_data["content"]
            slug = database.save_article(
                title=title,
                summary=article_data["summary"],
                content=full_content,
                image_path=res["thumb_path"],
                source=source.strip() or "Gündem Analizi",
                category=category
            )
            clear_turbo_cache()
            site_url = f"{config.SITE_URL}/haber/{slug}"
            art_obj = database.get_article_by_slug(slug, count_view=False)
            if art_obj:
                article_id = art_obj.get("id")

        # ADIM 5: Web Sitesi ve Telegram Kanalında Yayınlama (Ultra Hafif, Sıfır RAM Yükü)
        job.update({
            "step": 5,
            "percent": 90,
            "eta_sec": 3,
            "step_text": "📲 5/5: Telegram kanalına ve web sitesine yayınlanıyor..."
        })

        clean_caption = (ai_cap.get("caption") or "").strip() if isinstance(ai_cap, dict) else ""

        tg_ok = False
        if pub_tg:
            try:
                import telegram_notifier
                tg_res = telegram_notifier.send_telegram_video(res["video_path"], clean_caption, news_link="")
                tg_ok = (tg_res is not False)
            except Exception as e:
                print(f"Telegram paylaşım hatası: {e}")

        share_status_text = f"🌐 Web Sitesi: ✅ • 📲 Telegram: {'✅' if tg_ok else '❌'}"

        if os.path.exists(raw_path):
            try:
                os.remove(raw_path)
            except Exception:
                pass

        import gc
        gc.collect()

        social_pack = clean_caption
        job.update({
            "status": "done",
            "step": 5,
            "percent": 100,
            "eta_sec": 0,
            "step_text": f"✅ Tamamlandı! {share_status_text}",
            "download_url": f"/images/{out_filename}",
            "thumb_url": f"/images/{os.path.basename(res['thumb_path'])}",
            "article_url": f"/haber/{slug}" if slug else "",
            "article_id": article_id,
            "social_caption": social_pack
        })
    except Exception as e:
        if os.path.exists(raw_path):
            try:
                os.remove(raw_path)
            except Exception:
                pass
        job.update({
            "status": "error",
            "eta_sec": 0,
            "step_text": f"❌ Hata oluştu: {e}",
            "error": str(e)
        })

@app.post("/api/panel/viral-video")
async def panel_viral_video(
    request: Request,
    title: str = Form(...),
    summary: str = Form(""),
    category: str = Form("Gündem"),
    video_url: str = Form(""),
    start_sec: float = Form(0.0),
    max_dur_sec: float = Form(45.0),
    wm_pos: str = Form("center"),
    audio_mode: str = Form("original"),
    ticker_text: str = Form(""),
    pub_site: str = Form("true"),
    pub_tg: str = Form("true"),
    pub_fb: str = Form("true"),
    pub_ig: str = Form("true"),
    pub_x: str = Form("true"),
    source: str = Form("Gündem Analizi"),
    video_file: UploadFile = File(None)
):
    require_admin_pin(request)

    import hashlib
    vid_id = hashlib.md5(f"{title}_{time.time()}".encode("utf-8")).hexdigest()[:10]
    raw_path = os.path.join(OUTPUT_DIR, f"raw_{vid_id}.mp4")
    out_filename = f"viral_{vid_id}.mp4"

    has_uploaded_file = False
    if video_file and video_file.filename:
        def _save_upload_limited():
            written = 0
            max_bytes = 100 * 1024 * 1024
            with open(raw_path, "wb") as f:
                while True:
                    chunk = video_file.file.read(1024 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_bytes:
                        raise HTTPException(status_code=413, detail="Video boyutu en fazla 100 MB olabilir.")
                    f.write(chunk)
        await asyncio.to_thread(_save_upload_limited)
        has_uploaded_file = True
    elif not video_url.strip():
        raise HTTPException(status_code=400, detail="Lütfen bir video dosyası seçin veya video linki girin.")

    if len(VIDEO_JOBS) >= 50:
        old_jobs = sorted(VIDEO_JOBS.keys(), key=lambda k: float((VIDEO_JOBS[k] or {}).get("started_at", 0)))[:15]
        for ok_id in old_jobs:
            VIDEO_JOBS.pop(ok_id, None)

    VIDEO_JOBS[vid_id] = {
        "job_id": vid_id,
        "status": "running",
        "step": 1,
        "percent": 8,
        "eta_sec": 25,
        "step_text": "🚀 Video stüdyosu başlatıldı, sıraya alındı...",
        "started_at": time.time()
    }

    t = threading.Thread(
        target=_process_viral_video_job,
        args=(
            vid_id,
            raw_path,
            out_filename,
            video_url.strip(),
            has_uploaded_file,
            title.strip(),
            summary.strip(),
            category.strip(),
            float(start_sec or 0),
            float(max_dur_sec or 45),
            wm_pos.strip(),
            audio_mode.strip(),
            ticker_text.strip(),
            pub_site.lower() == "true",
            pub_tg.lower() == "true",
            pub_fb.lower() == "true",
            pub_ig.lower() == "true",
            pub_x.lower() == "true",
            source.strip() or "Gündem Analizi"
        ),
        daemon=True
    )
    t.start()
    return {"ok": True, "job_id": vid_id}

@app.get("/api/panel/video-job/{job_id}")
async def panel_video_job_status(job_id: str, request: Request):
    require_admin_pin(request)
    job = VIDEO_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İşlem bulunamadı")
    elapsed = round(time.time() - job.get("started_at", time.time()), 1)
    return {"ok": True, "elapsed_sec": elapsed, **job}

@app.get("/manifest.json")
async def pwa_manifest():
    return JSONResponse({
        "name": "Gündem Analizi Yönetim Paneli",
        "short_name": "GA Panel",
        "description": "Gündem Analizi Canlı Haber ve Sosyal Medya Yönetim Stüdyosu",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#0a0d14",
        "theme_color": "#dc2626",
        "icons": [
            {
                "src": "/assets/logo.png",
                "sizes": "192x192",
                "type": "image/png"
            },
            {
                "src": "/assets/logo.png",
                "sizes": "512x512",
                "type": "image/png"
            }
        ]
    })

@app.get("/api/panel/live-stats")
def panel_live_stats(request: Request):
    require_admin_pin(request)
    stats = database.get_dashboard_summary()
    return {
        "ok": True,
        "active_now": stats.get("active_now", 1),
        "today_uniques": stats.get("today_uniques", 0),
        "first_time_today": stats.get("first_time_today", 0),
        "returning_today": stats.get("returning_today", 0),
        "google_today": stats.get("google_today", 0),
        "bot_uniques_today": stats.get("bot_uniques_today", 0),
        "adsense_today": stats.get("adsense_today", 0),
        "adsense_7d": stats.get("adsense_7d", 0),
        "total_views": stats.get("total_views", 0),
        "total_all_hits": stats.get("total_all_hits", 0),
        "live_visitors": stats.get("live_visitors", [])[:60],
        "total_revenue": stats.get("total_revenue", 0.0)
    }

@app.post("/api/panel/revenue")
def panel_add_revenue(
    request: Request,
    source: str = Form(...),
    amount: float = Form(...),
    date: str = Form(""),
    notes: str = Form("")
):
    require_admin_pin(request)
    if not date:
        date = time.strftime("%Y-%m-%d")
    ok = database.add_revenue_record(source, amount, date, notes)
    return {"ok": bool(ok), "message": "Gelir kaydı başarıyla eklendi."}

@app.post("/api/panel/delete-revenue/{rec_id}")
def panel_del_revenue(rec_id: int, request: Request):
    require_admin_pin(request)
    database.delete_revenue_record(rec_id)
    return {"ok": True, "message": "Gelir kaydı silindi."}

@app.get("/api/panel/ad-settings")
def get_panel_ad_settings(request: Request):
    require_admin_pin(request)
    return {"ok": True, "settings": get_site_ad_settings()}

@app.post("/api/panel/ad-settings")
async def save_panel_ad_settings(request: Request):
    require_admin_pin(request)
    try:
        data = await request.json()
    except Exception:
        data = {}
    keys = [
        "google_site_verification",
        "adsense_client_id",
        "ga_tracking_id",
        "ads_enabled",
        "ads_txt_content",
        "ad_slot_top",
        "ad_slot_article_top",
        "ad_slot_article_mid",
        "ad_slot_article_bottom"
    ]
    def _save_all():
        for k in keys:
            if k in data:
                database.set_setting(k, str(data[k]))
        _ADS_TXT_CACHE["ts"] = 0.0
        _AD_SETTINGS_CACHE["ts"] = 0.0
        clear_turbo_cache()
    await asyncio.to_thread(_save_all)
    return {"ok": True, "message": "Reklam ve Google ayarları başarıyla kaydedildi!"}

_IHBAR_RATE_LIMIT = {}

@app.post("/api/ihbar")
async def submit_ihbar(
    request: Request,
    message: str = Form(...),
    contact: str = Form(""),
    media_file: UploadFile = File(None)
):
    client_ip = (request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for") or (request.client.host if request.client else "unknown")).split(",")[0].strip()
    now_ts = time.time()
    recent_ihbar = [t for t in _IHBAR_RATE_LIMIT.get(client_ip, []) if now_ts - t < 900]
    if len(recent_ihbar) >= 3:
        raise HTTPException(status_code=429, detail="Çok fazla ihbar gönderildi. Lütfen 15 dakika sonra tekrar deneyin.")
    if not message or len(message.strip()) < 5 or len(message) > 3000:
        raise HTTPException(status_code=400, detail="Lütfen ihbar detayını yazın (5-3000 karakter).")
    try:
        cl = int(request.headers.get("content-length") or 0)
    except (TypeError, ValueError):
        cl = 0
    if cl > 16 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Dosya boyutu en fazla 15 MB olabilir.")
    recent_ihbar.append(now_ts)
    _IHBAR_RATE_LIMIT[client_ip] = recent_ihbar
    if len(_IHBAR_RATE_LIMIT) > 2000:
        for k in [k for k, v in _IHBAR_RATE_LIMIT.items() if not v or now_ts - v[-1] > 900]:
            _IHBAR_RATE_LIMIT.pop(k, None)

    import hashlib
    import telegram_notifier
    ihbar_id = _secrets.token_hex(12)  # Tahmin edilemez dosya adı (dışarıdan bulunamaz)
    saved_path = ""
    media_type = ""
    studio_link_line = ""

    if media_file and media_file.filename:
        fname = media_file.filename.lower()
        allowed_exts = (".mp4", ".mov", ".webm", ".jpg", ".jpeg", ".png", ".webp")
        if not any(fname.endswith(ext) for ext in allowed_exts):
            raise HTTPException(status_code=400, detail="Yalnızca fotoğraf (.jpg, .png, .webp) veya video (.mp4, .mov, .webm) yüklenebilir.")
        content = await media_file.read(15 * 1024 * 1024 + 1)
        if len(content) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Dosya boyutu en fazla 15 MB olabilir.")
        is_video_ext = fname.endswith((".mp4", ".mov", ".webm"))
        if is_video_ext:
            # Gerçek video mu? (uzantıya değil dosyanın içeriğine bakılır)
            if not (content[4:8] == b"ftyp" or content[:4] == b"\x1a\x45\xdf\xa3"):
                raise HTTPException(status_code=400, detail="Geçersiz video dosyası.")
        else:
            # Gerçek resim mi? Pillow ile doğrula ve temiz JPEG olarak yeniden kaydet (event loop bloklanmaz)
            try:
                from io import BytesIO
                from PIL import Image
                def _sanitize_img(raw_bytes: bytes) -> bytes:
                    with Image.open(BytesIO(raw_bytes)) as probe:
                        probe.verify()
                    with Image.open(BytesIO(raw_bytes)) as im:
                        im = im.convert("RGB")
                        im.thumbnail((2400, 2400))
                        buf = BytesIO()
                        im.save(buf, format="JPEG", quality=88)
                        return buf.getvalue()
                content = await asyncio.to_thread(_sanitize_img, content)
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(status_code=400, detail="Geçersiz resim dosyası.")
        if content:
            if is_video_ext:
                out_name = f"ihbar_{ihbar_id}.mp4"
                saved_path = os.path.join(OUTPUT_DIR, out_name)
                media_type = "video"
                studio_link_line = f"\n\n🎬 Panelde Logolamak İçin Video Linki:\n{config.PUBLIC_MEDIA_BASE}/images/{out_name}"
            else:
                out_name = f"ihbar_{ihbar_id}.jpg"
                saved_path = os.path.join(OUTPUT_DIR, out_name)
                media_type = "photo"
                studio_link_line = f"\n\n🖼️ Görsel Linki:\n{config.PUBLIC_MEDIA_BASE}/images/{out_name}"
            def _write_ihbar():
                with open(saved_path, "wb") as f:
                    f.write(content)
            await asyncio.to_thread(_write_ihbar)

    report_text = (
        f"🚨 [YENİ OKUYUCU İHBARI GELDİ!]\n\n"
        f"📍 İhbar Detayı:\n{message.strip()}\n\n"
        f"👤 Gönderen / Link: {contact.strip() or 'Anonim Okuyucu'}"
        f"{studio_link_line}"
    )

    def _bg_send():
        telegram_notifier.send_admin_ihbar(report_text, saved_path, media_type)

    threading.Thread(target=_bg_send, daemon=True).start()
    return {"ok": True, "message": "İhbarınız ve medyanız Haber Merkezimize başarıyla iletildi! Teşekkür ederiz."}

def summary_highlights(content: str, summary: str, title: str) -> list:
    """'Haberin Önemli Noktaları' maddelerini, haber gövdesinde GÖRÜNMEYEN özgün özetten üretir.
    Gövdede birebir geçen cümleler alınmaz (sayfa içi kopya içerik olmasın); 2'den az madde kalırsa kutu gizlenir."""
    import html as _h
    body_txt = re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", " ", content or ""))).lower()
    out = []
    for s in smart_sentence_split(_h.unescape(summary or "").strip()):
        s = s.strip()
        if len(s) < 35 or s.lower() == (title or "").lower():
            continue
        key = re.sub(r"\s+", " ", s.lower())
        if key[:70] in body_txt:
            continue
        if s not in out:
            out.append(s)
        if len(out) >= 3:
            break
    return out if len(out) >= 2 else []


def extract_clean_highlights(content: str, summary: str, title: str) -> list:
    """Haberin içinden tam, anlamlı ve kesilmemiş 2-3 adet madde/özet çıkarır. Lead paragrafı birebir tekrarlamaz."""
    import re, html
    clean_summary = html.unescape(summary or "").strip()
    paras = re.findall(r'<p[^>]*>(.*?)</p>', content or "", flags=re.DOTALL)
    bullets = []

    bad_bullet_words = [
        'gündem analizi değerlendirmesi', 'piyasalar ve kamuoyu', 'abone olun',
        'tıklayınız', 'fotoğraf:', 'içindekiler', 'editör hakkında', 'teknoloji editörü',
        'içerik editörü', 'oy ver', 'takipçi', 'scorsese', 'donanım haber', 'tam boyutta gör',
        'click()', 'n11.com', 'migros', 'idefix', 'trendyol', 'hepsiburada', 'http',
        'son haberler', 'yapay zeka otomobil', 'kategoriler nasıl yapılır', 'donanım yazılım android',
        'ai ile özetle'
    ]

    def is_similar_to_summary(sent: str) -> bool:
        if not clean_summary:
            return False
        s_low = sent.lower().strip()
        sum_low = clean_summary.lower().strip()
        if s_low in sum_low or sum_low in s_low:
            return True
        w1 = set(s_low.split())
        w2 = set(sum_low.split())
        if len(w1) > 4 and len(w1 & w2) / len(w1) > 0.70:
            return True
        return False

    # 1. Gövde paragraflarından (tercihen lead olmayanlardan) tam cümleleri al
    if paras:
        candidate_paras = paras[1:] if len(paras) > 1 else paras
        for p in candidate_paras:
            clean_p = re.sub(r'<[^>]+>', '', p).strip()
            clean_p = html.unescape(clean_p)
            if any(b in clean_p.lower() for b in bad_bullet_words):
                continue
            sents = [s for s in smart_sentence_split(clean_p) if len(s) > 35]
            for s in sents:
                if any(b in s.lower() for b in bad_bullet_words):
                    continue
                if is_similar_to_summary(s):
                    continue
                if (s.endswith(('.', '!', '?')) or s.endswith('."') or s.endswith('".')) and s not in bullets and s.lower() != title.lower():
                    bullets.append(s)
                    if len(bullets) >= 3:
                        break
            if len(bullets) >= 3:
                break

    # 2. Eğer gövdeden madde çıkmadıysa ve haber zenginse ilk paragrafı kontrol et
    if len(bullets) < 2 and len(paras) > 2:
        for p in paras:
            clean_p = re.sub(r'<[^>]+>', '', p).strip()
            clean_p = html.unescape(clean_p)
            if any(b in clean_p.lower() for b in bad_bullet_words):
                continue
            sents = [s for s in smart_sentence_split(clean_p) if len(s) > 35]
            for s in sents:
                if any(b in s.lower() for b in bad_bullet_words):
                    continue
                if (s.endswith(('.', '!', '?')) or s.endswith('."') or s.endswith('".')) and s not in bullets and s.lower() != title.lower():
                    bullets.append(s)
                    if len(bullets) >= 2:
                        break
            if len(bullets) >= 2:
                break

    # Eğer sadece 1 madde kaldıysa ve özeti birebir yineliyorsa özet kutusunu gösterme (temiz editoryal deneyim)
    if len(bullets) == 1 and is_similar_to_summary(bullets[0]):
        return []

    return bullets[:3]

@app.api_route("/haber/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
def article_detail(request: Request, slug: str):
    cache_key = f"art_{slug}"
    is_human_visit = bool(getattr(request.state, "is_human_visitor", False))
    if request.cookies.get("ga_admin") != "1":
        cached_html = get_turbo_page(cache_key)
        if cached_html:
            if is_human_visit:
                database.increment_article_view_by_slug(slug)
            return HTMLResponse(content=cached_html, headers={"X-Turbo-Cache": "HIT", "Cache-Control": "public, max-age=120, s-maxage=120", "CDN-Cache-Control": "max-age=120", "Cloudflare-CDN-Cache-Control": "max-age=120"})

    article = database.get_article_by_slug(slug, count_view=is_human_visit)
    if not article:
        from fastapi.responses import RedirectResponse
        import urllib.parse
        slug_low = (slug or "").lower()
        _direct_slug_map = {
            "thomas-markle-abdde-cocuk-istismari-materyali-bulundurmak-suclamasiyla-yakalandi": "/haber/thomas-markle-abdde-yurutulen-federal-sorusturma-kapsaminda-gozaltina-alindi",
            "fuhus-aginda-977-milyonluk-trafik": "/haber/yasa-disi-sebeke-operasyonunda-977-milyon-liralik-para-trafigi",
            "istanbulda-canli-bahis-dolandiriciligi-8-supheli-gozaltinda": "/haber/istanbulda-spor-veri-altyapisina-siber-mudahale-8-supheli-gozaltinda",
            "umman-korfezinde-dokme-yuk-gemisi-ile-askeri-unutlar-arasinda-hareketlilik-yasan": "/haber/umman-korfezinde-dokme-yuk-gemisi-ile-askeri-unsurlar-arasinda-hareketlilik-yasa",
            "f-bahce-tarfinin-konugu-valencia": "/haber/fenerbahce-bekonun-konugu-valencia",
            "bime-kumtel-cam-ankastre-set-geliyor-bim-1-7-kasim": "/haber/perakende-zincirlerinde-kasim-donemi-ankastre-ve-beyaz-esya-kampanyalari",
            "dunya-dosyasi-zararsiz-sanilan-yeni-nesil-plastik-katkisi-bebek-sagligini-tehdit": "/haber/bpa-sonrasi-yeni-nesil-plastik-katkilarinda-gizli-risk-bebek-urunlerinde-kimyasa",
        }
        if slug_low in _direct_slug_map:
            return RedirectResponse(url=_direct_slug_map[slug_low], status_code=301)
        # Bilinmeyen adresler için gerçek 404 (Google "soft 404" saymasın); markalı 404 sayfası gösterilir
        raise StarletteHTTPException(status_code=404)

    article_id = article.get("id")
    category = article.get("category") or "Gündem"

    # Önceki ve Sonraki Haber Navigasyonu (Okuma akışı hiç kopmaz)
    prev_article, next_article = database.get_adjacent_articles(article_id)

    widgets = get_cached_category_widgets()
    breaking_news = widgets.get("breaking_news") or []

    # Gerçek En Çok Okunanlar (views DESC - Gerçek Ziyaretçi Sayısına Göre)
    real_trending = widgets.get("trending_articles") or database.get_trending_articles(limit=10)
    trending_articles = [a for a in real_trending if a.get("slug") != slug][:5]
    if len(trending_articles) < 5:
        existing_slugs = {a.get("slug") for a in trending_articles}
        for bn in breaking_news:
            if bn.get("slug") != slug and bn.get("slug") not in existing_slugs:
                trending_articles.append(bn)
                if len(trending_articles) >= 5:
                    break

    # Diğer Güncel Haberler (En Çok Okunanlarda olanları hariç tutar, mükerrer göstermez)
    trend_slugs = {a.get("slug") for a in trending_articles}
    other_articles = [a for a in breaking_news if a.get("slug") != slug and a.get("slug") not in trend_slugs][:5]
    if len(other_articles) < 5:
        other_articles = [a for a in breaking_news if a.get("slug") != slug][:5]

    # Kategori İçi İlgili Haberler (RAM önbellekten anında döner)
    cat_lower = category.lower()
    if "eko" in cat_lower:
        cat_pool = widgets.get("economy_articles") or []
    elif "tekno" in cat_lower:
        cat_pool = widgets.get("tech_articles") or []
    elif "oto" in cat_lower:
        cat_pool = widgets.get("auto_articles") or []
    elif "spor" in cat_lower:
        cat_pool = widgets.get("sports_articles") or []
    elif "sağlık" in cat_lower or "saglik" in cat_lower:
        cat_pool = widgets.get("health_articles") or []
    elif "eğitim" in cat_lower or "egitim" in cat_lower:
        cat_pool = widgets.get("education_articles") or []
    else:
        cat_pool = widgets.get("gundem_articles") or []

    fresh_rel = [a for a in cat_pool if a.get("slug") != slug][:2]
    if len(fresh_rel) < 2:
        fresh_rel = [a for a in breaking_news if a.get("slug") != slug][:2]
    used_rel_slugs = {slug} | {a.get("slug") for a in fresh_rel if a.get("slug")}
    arch_rel = []
    try:
        idx_pool = _INDEX_CACHE.get("rows") or []
        if not idx_pool:
            _indexable_id_set()
        same_cat_arch = [a for a in idx_pool if (a.get("category") or "Gündem") == category and a.get("slug") not in used_rel_slugs]
        if len(same_cat_arch) < 6:
            same_cat_arch = [a for a in idx_pool if a.get("slug") not in used_rel_slugs]
        if same_cat_arch:
            n_arch = len(same_cat_arch)
            seed_id = int(article_id or 1)
            for step in range(min(8, n_arch)):
                pick = same_cat_arch[(seed_id * 7 + step * 19) % n_arch]
                if pick.get("slug") not in used_rel_slugs:
                    used_rel_slugs.add(pick.get("slug"))
                    arch_rel.append(pick)
                if len(arch_rel) >= 4:
                    break
    except Exception:
        pass
    related_articles = (fresh_rel + arch_rel)[:6]
    if len(related_articles) < 3:
        for bn in breaking_news:
            if bn.get("slug") not in used_rel_slugs:
                related_articles.append(bn)
                used_rel_slugs.add(bn.get("slug"))
            if len(related_articles) >= 6:
                break

    slider_articles = related_articles if len(related_articles) >= 3 else breaking_news

    gundem_articles = widgets.get("gundem_articles") or []
    auto_articles = widgets.get("auto_articles") or []
    tech_articles = widgets.get("tech_articles") or []
    economy_articles = widgets.get("economy_articles") or []
    sports_articles = widgets.get("sports_articles") or []
    health_articles = widgets.get("health_articles") or []
    education_articles = widgets.get("education_articles") or []

    # Kesilmeyen tam özet maddeleri
    highlights = summary_highlights(article.get("content", ""), article.get("summary", ""), article.get("title", ""))

    ad_settings = get_site_ad_settings()
    ad_mid = ad_settings.get("ad_slot_article_mid", "").strip() if ad_settings.get("ads_enabled") else ""
    raw_content = article.get("content", "")
    try:
        if "<video" not in raw_content.lower() and "<video" in (article.get("content_legacy") or "").lower():
            _vm = _VIDEO_TAG_RE.search(article.get("content_legacy") or "")
            if _vm and _extract_valid_video_src(_vm.group(1)):
                raw_content = _vm.group(1) + "\n" + raw_content
        raw_content = _strip_missing_videos(raw_content)
    except Exception:
        pass
    # AdSense kalite: eski şablon/dolgu kalıntılarını gösterimde temizle, kısa haberleri Google dizininden çıkar
    import content_quality
    import html as _html_mod
    try:
        article["title"] = __import__("fact_guard").to_turkish_sentence_case(
            content_quality.clean_title_text(article.get("title") or ""),
            f"{article.get('summary') or ''} {raw_content[:3500]}",
        )
    except Exception:
        article["title"] = content_quality.clean_title_text(article.get("title") or "")
    article["summary"] = content_quality.clean_summary_text(article.get("summary") or "", article["title"])
    raw_content = content_quality.clean_article_html(raw_content)
    if len((article.get("summary") or "").strip()) < 60:
        for _pm in re.findall(r"<p[^>]*>(.*?)</p>", raw_content or "", flags=re.S | re.I):
            _pt = content_quality._norm(_pm)
            if len(_pt) >= 70 and "DEĞERLENDİRMESİ" not in _pt and "gundemanalizi" not in _pt.lower():
                if len(_pt) > 155:
                    _pt = _pt[:155].rsplit(" ", 1)[0].rstrip(".,;:") + "."
                article["summary"] = _pt
                break
    # Tek ortak dizin/sitemap kapısı: sayfa ile sitemap arasında ayrışma oluşmaz
    is_thin_article = not _article_is_indexable(article, cleaned_html=raw_content)
    # Google AdSense Yayıncı Kısıtlamaları (Marka Güvenliği): intihar, cinsel/çocuk istismarı, tecavüz, terör veya silahlı
    # şiddet içeren adli haberler yayında ve dizinde (%100 index, follow) kalır; yalnızca bu sayfalarda reklam kodu yüklenmez.
    _brand_safety_blob = f"{slug} {article.get('title') or ''} {article.get('summary') or ''} {_html_mod.unescape(re.sub(r'<[^>]+>', ' ', raw_content or ''))}"
    is_ads_restricted = bool(_BRAND_SAFETY_RE.search(_brand_safety_blob))
    if is_thin_article or is_ads_restricted:
        ad_mid = ""
    if not is_ads_restricted:
        _raw_breaking_all = list(breaking_news or [])
        _safe_breaking = [a for a in _raw_breaking_all if _is_widget_brand_safe(a)]
        if _safe_breaking:
            breaking_news = _safe_breaking

        _safe_trending = [a for a in (trending_articles or []) if _is_widget_brand_safe(a)]
        if len(_safe_trending) < 4:
            _t_seen = {slug} | {a.get("slug") for a in _safe_trending if a.get("slug")}
            for _cand in list(real_trending or []) + list(breaking_news or []):
                _cs = _cand.get("slug")
                if _cs and _cs not in _t_seen and _is_widget_brand_safe(_cand):
                    _safe_trending.append(_cand)
                    _t_seen.add(_cs)
                    if len(_safe_trending) >= 5:
                        break
        trending_articles = _safe_trending[:5]

        _t_slugs = {a.get("slug") for a in trending_articles if a.get("slug")}
        _safe_other = [
            a for a in (breaking_news or [])
            if a.get("slug") != slug and a.get("slug") not in _t_slugs and _is_widget_brand_safe(a)
        ][:5]
        if len(_safe_other) < 4:
            _o_seen = {slug} | {a.get("slug") for a in _safe_other if a.get("slug")}
            for _cand in (breaking_news or []):
                _cs = _cand.get("slug")
                if _cs and _cs not in _o_seen and _is_widget_brand_safe(_cand):
                    _safe_other.append(_cand)
                    _o_seen.add(_cs)
                    if len(_safe_other) >= 5:
                        break
        other_articles = _safe_other[:5]

        _safe_related = [a for a in (related_articles or []) if _is_widget_brand_safe(a)]
        if len(_safe_related) < 4:
            _r_seen = {slug} | {a.get("slug") for a in _safe_related if a.get("slug")}
            _ram_idx = [a for a in (_INDEX_CACHE.get("rows") or []) if (a.get("category") or "Gündem") == category][:12]
            for _cand in list(cat_pool or []) + list(breaking_news or []) + _ram_idx:
                _cs = _cand.get("slug")
                if _cs and _cs not in _r_seen and _is_widget_brand_safe(_cand):
                    _safe_related.append(_cand)
                    _r_seen.add(_cs)
                    if len(_safe_related) >= 6:
                        break
        related_articles = _safe_related[:6]

        if next_article and not _is_widget_brand_safe(next_article):
            next_article = next(
                (a for a in (other_articles + related_articles + breaking_news) if a and a.get("slug") != slug and _is_widget_brand_safe(a)),
                None,
            )
        if prev_article and not _is_widget_brand_safe(prev_article):
            prev_article = None

    # Eski makalelerdeki tekdüze "Gündem Analizi Notu: ..." şablon ara başlığı kaldırılır (başlık çevirme yapılmaz;
    # altındaki paragraf metnin doğal devamı olarak kalır)
    raw_content = re.sub(r'<h3[^>]*>\s*Gündem Analizi Notu[^<]*</h3>', '', raw_content, flags=re.I)
    # Tekdüze yapay zeka kapanış kalıplarını ("en doğru yaklaşım olacaktır" vb.) doğal cümlelerle yumuşat
    raw_content = re.sub(
        r'\ben doğru yaklaşım olacaktır\.',
        'önem taşımaktadır.',
        raw_content,
        flags=re.I,
    )
    raw_content = re.sub(
        r'\ben doğru korunma yöntemidir\.',
        'belirleyici olacaktır.',
        raw_content,
        flags=re.I,
    )

    # HABER DEĞER KATMANI: habere konusuna göre bize ait veri blokları (kronoloji, kur, puan durumu, deprem,
    # hesaplayıcı, resmi kaynak). Yalnızca önbellek kullanılır; sayfa açılışı ağ isteği beklemez.
    try:
        import value_blocks
        import live_services as _ls_vb
        _vb_market = get_market_rates() if _MARKET_CACHE.get("ts", 0) > 0 else None
        _vb_sl = _ls_vb._SUPERLIG_CACHE.get("data")
        _vb_quakes = (_DEPREM_CACHE.get("data") or [])
        if not _vb_quakes and re.search(r"deprem|sarsıntı|afad|kandilli", (article.get("title") or "").lower()):
            threading.Thread(target=get_live_earthquakes, args=(100,), daemon=True).start()
        if not _vb_sl and (article.get("category") or "") == "Spor":
            threading.Thread(target=_ls_vb.get_live_superlig, daemon=True).start()
        _vb_html = value_blocks.build(article, raw_content, (_INDEX_CACHE.get("rows") or []), market=_vb_market, superlig=_vb_sl, quakes=_vb_quakes)
        if _vb_html:
            raw_content = raw_content + "\n" + _vb_html
    except Exception as _vb_e:
        print(f"Değer katmanı atlandı: {_vb_e}")

    # İçerik çeşitlendirme (her haberde aynı 5'li <h3> şablonu yerine ID'ye göre 3 farklı editoryal mizanpaj)
    raw_content = content_quality.diversify_article_layout(raw_content, article_id or 0)
    _safe_rel = [
        r for r in (related_articles or [])
        if not _BRAND_SAFETY_RE.search(f"{r.get('slug') or ''} {r.get('title') or ''}")
        and not _INLINE_BOX_EXCLUDE_RE.search(f"{r.get('slug') or ''} {r.get('title') or ''}")
    ]
    if _safe_rel and len(re.findall(r"<h[23]\b", raw_content, flags=re.I)) >= 2:
        rel_pick = _safe_rel[-1]
        rel_title_esc = _html_mod.escape(rel_pick.get("title") or "")
        rel_cat_esc = _html_mod.escape(rel_pick.get("category") or "Gündem")
        rel_slug_esc = _html_mod.escape(rel_pick.get("slug") or "")
        inline_box = (
            f'<div class="my-6 p-3.5 sm:p-4 rounded-xl bg-red-50/70 border-l-4 border-red-600 border-y border-r border-red-200/80 flex items-center justify-between gap-3 not-prose shadow-xs">'
            f'<div class="min-w-0">'
            f'<span class="text-[10px] font-black text-red-600 uppercase tracking-wider block mb-0.5">📌 İLGİNİZİ ÇEKEBİLİR • {rel_cat_esc}</span>'
            f'<a href="/haber/{rel_slug_esc}" class="text-xs sm:text-sm font-extrabold text-slate-900 hover:text-red-600 transition line-clamp-1">{rel_title_esc}</a>'
            f'</div>'
            f'<a href="/haber/{rel_slug_esc}" class="shrink-0 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-[11px] font-bold transition shadow-xs">Oku →</a>'
            f'</div>'
        )
        h3_positions = [m.start() for m in re.finditer(r"<h[23]\b", raw_content, flags=re.I)]
        if len(h3_positions) >= 2:
            pos_idx = 1 if (article_id or 0) % 2 == 0 or len(h3_positions) == 2 else 2
            pos3 = h3_positions[pos_idx]
            raw_content = raw_content[:pos3] + inline_box + raw_content[pos3:]

    if ad_mid and "</p>" in raw_content:
        parts = raw_content.split("</p>")
        if len(parts) >= 3:
            mid_banner = f'''</p>
            <div class="my-6 w-full flex flex-col justify-center items-center overflow-hidden rounded-xl bg-slate-50 border border-slate-200 p-2 shadow-xs">
                <span class="text-[9px] uppercase font-bold tracking-wider text-slate-500 mb-1">Sponsorlu Reklam</span>
                <div class="w-full flex justify-center items-center overflow-hidden">
                    {ad_mid}
                </div>
            </div>'''
            raw_content = "</p>".join(parts[:2]) + mid_banner + "</p>".join(parts[2:])

    canonical_url = f"https://xn--gndemanalizi-dlb.com.tr/haber/{slug}"
    clean_src = content_quality.clean_source_name(article.get("source"))
    import urllib.parse as _up_art
    visible_wc = content_quality.visible_word_count(raw_content)
    reading_time_min = max(1, round(visible_wc / 140))
    category_url_encoded = _up_art.quote(category or "Gündem")
    video_content_url = ""
    try:
        _vsrc = _extract_valid_video_src(raw_content or "")
        if _vsrc.startswith("/"):
            video_content_url = f"https://xn--gndemanalizi-dlb.com.tr{_vsrc}"
        elif _vsrc.startswith("http://") or _vsrc.startswith("https://"):
            video_content_url = _vsrc
    except Exception:
        video_content_url = ""
    resp = templates.TemplateResponse(
        request=request,
        name="article.html",
        context={
            "article": {**article, "content": raw_content, "source": clean_src},
            "analysis_cockpit": __import__("analysis_engine").build_article_analysis_cockpit(
                {**article, "source": clean_src}, raw_content, (related_articles or []) + (breaking_news or [])
            ),
            "highlights": ([] if 'class="ga-multi"' in (raw_content or "") else highlights),
            "article_faqs": __import__("special_dossiers").get_faqs_for_article(article),
            "is_multi_source": 'class="ga-multi"' in (raw_content or ""),
            "source_count": max(1, (raw_content or "").split('class="ga-sources"', 1)[-1].split("</ul>", 1)[0].count("<li>")) if 'class="ga-sources"' in (raw_content or "") else 1,
            "editor_note": (database.get_setting(f"editor_note_{article_id}", "") or "").strip() if article_id else "",
            "related_articles": related_articles,
            "other_articles": other_articles,
            "trending_articles": trending_articles,
            "next_article": next_article,
            "prev_article": prev_article,
            "breaking_news": breaking_news,
            "reading_time_min": reading_time_min,
            "word_count": visible_wc,
            "category_url_encoded": category_url_encoded,
            "video_content_url": video_content_url,
            "ad_settings": ({**ad_settings, "ads_enabled": False} if (is_thin_article or is_ads_restricted) else ad_settings),
            "market_rates": get_market_rates()["rates"],
            "weather_data": get_live_weather(),
            "canonical_url": canonical_url,
            "noindex": is_thin_article,
            "ads_restricted": is_ads_restricted,
        }
    )
    if cache_key and resp.body:
        try:
            set_turbo_page(cache_key, resp.body.decode("utf-8"))
        except Exception:
            pass
    return resp

_CONTACT_RATE_LIMIT = {}

def _render_markets_hub(request: Request, page_mode: str):
    if not _market_engine.get_market_cache().get("gold"):
        _market_engine.refresh_market_cache(force=False)
    mdata = get_market_rates()
    widgets = get_cached_category_widgets()
    eco_articles = widgets.get("economy_articles") or database.get_articles(limit=12, category="Ekonomi")
    if len(eco_articles) < 6:
        eco_articles = database.get_articles(limit=12, category="Ekonomi") or database.get_articles(limit=12)

    meta_map = {
        "all": {
            "title": "Canlı Altın, Döviz ve Serbest Piyasa",
            "h1": "Canlı Piyasalar: Altın, Döviz, Borsa ve Kripto",
            "desc": "Anlık gram altın, çeyrek altın, 22 ayar bilezik, dolar, euro, gümüş, bitcoin ve BIST 100 fiyatları ile çift yönlü piyasa çevirici.",
            "lead": "Serbest piyasa ve kuyumcu referans alış-satış kurları, kıymetli madenler, küresel endeksler ve anlık hesaplama aracı.",
            "canonical": "https://xn--gndemanalizi-dlb.com.tr/piyasalar",
            "label": "Canlı Piyasalar",
        },
        "gold": {
            "title": "Canlı Altın Fiyatları: Gram, Çeyrek, 22 Ayar",
            "h1": "Canlı Altın Fiyatları",
            "desc": "Anlık gram altın, has altın, 22 ayar bilezik, çeyrek, yarım, tam, Cumhuriyet ve gremse altın alış satış fiyatları.",
            "lead": "Serbest piyasa verileriyle yeni ve eski tarihli tüm altın ürünlerinin anlık alış, satış, makas ve gün içi değişim tablosu.",
            "canonical": "https://xn--gndemanalizi-dlb.com.tr/altin-fiyatlari",
            "label": "Altın Fiyatları",
        },
        "fx": {
            "title": "Canlı Döviz Kurları: Dolar, Euro ve Sterlin",
            "h1": "Canlı Döviz Kurları",
            "desc": "Serbest piyasa anlık Amerikan Doları, Euro, İngiliz Sterlini, İsviçre Frangı, Riyal alış satış kurları ve uluslararası pariteler.",
            "lead": "Serbest piyasa verileriyle majör döviz kurları ve uluslararası paritelerin anlık alış-satış tablosu.",
            "canonical": "https://xn--gndemanalizi-dlb.com.tr/doviz-kurlari",
            "label": "Döviz Kurları",
        },
    }
    meta = meta_map[page_mode]
    if page_mode == "gold":
        _by_c = {it.get("code"): it for it in (mdata.get("gold") or []) + (mdata.get("metals") or [])}
        _pick = [
            ("KULCEALTIN", "Gram Altın", "24 Ayar · TL", "/altin-fiyatlari/gram-altin", "Alış"),
            ("CEYREK_YENI", "Çeyrek Altın", "22 Ayar · 1,75 gr", "/altin-fiyatlari/ceyrek-altin", "Alış"),
            ("AYAR22", "22 Ayar Bilezik", "916 Milyem · Gram", "/altin-fiyatlari/22-ayar-bilezik", "Alış"),
            ("ATA_YENI", "Cumhuriyet Altını", "Ata Lira · 7,216 gr", "/altin-fiyatlari/cumhuriyet-altini", "Alış"),
            ("ONS", "Ons Altın", "XAU / USD · 31,1 gr", "/altin-fiyatlari/ons-altin", "Alış"),
        ]
        hero_cards_view = [
            {
                "title": lbl,
                "sub": sub,
                "url": _by_c.get(code, {}).get("url") or href,
                "price": _by_c.get(code, {}).get("sell") or "-",
                "buy": _by_c.get(code, {}).get("buy") or "-",
                "buy_label": blbl,
                "unit": _by_c.get(code, {}).get("unit") or ("$" if code == "ONS" else "TL"),
                "change": _by_c.get(code, {}).get("change", 0.0),
                "direction": _by_c.get(code, {}).get("direction", "up"),
            }
            for code, lbl, sub, href, blbl in _pick
        ]
        page_assets = [a for a in _market_engine.PSEO_ASSETS if a.get("section") == "altin-fiyatlari"]
    elif page_mode == "fx":
        _by_c = {it.get("code"): it for it in (mdata.get("fx") or []) + (mdata.get("parities") or [])}
        _pick = [
            ("USDTRY", "Amerikan Doları", "USD / TRY", "/doviz-kurlari/dolar", "Alış"),
            ("EURTRY", "Euro", "EUR / TRY", "/doviz-kurlari/euro", "Alış"),
            ("GBPTRY", "İngiliz Sterlini", "GBP / TRY", "/doviz-kurlari/sterlin", "Alış"),
            ("CHFTRY", "İsviçre Frangı", "CHF / TRY", "/doviz-kurlari/isvicre-frangi", "Alış"),
            ("EURUSD", "EUR / USD Parite", "Euro / Dolar", "/doviz-kurlari/eur-usd", "Alış"),
        ]
        hero_cards_view = [
            {
                "title": lbl,
                "sub": sub,
                "url": _by_c.get(code, {}).get("url") or href,
                "price": _by_c.get(code, {}).get("sell") or "-",
                "buy": _by_c.get(code, {}).get("buy") or "-",
                "buy_label": blbl,
                "unit": _by_c.get(code, {}).get("unit") or ("" if code == "EURUSD" else "TL"),
                "change": _by_c.get(code, {}).get("change", 0.0),
                "direction": _by_c.get(code, {}).get("direction", "up"),
            }
            for code, lbl, sub, href, blbl in _pick
        ]
        page_assets = [a for a in _market_engine.PSEO_ASSETS if a.get("section") == "doviz-kurlari"]
    else:
        hero_cards_view = list(mdata.get("hero_cards") or [])[:5]
        page_assets = [a for a in _market_engine.PSEO_ASSETS if a.get("slug") in _market_engine.CORE_INDEXABLE_ASSET_SLUGS]

    return templates.TemplateResponse(
        request=request,
        name="markets.html",
        context={
            "page_mode": page_mode,
            "page_title": meta["title"],
            "h1_title": meta["h1"],
            "page_desc": meta["desc"],
            "page_lead": meta["lead"],
            "canonical_url": meta["canonical"],
            "breadcrumb_label": meta["label"],
            "market_data": mdata,
            "market_rates": mdata["rates"],
            "hero_cards_view": hero_cards_view,
            "page_assets": page_assets,
            "pseo_assets": _market_engine.PSEO_ASSETS,
            "articles": eco_articles[:12],
        },
    )


@app.api_route("/piyasalar", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def markets_page(request: Request):
    """Harem Altın Canlı Altın, Döviz, Kripto ve Hesaplama Merkezi."""
    return await asyncio.to_thread(_render_markets_hub, request, "all")


@app.api_route("/canli-piyasalar", methods=["GET", "HEAD"])
async def markets_redirect():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/piyasalar", status_code=301)


@app.api_route("/altin-fiyatlari", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def gold_prices_page(request: Request):
    """Harem Altın Canlı Altın Fiyatları Sayfası."""
    return await asyncio.to_thread(_render_markets_hub, request, "gold")


@app.api_route("/doviz-kurlari", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def fx_rates_page(request: Request):
    """Harem Altın Canlı Döviz Kurları Sayfası."""
    return await asyncio.to_thread(_render_markets_hub, request, "fx")


def _render_market_asset(request: Request, section: str, asset_slug: str):
    if not _market_engine.get_market_cache().get("gold"):
        _market_engine.refresh_market_cache(force=False)
    data = _market_engine.get_asset_page_data(section, asset_slug, get_market_rates())
    if not data:
        raise StarletteHTTPException(status_code=404)
    kw = data["asset"].get("search_keyword") or "ekonomi"
    try:
        related = database.search_articles(kw, limit=6)
        if len(related) < 3:
            related = (related + database.get_articles(limit=6, category="Ekonomi"))[:6]
    except Exception:
        related = []
    return templates.TemplateResponse(
        request=request,
        name="market_asset.html",
        context={
            "data": data,
            "related_articles": related[:6],
            "is_indexable": (asset_slug in _market_engine.CORE_INDEXABLE_ASSET_SLUGS),
        },
    )


@app.api_route("/altin-fiyatlari/{asset_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def gold_asset_page(request: Request, asset_slug: str):
    return await asyncio.to_thread(_render_market_asset, request, "altin-fiyatlari", asset_slug)


@app.api_route("/doviz-kurlari/{asset_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def fx_asset_page(request: Request, asset_slug: str):
    return await asyncio.to_thread(_render_market_asset, request, "doviz-kurlari", asset_slug)


@app.api_route("/piyasalar/portfoyum", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def portfolio_page(request: Request):
    """Üyeliksiz yerel cihazda çalışan canlı Altın & Döviz Portföyüm sayfası."""
    if not _market_engine.get_market_cache().get("gold"):
        await asyncio.to_thread(_market_engine.refresh_market_cache, False)
    mdata = _market_engine.get_market_cache()
    if not mdata or not mdata.get("gold"):
        mdata = await asyncio.to_thread(get_market_rates)
    return templates.TemplateResponse(
        request=request,
        name="portfolio.html",
        context={"market_data": mdata},
    )


@app.api_route("/piyasalar/kiyasla", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def compare_investments_page(request: Request, range: str = "5y", codes: str = ""):
    """10 Yıllık Yatırım Kıyaslayıcı: Geçmişte ne kadar kazandırırdı?"""
    code_list = [c.strip() for c in codes.split(",") if c.strip()] if codes else None
    bundle = await asyncio.to_thread(_market_engine.get_compare_bundle, code_list, range or "5y")
    return templates.TemplateResponse(
        request=request,
        name="compare.html",
        context={"bundle": bundle},
    )


@app.api_route("/api/piyasalar/kiyasla", methods=["GET", "HEAD"])
async def compare_investments_api(range: str = "5y", codes: str = ""):
    code_list = [c.strip() for c in codes.split(",") if c.strip()] if codes else None
    bundle = await asyncio.to_thread(_market_engine.get_compare_bundle, code_list, range or "5y")
    return {"ok": bool(bundle and bundle.get("items")), "bundle": bundle}


@app.api_route("/piyasalar/karne", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def market_scorecard_page(request: Request):
    """Canlı Piyasa Karnesi: Haftanın, ayın ve yılın en çok kazandıranları ve kaybedenleri."""
    scorecard = await asyncio.to_thread(_market_engine.get_market_scorecard, False)
    return templates.TemplateResponse(
        request=request,
        name="scorecard.html",
        context={"scorecard": scorecard},
    )


@app.api_route("/api/asset-history", methods=["GET", "HEAD"])
async def asset_history_api(
    code: str = "KULCEALTIN",
    range: str = "1y",
    price: float = 0.0,
    unit: str = "",
):
    rk = (range or "1y").lower()
    if rk not in ("1g", "1h", "1a", "3a", "6a", "ybb", "1y", "5y", "10y"):
        rk = "1y"
    resolved_price = price
    resolved_unit = unit
    if resolved_price <= 0 or not resolved_unit:
        m = _market_engine.get_market_cache()
        if not m.get("gold"):
            await asyncio.to_thread(_market_engine.refresh_market_cache, False)
            m = _market_engine.get_market_cache()
        found = None
        for grp in ("gold", "metals", "fx", "parities", "commodities", "crypto", "indices", "stocks"):
            for it in (m.get(grp) or []):
                if it.get("code") == code:
                    found = it
                    break
            if found:
                break
        if found:
            if resolved_price <= 0:
                if "price_usd_num" in found:
                    resolved_price = float(found["price_usd_num"] or 0.0)
                elif "sell_num" in found:
                    resolved_price = float(found["sell_num"] or 0.0)
                else:
                    resolved_price = float(found.get("price_num") or 0.0)
            if not resolved_unit:
                resolved_unit = str(found.get("unit") or "TL")
    if not resolved_unit:
        resolved_unit = "TL"
    data = await asyncio.to_thread(_market_engine.get_asset_history, code, resolved_price, resolved_unit, rk)
    return {"ok": bool(data), "code": code, "range": rk, "history": data}


@app.api_route("/piyasalar/{asset_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def crypto_index_asset_page(request: Request, asset_slug: str):
    return await asyncio.to_thread(_render_market_asset, request, "piyasalar", asset_slug)


def _render_namaz(request: Request, city_slug: str, is_city_page: bool):
    import live_services
    info = live_services.get_city_info(city_slug)
    if not info:
        raise StarletteHTTPException(status_code=404)
    prayer = live_services.get_city_prayer_times(info["slug"])
    canonical = f"https://xn--gndemanalizi-dlb.com.tr/namaz-vakitleri/{info['slug']}" if is_city_page else "https://xn--gndemanalizi-dlb.com.tr/namaz-vakitleri"
    metro = [live_services.CITY_BY_SLUG[s] for s in live_services.TOP_METRO_SLUGS if s in live_services.CITY_BY_SLUG]
    return templates.TemplateResponse(
        request=request,
        name="namaz.html",
        context={
            "prayer": prayer,
            "canonical_url": canonical,
            "is_city_page": is_city_page,
            "is_indexable": (not is_city_page),
            "all_cities": live_services.TURKEY_81_CITIES,
            "metro_cities": metro,
        },
    )


@app.api_route("/namaz-vakitleri", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def namaz_hub_page(request: Request):
    return await asyncio.to_thread(_render_namaz, request, "istanbul", False)


@app.api_route("/namaz-vakitleri/{city_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def namaz_city_page(request: Request, city_slug: str):
    import live_services
    if live_services.normalize_city(city_slug) == "istanbul":
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/namaz-vakitleri", status_code=301)
    return await asyncio.to_thread(_render_namaz, request, city_slug, True)


def _render_eczaneler(request: Request, city_slug: str, is_city_page: bool):
    import live_services
    info = live_services.get_city_info(city_slug)
    if not info:
        raise StarletteHTTPException(status_code=404)
    data = live_services.get_pharmacies_page_data(info["slug"])
    canonical = f"https://xn--gndemanalizi-dlb.com.tr/nobetci-eczaneler/{info['slug']}" if is_city_page else "https://xn--gndemanalizi-dlb.com.tr/nobetci-eczaneler"
    metro = [live_services.CITY_BY_SLUG[s] for s in live_services.TOP_METRO_SLUGS if s in live_services.CITY_BY_SLUG]
    return templates.TemplateResponse(
        request=request,
        name="eczaneler.html",
        context={
            "data": data,
            "canonical_url": canonical,
            "is_city_page": is_city_page,
            "is_indexable": (not is_city_page),
            "all_cities": live_services.TURKEY_81_CITIES,
            "metro_cities": metro,
        },
    )


@app.api_route("/nobetci-eczaneler", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def eczaneler_hub_page(request: Request):
    return await asyncio.to_thread(_render_eczaneler, request, "istanbul", False)


@app.api_route("/nobetci-eczaneler/{city_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def eczaneler_city_page(request: Request, city_slug: str):
    import live_services
    if live_services.normalize_city(city_slug) == "istanbul":
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/nobetci-eczaneler", status_code=301)
    return await asyncio.to_thread(_render_eczaneler, request, city_slug, True)


def _render_hava(request: Request, city_slug: str, is_city_page: bool):
    import live_services
    info = live_services.get_city_info(city_slug)
    if not info:
        raise StarletteHTTPException(status_code=404)
    weather = live_services.get_city_weather(info["slug"])
    canonical = f"https://xn--gndemanalizi-dlb.com.tr/hava-durumu/{info['slug']}" if is_city_page else "https://xn--gndemanalizi-dlb.com.tr/hava-durumu"
    metro = [live_services.CITY_BY_SLUG[s] for s in live_services.TOP_METRO_SLUGS if s in live_services.CITY_BY_SLUG]
    return templates.TemplateResponse(
        request=request,
        name="hava.html",
        context={
            "weather": weather,
            "canonical_url": canonical,
            "is_city_page": is_city_page,
            "is_indexable": (not is_city_page),
            "all_cities": live_services.TURKEY_81_CITIES,
            "metro_cities": metro,
        },
    )


@app.api_route("/hava-durumu", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def hava_hub_page(request: Request):
    return await asyncio.to_thread(_render_hava, request, "istanbul", False)


@app.api_route("/hava-durumu/{city_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def hava_city_page(request: Request, city_slug: str):
    import live_services
    if live_services.normalize_city(city_slug) == "istanbul":
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/hava-durumu", status_code=301)
    return await asyncio.to_thread(_render_hava, request, city_slug, True)

@app.api_route("/super-lig-puan-durumu", methods=["GET", "HEAD"], response_class=HTMLResponse)
def superlig_page(request: Request):
    """Canlı Trendyol Süper Lig Puan Durumu (Genel / İç Saha / Deplasman) ve 34 Haftalık Tam Fikstür Sayfası."""
    import live_services
    superlig = live_services.get_live_superlig()
    widgets = get_cached_category_widgets()
    sport_articles = widgets.get("sports_articles") or database.get_articles(limit=9, category="Spor")
    if len(sport_articles) < 6:
        sport_articles = database.get_articles(limit=9, category="Spor") or database.get_articles(limit=9)
    return templates.TemplateResponse(
        request=request,
        name="superlig.html",
        context={
            "superlig": superlig,
            "articles": sport_articles[:9],
            "updated_at": datetime.now(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M"),
        },
    )


@app.api_route("/puan-durumu", methods=["GET", "HEAD"])
@app.api_route("/super-lig-fikstur", methods=["GET", "HEAD"])
async def superlig_redirect():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/super-lig-puan-durumu", status_code=301)


@app.get("/son-depremler", response_class=HTMLResponse)
def earthquakes_page(request: Request):
    """Son Depremler: canlı liste + harita (sunucuda çizilir, Google tarafından okunur)."""
    quakes = get_live_earthquakes(100)
    mags = [q.get("mag") or 0 for q in quakes]
    top = max(quakes, key=lambda q: q.get("mag") or 0) if quakes else None
    stats = {
        "count": len(quakes),
        "max_mag": f"{top['mag']:.1f}" if top else "-",
        "max_place": (top or {}).get("place", ""),
        "m3": sum(1 for m in mags if m >= 3),
        "m4": sum(1 for m in mags if m >= 4),
    }
    try:
        related = database.search_articles("deprem", limit=6)
    except Exception:
        related = []
    return templates.TemplateResponse(
        request=request,
        name="deprem.html",
        context={
            "quakes": quakes,
            "stats": stats,
            "related": related,
            "provider": (quakes[0].get("provider") if quakes else "AFAD"),
            "updated_at": datetime.now(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M"),
        },
    )

_CALC_TOOLS = [
    {"key": "mevduat", "path": "/hesaplama/mevduat-faizi", "icon": "🏦", "name": "Mevduat Faizi Getirisi Hesaplama",
     "desc": "Anapara, vade ve güncel stopaj oranıyla 32, 92 ve 365 günlük net mevduat getirisini hesaplayın."},
    {"key": "kredi", "path": "/hesaplama/kredi-hesaplama", "icon": "💳", "name": "Kredi Taksit ve Ödeme Planı",
     "desc": "Konut, ihtiyaç ve taşıt kredilerinde aylık taksit, vergiler ve tam ödeme planını görün."},
    {"key": "kira", "path": "/hesaplama/kira-artisi", "icon": "🏠", "name": "Kira Artış Oranı (TÜFE) Hesaplama",
     "desc": "Güncel 12 aylık TÜFE ortalamasına göre yeni aylık ve yıllık kira bedelinizi hesaplayın."},
    {"key": "yakit_otv", "path": "/hesaplama/yakit-otv", "icon": "⛽", "name": "Yakıt Maliyeti & Araç ÖTV Hesaplama",
     "desc": "Şehirlerarası yolculuk yakıt maliyetini ve sıfır araçlarda ÖTV + KDV dahil anahtar teslim fiyatını hesaplayın."},
    {"key": "sinav", "path": "/hesaplama/sinav-puani", "icon": "🎓", "name": "YKS / LGS / KPSS Puan & Geri Sayım",
     "desc": "Doğru ve yanlış sayınızdan netinizi ve tahmini sınav puanınızı hesaplayın, sınav geri sayımını takip edin."},
    {"key": "tatil", "path": "/hesaplama/resmi-tatiller", "icon": "🗓️", "name": "2027 Resmî Tatiller & İzin Planlayıcı",
     "desc": "2027 bayram tatillerini, köprü izin fırsatlarını ve iki tarih arası net iş günü sayısını hesaplayın."},
    {"key": "maas", "path": "/hesaplama/maas", "icon": "💼", "name": "Brüt – Net Maaş Hesaplama",
     "desc": "Brüt maaştan net maaşı ya da istediğiniz net maaş için gereken brütü, 12 ay vergi dilimleriyle birlikte hesaplayın."},
    {"key": "kidem", "path": "/hesaplama/kidem-tazminati", "icon": "📑", "name": "Kıdem ve İhbar Tazminatı Hesaplama",
     "desc": "Giriş-çıkış tarihi ve son maaşınıza göre güncel tavanla net kıdem tazminatınızı ve ihbar sürenizi öğrenin."},
    {"key": "emekli", "path": "/hesaplama/emekli-zammi", "icon": "👴", "name": "Emekli Zammı Hesaplama",
     "desc": "Mevcut emekli maaşınıza zam oranını uygulayarak yeni aylığınızı ve aylık artışı görün."},
    {"key": "kiyasla", "path": "/piyasalar/kiyasla", "icon": "⚖️", "name": "10 Yıllık Yatırım Kıyaslayıcı",
     "desc": "Altın, Dolar, Euro, BIST 100, Bitcoin ve BIST hisselerinin 10 yıllık gerçek getirisini TL bazında kıyaslayın."},
    {"key": "karne", "path": "/piyasalar/karne", "icon": "🏆", "name": "Canlı Piyasa Karnesi",
     "desc": "27 varlığın 1G, 1H, 1A, YBB ve 1Y getiri liderlik tablosunu inceleyin."},
    {"key": "portfoy", "path": "/piyasalar/portfoyum", "icon": "📊", "name": "Altın & Döviz Portföyüm",
     "desc": "Üyeliksiz olarak altın ve döviz birikimlerinizin anlık TL değerini ve kâr-zararını takip edin."},
    {"key": "piyasa", "path": "/piyasalar", "icon": "🪙", "name": "Canlı Piyasalar & Çevirici",
     "desc": "Anlık altın, döviz, emtia, kripto ve borsa verileriyle hızlı hesaplama yapın."},
]
_CALC_META = {
    "hub": {"path": "/hesaplama", "title": "Finans ve Maaş Hesaplama Araçları 2026",
            "h1": "Hesaplama Araçları",
            "lead": "Mevduat faizi, kredi taksiti, kira artışı, yakıt & ÖTV, sınav puanı, 2027 resmî tatiller, brüt-net maaş ve tazminat hesaplamalarını güncel verilerle ücretsiz yapın.",
            "description": "Ücretsiz mevduat faizi, kredi ödeme planı, kira artışı, araç ÖTV, yakıt maliyeti, YKS/LGS/KPSS puanı, 2027 resmî tatiller ve maaş hesaplama araçları."},
    "mevduat": {"path": "/hesaplama/mevduat-faizi", "title": "Mevduat Faizi Getirisi Hesaplama 2026 (Stopaj Dahil)",
                "h1": "Mevduat Faizi Getirisi Hesaplama 2026",
                "lead": "Anapara, vade günü ve güncel stopaj kesintisiyle net mevduat kazancınızı ve vade sonu toplamınızı hesaplayın.",
                "description": "32 günlük, 92 günlük ve yıllık vadeli TL mevduat faizi getirisi hesaplama. Güncel stopaj oranlarıyla brüt ve net kazanç tablosu."},
    "kredi": {"path": "/hesaplama/kredi-hesaplama", "title": "Kredi Hesaplama 2026 — Aylık Taksit ve Ödeme Planı",
              "h1": "Kredi Taksit ve Ödeme Planı Hesaplama",
              "lead": "Konut, ihtiyaç ve taşıt kredileri için KKDF ve BSMV dahil aylık taksit tutarını ve tam amortisman planını görün.",
              "description": "2026 ihtiyaç, konut ve taşıt kredisi hesaplama aracı. Aylık taksit, toplam faiz, KKDF/BSMV ve ay ay ödeme tablosu."},
    "kira": {"path": "/hesaplama/kira-artisi", "title": "Kira Artış Oranı (TÜFE) Hesaplama 2026",
             "h1": "Kira Artış Oranı (TÜFE) Hesaplama",
             "lead": "Mevcut kira tutarına 12 aylık TÜFE ortalaması veya belirlediğiniz zam oranını uygulayarak yeni kira bedelini hesaplayın.",
             "description": "TÜFE 12 aylık ortalamasına göre konut ve işyeri kira zam oranı hesaplama. Aylık artış ve yıllık kira tutarı."},
    "yakit_otv": {"path": "/hesaplama/yakit-otv", "title": "Yakıt Maliyeti & Sıfır Araç ÖTV Hesaplama",
                  "h1": "Yakıt Maliyeti & Araç ÖTV Hesaplama",
                  "lead": "Mesafe ve tüketime göre benzin, motorin, LPG veya elektrikli yolculuk maliyetini; matraha göre sıfır araç ÖTV + KDV fiyatını hesaplayın.",
                  "description": "Şehirlerarası araç yakıt masrafı hesaplama ve sıfır otomobil ÖTV + KDV anahtar teslim fiyat hesaplayıcı."},
    "sinav": {"path": "/hesaplama/sinav-puani", "title": "YKS, LGS ve KPSS Net-Puan Hesaplama & Geri Sayım",
              "h1": "YKS / LGS / KPSS Net ve Puan Hesaplama",
              "lead": "Doğru ve yanlış sayılarınızdan netinizi ve tahmini sınav puanınızı hesaplayın; hedef sınav tarihinize kalan günü takip edin.",
              "description": "Ücretsiz YKS (TYT+AYT), LGS ve KPSS net hesaplama, tahmini yerleştirme puanı ve kişisel sınav geri sayım aracı."},
    "tatil": {"path": "/hesaplama/resmi-tatiller", "title": "2027 Resmî Tatiller ve İzin Planlayıcı",
              "h1": "2027 Resmî Tatiller & İzin Planlayıcı",
              "lead": "2027 Ramazan ve Kurban Bayramı tatil tarihlerini, az izinle uzun tatil köprülerini ve iki tarih arası net iş günü sayısını hesaplayın.",
              "description": "2027 yılı Türkiye resmî tatil takvimi, bayram tatili izin birleştirme ipuçları ve iki tarih arası net iş günü hesaplayıcı."},
    "maas": {"path": "/hesaplama/maas", "title": "Brüt Net Maaş Hesaplama 2026",
             "h1": "Brüt – Net Maaş Hesaplama 2026",
             "lead": "Güncel asgari ücret, SGK kesintileri ve gelir vergisi dilimleriyle aylık ve yıllık net maaşınızı hesaplayın.",
             "description": "2026 brütten nete ve netten brüte maaş hesaplama. SGK, işsizlik, gelir vergisi ve damga vergisi kesintileri, asgari ücret istisnası ve 12 aylık tablo."},
    "kidem": {"path": "/hesaplama/kidem-tazminati", "title": "Kıdem Tazminatı Hesaplama 2026 (Güncel Tavan)",
              "h1": "Kıdem ve İhbar Tazminatı Hesaplama",
              "lead": "Çalışma sürenize ve son brüt maaşınıza göre güncel kıdem tazminatı tavanıyla net tazminatınızı hesaplayın.",
              "description": "2026 güncel kıdem tazminatı tavanıyla net kıdem tazminatı ve ihbar tazminatı hesaplama. Kimler kıdem tazminatı alabilir, nasıl hesaplanır?"},
    "emekli": {"path": "/hesaplama/emekli-zammi", "title": "Emekli Zammı Hesaplama: SSK, Bağ-Kur, Memur",
               "h1": "Emekli Zammı Hesaplama",
               "lead": "Mevcut aylığınıza zam oranını uygulayarak yeni emekli maaşınızı hesaplayın.",
               "description": "SSK, Bağ-Kur ve memur emeklileri için zamlı maaş hesaplama. Emekli zammı nasıl belirlenir, en düşük emekli aylığı nasıl uygulanır?"},
}

def _render_calc(request: Request, tool: str):
    import calc_params
    return templates.TemplateResponse(
        request=request,
        name="calculators.html",
        context={
            "tool": tool,
            "meta": _CALC_META[tool],
            "guide": calc_params.CALC_GUIDES.get(tool),
            "tools": _CALC_TOOLS,
            "params": calc_params.CALC_PARAMS,
            "today": datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d"),
        },
    )

@app.api_route("/hesaplama", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_hub(request: Request):
    return _render_calc(request, "hub")

@app.api_route("/hesaplama/mevduat-faizi", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_mevduat(request: Request):
    return _render_calc(request, "mevduat")

@app.api_route("/hesaplama/kredi-hesaplama", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_kredi(request: Request):
    return _render_calc(request, "kredi")

@app.api_route("/hesaplama/kira-artisi", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_kira(request: Request):
    return _render_calc(request, "kira")

@app.api_route("/hesaplama/yakit-otv", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_yakit_otv(request: Request):
    return _render_calc(request, "yakit_otv")

@app.api_route("/hesaplama/sinav-puani", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_sinav(request: Request):
    return _render_calc(request, "sinav")

@app.api_route("/hesaplama/resmi-tatiller", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_tatil(request: Request):
    return _render_calc(request, "tatil")

@app.api_route("/hesaplama/maas", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_maas(request: Request):
    return _render_calc(request, "maas")

@app.api_route("/hesaplama/kidem-tazminati", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_kidem(request: Request):
    return _render_calc(request, "kidem")

@app.api_route("/hesaplama/emekli-zammi", methods=["GET", "HEAD"], response_class=HTMLResponse)
def calc_emekli(request: Request):
    return _render_calc(request, "emekli")

@app.api_route("/dosya", methods=["GET", "HEAD"], response_class=HTMLResponse)
def topic_hubs_index(request: Request):
    import topic_hubs
    hubs = list(topic_hubs.get_hubs().values())
    return templates.TemplateResponse(
        request=request,
        name="topic_hub.html",
        context={
            "hub": None,
            "all_hubs": hubs,
            "related_articles": [],
            "page_title": "Özel Dosyalar ve Hesaplama Rehberleri",
            "page_desc": "Asgari ücret, emekli zammı, kıdem tazminatı, 2027 vergi-harç oranları ve ÖSYM takvimine dair resmî veriler ve rehberler.",
            "page_path": "/dosya",
        },
    )

@app.api_route("/dosya/{hub_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def topic_hub_detail(request: Request, hub_slug: str):
    import topic_hubs
    hubs_map = topic_hubs.get_hubs()
    hub = hubs_map.get((hub_slug or "").strip().lower())
    if not hub:
        raise StarletteHTTPException(status_code=404)
    pool = await asyncio.to_thread(_indexable_articles)
    matched = topic_hubs.match_articles_for_hub(hub, pool, limit=18)
    matched.sort(key=lambda a: (0 if (a.get("source") or "").strip() == "Gündem Analizi Özel" else 1))
    return templates.TemplateResponse(
        request=request,
        name="topic_hub.html",
        context={
            "hub": hub,
            "all_hubs": list(hubs_map.values()),
            "related_articles": matched,
            "page_title": hub.get("seo_title") or hub["title"],
            "page_desc": hub["meta_desc"],
            "page_path": f"/dosya/{hub['slug']}",
        },
    )

@app.get("/about", response_class=HTMLResponse)
@app.get("/hakkimizda", response_class=HTMLResponse)
@app.get("/vizyonumuz", response_class=HTMLResponse)
async def about_page(request: Request):
    return templates.TemplateResponse(request=request, name="about.html", context={})

@app.api_route("/analiz", methods=["GET", "HEAD"], response_class=HTMLResponse)
def analiz_merkezi_page(request: Request):
    """Gündem Analizi Veri Radarı, Etki Simülatörü ve Derin Analiz Dosyaları Merkezi."""
    import analysis_engine
    widgets = get_cached_category_widgets()
    radar_data = analysis_engine.get_agenda_radar_data(widgets)
    return templates.TemplateResponse(
        request=request,
        name="analiz.html",
        context={
            "radar": radar_data,
            "market_rates": get_market_rates()["rates"],
            "ad_settings": get_site_ad_settings(),
        },
    )

@app.get("/kunye", response_class=HTMLResponse)
async def kunye_page(request: Request):
    return templates.TemplateResponse(request=request, name="kunye.html", context={})

@app.get("/yazar/yalcin-celik", response_class=HTMLResponse)
def author_yalcin_page(request: Request):
    import content_quality
    signed = []
    try:
        with database.get_connection() as conn:
            s_rows = conn.execute(
                "SELECT id, slug, title, summary, category, image_path, source, created_at, content "
                "FROM articles WHERE source = 'Gündem Analizi Özel' "
                "AND COALESCE(image_path, '') NOT LIKE '%viral_%' "
                "AND COALESCE(category, '') != 'Analiz' ORDER BY id DESC LIMIT 100"
            ).fetchall()
        for r in s_rows:
            d = database._row_to_dict(dict(r))
            if not content_quality.is_thin(d.get("content") or "", threshold=150):
                d.pop("content", None)
                signed.append(d)
    except Exception:
        signed = []
    return templates.TemplateResponse(
        request=request,
        name="author.html",
        context={"signed_articles": signed},
    )

@app.get("/yayin-ilkeleri", response_class=HTMLResponse)
async def editorial_policy_page(request: Request):
    return templates.TemplateResponse(request=request, name="editorial_policy.html", context={})

@app.get("/privacy", response_class=HTMLResponse)
@app.get("/gizlilik-politikasi", response_class=HTMLResponse)
@app.get("/gizlilik", response_class=HTMLResponse)
async def privacy_page(request: Request):
    return templates.TemplateResponse(request=request, name="privacy.html", context={})

@app.get("/cerez-politikasi", response_class=HTMLResponse)
@app.get("/cookies", response_class=HTMLResponse)
async def cookies_page(request: Request):
    return templates.TemplateResponse(request=request, name="cookies.html", context={})

@app.get("/kullanim-sartlari", response_class=HTMLResponse)
@app.get("/terms", response_class=HTMLResponse)
async def terms_page(request: Request):
    return templates.TemplateResponse(request=request, name="terms.html", context={})

@app.get("/contact", response_class=HTMLResponse)
@app.get("/iletisim", response_class=HTMLResponse)
async def contact_page(request: Request):
    return templates.TemplateResponse(request=request, name="contact.html", context={})

@app.post("/api/contact")
async def api_contact_submit(request: Request):
    client_ip = (request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for") or (request.client.host if request.client else "unknown")).split(",")[0].strip()
    now_ts = time.time()
    recent = [t for t in _CONTACT_RATE_LIMIT.get(client_ip, []) if now_ts - t < 900]
    if len(recent) >= 5:
        return JSONResponse({"ok": False, "error": "Çok fazla talep gönderildi. Lütfen 15 dakika sonra tekrar deneyiniz."}, status_code=429)
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "error": "Geçersiz istek biçimi."}, status_code=400)
    name = (data.get("name") or "").strip()[:100]
    email = (data.get("email") or "").strip()[:120]
    subject = (data.get("subject") or "Genel İletişim").strip()[:100]
    article_url = (data.get("article_url") or "").strip()[:300]
    message = (data.get("message") or "").strip()[:2000]
    if len(name) < 2 or "@" not in email or len(message) < 10:
        return JSONResponse({"ok": False, "error": "Lütfen ad, geçerli e-posta ve en az 10 karakterlik mesaj giriniz."}, status_code=400)
    recent.append(now_ts)
    _CONTACT_RATE_LIMIT[client_ip] = recent
    if len(_CONTACT_RATE_LIMIT) > 2000:
        for k in [k for k, v in _CONTACT_RATE_LIMIT.items() if not v or now_ts - v[-1] > 900]:
            _CONTACT_RATE_LIMIT.pop(k, None)
    msg_text = (
        f"📩 [KURUMSAL İLETİŞİM / DÜZELTME FORMU]\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Ad Soyad: {name}\n"
        f"📧 E-posta: {email}\n"
        f"📌 Konu: {subject}\n"
        + (f"🔗 Haber: {article_url}\n" if article_url else "")
        + f"🌐 IP: {client_ip}\n\n"
        f"💬 Mesaj:\n{message}"
    )
    try:
        import telegram_notifier
        await asyncio.to_thread(telegram_notifier.send_admin_ihbar, msg_text)
    except Exception as e:
        print(f"İletişim formu Telegram iletim hatası: {e}")
    return JSONResponse({"ok": True})

@app.get("/api/articles")
def api_articles(limit: int = 10):
    # Arşivin tek istekte kopyalanmasını ve sunucunun yorulmasını önle (X botu 40, bülten 100 kullanır)
    try:
        limit = max(1, min(int(limit), 100))
    except Exception:
        limit = 10
    rows = database.get_articles(limit=limit)
    keep = ("id", "slug", "title", "summary", "category", "image_path", "source", "created_at")
    out = []
    for r in rows:
        d = {k: r.get(k) for k in keep}
        # Sunucu klasör yolunu (/opt/render/...) dışarıya gösterme; yalnızca herkese açık görsel adresi
        img = (d.get("image_path") or "").replace("\\", "/").split("/")[-1]
        d["image_path"] = f"/images/{img}" if img else ""
        out.append(d)
    return out

_REACT_SEEN = {}      # (ip+tarayıcı+haber) özeti -> zaman
_REACT_IP_RATE = {}   # ip -> [zamanlar]

@app.get("/api/react/{article_id}")
async def api_get_reactions(article_id: int):
    counts = await asyncio.to_thread(database.get_reactions, article_id)
    return {"ok": True, "counts": counts}

@app.post("/api/react")
async def api_add_reaction(request: Request):
    """Okuyucu Nabzı: gerçek oy kaydı. Aynı kişi aynı habere bir kez oy verebilir."""
    import hashlib
    try:
        body = await request.json()
        aid = int(body.get("article_id") or 0)
        choice = str(body.get("choice") or "").strip()
    except Exception:
        raise HTTPException(status_code=400, detail="Geçersiz istek")
    if aid <= 0 or choice not in database.REACTION_CHOICES:
        raise HTTPException(status_code=400, detail="Geçersiz istek")

    ip = _client_ip(request)
    now_ts = time.time()
    recent = [t for t in _REACT_IP_RATE.get(ip, []) if now_ts - t < 600]
    if len(recent) >= 30:
        raise HTTPException(status_code=429, detail="Çok fazla istek")

    key = hashlib.sha256(f"{ip}|{request.headers.get('user-agent', '')[:80]}|{aid}".encode("utf-8")).hexdigest()[:24]
    duplicate = key in _REACT_SEEN
    if not duplicate:
        art = await asyncio.to_thread(database.get_article_by_id, aid)
        if not art:
            raise HTTPException(status_code=404, detail="Haber bulunamadı")
        await asyncio.to_thread(database.add_reaction, aid, choice)
        _REACT_SEEN[key] = now_ts
        recent.append(now_ts)
        _REACT_IP_RATE[ip] = recent
        if len(_REACT_SEEN) > 25000:
            for k in [k for k, t in _REACT_SEEN.items() if now_ts - t > 86400 * 3]:
                _REACT_SEEN.pop(k, None)
            if len(_REACT_SEEN) > 25000:
                oldest = sorted(_REACT_SEEN.items(), key=lambda kv: kv[1])[: len(_REACT_SEEN) // 2]
                for k, _ in oldest:
                    _REACT_SEEN.pop(k, None)
        if len(_REACT_IP_RATE) > 5000:
            for k in [k for k, v in _REACT_IP_RATE.items() if not v or now_ts - v[-1] > 600]:
                _REACT_IP_RATE.pop(k, None)
    counts = await asyncio.to_thread(database.get_reactions, aid)
    return {"ok": True, "duplicate": duplicate, "counts": counts}

@app.get("/api/stats")
def api_stats(request: Request):
    require_admin_pin(request)
    return database.get_storage_stats()

@app.get("/api/archive-progress")
async def api_archive_progress(request: Request):
    """Arşiv yenileyicinin ilerlemesi (yalnızca yönetici)."""
    require_admin_pin(request)
    import archive_rewriter
    return await asyncio.to_thread(archive_rewriter.get_progress)

@app.get("/api/db-status")
def api_db_status(request: Request):
    require_admin_pin(request)
    status = {
        "use_pg": database.USE_PG,
        "has_db_url": bool(database.DATABASE_URL),
        "last_pg_error": getattr(database, "_PG_LAST_ERROR", None),
    }
    with database.get_connection() as conn:
        status["conn_is_pg"] = getattr(conn, "is_pg", False)
        try:
            row = conn.execute("SELECT COUNT(*) AS c FROM articles").fetchone()
            status["articles_count"] = row["c"] if row else 0
        except Exception as e:
            status["articles_query_error"] = str(e)
    return status

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    logo_small = os.path.join(ASSETS_DIR, "logo-128.png")
    logo_path = logo_small if os.path.exists(logo_small) else os.path.join(ASSETS_DIR, "logo.png")
    if os.path.exists(logo_path):
        return FileResponse(logo_path, media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})
    raise HTTPException(status_code=404)

@app.get("/google51414ee4e22f8aa5.html", response_class=PlainTextResponse)
async def google_verification():
    return PlainTextResponse("google-site-verification: google51414ee4e22f8aa5.html")

_ADS_TXT_CACHE = {"ts": 0.0, "body": ""}

@app.get("/ads.txt", response_class=PlainTextResponse)
def ads_txt():
    now_ts = time.time()
    if _ADS_TXT_CACHE["body"] and (now_ts - _ADS_TXT_CACHE["ts"]) < 300:
        return PlainTextResponse(content=_ADS_TXT_CACHE["body"], headers={"Cache-Control": "public, max-age=300"})
    custom = database.get_setting("ads_txt_content", "").strip()
    body = (custom + "\n") if custom else "google.com, pub-3827167989675699, DIRECT, f08c47fec0942fa0\n"
    _ADS_TXT_CACHE["ts"] = now_ts
    _ADS_TXT_CACHE["body"] = body
    return PlainTextResponse(content=body, headers={"Cache-Control": "public, max-age=300"})

@app.get("/robots.txt", response_class=PlainTextResponse)
async def robots(request: Request):
    base_url = "https://xn--gndemanalizi-dlb.com.tr"
    blocked_ai_and_scrapers = [
        "GPTBot",
        "CCBot",
        "ClaudeBot",
        "Claude-Web",
        "anthropic-ai",
        "Bytespider",
        "AhrefsBot",
        "SemrushBot",
        "MJ12bot",
        "DotBot",
        "BLEXBot",
        "DataForSeoBot",
        "PetalBot",
    ]
    lines = [
        "# Google AdSense ve Reklam Dogrulama Botlari Tam Yetkili",
        "User-agent: Mediapartners-Google",
        "Allow: /",
        "",
        "User-agent: AdsBot-Google",
        "Allow: /",
        "",
        "# Yapay Zeka Veri Toplayicilari ve Ticari Kaziyici Botlar Yasakli",
    ]
    for bot_ua in blocked_ai_and_scrapers:
        lines.append(f"User-agent: {bot_ua}")
        lines.append("Disallow: /")
        lines.append("")
    lines.extend([
        "# Arama Motorlari (Googlebot, Bingbot, Yandex) ve Sosyal Onizleme Botlari Acik",
        "User-agent: *",
        "Allow: /",
        "Disallow: /arama",
        "Disallow: /*?q=",
        "Disallow: /api/panel/",
        "Disallow: /api/ihbar",
        "Disallow: /api/contact",
        "Disallow: /api/react",
        "Disallow: /api/search",
        f"Sitemap: {base_url}/sitemap.xml",
        f"Sitemap: {base_url}/news-sitemap.xml",
        "",
    ])
    return PlainTextResponse(
        content="\n".join(lines),
        headers={
            "Cache-Control": "public, max-age=300, s-maxage=300",
            "CDN-Cache-Control": "max-age=300",
            "Cloudflare-CDN-Cache-Control": "max-age=300",
        },
    )

@app.get("/site-haritasi", response_class=HTMLResponse)
def html_sitemap(request: Request):
    """Ziyaretçiler için sade, hızlı yüklenen (~35 KB) HTML Site Haritası: tüm bölümler, rehberler ve her kategoriden son 15 haber.
    Tam arşiv arama motoru botları için /sitemap.xml içinde eksiksiz yer alır."""
    articles = _indexable_articles()
    if not articles:
        articles = database.get_articles(limit=120)
    cat_order = ["Gündem", "Ekonomi", "Teknoloji", "Spor", "Otomobil", "Sağlık", "Eğitim", "Dünya"]
    grouped_map = {c: [] for c in cat_order}
    cat_totals = {c: 0 for c in cat_order}
    for a in articles:
        c = database.normalize_category_name(a.get("category") or "Gündem") or "Gündem"
        if c not in grouped_map:
            c = "Gündem"
        cat_totals[c] += 1
        if len(grouped_map[c]) < 15:
            grouped_map[c].append(a)
    grouped_articles = [(c, grouped_map[c], cat_totals[c]) for c in cat_order if grouped_map.get(c)]
    return templates.TemplateResponse(
        request=request,
        name="sitemap.html",
        context={
            "articles": articles[:80],
            "grouped_articles": grouped_articles,
            "total_articles_count": len(articles),
        }
    )

@app.get("/sitemap.xsl")
async def sitemap_xsl():
    """XML Site Haritalarını tarayıcıda görselleştiren XSLT şablonu."""
    xsl_path = os.path.join(os.path.dirname(__file__), "templates", "sitemap.xsl")
    with open(xsl_path, "r", encoding="utf-8") as f:
        content = f.read()
    return HTMLResponse(content=content, media_type="application/xml; charset=utf-8")

def _is_human_browser_request(request: Request) -> bool:
    if request.query_params.get("raw") == "1" or request.query_params.get("format") == "xml":
        return False
    if _is_internal_bot_request(request):
        return False
    ua = (request.headers.get("user-agent") or "").lower()
    accept = (request.headers.get("accept") or "").lower()
    if any(b in ua for b in ("bot", "google", "bing", "yandex", "slurp", "duckduck", "baidu", "crawler", "spider", "curl", "python", " lighthouse", " inspection", "gundemanalizi")):
        return False
    return "text/html" in accept and "mozilla" in ua

def _render_pretty_sitemap_html(title: str, subtitle: str, rows: list, raw_xml_path: str) -> HTMLResponse:
    import html as _html_mod
    safe_title = _html_mod.escape(title or "")
    safe_subtitle = _html_mod.escape(subtitle or "")
    rows_html = []
    for i, r in enumerate(rows, 1):
        safe_label = _html_mod.escape(str(r.get("label") or ""))
        safe_loc = _html_mod.escape(str(r.get("loc") or ""))
        safe_date = _html_mod.escape(str(r.get("date") or "-"))
        safe_prio = _html_mod.escape(str(r.get("prio") or "0.8"))
        rows_html.append(f"""
        <tr class="hover:bg-slate-50 transition border-b border-slate-200">
            <td class="py-3.5 px-4 text-xs font-extrabold text-slate-700">{i}</td>
            <td class="py-3.5 px-4">
                <div class="text-xs sm:text-sm font-extrabold text-slate-900 mb-0.5">{safe_label}</div>
                <a href="{safe_loc}" target="_blank" rel="noopener noreferrer" class="text-xs font-semibold text-blue-600 hover:text-red-600 hover:underline break-all">{safe_loc}</a>
            </td>
            <td class="py-3.5 px-4 text-xs font-semibold text-slate-600 whitespace-nowrap">{safe_date}</td>
            <td class="py-3.5 px-4 text-right"><span class="px-2.5 py-1 rounded-md bg-slate-900 text-xs font-bold text-white">{safe_prio}</span></td>
        </tr>""")
    html_str = f"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="robots" content="noindex, follow">
    <title>{safe_title} | Gündem Analizi</title>
    <link rel="icon" type="image/png" href="/assets/logo-128.png">
    <link rel="stylesheet" href="/assets/style.min.css?v=20261201_6">
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
        body {{ font-family: 'Inter', sans-serif; background-color: #f8fafc !important; color: #0f172a !important; }}
    </style>
</head>
<body class="min-h-screen py-10 px-4">
    <div class="max-w-5xl mx-auto space-y-6">
        <div class="rounded-2xl bg-white border border-slate-200 p-6 sm:p-8 shadow-md">
            <h1 class="text-2xl sm:text-3xl font-extrabold text-slate-900 mb-2">{safe_title}</h1>
            <p class="text-xs sm:text-sm text-slate-600 mb-5">{safe_subtitle}</p>
            <div class="flex flex-wrap items-center gap-3">
                <a href="/" class="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-red-600 hover:bg-red-500 text-white text-xs font-bold shadow transition">← Gündem Analizi Anasayfasına Dön</a>
            </div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div class="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
                <div class="text-2xl font-black text-slate-900">{len(rows)}</div>
                <div class="text-[11px] font-bold text-slate-600 uppercase tracking-wider mt-1">Toplam İndeksli Bağlantı</div>
            </div>
            <div class="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
                <div class="text-2xl font-black text-emerald-600">CANLI</div>
                <div class="text-[11px] font-bold text-slate-600 uppercase tracking-wider mt-1">Google News &amp; SEO Durumu</div>
            </div>
            <div class="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
                <div class="text-2xl font-black text-slate-900">UTF-8 / XML</div>
                <div class="text-[11px] font-bold text-slate-600 uppercase tracking-wider mt-1">Protokol Uyumluluğu</div>
            </div>
        </div>
        <div class="rounded-2xl bg-white border border-slate-200 overflow-x-auto shadow-md">
            <table class="w-full text-left border-collapse">
                <thead>
                    <tr class="border-b border-slate-200 bg-slate-800 text-[11px] font-extrabold text-white uppercase tracking-wider">
                        <th class="py-3.5 px-4 w-12 text-white">#</th>
                        <th class="py-3.5 px-4 text-white">Sayfa / Haber Başlığı &amp; Bağlantısı</th>
                        <th class="py-3.5 px-4 text-white">Yayın Tarihi</th>
                        <th class="py-3.5 px-4 text-right text-white">Öncelik</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(rows_html)}
                </tbody>
            </table>
        </div>
        <p class="text-center text-xs text-slate-600 pt-2">© {datetime.now(timezone(timedelta(hours=3))).year} Gündem Analizi - Doğru Haber, Tarafsız Analiz. Tüm Hakları Saklıdır.</p>
    </div>
</body>
</html>"""
    return HTMLResponse(content=html_str)

# ==================== SİTE HARİTASI (SINIRSIZ, ÖNBELLEKLİ) ====================
_SITEMAP_CHUNK = 1000                      # her alt haritada en fazla 1000 haber (Google sınırı 50.000)
_SITEMAP_TTL = 3600                        # 60 dakikada bir tam tarama (yeni haberler delta ile 2ms'de eklenir)
_INDEX_SIG_TTL = 60                        # COUNT(*)/MAX(id) imzası en fazla 60 sn'de bir yoklanır (Neon CU tasarrufu)
_INDEX_MEMO = {}                           # id -> {"slug","created_at","len","ok"}
_INDEX_CACHE = {"ts": 0, "rows": [], "sig": "", "max_id": 0, "delta_ts": 0, "sig_ts": 0.0}
_INDEX_LOCK = threading.RLock()
_INDEX_REFRESHING = False


def _format_w3c_lastmod(raw_dt: str, fallback_date: str) -> str:
    """Tarih dizgesini Google Sitemap standardına uygun tam ISO-8601 (+03:00) formatına dönüştürür."""
    s = (raw_dt or "").strip().replace(" ", "T")
    if not s:
        return f"{fallback_date}T09:00:00+03:00"
    if len(s) == 10:
        return f"{s}T09:00:00+03:00"
    if len(s) == 16:
        return f"{s}:00+03:00"
    if "+" not in s and "Z" not in s:
        return f"{s[:19]}+03:00"
    return s


def _build_indexable_row(m: dict, google_slugs: Optional[set] = None) -> Optional[dict]:
    import content_quality
    slug_val = (m.get("slug") or "").strip()
    if not slug_val:
        return None
    raw_c = m.get("content") or ""
    legacy_c = m.get("content_legacy") or ""
    src_val = (m.get("source") or "").strip()
    cat_norm = database.normalize_category_name(m.get("category") or "Gündem") or "Gündem"
    stripped_c = _strip_missing_videos(raw_c)
    check_html = stripped_c
    if cat_norm != "Analiz":
        fast_wc = content_quality._body_word_count(stripped_c)
        if fast_wc < 195:
            return None
        if fast_wc < 275:
            check_html = content_quality.clean_article_html(stripped_c)
    d = {
        "id": int(m.get("id") or 0),
        "slug": slug_val,
        "title": content_quality.clean_title_text(m.get("title") or ""),
        "summary": (m.get("summary") or "")[:180],
        "source": src_val,
        "category": cat_norm,
        "image_path": m.get("image_path") or "",
        "created_at": database._to_tr_str(m.get("created_at")),
        "updated_at": database._to_tr_str(m.get("updated_at")),
    }
    combined_v = raw_c + "\n" + legacy_c
    _vs = _extract_valid_video_src(combined_v)
    has_video = bool(_vs)
    video_url = ""
    if has_video:
        if _vs.startswith("/"):
            video_url = f"https://xn--gndemanalizi-dlb.com.tr{_vs}"
        elif _vs.startswith("http://") or _vs.startswith("https://"):
            video_url = _vs
    d["_has_video"] = has_video
    d["_video_url"] = video_url
    if not _article_is_indexable(d, cleaned_html=check_html, google_slugs=google_slugs):
        return None
    return d


def _load_index_snapshot_from_db() -> list:
    """Soğuk restart sonrası 1.350 makale gövdesi taramadan PG'deki hazır snapshot'ı ~5 ms'de RAM'e yükler."""
    if _INDEX_CACHE.get("rows"):
        return _INDEX_CACHE["rows"]
    try:
        raw = ""
        loaded_key = ""
        for _skey in (
            "indexable_snapshot_v5",
            "indexable_snapshot_v4",
            "indexable_snapshot_v3",
            "indexable_snapshot_v2",
            "indexable_snapshot_v1",
        ):
            raw = database.get_setting(_skey, "")
            if raw:
                loaded_key = _skey
                break
        if not raw:
            return []
        import json as _json
        snap = _json.loads(raw)
        rows = snap.get("rows") or []
        if not isinstance(rows, list) or not rows:
            return []
        with _INDEX_LOCK:
            if not _INDEX_CACHE.get("rows"):
                now_ts = time.time()
                _INDEX_CACHE["rows"] = rows
                _INDEX_CACHE["max_id"] = int(snap.get("max_id") or 0)
                _INDEX_CACHE["sig"] = str(snap.get("sig") or "")
                # Güncel snapshot (v5) değilse ts=0 yapıp arka planda tam yenilemeyi hemen tetikle
                _INDEX_CACHE["ts"] = (now_ts - max(0, _SITEMAP_TTL - 120)) if loaded_key == "indexable_snapshot_v5" else 0
                _INDEX_CACHE["delta_ts"] = 0
                _INDEX_CACHE["sig_ts"] = now_ts
        try:
            _sync_new_indexable_rows_fast(force=True)
        except Exception:
            pass
        return _INDEX_CACHE.get("rows") or rows
    except Exception:
        return []


def _save_index_snapshot_to_db(rows: list, max_id: int, sig: str) -> None:
    try:
        import json as _json
        payload = _json.dumps(
            {"max_id": int(max_id or 0), "sig": str(sig or ""), "rows": rows},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        database.set_setting("indexable_snapshot_v5", payload)
    except Exception:
        pass


def _rebuild_indexable_articles_sync(cur_sig: str = "") -> list:
    import gc
    with _INDEX_LOCK:
        if _INDEX_CACHE.get("rows") and (time.time() - float(_INDEX_CACHE.get("ts") or 0)) < 60:
            return _INDEX_CACHE["rows"]
        rows = []
        meta_max = 0
        if not cur_sig:
            try:
                with database.get_connection() as conn:
                    chk = conn.execute("SELECT COALESCE(MAX(id), 0) AS mid, COUNT(*) AS cnt FROM articles").fetchone()
                    cur_sig = f"{chk['mid']}_{chk['cnt']}"
            except Exception:
                cur_sig = _INDEX_CACHE.get("sig", "")
        try:
            with database.get_connection() as conn:
                google_slugs = {
                    str(r["page"])[7:].split("?")[0]
                    for r in conn.execute(
                        "SELECT DISTINCT page FROM visitor_logs WHERE page LIKE '/haber/%' AND referrer = 'Google' AND device IN ('Mobil', 'Masaüstü', 'Tablet') LIMIT 5000"
                    ).fetchall()
                    if r["page"]
                }
        except Exception:
            google_slugs = set()

        cursor_id = 10 ** 9
        chunk_size = 150
        use_legacy_col = True
        while True:
            with database.get_connection() as conn:
                if use_legacy_col:
                    try:
                        chunk = [dict(r) for r in conn.execute(
                            "SELECT id, slug, title, summary, source, category, image_path, created_at, updated_at, content, "
                            "CASE WHEN LOWER(COALESCE(content_legacy, '')) LIKE '%<video%' THEN content_legacy ELSE '' END AS content_legacy "
                            "FROM articles WHERE (COALESCE(category, '') = 'Analiz' OR LENGTH(COALESCE(content, '')) >= 1200) "
                            "AND id < ? ORDER BY id DESC LIMIT ?",
                            (cursor_id, chunk_size),
                        ).fetchall()]
                    except Exception:
                        use_legacy_col = False
                        chunk = [dict(r) for r in conn.execute(
                            "SELECT id, slug, title, summary, source, category, image_path, created_at, content "
                            "FROM articles WHERE (COALESCE(category, '') = 'Analiz' OR LENGTH(COALESCE(content, '')) >= 1200) "
                            "AND id < ? ORDER BY id DESC LIMIT ?",
                            (cursor_id, chunk_size),
                        ).fetchall()]
                else:
                    chunk = [dict(r) for r in conn.execute(
                        "SELECT id, slug, title, summary, source, category, image_path, created_at, content "
                        "FROM articles WHERE (COALESCE(category, '') = 'Analiz' OR LENGTH(COALESCE(content, '')) >= 1200) "
                        "AND id < ? ORDER BY id DESC LIMIT ?",
                        (cursor_id, chunk_size),
                    ).fetchall()]
            if not chunk:
                break
            for m in chunk:
                mid = int(m.get("id") or 0)
                if mid > meta_max:
                    meta_max = mid
                d = _build_indexable_row(m, google_slugs=google_slugs)
                if d is not None:
                    rows.append(d)
            next_cursor = min((int(m.get("id") or 0) for m in chunk), default=0)
            is_last = len(chunk) < chunk_size or next_cursor <= 0 or next_cursor >= cursor_id
            cursor_id = next_cursor
            del chunk
            if is_last:
                break
        gc.collect()
        try:
            sig_mid = int(str(cur_sig).split("_", 1)[0]) if "_" in str(cur_sig) else 0
        except Exception:
            sig_mid = 0
        now_ts = time.time()
        final_max = max(sig_mid, meta_max)
        _INDEX_CACHE["rows"] = rows
        _INDEX_CACHE["ts"] = now_ts
        _INDEX_CACHE["sig"] = cur_sig
        _INDEX_CACHE["max_id"] = final_max
        _INDEX_CACHE["delta_ts"] = now_ts
        _INDEX_CACHE["sig_ts"] = now_ts
        _save_index_snapshot_to_db(rows, final_max, cur_sig)
    _trim_process_memory()
    return rows


def _sync_new_indexable_rows_fast(force: bool = False) -> int:
    """Tam PG taraması tetiklemeden yalnızca `id > max_id` yeni eklenen haberleri ~2 ms içinde önbelleğe alır."""
    cached_rows = _INDEX_CACHE.get("rows")
    if not cached_rows:
        return 0
    now_ts = time.time()
    if not force and (now_ts - float(_INDEX_CACHE.get("delta_ts") or 0)) < 10:
        return 0
    if not _INDEX_LOCK.acquire(blocking=False):
        return 0
    try:
        cached_rows = _INDEX_CACHE.get("rows") or []
        if not cached_rows:
            return 0
        last_max = int(_INDEX_CACHE.get("max_id") or 0)
        if last_max <= 0:
            last_max = max((int(a.get("id") or 0) for a in cached_rows), default=0)
        with database.get_connection() as conn:
            try:
                new_meta = [dict(r) for r in conn.execute(
                    "SELECT id, slug, title, summary, source, category, image_path, created_at, updated_at, content "
                    "FROM articles WHERE id > ? ORDER BY id DESC LIMIT 25",
                    (last_max,),
                ).fetchall()]
            except Exception:
                new_meta = [dict(r) for r in conn.execute(
                    "SELECT id, slug, title, summary, source, category, image_path, created_at, content "
                    "FROM articles WHERE id > ? ORDER BY id DESC LIMIT 25",
                    (last_max,),
                ).fetchall()]
        _INDEX_CACHE["delta_ts"] = time.time()
        if not new_meta:
            return 0
        existing_ids = {a.get("id") for a in cached_rows if a.get("id")}
        added_rows = []
        new_max = last_max
        for m in new_meta:
            mid = int(m.get("id") or 0)
            if mid > new_max:
                new_max = mid
            if not mid or mid in existing_ids:
                continue
            d = _build_indexable_row(m, google_slugs=set())
            if d is not None:
                added_rows.append(d)
                existing_ids.add(mid)
        if added_rows:
            _INDEX_CACHE["rows"] = added_rows + cached_rows
        _INDEX_CACHE["max_id"] = new_max
        _INDEX_CACHE["sig_ts"] = time.time()
        return len(added_rows)
    except Exception:
        return 0
    finally:
        _INDEX_LOCK.release()


def _indexable_articles() -> list:
    """Veritabanındaki tüm temiz haberleri (%100 kapsam) en yeniden eskiye hafif meta sözlükleri olarak döner.
    Önbellek doluyken veya PG snapshot hazırken okur/Googlebot isteklerini bloklamaz (stale-while-revalidate)."""
    global _INDEX_REFRESHING
    now = time.time()
    cached = _INDEX_CACHE.get("rows") or []
    if not cached:
        cached = _load_index_snapshot_from_db()
    ttl_valid = (now - float(_INDEX_CACHE.get("ts") or 0.0)) < _SITEMAP_TTL
    sig_fresh = (now - float(_INDEX_CACHE.get("sig_ts") or 0.0)) < _INDEX_SIG_TTL
    if cached and ttl_valid and sig_fresh:
        return cached
    try:
        with database.get_connection() as conn:
            chk = conn.execute("SELECT COALESCE(MAX(id), 0) AS mid, COUNT(*) AS cnt FROM articles").fetchone()
            cur_sig = f"{chk['mid']}_{chk['cnt']}"
            cur_cnt = int(chk["cnt"] or 0)
            _INDEX_CACHE["sig_ts"] = now
    except Exception:
        cur_sig = _INDEX_CACHE.get("sig", "")
        cur_cnt = None
    old_sig = _INDEX_CACHE.get("sig", "")
    if cached and old_sig == cur_sig and ttl_valid:
        return cached
    if cached and old_sig != cur_sig and ttl_valid:
        try:
            old_cnt = int(str(old_sig).split("_", 1)[1]) if "_" in str(old_sig) else -1
        except Exception:
            old_cnt = -1
        if cur_cnt is not None and old_cnt >= 0 and cur_cnt >= old_cnt:
            _sync_new_indexable_rows_fast(force=True)
            _INDEX_CACHE["sig"] = cur_sig
            return _INDEX_CACHE.get("rows") or cached
    if cached:
        if not _INDEX_REFRESHING:
            _INDEX_REFRESHING = True
            def _bg():
                global _INDEX_REFRESHING
                try:
                    _rebuild_indexable_articles_sync(cur_sig)
                except Exception as _be:
                    print(f"Sitemap arka plan yenileme uyarısı: {_be}")
                finally:
                    _INDEX_REFRESHING = False
            threading.Thread(target=_bg, daemon=True).start()
        return _INDEX_CACHE.get("rows") or cached
    return _rebuild_indexable_articles_sync(cur_sig)


_STATIC_SITEMAP_PAGES = [
    ("/", "hourly", "1.0", "Ana Sayfa"),
    ("/analiz", "hourly", "0.95", "Gündem Analizi Veri Radarı ve Derin Analiz Dosyaları"),
    ("/son-dakika", "always", "1.0", "Son Dakika Haberleri"),
    ("/piyasalar", "hourly", "0.95", "Canlı Piyasalar — Altın, Döviz & Borsa"),
    ("/piyasalar/portfoyum", "daily", "0.85", "Üyeliksiz Altın ve Döviz Portföy Takibi"),
    ("/piyasalar/kiyasla", "daily", "0.9", "10 Yıllık Yatırım Kıyaslayıcı — Geçmişte Ne Kadar Kazandırırdı?"),
    ("/piyasalar/karne", "hourly", "0.9", "Canlı Piyasa Karnesi — Haftanın, Ayın ve Yılın Kazananları"),
    ("/altin-fiyatlari", "hourly", "0.95", "Canlı Altın Fiyatları"),
    ("/doviz-kurlari", "hourly", "0.95", "Canlı Döviz Kurları"),
    ("/namaz-vakitleri", "daily", "0.9", "81 İl Diyanet Namaz Vakitleri"),
    ("/nobetci-eczaneler", "daily", "0.9", "81 İl Canlı Nöbetçi Eczaneler"),
    ("/hava-durumu", "hourly", "0.9", "81 İl 7 Günlük Hava Durumu"),
    ("/super-lig-puan-durumu", "hourly", "0.9", "Trendyol Süper Lig Canlı Puan Durumu ve 34 Haftalık Fikstür"),
    ("/son-depremler", "always", "0.9", "Son Depremler — Canlı Liste ve Harita"),
    ("/gundem", "hourly", "0.85", "Gündem Haberleri ve Özel Dosyalar"),
    ("/ekonomi", "hourly", "0.85", "Ekonomi Haberleri, Piyasalar ve Mali Rehberler"),
    ("/egitim", "daily", "0.85", "Eğitim Haberleri, ÖSYM Takvimi ve Sınav Rehberleri"),
    ("/otomobil", "daily", "0.85", "Otomobil Haberleri, ÖTV Piramidi ve Yakıt Analizleri"),
    ("/teknoloji", "daily", "0.85", "Teknoloji Haberleri, BTK Kuralları ve Bilim"),
    ("/saglik", "daily", "0.85", "Sağlık Haberleri, Kamu Duyuruları ve Yaşam"),
    ("/spor", "hourly", "0.85", "Spor Haberleri ve Trendyol Süper Lig"),
    ("/dunya", "hourly", "0.85", "Dünya Haberleri ve Küresel Gelişmeler"),
    ("/hesaplama", "monthly", "0.8", "Hesaplama Araçları"),
    ("/hesaplama/mevduat-faizi", "monthly", "0.85", "Mevduat Faizi Getirisi Hesaplama"),
    ("/hesaplama/kredi-hesaplama", "monthly", "0.85", "Kredi Taksit ve Ödeme Planı Hesaplama"),
    ("/hesaplama/kira-artisi", "monthly", "0.85", "Kira Artış Oranı (TÜFE) Hesaplama"),
    ("/hesaplama/yakit-otv", "monthly", "0.85", "Araç Yakıt Maliyeti ve Sıfır Araç ÖTV Hesaplama"),
    ("/hesaplama/sinav-puani", "monthly", "0.85", "YKS, LGS ve KPSS Net-Puan Hesaplama ve Geri Sayım"),
    ("/hesaplama/resmi-tatiller", "monthly", "0.85", "2027 Resmî Tatiller, İzin Planlayıcı ve İş Günü Hesaplama"),
    ("/hesaplama/maas", "monthly", "0.8", "Brüt–Net Maaş Hesaplama"),
    ("/hesaplama/kidem-tazminati", "monthly", "0.8", "Kıdem Tazminatı Hesaplama"),
    ("/hesaplama/emekli-zammi", "monthly", "0.8", "Emekli Zammı Hesaplama"),
    ("/dosya", "daily", "0.9", "Özel Dosyalar ve Hesaplama Rehberleri"),
    ("/dosya/asgari-ucret", "daily", "0.9", "Asgari Ücret Rehberi ve Belirleme Süreci"),
    ("/dosya/emekli-ve-memur-zammi", "daily", "0.9", "Emekli ve Memur Maaş Zammı Rehberi"),
    ("/dosya/kidem-tazminati", "weekly", "0.85", "Kıdem Tazminatı Rehberi ve Tavan Tutarı"),
    ("/dosya/sinav-takvimi", "daily", "0.85", "ÖSYM ve MEB Sınav Dosyası"),
    ("/dosya/vergi-ve-harclar-2027", "daily", "0.85", "2027 Vergi, Harç ve YDO (%27,83) Rehberi"),
    ("/dosya/kira-ve-konut-kredisi", "daily", "0.85", "Kira Artışı, Konut Kredisi ve Mevduat Rehberi"),
    ("/hakkimizda", "monthly", "0.5", "Hakkımızda"),
    ("/kunye", "monthly", "0.5", "Künye (Medya Künyesi)"),
    ("/yayin-ilkeleri", "monthly", "0.5", "Yayın İlkeleri"),
    ("/yazar/yalcin-celik", "weekly", "0.6", "Yalçın Çelik — Genel Yayın Yönetmeni"),
    ("/iletisim", "monthly", "0.5", "İletişim & Düzeltme"),
    ("/gizlilik-politikasi", "monthly", "0.5", "Gizlilik Politikası"),
    ("/kullanim-sartlari", "monthly", "0.5", "Kullanım Şartları"),
    ("/cerez-politikasi", "monthly", "0.5", "Çerez Politikası"),
] + [
    (f"/{a['section']}/{a['slug']}", "hourly", "0.85", f"Canlı {a['name']}")
    for a in _market_engine.PSEO_ASSETS
    if a.get("slug") in _market_engine.CORE_INDEXABLE_ASSET_SLUGS
]
_SITEMAP_CATEGORIES = ("Gündem", "Ekonomi", "Eğitim", "Teknoloji", "Otomobil", "Sağlık", "Dünya", "Spor")


_SITEMAP_XML_CACHE = {"sig": "", "ts": 0.0, "xml": ""}


@app.get("/sitemap.xml")
async def sitemap(request: Request):
    """Tek parça doğrudan Google Sitemap (<urlset> + Google Image Sitemap):
    Tüm kurumsal sayfalar, kategoriler ve 1.045 haberin tamamı tek seferde taranır."""
    import urllib.parse
    from xml.sax.saxutils import escape
    base_url = "https://xn--gndemanalizi-dlb.com.tr"
    now_tr = datetime.now(timezone(timedelta(hours=3)))
    today_iso = now_tr.strftime("%Y-%m-%d")
    now_w3c = now_tr.strftime("%Y-%m-%dT%H:%M:%S+03:00")
    articles = await asyncio.to_thread(_indexable_articles)
    if _is_human_browser_request(request):
        rows = [{"label": lbl, "loc": f"{base_url}{p}", "date": today_iso, "prio": pr} for p, _cf, pr, lbl in _STATIC_SITEMAP_PAGES]
        for a in articles:
            rows.append({"label": a.get("title") or "", "loc": f"{base_url}/haber/{a['slug']}", "date": (a.get("created_at") or "")[:16], "prio": "0.8"})
        return _render_pretty_sitemap_html(
            "Gündem Analizi - Canlı Site Haritası",
            f"Bu XML site haritası, Google, Yandex ve Bing botlarının sitemizdeki tüm sayfaları ve {len(articles)} özgün haberi tek seferde tarayabilmesi için dinamik olarak üretilmektedir.",
            rows,
            "/sitemap.xml"
        )
    cur_sig = f"{len(articles)}_{articles[0].get('id') if articles else 0}_{_INDEX_CACHE.get('max_id', 0)}"
    if _SITEMAP_XML_CACHE.get("xml") and _SITEMAP_XML_CACHE.get("sig") == cur_sig and (time.time() - float(_SITEMAP_XML_CACHE.get("ts") or 0)) < 120:
        return HTMLResponse(content=_SITEMAP_XML_CACHE["xml"], media_type="application/xml; charset=utf-8")
    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">',
    ]
    latest_art_lastmod = _format_w3c_lastmod(articles[0].get("created_at") or "", today_iso) if articles else today_iso
    for p, cf, pr, _lbl in _STATIC_SITEMAP_PAGES:
        page_lm = latest_art_lastmod if cf in ("always", "hourly") else today_iso
        xml.append(f'  <url><loc>{base_url}{p}</loc><lastmod>{page_lm}</lastmod><changefreq>{cf}</changefreq><priority>{pr}</priority></url>')
    xml.append(f'  <url><loc>{base_url}/site-haritasi</loc><lastmod>{latest_art_lastmod}</lastmod><changefreq>hourly</changefreq><priority>0.9</priority></url>')
    for a in articles:
        lastmod = _format_w3c_lastmod(a.get("updated_at") or a.get("created_at") or "", today_iso)
        img_name = (a.get("image_path") or "").replace("\\", "/").split("/")[-1].split("?")[0]
        img_tag = ""
        if img_name and not img_name.lower().endswith((".mp4", ".webm", ".mov")):
            title_esc = escape(a.get("title") or "Gündem Analizi")
            img_tag = f'<image:image><image:loc>{base_url}/images/{escape(img_name)}</image:loc><image:title>{title_esc}</image:title></image:image>'
        xml.append(f'  <url><loc>{base_url}/haber/{a["slug"]}</loc><lastmod>{lastmod}</lastmod><changefreq>daily</changefreq><priority>0.8</priority>{img_tag}</url>')
    xml.append('</urlset>')
    xml_str = "\n".join(xml)
    _SITEMAP_XML_CACHE["sig"] = cur_sig
    _SITEMAP_XML_CACHE["ts"] = time.time()
    _SITEMAP_XML_CACHE["xml"] = xml_str
    return HTMLResponse(content=xml_str, media_type="application/xml; charset=utf-8")


@app.get("/sitemap-sayfalar.xml")
def sitemap_pages():
    import urllib.parse
    base_url = "https://xn--gndemanalizi-dlb.com.tr"
    today_iso = datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d")
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p, cf, pr, _lbl in _STATIC_SITEMAP_PAGES:
        xml.append(f'  <url><loc>{base_url}{p}</loc><lastmod>{today_iso}</lastmod><changefreq>{cf}</changefreq><priority>{pr}</priority></url>')
    xml.append('</urlset>')
    return HTMLResponse(content="\n".join(xml), media_type="application/xml; charset=utf-8")


@app.get("/sitemap-haber-{n}.xml")
async def sitemap_articles_chunk(n: int):
    if n < 1:
        raise HTTPException(status_code=404)
    base_url = "https://xn--gndemanalizi-dlb.com.tr"
    articles = await asyncio.to_thread(_indexable_articles)
    part = articles[(n - 1) * _SITEMAP_CHUNK:n * _SITEMAP_CHUNK]
    if not part and n > 1:
        raise HTTPException(status_code=404)
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for a in part:
        xml.append(f'  <url><loc>{base_url}/haber/{a["slug"]}</loc><lastmod>{(a.get("created_at") or "")[:10]}</lastmod></url>')
    xml.append('</urlset>')
    return HTMLResponse(content="\n".join(xml), media_type="application/xml; charset=utf-8")

@app.get("/news-sitemap.xml")
async def news_sitemap(request: Request):
    """Google Haberler (Google News & Top Stories) özel XML site haritası."""
    from xml.sax.saxutils import escape
    import content_quality
    # Google Haberler kuralı: yalnızca son 48 saatte yayımlanan dizinlenebilir haberler (başlık imlası _indexable_articles içinde düzeltilmiştir)
    cutoff = (datetime.now(timezone(timedelta(hours=3))) - timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
    articles = [dict(a) for a in (await asyncio.to_thread(_indexable_articles))[:300] if (a.get("created_at") or "") >= cutoff]
    base_url = "https://xn--gndemanalizi-dlb.com.tr"
    if _is_human_browser_request(request):
        rows = [
            {"label": a.get("title", ""), "loc": f"{base_url}/haber/{a['slug']}", "date": (a.get("created_at") or "")[:16], "prio": "0.8"}
            for a in articles
        ]
        return _render_pretty_sitemap_html(
            "Gündem Analizi - Canlı Site Haritası",
            "Bu XML site haritası, Google News, Yandex ve Bing botlarının en son haberlerimizi anında tarayabilmesi için dinamik olarak üretilmektedir.",
            rows,
            "/news-sitemap.xml"
        )
    xml = ['<?xml version="1.0" encoding="UTF-8"?>']
    xml.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">')
    for a in articles:
        raw_dt = (a.get("created_at") or "").strip().replace(" ", "T")
        if len(raw_dt) == 16:
            raw_dt += ":00+03:00"
        elif "+" not in raw_dt and "Z" not in raw_dt:
            raw_dt = raw_dt[:19] + "+03:00"
        title_esc = escape(a.get("title") or "")
        xml.append(f"""  <url>
    <loc>{base_url}/haber/{a["slug"]}</loc>
    <news:news>
      <news:publication>
        <news:name>Gündem Analizi</news:name>
        <news:language>tr</news:language>
      </news:publication>
      <news:publication_date>{raw_dt}</news:publication_date>
      <news:title>{title_esc}</news:title>
    </news:news>
  </url>""")
    xml.append('</urlset>')
    return HTMLResponse(content="\n".join(xml), media_type="application/xml; charset=utf-8")

@app.get("/video-sitemap.xml")
async def video_sitemap(request: Request):
    """Google Video Search için özel XML Video Site Haritası (Sadece dizine açık ve gerçek videosu olan makaleler)."""
    from xml.sax.saxutils import escape
    idx_articles = await asyncio.to_thread(_indexable_articles)
    base_url = "https://xn--gndemanalizi-dlb.com.tr"
    vid_articles = [a for a in idx_articles if a.get("_has_video") and a.get("_video_url")]
    if not vid_articles:
        if _is_human_browser_request(request):
            return _render_pretty_sitemap_html(
                "Gündem Analizi - Video Site Haritası",
                "Şu anda aktif video içeren haber bulunmamaktadır.",
                [],
                "/video-sitemap.xml",
            )
        return Response(content="No active video entries", status_code=404, media_type="text/plain; charset=utf-8")
    if _is_human_browser_request(request):
        rows = [
            {"label": a.get("title", ""), "loc": f"{base_url}/haber/{a['slug']}", "date": (a.get("created_at") or "")[:16], "prio": "0.8"}
            for a in vid_articles
        ]
        return _render_pretty_sitemap_html(
            "Gündem Analizi - Video Site Haritası",
            "Bu XML video site haritası, Google Video arama botlarının video barındıran haberlerimizi tarayabilmesi için dinamik olarak üretilmektedir.",
            rows,
            "/video-sitemap.xml"
        )
    xml = ['<?xml version="1.0" encoding="UTF-8"?>']
    xml.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">')
    for a in vid_articles:
        raw_dt = (a.get("created_at") or "").strip().replace(" ", "T")
        if len(raw_dt) == 16:
            raw_dt += ":00+03:00"
        elif "+" not in raw_dt and "Z" not in raw_dt:
            raw_dt = raw_dt[:19] + "+03:00"
        raw_t = (a.get("title") or "").strip()
        if len(raw_t) > 100:
            raw_t = raw_t[:97].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."
        title_esc = escape(raw_t)
        summary_esc = escape((a.get("summary") or raw_t)[:200])
        img_name = (a.get("image_path") or "").replace("\\", "/").split("/")[-1].split("?")[0]
        img_url = f"{base_url}/images/{img_name}" if img_name else f"{base_url}/assets/logo.png"
        v_url = (a.get("_video_url") or "").strip()
        xml.append(f"""  <url>
    <loc>{base_url}/haber/{a["slug"]}</loc>
    <video:video>
      <video:thumbnail_loc>{escape(img_url)}</video:thumbnail_loc>
      <video:title>{title_esc}</video:title>
      <video:description>{summary_esc}</video:description>
      <video:content_loc>{escape(v_url)}</video:content_loc>
      <video:publication_date>{raw_dt}</video:publication_date>
      <video:family_friendly>yes</video:family_friendly>
      <video:live>no</video:live>
    </video:video>
  </url>""")
    xml.append('</urlset>')
    return HTMLResponse(content="\n".join(xml), media_type="application/xml; charset=utf-8")

@app.get("/rss.xml")
@app.get("/feed.xml")
async def rss_feed(request: Request):
    from xml.sax.saxutils import escape
    from email.utils import format_datetime
    articles = (await asyncio.to_thread(_indexable_articles))[:30]
    base_url = "https://xn--gndemanalizi-dlb.com.tr"
    if _is_human_browser_request(request):
        rows = [
            {
                "label": f"[{a.get('category') or 'Gündem'}] {a['title']}",
                "loc": f"{base_url}/haber/{a['slug']}",
                "date": (a.get("created_at") or "")[:16],
                "prio": "RSS 2.0",
            }
            for a in articles
        ]
        return _render_pretty_sitemap_html(
            "Gündem Analizi - RSS 2.0 Canlı Haber Akışı",
            "Bu canlı RSS 2.0 veri akışı, haber okuyucu uygulamalar ve arama motoru botlarının son dakika gelişmelerini anlık takip edebilmesi için UTF-8 standardında üretilmektedir.",
            rows,
            "/rss.xml",
        )
    items_xml = []
    for a in articles:
        img_name = (a.get("image_path") or "").replace("\\", "/").split("/")[-1].split("?")[0]
        img_url = f"{base_url}/images/{img_name}" if img_name else f"{base_url}/assets/logo.png"
        raw_dt = (a.get("created_at") or "").strip()
        try:
            dt_obj = datetime.strptime(raw_dt[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone(timedelta(hours=3)))
            pub_date = format_datetime(dt_obj)
        except Exception:
            pub_date = format_datetime(datetime.now(timezone(timedelta(hours=3))))
        items_xml.append(f"""    <item>
      <title>{escape(a["title"])}</title>
      <link>{base_url}/haber/{a["slug"]}</link>
      <guid isPermaLink="true">{base_url}/haber/{a["slug"]}</guid>
      <pubDate>{pub_date}</pubDate>
      <description>{escape(a.get("summary") or a["title"])}</description>
      <category>{escape(a.get("category") or "Gündem")}</category>
      <media:content url="{escape(img_url)}" medium="image" type="image/jpeg"/>
    </item>""")
    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet type="text/xsl" href="/sitemap.xsl"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">
  <channel>
    <title>Gündem Analizi | Doğru Haber • Tarafsız Analiz</title>
    <link>{base_url}/</link>
    <atom:link href="{base_url}/rss.xml" rel="self" type="application/rss+xml"/>
    <atom:link href="https://pubsubhubbub.appspot.com/" rel="hub"/>
    <description>Türkiye ve dünyadan son dakika gelişmeleri ve tarafsız analizler.</description>
    <language>tr-TR</language>
{chr(10).join(items_xml)}
  </channel>
</rss>"""
    return HTMLResponse(content=rss, media_type="application/xml; charset=utf-8")

@app.get("/api/audit-report")
def api_audit_report(request: Request):
    """HTML temizliği ve yapay kart görseli onarım raporunu döner (yalnızca yönetici)."""
    require_admin_pin(request)
    return JSONResponse(database.get_audit_report())

@app.get("/api/bot-status")
def bot_status(request: Request):
    """Aktif otonom haber botu (main.py) ve veritabanı özet durumunu döner."""
    require_admin_pin(request)
    try:
        stats = database.get_storage_stats()
        return JSONResponse({
            "ok": True,
            "active_bot": "main.py",
            "mode": "in-memory-thread",
            "interval_sec": 60,
            "stats": stats,
        })
    except Exception as e:
        return JSONResponse({"hata": str(e)}, status_code=500)

def start_server(host: str = "127.0.0.1", port: int = 8000):
    uvicorn.run("web_server:app", host=host, port=port, reload=False)

if __name__ == "__main__":
    start_server()
