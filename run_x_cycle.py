"""
X (Twitter) 7/24 Bağımsız Bulut & Yerel Döngüsü (@gndmanalizi)
- Canlı sitedeki /api/articles ve /rss.xml akışını tarar.
- Saat başı (55 dk kilit tamponuyla) 1 adet yüksek değerli, fotoğraflı tweet yayınlar.
"""
import json
import os
import sys
import time
import urllib.request
import feedparser
import requests
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

LOG_PATH = os.path.join(BASE_DIR, "x_daemon.log")
if sys.stdout is None or sys.stderr is None:
    _log_f = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
    sys.stdout = _log_f
    sys.stderr = _log_f
else:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from dotenv import load_dotenv
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

import config
import x_poster

HISTORY_FILE = os.path.join(BASE_DIR, "x_posted_history.json")
TEMP_IMG_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(TEMP_IMG_DIR, exist_ok=True)


def load_history() -> list:
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_history(history: list):
    """Paylaşılan (posted) kayıtlar ASLA atlanan kayıtlar yüzünden silinmez.
    Son 400 paylaşım + son 150 atlama kaydı tutulur (mükerrer kalkanı hafızası)."""
    try:
        posted = [h for h in history if isinstance(h, dict) and h.get("status") == "posted"][-400:]
        others = [h for h in history if isinstance(h, dict) and h.get("status") != "posted"][-150:]
        merged = sorted(posted + others, key=lambda h: float(h.get("ts", 0) or 0))
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"⚠️ Geçmiş kaydedilemedi: {e}")


def get_latest_articles_pool() -> list:
    """Önce canlı sitedeki /api/articles uç noktasından (gerçek kategorileriyle), yedek olarak RSS'ten çeker."""
    articles = []
    try:
        req = urllib.request.Request(
            "https://xn--gndemanalizi-dlb.com.tr/api/articles?limit=60",
            headers=config.get_internal_bot_headers()
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for a in data:
            slug = (a.get("slug") or "").strip()
            img_p = (a.get("image_path") or "").strip()
            safe_img = os.path.basename(img_p.replace("\\", "/")).split("?")[0] if img_p else ""
            img_url = f"https://xn--gndemanalizi-dlb.com.tr/images/{safe_img}?v=3" if safe_img else ""
            articles.append({
                "title": (a.get("title") or "").strip(),
                "summary": (a.get("summary") or "").strip(),
                "category": (a.get("category") or "Gündem").strip(),
                "slug": slug,
                "site_url": f"https://xn--gndemanalizi-dlb.com.tr/haber/{slug}",
                "image_url": img_url,
                "created_at": str(a.get("created_at") or "").strip(),
                "article_source": (a.get("source") or "").strip(),
                "source": "api"
            })
    except Exception as e:
        print(f"⚠️ Canlı API okunamadı ({e}), RSS deneniyor...")

    if not articles:
        rss_url = "https://xn--gndemanalizi-dlb.com.tr/rss.xml"
        try:
            feed = feedparser.parse(rss_url)
            for entry in feed.entries:
                img_url = entry.enclosures[0].href if (hasattr(entry, "enclosures") and entry.enclosures) else None
                slug = entry.link.rstrip("/").split("/")[-1]
                articles.append({
                    "title": entry.title,
                    "summary": getattr(entry, "description", ""),
                    "category": getattr(entry, "category", "Gündem") or "Gündem",
                    "slug": slug,
                    "site_url": entry.link,
                    "image_url": img_url,
                    "created_at": getattr(entry, "published", "") or "",
                    "article_source": "",
                    "source": "rss"
                })
        except Exception as e:
            print(f"⚠️ RSS okunamadı: {e}")

    return articles


def _article_age_hours(created_at_str: str) -> float:
    """TSİ (UTC+3) created_at veya RFC822 tarihten makalenin kaç saatlik olduğunu döner (bilinmiyorsa 3.0)."""
    from datetime import datetime, timezone, timedelta
    raw = (created_at_str or "").strip()
    if not raw:
        return 3.0
    tr_tz = timezone(timedelta(hours=3))
    now_tr = datetime.now(tr_tz)
    try:
        clean = raw.split(".")[0].replace("T", " ")[:19]
        dt = datetime.strptime(clean, "%Y-%m-%d %H:%M:%S").replace(tzinfo=tr_tz)
        return max(0.0, (now_tr - dt).total_seconds() / 3600.0)
    except Exception:
        pass
    try:
        from email.utils import parsedate_to_datetime
        dt2 = parsedate_to_datetime(raw)
        if dt2.tzinfo is None:
            dt2 = dt2.replace(tzinfo=tr_tz)
        return max(0.0, (now_tr - dt2).total_seconds() / 3600.0)
    except Exception:
        return 3.0


def normalize_text_loose(t: str) -> str:
    if not t:
        return ""
    t = t.lower().replace("ı", "i").replace("ğ", "g").replace("ü", "u").replace("ş", "s").replace("ö", "o").replace("ç", "c")
    return re.sub(r'[^a-z0-9\s]', ' ', t)


_AUTO_TOPIC_REGEX = re.compile(
    r'\b(togg|t10x|t10f|ferrari|mercedes|bmw|audi|volkswagen|renault|peugeot|fiat|egea|clio|'
    r'toyota|hyundai|honda|ford|skoda|karoq|octavia|volvo|nissan|chery|byd|tesla|porsche|'
    r'lamborghini|maserati|citroen|opel|dacia|kia|seat|cupra|lexus|corvette|suv|sedan|hatchback|'
    r'otomobil\w*|otomotiv\w*|hibrit|elektrikli araç\w*|kış lastiği|araç bakım\w*|sürüş güvenliği)\b',
    re.I
)


_WORLD_DIPLOMACY_RE = re.compile(
    r'\b(dışişleri\s+bakan\w*|nato|brüksel|birleşmiş\s+milletler|bm\b|kremlin|beyaz\s+saray|'
    r'ukrayna|lübnan|gazze|israil|iran|rusya|çin\b|trump|putin|avrupa\s+birliği)\b',
    re.I,
)
_ECONOMY_X_RE = re.compile(
    r'\b(enflasyon|tüfe|tüik|asgari\s+ücret\w*|emekli\w*|memur\s+zamm\w*|tcmb|merkez\s+bankası|'
    r'faiz\w*|altın\w*|dolar\w*|euro\b|borsa|bist\b|vergi\w*|ötv|mtv|kira\s+artış\w*|kredi\w*|mevduat\w*|sgk\b)\b',
    re.I,
)
_SPORTS_X_RE = re.compile(
    r'\b(fenerbahçe\w*|galatasaray\w*|beşiktaş\w*|trabzonspor\w*|süper\s+lig\w*|şampiyonlar\s+ligi|uefa|milli\s+takım\w*)\b',
    re.I,
)
_TECH_X_RE = re.compile(
    r'\b(yapay\s+zeka|openai|chatgpt|nvidia|apple|iphone\w*|btk\b|imei\b|siber\s+güvenlik)\b',
    re.I,
)
_HEALTH_X_RE = re.compile(
    r'\b(sağlık\s+bakanlığ\w*|mhrs|ketem|gss\b|katılım\s+pay\w*|kanser\w*|enfeksiyon\w*|hpv|aşı\b|hastane\w*)\b',
    re.I,
)
_EDU_X_RE = re.compile(
    r'\b(meb|mill[iî]\s+eğitim\w*|ösym|yks|lgs|kpss|yarıyıl\s+tatil\w*|ara\s+tatil)\b',
    re.I,
)


def detect_effective_category(title: str, summary: str, raw_cat: str = "Gündem") -> str:
    """Karttaki kategori rozetinin içerikle %100 uyuşmasını sağlar (örn. NATO/Dışişleri -> Dünya)."""
    t_only = (title or "").strip()
    combined = f"{t_only} {(summary or '')[:180]}"
    if _SPORTS_X_RE.search(t_only):
        return "Spor"
    if _AUTO_TOPIC_REGEX.search(combined) and not _ECONOMY_X_RE.search(t_only):
        return "Otomobil"
    if _WORLD_DIPLOMACY_RE.search(t_only) and not _ECONOMY_X_RE.search(t_only):
        return "Dünya"
    if _HEALTH_X_RE.search(t_only):
        return "Sağlık"
    if _EDU_X_RE.search(t_only):
        return "Eğitim"
    if _ECONOMY_X_RE.search(t_only):
        return "Ekonomi"
    if _TECH_X_RE.search(t_only):
        return "Teknoloji"
    return (raw_cat or "Gündem").strip().title()


def extract_key_entities(text: str) -> set:
    """Metindeki gerçek özel isimleri ve kilit kurum/kişi adlarını çıkarır (Başlık büyük harf gürültüsünü eler)."""
    if not text:
        return set()
    proper_nouns = re.findall(r'\b[A-ZÇĞİÖŞÜ][a-zçğıöşü]{3,}\b', text)
    acronyms = re.findall(r'\b[A-ZÇĞİÖŞÜ]{2,}\b', text)
    res = set(normalize_text_loose(p).strip() for p in proper_nouns + acronyms if p)
    common_stops = {
        "turkiye", "bakan", "baskan", "baskani", "bakanligi", "haber", "bugun", "resmi", "karar", "sayisi",
        "yeni", "eski", "donem", "icin", "yuksek", "milli", "egitim", "saglik", "ekonomi", "teknoloji",
        "otomobil", "otomotiv", "dunya", "gundem", "spor", "super", "sampiyonlar", "ligi", "ligde",
        "avrupa", "uefa", "fifa", "futbol", "basketbol", "voleybol", "kadin", "erkek", "cocuk",
        "cocuklar", "genel", "merkez", "merkezi", "kurulu", "kurumu", "birligi", "federasyonu",
        "universitesi", "fakultesi", "belediyesi", "valiligi", "emniyet", "mudurlugu", "istanbul", "ankara",
        "izmir", "bursa", "antalya", "adana", "konya", "gaziantep", "hatay", "model", "modelleri",
        "serisi", "devlet", "devletleri", "birlesik", "amerika", "abd", "ingiltere", "almanya", "fransa",
        "rusya", "ukrayna", "iran", "israil", "filistin", "meksika", "cin", "japonya", "irlanda",
        "kuresel", "uluslararasi", "ulusal", "buyuk", "kucuk", "orta", "uzun",
        "kisa", "ozel", "kritik", "onemli", "tarihi", "rekor", "rekoru", "satis", "fiyat", "fiyatlari",
        "piyasa", "piyasasinda", "sektor", "sektorel", "bolge", "bolgesinde", "ucuncu", "ikinci", "ceyrek", "ceyrekte",
        "arastirma", "arastirmasi", "rapor", "raporu", "hamle", "hamlesi", "hamlesiyle",
        "yapay", "zeka", "yari", "iletken", "devi", "devleri", "sirket", "sirketi", "girisim", "girisimleri", "girisimlerine",
        "olarak", "sonra", "once", "karsi", "arasinda", "uzerinde", "altinda", "icinde", "boyunca",
        "kadar", "gore", "daha", "cok", "ilk", "son", "tum", "her", "bir", "iki", "uc", "dort",
        "bes", "alti", "yedi", "sekiz", "dokuz", "on", "yil", "yillik", "aylik", "gunluk", "saat",
        "dakika", "saniye", "hafta", "haftanin", "teknik", "detaylar", "detaylari", "aciklandi",
        "belli", "oldu", "basladi", "geliyor", "geri", "sayim", "mucadelesi", "maci", "kadrosu",
        "transfer", "sezon", "sezonu", "kupasi", "turk", "alman", "amerikan", "ispanyol", "ingiliz"
    }
    return {w for w in (res - common_stops) if len(w) >= 3}


_SUMMARY_STOPWORDS = {
    "olarak", "sonra", "once", "karsi", "arasinda", "uzerinde", "altinda", "icinde", "boyunca",
    "kadar", "gore", "daha", "cok", "ilk", "son", "tum", "her", "bir", "iki", "uc", "dort",
    "bes", "alti", "yedi", "sekiz", "dokuz", "on", "yil", "yillik", "aylik", "gunluk", "saat",
    "icin", "olan", "oldu", "oldugu", "edildi", "etti", "yapildi", "yapti", "verdi", "aldi",
    "devam", "yeni", "buyuk", "onemli", "kritik", "kuresel", "turkiye", "tarafindan", "birlikte",
    "kapsaminda", "nedeniyle", "ragmen", "iliskin", "konusunda", "hakkinda", "uzere"
}


def is_duplicate_story(candidate_title: str, candidate_summary: str, candidate_slug: str, history: list) -> tuple:
    """
    Haberin başlığı tamamen farklı olsa bile; içerik, özet, kişi ve kurum adlarını
    tarayarak aynı olayın ikinci kez paylaşılmasını %100 engeller.
    """
    cand_norm_title = normalize_text_loose(candidate_title)
    cand_title_words = set(w for w in cand_norm_title.split() if len(w) >= 4 and w not in _SUMMARY_STOPWORDS)
    cand_entities = extract_key_entities(candidate_title + " " + candidate_summary)
    cand_norm_summary = normalize_text_loose(candidate_summary)[:220]
    cand_sum_words = set(w for w in cand_norm_summary.split() if len(w) >= 4 and w not in _SUMMARY_STOPWORDS)

    for h in history:
        if not isinstance(h, dict):
            continue
        h_slug = h.get("slug", "")
        h_title = h.get("title", "")
        h_summary = h.get("summary", "")

        # 1. Birebir Slug veya Başlık Eşleşmesi
        if candidate_slug and candidate_slug == h_slug:
            return True, f"Birebir slug eşleşmesi: {h_slug}"

        # Aşağıdaki benzerlik kontrolleri yalnızca GERÇEKTEN paylaşılmış haberlerle yapılır
        if h.get("status") != "posted":
            continue
        
        h_norm_title = normalize_text_loose(h_title)
        if cand_norm_title and h_norm_title:
            if cand_norm_title == h_norm_title:
                return True, f"Birebir başlık eşleşmesi: {h_title[:35]}"
            if len(cand_norm_title) > 20 and cand_norm_title in h_norm_title:
                return True, f"Başlık içerme: {h_title[:35]}"
            if len(h_norm_title) > 20 and h_norm_title in cand_norm_title:
                return True, f"Başlık içerme: {h_title[:35]}"

        # 2. Başlık Kelime Benzerliği (%65+ ve en az 3 ortak anlamlı kelime)
        h_title_words = set(w for w in h_norm_title.split() if len(w) >= 4 and w not in _SUMMARY_STOPWORDS)
        title_common = (cand_title_words & h_title_words) if (cand_title_words and h_title_words) else set()
        if len(title_common) >= 3 and len(title_common) / max(len(cand_title_words), 1) >= 0.65:
            return True, f"Başlık kelime benzerliği ({len(title_common)} kelime): {h_title[:35]}"

        # 3. İÇERİK & ÖZET BENZERLİĞİ (Gerçek kelime kesişimi + kelime dizisi benzerliği)
        if h_summary and candidate_summary:
            import difflib
            h_norm_summary = normalize_text_loose(h_summary)[:220]
            h_sum_words = set(w for w in h_norm_summary.split() if len(w) >= 4 and w not in _SUMMARY_STOPWORDS)
            sum_common = (cand_sum_words & h_sum_words) if (cand_sum_words and h_sum_words) else set()

            # Karakter bazlı SequenceMatcher alakasız Türkçe cümlelerde %45-52 ürettiği için
            # kelime dizisi bazlı SequenceMatcher + anlamlı kelime kesişimi birlikte kontrol edilir
            word_seq_ratio = difflib.SequenceMatcher(None, cand_norm_summary.split(), h_norm_summary.split()).ratio()
            if word_seq_ratio >= 0.55 and len(sum_common) >= 5:
                return True, f"Özet/İçerik benzerliği (%{int(word_seq_ratio*100)} aynı metin): {h_title[:35]}"

            if len(sum_common) >= 7 and len(sum_common) / max(len(cand_sum_words), 1) >= 0.50 and len(title_common) >= 1:
                return True, f"Özet ortak terimleri ({len(sum_common)} kelime): {h_title[:35]}"

        # 4. KİŞİ / KURUM / OLAY VARLIK EŞLEŞMESİ (Yalnızca son 24 saatteki haberlerle ve başlık bağlamıyla kontrol edilir)
        try:
            h_ts_ent = float(h.get("ts", 0) or 0)
        except Exception:
            h_ts_ent = 0.0
        if time.time() - h_ts_ent < 86400:
            h_entities = extract_key_entities(h_title + " " + h_summary)
            if cand_entities and h_entities:
                common_ent = cand_entities & h_entities
                title_overlap = len(title_common)
                if (len(common_ent) >= 3 and title_overlap >= 2) or (len(common_ent) >= 2 and title_overlap >= 3):
                    return True, f"Ortak varlıklar ({', '.join(list(common_ent)[:3])}): {h_title[:35]}"

        # 5. SPOR KULÜBÜ KORUMASI: Son 6 saatte aynı kulüp hakkında haber paylaşıldıysa mükerrer say
        MAJOR_CLUBS = ["fenerbahce", "galatasaray", "besiktas", "trabzonspor"]
        cand_lower = cand_norm_title.lower()
        h_lower = h_norm_title.lower()
        for club in MAJOR_CLUBS:
            if club in cand_lower and club in h_lower:
                try:
                    h_ts = float(h.get("ts", 0))
                    if time.time() - h_ts < 21600:  # 6 saat kilit
                        return True, f"Aynı kulüp ({club.title()}) son 6 saatte paylaşıldı: {h_title[:35]}"
                except Exception:
                    pass

    return False, ""


def is_placeholder_image(path: str) -> bool:
    """Sitenin fotoğraf bulamayınca ürettiği tüm yapay yazılı kart görsellerini tespit eder."""
    try:
        import image_generator
        if image_generator.is_synthetic_card_image(path):
            return True
        from PIL import Image, ImageStat
        im = Image.open(path).convert("RGB").resize((128, 72))
        top = ImageStat.Stat(im.crop((0, 0, 128, 3))).mean
        mid = ImageStat.Stat(im.crop((20, 30, 108, 55))).stddev
        return top[0] > 170 and top[1] < 80 and top[2] < 80 and max(mid) < 18
    except Exception:
        return False


def _due_market_slot(history: list) -> str:
    """Hafta içi 09:20-10:15 ('open') ve 18:05-18:55 ('close') TSİ arası bekleyen piyasa özet slotunu döner."""
    from datetime import datetime, timezone, timedelta
    now_tr = datetime.now(timezone(timedelta(hours=3)))
    if now_tr.weekday() >= 5:
        return ""
    hm = now_tr.hour * 60 + now_tr.minute
    day_str = now_tr.strftime("%Y-%m-%d")
    slot = ""
    if 9 * 60 + 20 <= hm <= 10 * 60 + 15:
        slot = "open"
    elif 18 * 60 + 5 <= hm <= 18 * 60 + 55:
        slot = "close"
    if not slot:
        return ""
    slug_key = f"market_{slot}_{day_str}"
    if any(isinstance(h, dict) and h.get("slug") == slug_key and h.get("status") == "posted" for h in (history or [])):
        return ""
    return slot


def _maybe_post_market_brief(history: list, force: bool = False) -> bool:
    """Hafta içi 09:30 / 18:15 canlı piyasa özetini %100 linksiz paylaşır."""
    from datetime import datetime, timezone, timedelta
    slot = _due_market_slot(history)
    if not slot:
        return False
    now_tr = datetime.now(timezone(timedelta(hours=3)))
    slug_key = f"market_{slot}_{now_tr.strftime('%Y-%m-%d')}"
    res = x_poster.post_market_brief_to_x(slot=slot, force=force)
    st = res.get("status")
    if st in ("success", "already_posted", "uncertain"):
        rec = {
            "slug": slug_key,
            "title": f"Canlı Piyasa Özeti ({slot})",
            "summary": (res.get("text") or "")[:240],
            "category": "Ekonomi",
            "status": "posted",
            "url": res.get("url", "https://x.com/gndmanalizi"),
            "ts": time.time(),
        }
        if st != "success":
            rec["note"] = st
        history.append(rec)
        save_history(history)
        return True
    return False


_X_WALLET_BOOST_RE = re.compile(
    r"\b(emekli\w*|asgari\s+ücret\w*|maaş\w*|memur\s+zamm\w*|sgk\b|gss\b|prim\w*|"
    r"akaryakıt\w*|benzin\w*|motorin\w*|lpg\b|kredi\s+faiz\w*|mevduat\s+faiz\w*|"
    r"ötv\b|kdv\b|vergi\w*|kira\w*|enflasyon\w*|elektrik\s+zamm\w*|doğalgaz\w*)\b",
    re.I,
)
_X_BREAKING_SOCIAL_BOOST_RE = re.compile(
    r"\b(şehit\w*|terör\w*|kara\s+para|vurgun\w*|yasa\s*dışı\s+bahis\w*|dolandırıcılık\w*|"
    r"cinayet\w*|silahlı\s+kavga\w*|bıçaklı\s+kavga\w*|silahlı\s+saldırı\w*|"
    r"gözaltı\w*|tutuklan\w*|büyük\s+operasyon\w*|deprem\w*)\b",
    re.I,
)
_X_BORING_CORP_RE = re.compile(
    r"\b(kap\s+bildirim\w*|genel\s+kurul\w*|temettü\s+dağıt\w*|pay\s+geri\s+alım\w*|"
    r"sermaye\s+artırım\w*|tahvil\s+ihrac\w*|konferansında\s+konuştu|finansal\s+sonuçlarını\s+açıkladı)\b",
    re.I,
)
_X_TR_RELEVANCE_RE = re.compile(
    r"\b(türkiye\w*|türk\w*|istanbul\w*|ankara\w*|izmir\w*|tbmm|erdoğan|tcmb|meb|ösym|sgk|tüik)\b",
    re.I,
)
_X_FOREIGN_ONLY_RE = re.compile(
    r"\b(ingiltere\w*|fransa\w*|almanya\w*|japonya\w*|avustralya\w*|kanada\w*|pekin\w*|tokyo\w*|londra\w*)\b",
    re.I,
)
_X_GLOBAL_MACRO_RE = re.compile(
    r"\b(altın\w*|dolar\w*|bitcoin\w*|fed\b|nato\b|trump|putin|savaş\w*)\b",
    re.I,
)
_X_TRUE_FLASH_RE = re.compile(
    r"\b(şehit\w*|terör\s+saldır\w*|bombalı\s+saldır\w*|deprem\w*|sokağa\s+çıkma|olağanüstü\s+hal|"
    r"faiz\s+karar\w*|asgari\s+ücret\s+(?:belli\s+oldu|açıklandı)|enflasyon\s+açıklandı|"
    r"büyük\s+operasyon\w*|tutuklandı|gözaltına\s+alındı|istifa\s+etti|görevden\s+alındı)\b",
    re.I,
)


def _social_priority_adjustment(title: str, summary: str = "") -> int:
    """Sosyal medya (X) etkileşim önceliği: Türkiye + cüzdan ekonomisi + acil asayiş/şehit artı, boş KAP/uzak dış eksi."""
    text = f"{title or ''} {summary or ''}"
    delta = 0
    if _X_WALLET_BOOST_RE.search(text):
        delta += 55
    if _X_BREAKING_SOCIAL_BOOST_RE.search(text):
        delta += 95
    if _X_TR_RELEVANCE_RE.search(text):
        delta += 45
    elif _X_FOREIGN_ONLY_RE.search(text) and not _X_GLOBAL_MACRO_RE.search(text):
        delta -= 70
    if _X_BORING_CORP_RE.search(text):
        delta -= 65
    return delta


def has_flash_breaking_candidate() -> bool:
    """
    Gerçek ulusal kırılma & piyasa özeti flaş kontrolü:
    - Bekleyen hafta içi 09:30 / 18:15 piyasa özeti varsa veya
    - Son 30 dk (<=0.50 saat) içinde yayınlanmış, _X_TRUE_FLASH_RE eşleşen ve ham skoru >=160 olan haber varsa True döner.
    """
    if x_poster.is_quiet_hours():
        return False
    history = load_history()
    if _due_market_slot(history):
        return True
    try:
        pool = get_latest_articles_pool()
        if not pool:
            return False
        import news_fetcher
        for art in pool[:15]:
            age_h = _article_age_hours(art.get("created_at", ""))
            if age_h > 0.50:
                continue
            title = (art.get("title") or "").strip()
            summary = (art.get("summary") or "").strip()
            slug = (art.get("slug") or "").strip()
            dup, _ = is_duplicate_story(title, summary, slug, history)
            if dup:
                continue
            eff_cat = detect_effective_category(title, summary, art.get("category", "Gündem"))
            if not x_poster.is_worthy_for_x(title, summary, eff_cat)[0]:
                continue
            if not _X_TRUE_FLASH_RE.search(f"{title} {summary}"):
                continue
            raw_sc = news_fetcher.calculate_virality_score(title, summary, eff_cat) + _social_priority_adjustment(title, summary)
            if raw_sc >= 160:
                return True
    except Exception:
        return False
    return False


def run_cycle(force: bool = False, max_attempts: int = 3) -> bool:
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now_str}] 🚀 [X Auto-Poster] Kontrol başlatılıyor...")

    allowed, reason = x_poster.can_post_to_x(force=force)
    if not allowed:
        print(f"⏳ [X Auto-Poster] {reason}")
        return False

    history = load_history()
    if _maybe_post_market_brief(history, force=force):
        return True

    articles = get_latest_articles_pool()
    if not articles:
        print("ℹ️ Şu an taranacak haber bulunamadı.")
        return False

    recent_posted = [h for h in history if isinstance(h, dict) and h.get("status") == "posted"][-4:]
    recent_cats = [
        detect_effective_category(h.get("title", ""), h.get("summary", ""), h.get("category", "Gündem"))
        for h in recent_posted
    ]

    # 🚀 X BÜYÜME SIRALAMASI (Sert <=6 Saat Tazelik + Özel Dosya Önceliği + Kategori Rotasyonu):
    # - Normal haberlerde >6 saat bayat haberler X'e çıkarılmaz (17 saatlik bayat gündem sonlandırıldı).
    # - Yalçın Çelik Özel Dosyaları ("Gündem Analizi Özel") <=72 saat içinde +120 Bookmark/Repost önceliği alır.
    fresh_articles = []
    try:
        import news_fetcher
        for art in articles:
            age_h = _article_age_hours(art.get("created_at", ""))
            art["age_hours"] = round(age_h, 2)
            is_special = (art.get("article_source") or "").strip() == "Gündem Analizi Özel"
            art["is_special"] = is_special
            if is_special:
                if age_h > 72.0:
                    continue
            elif age_h > 6.0:
                continue

            eff_cat = detect_effective_category(
                art.get("title", ""),
                art.get("summary", ""),
                art.get("category", "Gündem")
            )
            art["effective_category"] = eff_cat
            score = news_fetcher.calculate_virality_score(
                art.get("title", ""),
                art.get("summary", ""),
                eff_cat
            ) + _social_priority_adjustment(
                art.get("title", ""),
                art.get("summary", ""),
            )
            if is_special:
                score += 120
            if age_h <= 1.0:
                score += 180
            elif age_h <= 2.0:
                score += 130
            elif age_h <= 3.0:
                score += 80
            elif age_h <= 5.0:
                score += 20
            if eff_cat in ("Gündem", "Ekonomi", "Dünya"):
                score += 15
            if eff_cat == "Otomobil" and "Otomobil" in recent_cats[-3:]:
                score -= 80
            elif recent_cats and eff_cat == recent_cats[-1]:
                score -= 40
            elif len(recent_cats) >= 2 and eff_cat == recent_cats[-2]:
                score -= 20
            art["virality_score"] = score
            fresh_articles.append(art)
        fresh_articles.sort(key=lambda x: x.get("virality_score", 0), reverse=True)
        articles = fresh_articles
    except Exception as e:
        print(f"⚠️ Virallik puanı sıralama uyarısı: {e}")

    if not articles:
        print("ℹ️ Son 6 saat içinde X paylaşımına uygun taze haber bulunamadı.")
        return False

    posted_slugs = {h.get("slug") for h in history if isinstance(h, dict)}
    posted_titles = {h.get("title") for h in history if isinstance(h, dict)}

    attempts = 0
    for art in articles:
        if attempts >= max_attempts:
            print(f"⚠️ {max_attempts} paylaşım denemesi başarısız oldu, bu tur sonlandırılıyor.")
            break
        title = art.get("title", "").strip()
        summary = art.get("summary", "").strip()
        category = art.get("category", "Gündem")
        slug = art.get("slug", "")
        site_url = art.get("site_url", "")

        dup, dup_reason = is_duplicate_story(title, summary, slug, history)
        if not title or dup:
            if dup:
                print(f"⏩ [Mükerrer Haber Kalkanı] Atlandı: {title[:35]}... ({dup_reason})")
            continue

        eff_cat = art.get("effective_category") or detect_effective_category(title, summary, category)
        worthy, w_reason = x_poster.is_worthy_for_x(title, summary, eff_cat)
        if not worthy:
            history.append({"slug": slug, "title": title, "status": "skipped", "reason": w_reason, "ts": time.time()})
            save_history(history)
            print(f"⏩ [Kalite Filtresi] Atlandı ({title[:35]}...): {w_reason}")
            continue

        local_img = art.get("image_path")
        if not local_img and art.get("image_url"):
            try:
                img_resp = requests.get(art["image_url"], timeout=15, headers=config.get_internal_bot_headers())
                if img_resp.status_code == 200 and len(img_resp.content) > 4000:
                    temp_img_path = os.path.join(TEMP_IMG_DIR, f"x_temp_{slug[:20]}.jpg")
                    with open(temp_img_path, "wb") as f:
                        f.write(img_resp.content)
                    local_img = temp_img_path
            except Exception as e:
                print(f"⚠️ Görsel indirilemedi: {e}")

        if not local_img or not os.path.exists(local_img):
            print(f"⏩ [Görsel Zorunlu] Görseli olmayan haber atlandı: {title[:40]}")
            continue

        if is_placeholder_image(local_img):
            history.append({"slug": slug, "title": title, "status": "skipped", "reason": "Gerçek fotoğraf yok (yazılı kart)", "ts": time.time()})
            save_history(history)
            print(f"⏩ [Görsel Zorunlu] Gerçek fotoğrafı olmayan (yazılı kart) haber atlandı: {title[:40]}")
            continue

        is_special = bool(art.get("is_special"))
        attempts += 1
        print(f"🎯 [X Paylaşım Adayı] Kategori: {eff_cat} | Yaş: {art.get('age_hours', '?')}s | Skor: {art.get('virality_score', 0)} | Başlık: {title}")

        res = x_poster.post_article_to_x(
            title=title,
            summary=summary,
            site_url=site_url,
            image_path=local_img,
            category=eff_cat,
            force=force,
            is_special=is_special,
        )

        if res.get("status") == "success":
            history.append({
                "slug": slug,
                "title": title,
                "summary": summary[:250],
                "category": art.get("effective_category", category),
                "status": "posted",
                "url": res.get("url"),
                "ts": time.time()
            })
            save_history(history)
            print(f"🎉 [X Auto-Poster] Başarıyla tweetlendi: {title}")
            return True
        elif res.get("status") == "already_posted":
            history.append({
                "slug": slug,
                "title": title,
                "status": "posted",
                "url": res.get("url", "https://x.com/gndmanalizi"),
                "ts": time.time()
            })
            save_history(history)
            print(f"🛡️ [X Auto-Poster] Canlı profilde zaten tespit edildi, mükerrer önlendi: {title}")
            continue
        elif res.get("status") == "uncertain":
            history.append({
                "slug": slug,
                "title": title,
                "summary": summary[:250],
                "status": "posted",
                "url": "https://x.com/gndmanalizi",
                "note": "uncertain",
                "ts": time.time()
            })
            save_history(history)
            print(f"⚠️ [X Auto-Poster] Gönderim sonucu belirsiz; mükerrer riskine karşı paylaşıldı sayıldı: {title}")
            return True
        else:
            print(f"⚠️ Paylaşım hatası ({res}), sıradaki haber deneniyor...")
            continue

    print("ℹ️ Şu an paylaşılacak yeni kaliteli haber bulunamadı.")
    return False


if __name__ == "__main__":
    force_mode = "--force" in sys.argv
    run_cycle(force=force_mode)
