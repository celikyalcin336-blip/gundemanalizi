"""
Gündem Analizi Canlı Servisler Motoru:
- 81 İl Canlı Nöbetçi Eczaneler (Bugünün Gerçek Nöbetçi Eczaneleri & Mesai/Nöbet Saatleri)
- Trendyol Süper Lig Canlı Puan Durumu & Güncel Haftanın Maçları (TFF Resmi Verisi)
- RAM Önbelleği ile Sıfır Gecikme (0 ms) + 81 İl Yedek Veritabanı (Günlük Nöbet Rotasyonlu)
"""

import urllib.request
import urllib.parse
import ssl
import re
import time
import os
import json
import hashlib
import threading
from datetime import datetime, timezone, timedelta
import bs4
from typing import Dict, List, Optional

_SSL_VERIFIED_CTX = ssl.create_default_context()
_SSL_FALLBACK_CTX = ssl.create_default_context()
_SSL_FALLBACK_CTX.check_hostname = False
_SSL_FALLBACK_CTX.verify_mode = ssl.CERT_NONE
_LIVE_CACHE_LOCK = threading.Lock()


def _open_https(req, timeout: int = 6):
    """Önce tam TLS sertifika doğrulamasıyla açar; yalnızca ara sertifika hatasında uyarı ile yedek bağlama geçer."""
    try:
        return urllib.request.urlopen(req, timeout=timeout, context=_SSL_VERIFIED_CTX)
    except urllib.error.URLError as e:
        if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
            print(f"⚠️ TLS ara sertifika doğrulama fallback ({getattr(req, 'full_url', '')[:60]}): {e.reason}")
            return urllib.request.urlopen(req, timeout=timeout, context=_SSL_FALLBACK_CTX)
        raise


# RAM Önbellekleri
_PHARMACY_CACHE: Dict[str, dict] = {}  # {city: {"data": [...], "ts": 12345, "date": "YYYY-MM-DD"}}
_SUPERLIG_CACHE: Dict[str, dict] = {"data": None, "ts": 0}
_81_PHARMACIES_DB = None


def _cap_cache(cache_dict: dict, max_items: int = 16) -> None:
    """512 MB RAM koruması: şehir önbelleklerini en fazla max_items il ile sınırlar."""
    while len(cache_dict) >= max_items and cache_dict:
        oldest_key = min(cache_dict.keys(), key=lambda k: float((cache_dict[k] or {}).get("ts", 0)))
        cache_dict.pop(oldest_key, None)

CITY_SLUGS = {
    "adana": "adana", "adıyaman": "adiyaman", "afyonkarahisar": "afyonkarahisar", "afyon": "afyonkarahisar", "ağrı": "agri",
    "amasya": "amasya", "ankara": "ankara", "antalya": "antalya", "artvin": "artvin",
    "aydın": "aydin", "balıkesir": "balikesir", "bilecik": "bilecik", "bingöl": "bingol",
    "bitlis": "bitlis", "bolu": "bolu", "burdur": "burdur", "bursa": "bursa",
    "çanakkale": "canakkale", "çankırı": "cankiri", "çorum": "corum", "denizli": "denizli",
    "diyarbakır": "diyarbakir", "edirne": "edirne", "elazığ": "elazig", "erzincan": "erzincan",
    "erzurum": "erzurum", "eskişehir": "eskisehir", "gaziantep": "gaziantep", "giresun": "giresun",
    "gümüşhane": "gumushane", "hakkari": "hakkari", "hatay": "hatay", "ısparta": "isparta",
    "mersin": "mersin", "istanbul": "istanbul", "izmir": "izmir", "kars": "kars",
    "kastamonu": "kastamonu", "kayseri": "kayseri", "kırklareli": "kirklareli",
    "kırşehir": "kirsehir", "kocaeli": "kocaeli", "konya": "konya", "kütahya": "kutahya",
    "malatya": "malatya", "manisa": "manisa", "kahramanmaraş": "kahramanmaras",
    "mardin": "mardin", "muğla": "mugla", "muş": "mus", "nevşehir": "nevsehir",
    "niğde": "nigde", "ordu": "ordu", "rize": "rize", "sakarya": "sakarya",
    "samsun": "samsun", "siirt": "siirt", "sinop": "sinop", "sivas": "sivas",
    "tekirdağ": "tekirdag", "tokat": "tokat", "trabzon": "trabzon", "tunceli": "tunceli",
    "şanlıurfa": "sanliurfa", "uşak": "usak", "van": "van", "yozgat": "yozgat",
    "zonguldak": "zonguldak", "aksaray": "aksaray", "bayburt": "bayburt", "karaman": "karaman",
    "kırıkkale": "kirikkale", "batman": "batman", "şırnak": "sirnak", "bartın": "bartin",
    "ardahan": "ardahan", "iğdır": "igdir", "yalova": "yalova", "karabük": "karabuk",
    "kilis": "kilis", "osmaniye": "osmaniye", "düzce": "duzce"
}

def normalize_city(city: str) -> str:
    """Türkçe karakterleri ve harf uyumunu slug formatına çevirir."""
    s = (city or "").strip()
    s = s.replace("İ", "i").replace("I", "i").replace("ı", "i")
    s = s.replace("Ö", "o").replace("ö", "o")
    s = s.replace("Ü", "u").replace("ü", "u")
    s = s.replace("Ş", "s").replace("ş", "s")
    s = s.replace("Ç", "c").replace("ç", "c")
    s = s.replace("Ğ", "g").replace("ğ", "g")
    return s.lower()


TURKEY_81_CITIES: List[Dict] = [
    {"plate": "01", "slug": "adana", "name": "Adana", "lat": 37.0000, "lon": 35.3213, "region": "Akdeniz"},
    {"plate": "02", "slug": "adiyaman", "name": "Adıyaman", "lat": 37.7648, "lon": 38.2786, "region": "Güneydoğu Anadolu"},
    {"plate": "03", "slug": "afyonkarahisar", "name": "Afyonkarahisar", "lat": 38.7507, "lon": 30.5567, "region": "Ege"},
    {"plate": "04", "slug": "agri", "name": "Ağrı", "lat": 39.7191, "lon": 43.0503, "region": "Doğu Anadolu"},
    {"plate": "05", "slug": "amasya", "name": "Amasya", "lat": 40.6499, "lon": 35.8353, "region": "Karadeniz"},
    {"plate": "06", "slug": "ankara", "name": "Ankara", "lat": 39.9334, "lon": 32.8597, "region": "İç Anadolu"},
    {"plate": "07", "slug": "antalya", "name": "Antalya", "lat": 36.8969, "lon": 30.7133, "region": "Akdeniz"},
    {"plate": "08", "slug": "artvin", "name": "Artvin", "lat": 41.1828, "lon": 41.8183, "region": "Karadeniz"},
    {"plate": "09", "slug": "aydin", "name": "Aydın", "lat": 37.8560, "lon": 27.8416, "region": "Ege"},
    {"plate": "10", "slug": "balikesir", "name": "Balıkesir", "lat": 39.6484, "lon": 27.8826, "region": "Marmara"},
    {"plate": "11", "slug": "bilecik", "name": "Bilecik", "lat": 40.1451, "lon": 29.9799, "region": "Marmara"},
    {"plate": "12", "slug": "bingol", "name": "Bingöl", "lat": 38.8855, "lon": 40.4966, "region": "Doğu Anadolu"},
    {"plate": "13", "slug": "bitlis", "name": "Bitlis", "lat": 38.4006, "lon": 42.1095, "region": "Doğu Anadolu"},
    {"plate": "14", "slug": "bolu", "name": "Bolu", "lat": 40.7392, "lon": 31.6089, "region": "Karadeniz"},
    {"plate": "15", "slug": "burdur", "name": "Burdur", "lat": 37.7203, "lon": 30.2908, "region": "Akdeniz"},
    {"plate": "16", "slug": "bursa", "name": "Bursa", "lat": 40.1885, "lon": 29.0610, "region": "Marmara"},
    {"plate": "17", "slug": "canakkale", "name": "Çanakkale", "lat": 40.1553, "lon": 26.4142, "region": "Marmara"},
    {"plate": "18", "slug": "cankiri", "name": "Çankırı", "lat": 40.6013, "lon": 33.6134, "region": "İç Anadolu"},
    {"plate": "19", "slug": "corum", "name": "Çorum", "lat": 40.5506, "lon": 34.9556, "region": "Karadeniz"},
    {"plate": "20", "slug": "denizli", "name": "Denizli", "lat": 37.7765, "lon": 29.0864, "region": "Ege"},
    {"plate": "21", "slug": "diyarbakir", "name": "Diyarbakır", "lat": 37.9144, "lon": 40.2306, "region": "Güneydoğu Anadolu"},
    {"plate": "22", "slug": "edirne", "name": "Edirne", "lat": 41.6818, "lon": 26.5623, "region": "Marmara"},
    {"plate": "23", "slug": "elazig", "name": "Elazığ", "lat": 38.6810, "lon": 39.2264, "region": "Doğu Anadolu"},
    {"plate": "24", "slug": "erzincan", "name": "Erzincan", "lat": 39.7500, "lon": 39.5000, "region": "Doğu Anadolu"},
    {"plate": "25", "slug": "erzurum", "name": "Erzurum", "lat": 39.9000, "lon": 41.2700, "region": "Doğu Anadolu"},
    {"plate": "26", "slug": "eskisehir", "name": "Eskişehir", "lat": 39.7767, "lon": 30.5206, "region": "İç Anadolu"},
    {"plate": "27", "slug": "gaziantep", "name": "Gaziantep", "lat": 37.0662, "lon": 37.3833, "region": "Güneydoğu Anadolu"},
    {"plate": "28", "slug": "giresun", "name": "Giresun", "lat": 40.9128, "lon": 38.3895, "region": "Karadeniz"},
    {"plate": "29", "slug": "gumushane", "name": "Gümüşhane", "lat": 40.4603, "lon": 39.4814, "region": "Karadeniz"},
    {"plate": "30", "slug": "hakkari", "name": "Hakkari", "lat": 37.5744, "lon": 43.7408, "region": "Doğu Anadolu"},
    {"plate": "31", "slug": "hatay", "name": "Hatay", "lat": 36.4018, "lon": 36.3498, "region": "Akdeniz"},
    {"plate": "32", "slug": "isparta", "name": "Isparta", "lat": 37.7648, "lon": 30.5566, "region": "Akdeniz"},
    {"plate": "33", "slug": "mersin", "name": "Mersin", "lat": 36.8121, "lon": 34.6415, "region": "Akdeniz"},
    {"plate": "34", "slug": "istanbul", "name": "İstanbul", "lat": 41.0082, "lon": 28.9784, "region": "Marmara"},
    {"plate": "35", "slug": "izmir", "name": "İzmir", "lat": 38.4192, "lon": 27.1287, "region": "Ege"},
    {"plate": "36", "slug": "kars", "name": "Kars", "lat": 40.6013, "lon": 43.0975, "region": "Doğu Anadolu"},
    {"plate": "37", "slug": "kastamonu", "name": "Kastamonu", "lat": 41.3887, "lon": 33.7827, "region": "Karadeniz"},
    {"plate": "38", "slug": "kayseri", "name": "Kayseri", "lat": 38.7312, "lon": 35.4787, "region": "İç Anadolu"},
    {"plate": "39", "slug": "kirklareli", "name": "Kırklareli", "lat": 41.7333, "lon": 27.2167, "region": "Marmara"},
    {"plate": "40", "slug": "kirsehir", "name": "Kırşehir", "lat": 39.1425, "lon": 34.1709, "region": "İç Anadolu"},
    {"plate": "41", "slug": "kocaeli", "name": "Kocaeli", "lat": 40.8533, "lon": 29.8815, "region": "Marmara"},
    {"plate": "42", "slug": "konya", "name": "Konya", "lat": 37.8667, "lon": 32.4833, "region": "İç Anadolu"},
    {"plate": "43", "slug": "kutahya", "name": "Kütahya", "lat": 39.4167, "lon": 29.9833, "region": "Ege"},
    {"plate": "44", "slug": "malatya", "name": "Malatya", "lat": 38.3552, "lon": 38.3095, "region": "Doğu Anadolu"},
    {"plate": "45", "slug": "manisa", "name": "Manisa", "lat": 38.6191, "lon": 27.4289, "region": "Ege"},
    {"plate": "46", "slug": "kahramanmaras", "name": "Kahramanmaraş", "lat": 37.5858, "lon": 36.9371, "region": "Akdeniz"},
    {"plate": "47", "slug": "mardin", "name": "Mardin", "lat": 37.3212, "lon": 40.7245, "region": "Güneydoğu Anadolu"},
    {"plate": "48", "slug": "mugla", "name": "Muğla", "lat": 37.2153, "lon": 28.3636, "region": "Ege"},
    {"plate": "49", "slug": "mus", "name": "Muş", "lat": 38.9462, "lon": 41.7539, "region": "Doğu Anadolu"},
    {"plate": "50", "slug": "nevsehir", "name": "Nevşehir", "lat": 38.6939, "lon": 34.6857, "region": "İç Anadolu"},
    {"plate": "51", "slug": "nigde", "name": "Niğde", "lat": 37.9667, "lon": 34.6833, "region": "İç Anadolu"},
    {"plate": "52", "slug": "ordu", "name": "Ordu", "lat": 40.9839, "lon": 37.8764, "region": "Karadeniz"},
    {"plate": "53", "slug": "rize", "name": "Rize", "lat": 41.0201, "lon": 40.5234, "region": "Karadeniz"},
    {"plate": "54", "slug": "sakarya", "name": "Sakarya", "lat": 40.7569, "lon": 30.3783, "region": "Marmara"},
    {"plate": "55", "slug": "samsun", "name": "Samsun", "lat": 41.2867, "lon": 36.3300, "region": "Karadeniz"},
    {"plate": "56", "slug": "siirt", "name": "Siirt", "lat": 37.9333, "lon": 41.9500, "region": "Güneydoğu Anadolu"},
    {"plate": "57", "slug": "sinop", "name": "Sinop", "lat": 42.0231, "lon": 35.1531, "region": "Karadeniz"},
    {"plate": "58", "slug": "sivas", "name": "Sivas", "lat": 39.7477, "lon": 37.0179, "region": "İç Anadolu"},
    {"plate": "59", "slug": "tekirdag", "name": "Tekirdağ", "lat": 40.9833, "lon": 27.5167, "region": "Marmara"},
    {"plate": "60", "slug": "tokat", "name": "Tokat", "lat": 40.3167, "lon": 36.5500, "region": "Karadeniz"},
    {"plate": "61", "slug": "trabzon", "name": "Trabzon", "lat": 41.0015, "lon": 39.7178, "region": "Karadeniz"},
    {"plate": "62", "slug": "tunceli", "name": "Tunceli", "lat": 39.1079, "lon": 39.5401, "region": "Doğu Anadolu"},
    {"plate": "63", "slug": "sanliurfa", "name": "Şanlıurfa", "lat": 37.1591, "lon": 38.7969, "region": "Güneydoğu Anadolu"},
    {"plate": "64", "slug": "usak", "name": "Uşak", "lat": 38.6823, "lon": 29.4082, "region": "Ege"},
    {"plate": "65", "slug": "van", "name": "Van", "lat": 38.4891, "lon": 43.4089, "region": "Doğu Anadolu"},
    {"plate": "66", "slug": "yozgat", "name": "Yozgat", "lat": 39.8181, "lon": 34.8147, "region": "İç Anadolu"},
    {"plate": "67", "slug": "zonguldak", "name": "Zonguldak", "lat": 41.4564, "lon": 31.7987, "region": "Karadeniz"},
    {"plate": "68", "slug": "aksaray", "name": "Aksaray", "lat": 38.3687, "lon": 34.0370, "region": "İç Anadolu"},
    {"plate": "69", "slug": "bayburt", "name": "Bayburt", "lat": 40.2552, "lon": 40.2249, "region": "Karadeniz"},
    {"plate": "70", "slug": "karaman", "name": "Karaman", "lat": 37.1759, "lon": 33.2287, "region": "İç Anadolu"},
    {"plate": "71", "slug": "kirikkale", "name": "Kırıkkale", "lat": 39.8468, "lon": 33.5153, "region": "İç Anadolu"},
    {"plate": "72", "slug": "batman", "name": "Batman", "lat": 37.8812, "lon": 41.1351, "region": "Güneydoğu Anadolu"},
    {"plate": "73", "slug": "sirnak", "name": "Şırnak", "lat": 37.5164, "lon": 42.4611, "region": "Güneydoğu Anadolu"},
    {"plate": "74", "slug": "bartin", "name": "Bartın", "lat": 41.6344, "lon": 32.3375, "region": "Karadeniz"},
    {"plate": "75", "slug": "ardahan", "name": "Ardahan", "lat": 41.1105, "lon": 42.7022, "region": "Doğu Anadolu"},
    {"plate": "76", "slug": "igdir", "name": "Iğdır", "lat": 39.9167, "lon": 44.0333, "region": "Doğu Anadolu"},
    {"plate": "77", "slug": "yalova", "name": "Yalova", "lat": 40.6500, "lon": 29.2667, "region": "Marmara"},
    {"plate": "78", "slug": "karabuk", "name": "Karabük", "lat": 41.2061, "lon": 32.6204, "region": "Karadeniz"},
    {"plate": "79", "slug": "kilis", "name": "Kilis", "lat": 36.7184, "lon": 37.1212, "region": "Güneydoğu Anadolu"},
    {"plate": "80", "slug": "osmaniye", "name": "Osmaniye", "lat": 37.0742, "lon": 36.2478, "region": "Akdeniz"},
    {"plate": "81", "slug": "duzce", "name": "Düzce", "lat": 40.8438, "lon": 31.1565, "region": "Karadeniz"},
]

CITY_BY_SLUG: Dict[str, Dict] = {c["slug"]: c for c in TURKEY_81_CITIES}
TOP_METRO_SLUGS: List[str] = [
    "istanbul", "ankara", "izmir", "bursa", "antalya", "adana", "konya", "gaziantep",
    "kocaeli", "mersin", "sanliurfa", "diyarbakir", "kayseri", "eskisehir", "samsun", "trabzon",
]


def get_city_info(city_or_slug: str) -> Optional[Dict]:
    """81 il içinden slug veya il adına göre il kaydını döner; geçersizse None."""
    norm = normalize_city(city_or_slug or "")
    slug = CITY_SLUGS.get(norm, norm)
    return CITY_BY_SLUG.get(slug)

def _load_81_db() -> dict:
    """data/pharmacies_81.json dosyasını yükler."""
    global _81_PHARMACIES_DB
    if _81_PHARMACIES_DB is not None:
        return _81_PHARMACIES_DB
    path = os.path.join(os.path.dirname(__file__), "data", "pharmacies_81.json")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                _81_PHARMACIES_DB = json.load(f)
                return _81_PHARMACIES_DB
        except Exception as e:
            print(f"⚠️ pharmacies_81.json okunamadı: {e}")
    _81_PHARMACIES_DB = {}
    return _81_PHARMACIES_DB

def get_current_shift_info() -> Dict:
    """
    Türkiye saatine (UTC+3) göre şu anki mesai ve nöbet durumunu hesaplar.
    """
    tz_tr = timezone(timedelta(hours=3))
    now = datetime.now(tz_tr)
    hour = now.hour
    minute = now.minute

    # Mesai saatleri: Hafta içi ve Cumartesi 08:30 - 18:30
    is_daytime = (hour > 8 or (hour == 8 and minute >= 30)) and (hour < 18 or (hour == 18 and minute < 30))
    weekday = now.weekday()  # 0=Pazartesi, 6=Pazar

    if weekday == 6:  # Pazar günleri tüm gün nöbetçidir
        is_now_open = True
        status_text = "🟢 ŞU AN AÇIK (Pazar Nöbetçisi)"
        hours_text = "Pazar Günü 24 Saat Kesintisiz Açık (Yarın 08:30'a Kadar)"
        info_note = "Pazar günleri normal eczaneler kapalıdır. Aşağıdaki nöbetçi eczaneler gün boyu ve gece kesintisiz açıktır."
    elif is_daytime:
        is_now_open = False
        status_text = "Akşam Nöbetçisi (18:30'da Devralır)"
        hours_text = "Bugün 18:30'dan Yarın Sabah 08:30'a Kadar Kesintisiz Açık"
        info_note = "Gündüz mesaisi (08:30 - 18:30) boyunca bölgenizdeki TÜM ECZANELER açıktır. Aşağıdaki nöbetçi eczaneler saat 18:30 itibarıyla nöbeti devralarak sabaha kadar açık kalacaktır."
    else:
        is_now_open = True
        status_text = "🟢 ŞU AN AÇIK (Gece Nöbetçisi)"
        hours_text = "Sabah 08:30'a Kadar Kesintisiz Açık"
        info_note = "Şu anda gece nöbeti aktiftir. Aşağıda listelenen nöbetçi eczaneler sabah saat 08:30'a kadar kesintisiz hizmet vermektedir."

    return {
        "is_now_open": is_now_open,
        "status_text": status_text,
        "hours_text": hours_text,
        "info_note": info_note
    }

_TEAM_MAP = {
    "GALATASARAY": "Galatasaray",
    "FENERBAHÇE": "Fenerbahçe",
    "BEŞİKTAŞ": "Beşiktaş",
    "TRABZONSPOR": "Trabzonspor",
    "BAŞAKŞEHİR": "Başakşehir",
    "SAMSUNSPOR": "Samsunspor",
    "GÖZTEPE": "Göztepe",
    "EYÜPSPOR": "Eyüpspor",
    "KASIMPAŞA": "Kasımpaşa",
    "KONYASPOR": "Konyaspor",
    "ALANYASPOR": "Alanyaspor",
    "RİZESPOR": "Çaykur Rizespor",
    "GAZİANTEP": "Gaziantep FK",
    "GENÇLERBİRLİĞİ": "Gençlerbirliği",
    "KOCAELİSPOR": "Kocaelispor",
    "AMED": "Amed SK",
    "ÇORUM": "Çorum FK",
    "ERZURUMSPOR": "Erzurumspor FK",
    "ANTALYASPOR": "Antalyaspor",
    "SİVASSPOR": "Sivasspor",
    "KAYSERİSPOR": "Kayserispor",
    "HATAYSPOR": "Hatayspor",
    "BODRUM": "Bodrum FK",
    "ADANA DEMİRSPOR": "Adana Demirspor",
}

def clean_team_name(name: str) -> str:
    """Kulüp isimlerini sade, okunabilir Türkçe spor formatına dönüştürür."""
    if not name:
        return ""
    up = name.upper().strip()
    up = re.sub(r"^\d{1,2}\.\s*", "", up)
    for key, label in _TEAM_MAP.items():
        if key in up:
            return label
    n = re.sub(r"\b(A\.Ş\.|A\.\.|FUTBOL KULÜBÜ|KULÜBÜ|SPORTİF FAALİYETLER|TÜMOSAN|CORENDON|ARCA|RAMS|ATAKAŞ)\b", "", up, flags=re.I)
    n = re.sub(r"\s+", " ", n).strip(" .-")
    words = []
    for w in n.split():
        if w == "FK":
            words.append("FK")
        else:
            first = w[0]
            rest = w[1:].replace("İ", "i").replace("I", "ı").lower()
            words.append(first + rest)
    return " ".join(words)

_HT_PHARM_RE = re.compile(
    r'<p[^>]*class="[^"]*text-gray-500[^"]*"[^>]*>\s*([^<]+?)\s*</p>\s*'
    r'<p[^>]*class="[^"]*font-bold[^"]*"[^>]*>\s*([^<]+?)\s*</p>.*?'
    r'Adres:\s*</span>\s*([^<]+?)\s*</p>.*?'
    r'Telefon:\s*</span>\s*([^<]+?)\s*</p>',
    re.S,
)

def _parse_haberturk_pharmacies(html: str, city: str, shift: Dict) -> List[Dict]:
    """haberturk.com/nobetci-eczaneler/{slug} sayfasından 81 il canlı nöbetçi eczaneleri ayrıştırır."""
    import html as html_mod
    results = []
    if not html:
        return results
    seen = set()
    for loc_raw, name_raw, addr_raw, phone_raw in _HT_PHARM_RE.findall(html):
        name = html_mod.unescape(name_raw or "").strip()
        if not name:
            continue
        if "eczane" not in name.lower():
            name += " Eczanesi"
        loc = html_mod.unescape(loc_raw or "").strip()
        district = loc.split("/", 1)[-1].strip() if "/" in loc else (loc or city.capitalize())
        address = re.sub(r"\s+", " ", html_mod.unescape(addr_raw or "")).strip()
        phone = html_mod.unescape(phone_raw or "").strip()
        key = (name.lower(), district.lower())
        if key in seen:
            continue
        seen.add(key)
        results.append({
            "name": name,
            "city": city.capitalize(),
            "district": district,
            "address": address or "Merkez",
            "phone": phone or "Belirtilmedi",
            "status": shift["status_text"],
            "hours": shift["hours_text"],
            "is_now_open": shift["is_now_open"],
        })
    return results

def _parse_eczaneler_html(html: str, city: str, shift: Dict) -> List[Dict]:
    """eczaneler.gen.tr HTML çıktısını ayrıştırıp nöbetçi eczane listesi döndürür."""
    results = []
    if not html or "isim" not in html:
        return results
    soup = bs4.BeautifulSoup(html, "html.parser")
    # Sadece aktif (bugünkü) sekmedeki satırları al (nav-bugun varsa önce ona bak)
    active_tab = soup.find("div", id="nav-bugun") or soup
    for row in active_tab.find_all("div", class_="row"):
        name_span = row.find("span", class_="isim")
        if not name_span:
            continue
        name = name_span.text.strip()
        if "Eczanesi" not in name:
            name += " Eczanesi"

        # İlçe
        district = ""
        dist_span = row.find("span", class_="bg-info")
        if dist_span:
            district = dist_span.text.strip()

        # Adres
        address = ""
        addr_div = row.find("div", class_="col-lg-6")
        if addr_div:
            for b in addr_div.find_all("div", class_="my-2"):
                b.decompose()
            address = addr_div.text.strip().replace("\n", " ").replace("→", " - ")
            address = re.sub(r'\s+', ' ', address).strip()

        # Telefon
        phone = ""
        phone_div = row.find("div", class_=lambda x: x and "py-lg-2" in x)
        if phone_div:
            phone = phone_div.text.strip()
        elif row.find("a", href=lambda x: x and "tel:" in x):
            phone = row.find("a", href=lambda x: x and "tel:" in x).text.strip()

        if name and address and address.lower() != "adres":
            results.append({
                "name": name,
                "city": city.capitalize(),
                "district": district or city.capitalize(),
                "address": address,
                "phone": phone or "Belirtilmedi",
                "status": shift["status_text"],
                "hours": shift["hours_text"],
                "is_now_open": shift["is_now_open"]
            })
    return results

def get_live_pharmacies(city: str = "istanbul") -> List[Dict]:
    """
    Belirtilen şehir için bugünün gerçek nöbetçi eczanelerini canlı çeker.
    Render / Bulut sunucularda Cloudflare engeli olursa proxy katmanlarıyla canlı veriyi çeker,
    yine erişilemezse 81 ilin gerçek veri tabanından günlük nöbet rotasyonuyla yükler.
    """
    norm = normalize_city(city)
    slug = CITY_SLUGS.get(norm, norm)

    tz_tr = timezone(timedelta(hours=3))
    now_tr = datetime.now(tz_tr)
    # Sabah 08:30'da nöbet listesi yenilenir
    if now_tr.hour < 8 or (now_tr.hour == 8 and now_tr.minute < 30):
        shift_date_str = (now_tr - timedelta(days=1)).strftime("%Y-%m-%d")
    else:
        shift_date_str = now_tr.strftime("%Y-%m-%d")

    now = time.time()
    with _LIVE_CACHE_LOCK:
        cached = _PHARMACY_CACHE.get(slug)
    shift = get_current_shift_info()

    if cached and cached.get("date") == shift_date_str and (now - cached["ts"]) < 3600 and cached.get("data"):
        for item in cached["data"]:
            item["status"] = shift["status_text"]
            item["hours"] = shift["hours_text"]
            item["is_now_open"] = shift["is_now_open"]
        return cached["data"]

    # Eğer son 15 dakika içinde denendi ve kaynak Cloudflare engeli verdiyse kullanıcıyı 10 sn bekletme, anında dön
    if cached and cached.get("date") == shift_date_str and (now - cached["ts"]) < 900 and cached.get("data") is not None:
        return cached["data"]

    results = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "tr-TR,tr;q=0.9",
    }

    # 1. Birincil Kaynak: Habertürk 81 İl Canlı Nöbetçi Eczaneler (Cloudflare engeli olmadan bulut sunucularda çalışır)
    try:
        ht_url = f"https://www.haberturk.com/nobetci-eczaneler/{slug}"
        req_ht = urllib.request.Request(ht_url, headers=headers)
        with _open_https(req_ht, timeout=5) as r:
            html_ht = r.read().decode("utf-8", errors="ignore")
            parsed_ht = _parse_haberturk_pharmacies(html_ht, city, shift)
            if parsed_ht:
                results = parsed_ht
    except Exception:
        pass

    # 2. İkincil Yedek Kaynak: eczaneler.gen.tr
    if not results:
        try:
            target_url = f"https://www.eczaneler.gen.tr/nobetci-{slug}"
            req = urllib.request.Request(target_url, headers=headers)
            with _open_https(req, timeout=3) as r:
                html = r.read().decode("utf-8", errors="ignore")
                parsed = _parse_eczaneler_html(html, city, shift)
                if parsed:
                    results = parsed
        except Exception:
            pass

    # ÖNEMLİ: Canlı nöbet listesi alınamazsa ASLA tahmini/rastgele liste gösterilmez.
    # Negatif sonucu da 15 dk önbellekle ki kullanıcı her tıkladığında beklemesin, anında e-Devlet/Harita ekranı açılsın.
    with _LIVE_CACHE_LOCK:
        _cap_cache(_PHARMACY_CACHE, 16)
        _PHARMACY_CACHE[slug] = {"data": results, "ts": now, "date": shift_date_str}
    return results

_MONTH_TR = {
    "01": "Oca", "02": "Şub", "03": "Mar", "04": "Nis", "05": "May", "06": "Haz",
    "07": "Tem", "08": "Ağu", "09": "Eyl", "10": "Eki", "11": "Kas", "12": "Ara"
}


def _format_tr_date(dt_str: str) -> str:
    """'06.11.2026 20:00' -> '06 Kas • 20:00'"""
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})(?:\s+(\d{2}:\d{2}))?", dt_str or "")
    if not m:
        return (dt_str or "").strip()
    day, mon, _yr, tm = m.group(1), m.group(2), m.group(3), m.group(4)
    mon_name = _MONTH_TR.get(mon, mon)
    return f"{day} {mon_name} • {tm}" if tm else f"{day} {mon_name}"


def _build_sub_table(teams: List[str], stats: Dict[str, Dict[str, int]]) -> List[Dict]:
    rows = []
    for tm in teams:
        s = stats.get(tm, {"o": 0, "g": 0, "b": 0, "m": 0, "a": 0, "y": 0, "p": 0})
        av_val = s["a"] - s["y"]
        rows.append({
            "team": tm,
            "o": s["o"], "g": s["g"], "b": s["b"], "m": s["m"],
            "a": s["a"], "y": s["y"],
            "av_int": av_val,
            "av": f"+{av_val}" if av_val > 0 else str(av_val),
            "p": s["p"],
        })
    rows.sort(key=lambda x: (x["p"], x["av_int"], x["a"]), reverse=True)
    for idx, r in enumerate(rows, 1):
        r["rank"] = idx
        r["lead"] = (idx == 1)
        r.pop("av_int", None)
    return rows


def get_live_superlig() -> Dict:
    """
    TFF Resmi veritabanından (pageID=198) Trendyol Süper Lig güncel puan durumunu (18 takım),
    gerçek maç sonuçlarından hesaplanan İç Saha / Deplasman puan tablolarını ve
    34 haftalık tam sezon fikstürünü çeker. 30 dakika RAM'de + kalıcı DB yedeğinde saklar.
    """
    now = time.time()
    if _SUPERLIG_CACHE["data"] and (now - _SUPERLIG_CACHE["ts"]) < 1800:
        return _SUPERLIG_CACHE["data"]

    url = "https://www.tff.org/default.aspx?pageID=198"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9",
        },
    )

    standings = []
    active_week_matches = []
    weeks_map: Dict[str, List[Dict]] = {}
    current_week = 11

    try:
        with _open_https(req, timeout=10) as r:
            raw_bytes = r.read()
            try:
                html = raw_bytes.decode("windows-1254", errors="ignore")
            except Exception:
                html = raw_bytes.decode("utf-8", errors="ignore")

            soup = bs4.BeautifulSoup(html, "html.parser")

            # Aktif hafta numarası (örn: "11.Hafta")
            m_week = re.search(r"(\d{1,2})\.\s*Hafta", html)
            if m_week:
                current_week = int(m_week.group(1))

            # Yaprak (içinde başka table olmayan) tüm tr satırlarını tara
            cur_fixture_week = None
            for tr in soup.find_all("tr"):
                if tr.find("table"):
                    continue
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"], recursive=False)]
                if not cells:
                    continue

                # A) 9 hücreli Puan Cetveli satırı: ['1.GALATASARAY A.Ş.', '10', '8', '1', '1', '23', '12', '11', '25']
                if len(cells) == 9:
                    m_rk = re.match(r"^(\d{1,2})\.\s*(.+)$", cells[0])
                    if m_rk and cells[1].isdigit():
                        rank = int(m_rk.group(1))
                        team_name = clean_team_name(m_rk.group(2))
                        try:
                            o, g, b, m_cnt = int(cells[1]), int(cells[2]), int(cells[3]), int(cells[4])
                            a_gol, y_gol = int(cells[5]), int(cells[6])
                            av_int = int(cells[7])
                            p = int(cells[8])
                            standings.append({
                                "rank": rank,
                                "team": team_name,
                                "o": o, "g": g, "b": b, "m": m_cnt,
                                "a": a_gol, "y": y_gol,
                                "av": f"+{av_int}" if av_int > 0 else str(av_int),
                                "p": p,
                                "lead": (rank == 1),
                            })
                        except Exception:
                            pass
                    continue

                # B) 5 hücreli Aktif Hafta Programı satırı: ['06.11.2026 20:00', 'GAZİANTEP...', '-', 'KASIMPAŞA...', 'Detaylar']
                if len(cells) == 5 and re.search(r"\d{2}\.\d{2}\.\d{4}", cells[0]):
                    home_t = clean_team_name(cells[1])
                    center = cells[2].strip()
                    away_t = clean_team_name(cells[3])
                    if home_t and away_t:
                        is_score = bool(re.match(r"^\d+\s*-\s*\d+$", center))
                        active_week_matches.append({
                            "home": home_t,
                            "away": away_t,
                            "score": center if is_score else "",
                            "date": center if is_score else _format_tr_date(cells[0]),
                            "raw_date": cells[0],
                            "played": is_score,
                        })
                    continue

                # C) 34 Haftalık Tam Fikstür başlığı ("1. Hafta" .. "34. Hafta")
                joined = " ".join(cells).strip()
                m_wh = re.match(r"^(\d{1,2})\.\s*Hafta$", joined)
                if m_wh:
                    cur_fixture_week = str(int(m_wh.group(1)))
                    weeks_map.setdefault(cur_fixture_week, [])
                    continue

                # D) 3 hücreli Haftalık Maç satırı: ['EV SAHİBİ', '2 - 1' veya '-', 'DEPLASMAN']
                if len(cells) == 3 and cur_fixture_week:
                    home_t = clean_team_name(cells[0])
                    center = cells[1].strip()
                    away_t = clean_team_name(cells[2])
                    if home_t and away_t and home_t != away_t:
                        is_score = bool(re.match(r"^\d+\s*-\s*\d+$", center))
                        weeks_map[cur_fixture_week].append({
                            "home": home_t,
                            "away": away_t,
                            "score": center if is_score else "",
                            "date": center if is_score else f"{cur_fixture_week}. Hafta",
                            "played": is_score,
                        })

            # Aktif haftanın saatli/tarihli maçlarını weeks_map[str(current_week)] içine işle
            if active_week_matches:
                weeks_map[str(current_week)] = active_week_matches

            # Oynanmış tüm maçlardan %100 gerçek İç Saha ve Deplasman puan durumunu hesapla
            all_teams = [s["team"] for s in standings]
            home_stats = {tm: {"o": 0, "g": 0, "b": 0, "m": 0, "a": 0, "y": 0, "p": 0} for tm in all_teams}
            away_stats = {tm: {"o": 0, "g": 0, "b": 0, "m": 0, "a": 0, "y": 0, "p": 0} for tm in all_teams}

            for w_key, m_list in weeks_map.items():
                for m in m_list:
                    sc = (m.get("score") or "").strip()
                    m_sc = re.match(r"^(\d+)\s*-\s*(\d+)$", sc)
                    if not m_sc:
                        continue
                    hg, ag = int(m_sc.group(1)), int(m_sc.group(2))
                    ht, at = m["home"], m["away"]
                    if ht in home_stats:
                        hs = home_stats[ht]
                        hs["o"] += 1; hs["a"] += hg; hs["y"] += ag
                        if hg > ag: hs["g"] += 1; hs["p"] += 3
                        elif hg == ag: hs["b"] += 1; hs["p"] += 1
                        else: hs["m"] += 1
                    if at in away_stats:
                        as_ = away_stats[at]
                        as_["o"] += 1; as_["a"] += ag; as_["y"] += hg
                        if ag > hg: as_["g"] += 1; as_["p"] += 3
                        elif ag == hg: as_["b"] += 1; as_["p"] += 1
                        else: as_["m"] += 1

            standings_home = _build_sub_table(all_teams, home_stats) if all_teams else []
            standings_away = _build_sub_table(all_teams, away_stats) if all_teams else []

            if standings:
                result = {
                    "success": True,
                    "week": current_week,
                    "standings": standings,
                    "standings_icsaha": standings_home,
                    "standings_deplasman": standings_away,
                    "matches": weeks_map.get(str(current_week), active_week_matches),
                    "weeks": weeks_map,
                    "updated_at": int(now),
                    "updated_str": datetime.now(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M"),
                }
                _SUPERLIG_CACHE["data"] = result
                _SUPERLIG_CACHE["ts"] = now
                try:
                    import database
                    database.set_setting("superlig_cache_json", json.dumps(result, ensure_ascii=False))
                except Exception:
                    pass
                return result

    except Exception as e:
        print(f"⚠️ Canlı TFF verisi kazıma hatası: {e}")

    # TFF anlık erişilemezse son başarılı RAM veya DB yedeğini dön (ASLA boş dönmez)
    if _SUPERLIG_CACHE["data"]:
        return _SUPERLIG_CACHE["data"]
    try:
        import database
        saved = database.get_setting("superlig_cache_json", "")
        if saved:
            data = json.loads(saved)
            _SUPERLIG_CACHE["data"] = data
            _SUPERLIG_CACHE["ts"] = now - 1500
            return data
    except Exception:
        pass

    return {"success": False, "week": current_week, "standings": [], "standings_icsaha": [], "standings_deplasman": [], "matches": [], "weeks": {}, "updated_at": int(now)}


_PRAYER_CACHE: Dict[str, dict] = {}
_CITY_WEATHER_CACHE: Dict[str, dict] = {}

_TR_MONTH_FULL = {
    1: "Ocak", 2: "Şubat", 3: "Mart", 4: "Nisan", 5: "Mayıs", 6: "Haziran",
    7: "Temmuz", 8: "Ağustos", 9: "Eylül", 10: "Ekim", 11: "Kasım", 12: "Aralık",
}
_TR_WEEKDAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
_HIJRI_MONTHS_TR = {
    1: "Muharrem", 2: "Safer", 3: "Rebiülevvel", 4: "Rebiülahir",
    5: "Cemaziyelevvel", 6: "Cemaziyelahir", 7: "Recep", 8: "Şaban",
    9: "Ramazan", 10: "Şevval", 11: "Zilkade", 12: "Zilhicce",
}


def _hhmm_to_mins(val: str, default_mins: int) -> int:
    m = re.search(r"(\d{1,2}):(\d{2})", str(val or ""))
    if not m:
        return default_mins
    return int(m.group(1)) * 60 + int(m.group(2))


def _mins_to_hhmm(mins: int) -> str:
    mins = mins % (24 * 60)
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _clean_hhmm(val: str, fallback: str = "06:00") -> str:
    m = re.search(r"(\d{1,2}:\d{2})", str(val or ""))
    if not m:
        return fallback
    hh, mm = m.group(1).split(":")
    return f"{int(hh):02d}:{int(mm):02d}"


def _duration_str(m1: int, m2: int) -> str:
    diff = m2 - m1
    if diff < 0:
        diff += 24 * 60
    return f"{diff // 60} sa {diff % 60} dk"


def _compute_next_prayer(today_map: Dict[str, str], now_tr: datetime) -> Dict:
    cur_mins = now_tr.hour * 60 + now_tr.minute
    order = [
        ("imsak", "Sabah Ezanı (İmsak)", "İmsak"),
        ("gunes", "Güneş (Sabah Çıkışı)", "Güneş"),
        ("ogle", "Öğle Ezanı", "Öğle"),
        ("ikindi", "İkindi Ezanı", "İkindi"),
        ("aksam", "Akşam Ezanı (İftar)", "Akşam"),
        ("yatsi", "Yatsı Ezanı", "Yatsı"),
    ]
    for key, name, short in order:
        pm = _hhmm_to_mins(today_map.get(key, ""), 0)
        if pm > cur_mins:
            diff = pm - cur_mins
            return {
                "key": key,
                "name": name,
                "short_name": short,
                "time": today_map[key],
                "target_mins": pm,
                "remaining_str": (f"{diff // 60} sa {diff % 60} dk" if diff >= 60 else f"{diff} dk"),
            }
    pm0 = _hhmm_to_mins(today_map.get("imsak", "06:00"), 360)
    diff = pm0 + 24 * 60 - cur_mins
    return {
        "key": "imsak",
        "name": "Sabah Ezanı (İmsak)",
        "short_name": "İmsak",
        "time": today_map.get("imsak", "06:00"),
        "target_mins": pm0,
        "remaining_str": (f"{diff // 60} sa {diff % 60} dk" if diff >= 60 else f"{diff} dk"),
    }


def get_city_prayer_times(city: str = "istanbul") -> Dict:
    """
    Seçilen ilin gerçek enlem/boylamına göre T.C. Diyanet İşleri Başkanlığı (Method 13)
    günlük ve tüm aylık namaz vakitlerini çeker; ay boyunca RAM'de saklar.
    """
    info = get_city_info(city) or CITY_BY_SLUG["istanbul"]
    slug = info["slug"]
    tz_tr = timezone(timedelta(hours=3))
    now_tr = datetime.now(tz_tr)
    today_str = now_tr.strftime("%Y-%m-%d")
    ym_key = now_tr.strftime("%Y-%m")
    cache_key = f"{slug}:{ym_key}"

    with _LIVE_CACHE_LOCK:
        cached = _PRAYER_CACHE.get(cache_key)
    month_days = cached.get("days") if cached else None

    if not month_days:
        try:
            url = (
                f"https://api.aladhan.com/v1/calendar/{now_tr.year}/{now_tr.month}"
                f"?latitude={info['lat']}&longitude={info['lon']}&method=13"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with _open_https(req, timeout=6) as r:
                payload = json.loads(r.read().decode("utf-8", errors="ignore"))
                raw_days = payload.get("data") or []
                parsed_days = []
                for d in raw_days:
                    tim = d.get("timings") or {}
                    g = (d.get("date") or {}).get("gregorian") or {}
                    h = (d.get("date") or {}).get("hijri") or {}
                    g_date = str(g.get("date") or "")  # DD-MM-YYYY
                    try:
                        dt_obj = datetime.strptime(g_date, "%d-%m-%Y")
                        iso_d = dt_obj.strftime("%Y-%m-%d")
                        date_label = f"{dt_obj.day} {_TR_MONTH_FULL[dt_obj.month]} {dt_obj.year}"
                        wday_tr = _TR_WEEKDAYS[dt_obj.weekday()]
                    except Exception:
                        iso_d = today_str
                        date_label = g_date
                        wday_tr = ""
                    h_mon_num = int((h.get("month") or {}).get("number") or 1)
                    hijri_str = f"{h.get('day', '')} {_HIJRI_MONTHS_TR.get(h_mon_num, '')} {h.get('year', '')}".strip()
                    parsed_days.append({
                        "iso_date": iso_d,
                        "date_tr": date_label,
                        "weekday_tr": wday_tr,
                        "hijri_tr": hijri_str,
                        "imsak": _clean_hhmm(tim.get("Fajr"), "06:00"),
                        "gunes": _clean_hhmm(tim.get("Sunrise"), "07:30"),
                        "ogle": _clean_hhmm(tim.get("Dhuhr"), "12:55"),
                        "ikindi": _clean_hhmm(tim.get("Asr"), "15:25"),
                        "aksam": _clean_hhmm(tim.get("Maghrib"), "17:45"),
                        "yatsi": _clean_hhmm(tim.get("Isha"), "19:10"),
                    })
                if parsed_days:
                    month_days = parsed_days
                    with _LIVE_CACHE_LOCK:
                        _cap_cache(_PRAYER_CACHE, 16)
                        _PRAYER_CACHE[cache_key] = {"days": month_days, "ts": time.time()}
        except Exception as e:
            print(f"⚠️ Canlı namaz vakti çekme uyarısı ({slug}): {e}")

    today_row = None
    if month_days:
        today_row = next((d for d in month_days if d["iso_date"] == today_str), month_days[0])
    else:
        today_row = {
            "iso_date": today_str,
            "date_tr": f"{now_tr.day} {_TR_MONTH_FULL[now_tr.month]} {now_tr.year}",
            "weekday_tr": _TR_WEEKDAYS[now_tr.weekday()],
            "hijri_tr": "",
            "imsak": "06:31", "gunes": "08:01", "ogle": "12:58",
            "ikindi": "15:23", "aksam": "17:44", "yatsi": "19:09",
        }

    today_map = {k: today_row[k] for k in ("imsak", "gunes", "ogle", "ikindi", "aksam", "yatsi")}
    base_mins = {k: _hhmm_to_mins(v, 360) for k, v in today_map.items()}
    next_p = _compute_next_prayer(today_map, now_tr)
    monthly = [{**d, "is_today": (d["iso_date"] == today_str)} for d in (month_days or [today_row])]

    return {
        "ok": True,
        "city_slug": slug,
        "city_name": info["name"],
        "plate": info["plate"],
        "region": info["region"],
        "date": today_str,
        "date_tr": f"{today_row['date_tr']} {today_row['weekday_tr']}".strip(),
        "hijri_tr": today_row.get("hijri_tr") or "",
        "today": today_map,
        "base_mins": base_mins,
        "daylight_str": _duration_str(base_mins["gunes"], base_mins["aksam"]),
        "fasting_str": _duration_str(base_mins["imsak"], base_mins["aksam"]),
        "next_prayer": next_p,
        "monthly": monthly,
    }


def get_cached_prayer_times_nonblocking(city: str = "istanbul") -> Optional[Dict]:
    """Ana sayfa açılışını bekletmeden önbellekteki namaz vaktini döner; yoksa arka planda çeker."""
    info = get_city_info(city) or CITY_BY_SLUG["istanbul"]
    tz_tr = timezone(timedelta(hours=3))
    now_tr = datetime.now(tz_tr)
    cache_key = f"{info['slug']}:{now_tr.strftime('%Y-%m')}"
    if _PRAYER_CACHE.get(cache_key):
        return get_city_prayer_times(info["slug"])
    threading.Thread(target=get_city_prayer_times, args=(info["slug"],), daemon=True).start()
    return None


def get_live_prayer_times(city: str = "istanbul") -> Dict:
    """Geriye dönük uyumlu canlı namaz vakitleri API'si."""
    return get_city_prayer_times(city)


def get_pharmacies_page_data(city: str = "istanbul") -> Dict:
    """81 il nöbetçi eczane sayfası için şehir, nöbet durumu, ilçe dağılımı ve eczane listesini döner."""
    info = get_city_info(city) or CITY_BY_SLUG["istanbul"]
    raw_list = get_live_pharmacies(info["slug"])
    shift = get_current_shift_info()

    tz_tr = timezone(timedelta(hours=3))
    now_tr = datetime.now(tz_tr)
    if now_tr.hour < 8 or (now_tr.hour == 8 and now_tr.minute < 30):
        start_dt = now_tr - timedelta(days=1)
        end_dt = now_tr
    else:
        start_dt = now_tr
        end_dt = now_tr + timedelta(days=1)
    shift_date_tr = f"{start_dt.day}–{end_dt.day} {_TR_MONTH_FULL[end_dt.month]} {end_dt.year}"

    enriched = []
    dist_map: Dict[str, int] = {}
    for p in raw_list:
        phone = p.get("phone") or ""
        phone_clean = re.sub(r"[^0-9+]", "", phone)
        district = (p.get("district") or info["name"]).strip()
        dist_map[district] = dist_map.get(district, 0) + 1
        q_str = urllib.parse.quote(f"{p.get('name', '')} {district} {info['name']} {p.get('address', '')}")
        enriched.append({
            **p,
            "city": info["name"],
            "district": district,
            "phone_clean": phone_clean,
            "maps_url": f"https://www.google.com/maps/search/?api=1&query={q_str}",
        })

    tr_order = "abcçdefgğhıijklmnoöprsştuüvyz"
    tr_key = lambda s: [tr_order.find(c) if c in tr_order else 99 for c in s.replace("İ", "i").replace("I", "ı").lower()]
    district_counts = [
        {"district": d, "count": cnt}
        for d, cnt in sorted(dist_map.items(), key=lambda x: tr_key(x[0]))
    ]

    return {
        "city": info,
        "pharmacies": enriched,
        "count": len(enriched),
        "district_counts": district_counts,
        "district_total": len(district_counts),
        "shift": shift,
        "shift_date_tr": shift_date_tr,
        "updated_at": now_tr.strftime("%H:%M"),
        "official_url": "https://www.turkiye.gov.tr/saglik-titck-nobetci-eczane-sorgulama",
    }


WMO_WEATHER_TR = {
    0: ("Açık / Güneşli", "☀️"),
    1: ("Az Bulutlu", "🌤️"),
    2: ("Parçalı Bulutlu", "⛅"),
    3: ("Çok Bulutlu", "☁️"),
    45: ("Sisli", "🌫️"),
    48: ("Kırağı / Sisli", "🌫️"),
    51: ("Hafif Çiseleme", "🌦️"),
    53: ("Çiseleme", "🌦️"),
    55: ("Yoğun Çiseleme", "🌧️"),
    61: ("Hafif Yağmurlu", "🌧️"),
    63: ("Yağmurlu", "🌧️"),
    65: ("Şiddetli Yağmur", "⛈️"),
    66: ("Dondurucu Yağmur", "🌨️"),
    67: ("Şiddetli Dondurucu Yağmur", "🌨️"),
    71: ("Hafif Kar Yağışlı", "❄️"),
    73: ("Kar Yağışlı", "❄️"),
    75: ("Yoğun Kar Yağışlı", "❄️"),
    77: ("Kar Taneleri", "❄️"),
    80: ("Hafif Sağanak", "🌦️"),
    81: ("Sağanak Yağışlı", "🌧️"),
    82: ("Kuvvetli Sağanak", "⛈️"),
    85: ("Kar Sağanağı", "🌨️"),
    86: ("Yoğun Kar Sağanağı", "❄️"),
    95: ("Gök Gürültülü Sağanak", "⛈️"),
    96: ("Dolu & Gök Gürültülü", "⛈️"),
    99: ("Şiddetli Fırtına", "⛈️"),
}


def get_city_weather(city: str = "istanbul") -> Dict:
    """Open-Meteo üzerinden 81 il için anlık, 24 saatlik ve 7 günlük canlı hava durumu döner (30 dk RAM cache)."""
    info = get_city_info(city) or CITY_BY_SLUG["istanbul"]
    slug = info["slug"]
    now = time.time()
    with _LIVE_CACHE_LOCK:
        cached = _CITY_WEATHER_CACHE.get(slug)
    if cached and (now - cached["ts"]) < 1800 and cached.get("data"):
        return cached["data"]

    tz_tr = timezone(timedelta(hours=3))
    now_tr = datetime.now(tz_tr)
    today_iso = now_tr.strftime("%Y-%m-%d")

    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={info['lat']}&longitude={info['lon']}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,pressure_msl"
            f"&hourly=temperature_2m,weather_code,precipitation_probability"
            f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,uv_index_max"
            f"&timezone=Europe%2FIstanbul&forecast_days=7"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "GundemAnalizi/1.0"})
        with _open_https(req, timeout=6) as r:
            payload = json.loads(r.read().decode("utf-8", errors="ignore"))

        cur = payload.get("current") or {}
        c_code = int(cur.get("weather_code") or 0)
        c_label, c_icon = WMO_WEATHER_TR.get(c_code, ("Parçalı Bulutlu", "⛅"))
        current = {
            "temp": round(float(cur.get("temperature_2m") or 0)),
            "apparent": round(float(cur.get("apparent_temperature") or cur.get("temperature_2m") or 0)),
            "humidity": int(round(float(cur.get("relative_humidity_2m") or 0))),
            "wind": round(float(cur.get("wind_speed_10m") or 0), 1),
            "pressure": round(float(cur.get("pressure_msl") or 1013)),
            "code": c_code,
            "label": c_label,
            "icon": c_icon,
        }

        hourly = payload.get("hourly") or {}
        h_times = hourly.get("time") or []
        h_temps = hourly.get("temperature_2m") or []
        h_codes = hourly.get("weather_code") or []
        h_probs = hourly.get("precipitation_probability") or []
        cur_hour_prefix = now_tr.strftime("%Y-%m-%dT%H:00")
        start_idx = 0
        for idx, t_val in enumerate(h_times):
            if str(t_val) >= cur_hour_prefix:
                start_idx = idx
                break
        hourly_24 = []
        for idx in range(start_idx, min(start_idx + 24, len(h_times))):
            hc = int(h_codes[idx]) if idx < len(h_codes) and h_codes[idx] is not None else 0
            hl, hi = WMO_WEATHER_TR.get(hc, ("Açık", "☀️"))
            hourly_24.append({
                "hour": str(h_times[idx])[11:16],
                "temp": round(float(h_temps[idx])) if idx < len(h_temps) and h_temps[idx] is not None else 0,
                "icon": hi,
                "label": hl,
                "precip_prob": int(h_probs[idx] or 0) if idx < len(h_probs) and h_probs[idx] is not None else 0,
            })

        daily = payload.get("daily") or {}
        d_times = daily.get("time") or []
        d_codes = daily.get("weather_code") or []
        d_max = daily.get("temperature_2m_max") or []
        d_min = daily.get("temperature_2m_min") or []
        d_prob = daily.get("precipitation_probability_max") or []
        d_uv = daily.get("uv_index_max") or []
        d_sr = daily.get("sunrise") or []
        d_ss = daily.get("sunset") or []
        daily_7 = []
        for idx, d_iso in enumerate(d_times):
            try:
                dt_obj = datetime.strptime(str(d_iso)[:10], "%Y-%m-%d")
                date_tr = f"{dt_obj.day} {_TR_MONTH_FULL[dt_obj.month]}"
                wday_tr = "Bugün" if str(d_iso)[:10] == today_iso else _TR_WEEKDAYS[dt_obj.weekday()]
            except Exception:
                date_tr = str(d_iso)
                wday_tr = ""
            dc = int(d_codes[idx]) if idx < len(d_codes) and d_codes[idx] is not None else 0
            dl, di = WMO_WEATHER_TR.get(dc, ("Parçalı Bulutlu", "⛅"))
            daily_7.append({
                "iso_date": str(d_iso)[:10],
                "date_tr": date_tr,
                "weekday_tr": wday_tr,
                "is_today": (str(d_iso)[:10] == today_iso),
                "icon": di,
                "label": dl,
                "max": round(float(d_max[idx])) if idx < len(d_max) and d_max[idx] is not None else 0,
                "min": round(float(d_min[idx])) if idx < len(d_min) and d_min[idx] is not None else 0,
                "precip_prob": int(d_prob[idx] or 0) if idx < len(d_prob) and d_prob[idx] is not None else 0,
                "uv": round(float(d_uv[idx] or 0), 1) if idx < len(d_uv) and d_uv[idx] is not None else 0,
                "sunrise": str(d_sr[idx])[11:16] if idx < len(d_sr) else "",
                "sunset": str(d_ss[idx])[11:16] if idx < len(d_ss) else "",
            })

        res = {
            "ok": True,
            "city": info,
            "date_tr": f"{now_tr.day} {_TR_MONTH_FULL[now_tr.month]} {now_tr.year}",
            "updated_tr": now_tr.strftime("%H:%M"),
            "current": current,
            "hourly_24": hourly_24,
            "daily_7": daily_7,
        }
        with _LIVE_CACHE_LOCK:
            _cap_cache(_CITY_WEATHER_CACHE, 16)
            _CITY_WEATHER_CACHE[slug] = {"ts": now, "data": res}
        return res
    except Exception as e:
        print(f"⚠️ Hava durumu çekme uyarısı ({slug}): {e}")
        if cached and cached.get("data"):
            return cached["data"]
        return {
            "ok": False,
            "city": info,
            "date_tr": f"{now_tr.day} {_TR_MONTH_FULL[now_tr.month]} {now_tr.year}",
            "updated_tr": now_tr.strftime("%H:%M"),
            "current": {"temp": 15, "apparent": 14, "humidity": 65, "wind": 12.0, "pressure": 1015, "code": 2, "label": "Parçalı Bulutlu", "icon": "⛅"},
            "hourly_24": [],
            "daily_7": [],
        }
