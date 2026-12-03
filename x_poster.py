"""
X (Twitter) Profesyonel Paylaşım ve Kalite Kalkanı (@gndmanalizi)
- Playwright Web Motoru Destekli (%100 Ücretsiz, Sıfır API Ücreti, Kesintisiz)
- Çöp / Magazin / Tık Tuzağı Engelleyici (Seçici Kalite Filtresi)
- Otomatik Zaman Kilidi & Gece Sessiz Saatler Koruyucusu (Günde ~20 tweet kotası)
- Kristal Netliğinde Haber Kartı Görseli & Video Desteği
"""
import os
import io
import time
import base64
import requests
import re
from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional
from PIL import Image

import config

# Doğrulanmış Oturum Çerezleri (@gndmanalizi) - GitHub Secrets / .env ortam değişkeninden okunur
TWITTER_AUTH_TOKEN = os.getenv("TWITTER_AUTH_TOKEN", "").strip()
TWITTER_CT0 = os.getenv("TWITTER_CT0", "").strip()

TR_TZ = timezone(timedelta(hours=3))

# Tweet sıklığı (Tam 50 dakikalık alt kilit tamponu)
X_COOLDOWN_MINUTES = float(os.getenv("X_COOLDOWN_MINUTES", 50.0))

_X_HARD_BAN_RE = re.compile(
    r"\b(intihar\w*|cinsel\s+(?:istismar|taciz)\w*)\b",
    re.I,
)
_X_NO_QUESTION_RE = re.compile(
    r"\b(şehit\w*|terör\w*|cinayet\w*|bıçakla\w*|öldür\w*|ölüm\w*|intihar\w*|"
    r"tabut\w*|cenaze\w*|can\s+kayb\w*|\d+\s+ölü\b|kavga\w*|saldırı\w*|"
    r"gözaltı\w*|tutuklan\w*|kara\s+para|vurgun\w*|operasyon\w*|kaza\w*|deprem\w*)\b",
    re.I,
)
_X_FOREIGN_SCIENCE_FILLER_RE = re.compile(
    r"\b(ingiltere|fransa|almanya|japonya|avustralya|kanada|isveç|norveç|finlandiya)"
    r"'(?:da|de)\s+(?:geliştirilen|yapılan\s+araştırma|bilim\s+insanları|araştırmacılar)\b",
    re.I,
)
_X_TR_CONTEXT_RE = re.compile(r"\b(türkiye\w*|türk\w*|ankara\w*|istanbul\w*)\b", re.I)

# -------------------------------------------------------------
# 🛡️ ÇÖP & TIK TUZAĞI (CLICKBAIT) ENGELLEYİCİ LİSTESİ
# -------------------------------------------------------------
JUNK_KEYWORDS = [
    # Magazin & Şöhret Dedikoduları
    "kimdir", "nereli", "nerelidir", "kaç yaşında", "sevgilisi", "eşi kim",
    "bomba iddia", "şok eden", "burç", "astroloji", "magazin", "evlilik",
    "göz kamaştırdı", "sosyal medyayı salladı", "can yeleği", "bikinili", "dekolteli",
    "dudak uçuklattı", "ağızları açık bıraktı", "görenler şaştı", "gözyaşlarına boğuldu",
    "survivor", "masterchef", "dizi fragmanı", "yalı çapkını", "kızılcık şerbeti",
    "şaşırtan olay", "yürek yakan", "kahreden", "inanılmaz görüntü",

    # Önemsiz Küçük Yerel Asayiş / Basit Trafik Olayları
    "kaldırıma çıktı", "tır devrildi", "direğe çarptı", "hafif ticari araç",
    "maddi hasarlı kaza", "komşuların kavgası", "balkondan düştü",
    "sokak köpeği kovaladı", "pazarcı kavgası", "apartmanda yangın paniği",

    # Reklam ve Tanıtım Tuzakları
    "sponsorlu", "tanıtım bülteni", "indirim kodu", "fırsatı kaçırma", "tıkla izle",

    # X'te Sıfır Etkileşim Getiren Niş / Teknik Servis / Uzak Dolgu Konular
    "teknik servis", "onarım rehberi", "laptop kullanıcıları", "nasıl yapılır",
    "tayland'da tanıttı", "asbest", "kongo", "ebola",
    "avustralya'da", "kolombiya", "şili", "peru",
    "yaşam öyküsü", "yılın rengi", "pantone", "dergisinde", "dergisine konuştu", "uzay silahı",
]

# X'te Yüksek Etkileşim ve Tıklama Getiren Öncelikli Konular
PRIORITY_KEYWORDS = [
    "enflasyon", "asgari ücret", "faiz", "dolar", "euro", "altın", "borsa", "bist",
    "emekli maaşı", "vergi", "memur zammı", "merkez bankası", "tcmb", "şimşek",
    "cumhurbaşkanı", "erdoğan", "bakanlık", "tbmm", "meclis", "yasa teklifi", "kanun",
    "togg", "elektrikli araç", "yapay zeka", "apple", "iphone", "tesla", "deprem",
    "baykar", "kızılelma", "kaan", "savunma sanayii", "milli takım", "şampiyonlar ligi",
    "avrupa ligi", "euroleague", "anadolu efes", "süper lig", "uefa",
    "derbi", "fenerbahçe", "galatasaray", "beşiktaş", "trabzonspor"
]


def is_configured() -> bool:
    """Oturum çerezlerinin tanımlı olup olmadığını doğrular."""
    return bool(TWITTER_AUTH_TOKEN and TWITTER_CT0)


def is_worthy_for_x(title: str, summary: str = "", category: str = "Gündem") -> Tuple[bool, str]:
    """
    Haberi kalite süzgecinden geçirir:
    - Çöp/magazin/tık tuzağı içerikleri eler.
    - Sadece X okuyucusunun ilgisini çekecek yüksek değerli haberlere onay verir.
    """
    clean_text = f"{title} {summary}".replace("İ", "i").replace("I", "ı").lower()

    if len(title.strip()) < 22:
        return False, "Başlık çok kısa veya özensiz."

    for junk in JUNK_KEYWORDS:
        if re.search(rf"\b{re.escape(junk)}\w*\b", clean_text):
            return False, f"Çöp/Magazin filtresine takıldı: '{junk}'"

    if _X_HARD_BAN_RE.search(clean_text):
        return False, "Platform kırmızı çizgisi (intihar/istismar) nedeniyle atlandı."

    if _X_FOREIGN_SCIENCE_FILLER_RE.search(clean_text) and not _X_TR_CONTEXT_RE.search(clean_text):
        return False, "Türkiye ilgisi olmayan yabancı bilim/sağlık dolgu haberi atlandı."

    norm_cat = category.strip().title()

    if norm_cat in ("Ekonomi", "Teknoloji", "Otomobil", "Gündem", "Dünya", "Sağlık", "Eğitim"):
        return True, f"Yüksek değerli ana kategori: {norm_cat}"

    if norm_cat == "Spor":
        for kw in PRIORITY_KEYWORDS:
            if kw in clean_text:
                return True, f"Önemli spor gelişmesi: '{kw}'"
        return False, "Sıradan spor haberi filtrelendi (Sadece derbi ve milli maçlar paylaşılır)."

    for kw in PRIORITY_KEYWORDS:
        if kw in clean_text:
            return True, f"Flaş gündem anahtar kelimesi: '{kw}'"

    return True, "Genel kalite onayından geçti."


def is_quiet_hours(now_tr: Optional[datetime] = None) -> bool:
    """01:00–07:30 TSİ arası sıfır etkileşimli gece tweetlerini durdurur."""
    cur = now_tr or datetime.now(TR_TZ)
    h_dec = cur.hour + (cur.minute / 60.0)
    return 1.0 <= h_dec < 7.5


def can_post_to_x(force: bool = False) -> Tuple[bool, str]:
    """
    Zaman kilidi ve gece sessiz saat kontrolü yapar.
    - Gece 01:00 - 07:30 TSİ arası sessiz mod (0 etkileşimli tweetlerin hesap puanını düşürmesini önler).
    - İki tweet arasında en az X_COOLDOWN_MINUTES (varsayılan: 45 dk) süre olmalıdır.
    """
    if force:
        return True, "Manuel zorlama (Force modu aktif)."

    if is_quiet_hours():
        return False, "Gece sessiz saatleri (01:00–07:30 TSİ) aktif; paylaşım 07:30 sonrasına ertelendi."

    # 2. Zaman Kilidi (Cooldown) Kontrolü
    try:
        history_path = os.path.join(os.path.dirname(__file__), "x_posted_history.json")
        last_ts = 0.0
        if os.path.exists(history_path):
            import json
            with open(history_path, "r", encoding="utf-8") as f:
                hist = json.load(f)
                posted_items = [h for h in hist if isinstance(h, dict) and h.get("status") == "posted" and h.get("ts")]
                if posted_items:
                    last_ts = float(posted_items[-1]["ts"])

        if last_ts > 0:
            elapsed_minutes = (time.time() - last_ts) / 60.0
            if elapsed_minutes < X_COOLDOWN_MINUTES:
                remaining = round(X_COOLDOWN_MINUTES - elapsed_minutes, 1)
                # AKILLI BEKLEME TAMPONU (Buffer Wait):
                # Kalan süre <= 7.5 dk ise görevi iptal etme, runner üzerinde bekle ve paylaş
                if remaining <= 7.5:
                    sleep_sec = int(remaining * 60) + 5
                    print(f"⏳ [X Auto-Poster] Zaman kilidine {remaining} dk kaldı. İptal EDİLMİYOR; {sleep_sec} sn beklenip ardından paylaşılacak...")
                    time.sleep(sleep_sec)
                    return True, f"Bekleme tamponu tamamlandı ({remaining} dk beklendi), paylaşıma geçiliyor."
                return False, f"Zaman kilidi devrede. Son tweet {round(elapsed_minutes, 1)} dk önce atıldı. ({remaining} dk kaldı)."
    except Exception as e:
        print(f"⚠️ X zaman kilidi kontrolü hatası: {e}")

    return True, "Zaman kilidi onaylandı."


def smart_sentence_split(text: str) -> list:
    """Türkçe sıra sayıları (10., 1., 2026.) ve unvan/kısaltmaları (Dr., Prof., vb.) bozmadan tam cümlelere böler."""
    if not text:
        return []
    t = text
    abbrevs = ["dr", "prof", "doç", "doc", "av", "uzm", "vb", "vs", "yy", "mad", "no", "m", "km"]
    for ab in abbrevs:
        t = re.sub(rf"\b({ab})\.", r"\1___DOT___", t, flags=re.I)
    t = re.sub(r"(\b\d+)\.", r"\1___DOT___", t)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ\"“])", t)
    clean_sents = []
    for p in parts:
        restored = p.replace("___DOT___", ".").strip()
        if len(restored) > 20:
            clean_sents.append(restored)
    return clean_sents

def _clean_x_headline(title: str) -> str:
    """Başlıktaki yalnızca sonda duran ' - Ajans' ekini temizler; 'F-16' veya 'e-Devlet' tirelerine dokunmaz."""
    t = (title or "").strip()
    return re.sub(r'\s+-\s+(?:AA|İHA|DHA|TRT\s+Haber|NTV|CNN\s+Türk|Hürriyet|Sözcü|Mynet|Bloomberg\s+HT|Sabah|Milliyet|Gündem\s+Analizi)$', '', t, flags=re.I).strip()


def _maybe_append_discussion_question(title: str, is_special: bool = False) -> str:
    """Seçili halk/cüzdan/derbi haberlerinde yorum etkileşimi için tek, doğal soru döner."""
    if is_special or not title:
        return ""
    low = title.replace("İ", "i").replace("I", "ı").lower()
    if _X_NO_QUESTION_RE.search(low):
        return ""
    if "asgari ücret" in low or "asgari ucret" in low:
        return "Sizce 2027 asgari ücreti ne kadar olmalı?"
    if "emekli" in low and any(k in low for k in ("maaş", "zam", "aylık")):
        return "Emekli zammında beklentiniz ne yönde?"
    if "poşet" in low and any(k in low for k in ("ücret", "zam", "fiyat")):
        return "Sizce market poşeti ücreti ne kadar olmalı?"
    if "kira" in low and any(k in low for k in ("artış", "zam", "tavan")):
        return "Sizin bölgenizde kira artışları ne durumda?"
    if any(k in low for k in ("ötv", "akaryakıt", "benzin", "motorin")):
        return "Bu değişim bütçenizi nasıl etkiler?"
    if "derbi" in low or ("süper lig" in low and any(c in low for c in ("fenerbahçe", "galatasaray", "beşiktaş", "trabzonspor"))):
        return "Sizce bu karşılaşmada favori kim?"
    return ""


_X_HASHTAG_RULES = (
    (r"\bfenerbahçe\w*\b", "#Fenerbahçe"),
    (r"\bgalatasaray\w*\b", "#Galatasaray"),
    (r"\bbeşiktaş\w*\b", "#Beşiktaş"),
    (r"\btrabzonspor\w*\b", "#Trabzonspor"),
    (r"\bsüper\s+lig\w*\b", "#SüperLig"),
    (r"\bmilli\s+takım\w*\b", "#MilliTakım"),
    (r"\basgari\s+ücret\w*\b", "#AsgariÜcret"),
    (r"\bemekli\w*\b", "#Emekli"),
    (r"\benflasyon\w*|\btüfe\b|\btüik\b", "#Enflasyon"),
    (r"\bdolar\w*\b", "#Dolar"),
    (r"\baltın\w*|\bgram\s+altın\b|\bçeyrek\b", "#Altın"),
    (r"\bborsa\w*|\bbist\s*100?\b", "#Borsa"),
    (r"\bakaryakıt\w*|\bbenzin\w*|\bmotorin\w*|\blpg\b", "#Akaryakıt"),
    (r"\bfaiz\w*|\btcmb\b|\bmerkez\s+bankası\b", "#Faiz"),
    (r"\bkira\w*\b", "#Kira"),
    (r"\bvergi\w*|\bötv\b|\bkdv\b|\bmtv\b", "#Vergi"),
    (r"\bmemur\w*\b", "#Memur"),
    (r"\bdeprem\w*\b", "#Deprem"),
    (r"\bşehit\w*\b", "#Şehit"),
    (r"\bterör\w*\b", "#Terör"),
    (r"\bbeyoğlu\w*\b", "#Beyoğlu"),
    (r"\bistanbul\w*\b", "#İstanbul"),
    (r"\bankara\w*\b", "#Ankara"),
    (r"\bizmir\w*\b", "#İzmir"),
    (r"\bmeb\b|\bmill[iî]\s+eğitim\w*\b", "#MEB"),
    (r"\bösym\b", "#ÖSYM"),
    (r"\byks\b", "#YKS"),
    (r"\bkpss\b", "#KPSS"),
    (r"\btbmm\b|\bmeclis\w*\b", "#TBMM"),
    (r"\bnato\b", "#NATO"),
    (r"\btogg\b", "#TOGG"),
    (r"\bbaykar\b|\bkızılelma\b|\bkaan\b", "#Baykar"),
    (r"\byapay\s+zeka\w*\b", "#YapayZeka"),
    (r"\botomobil\w*|\belektrikli\s+araç\w*\b", "#Otomobil"),
    (r"\bsağlık\w*|\bhastane\w*|\bmhrs\b", "#Sağlık"),
)

_X_CAT_HASHTAG_MAP = {
    "ekonomi": "#Ekonomi",
    "dünya": "#Dünya",
    "dunya": "#Dünya",
    "spor": "#Spor",
    "teknoloji": "#Teknoloji",
    "otomobil": "#Otomobil",
    "sağlık": "#Sağlık",
    "saglik": "#Sağlık",
    "eğitim": "#Eğitim",
    "egitim": "#Eğitim",
    "gündem": "#Gündem",
    "gundem": "#Gündem",
}


def _build_smart_x_hashtags(
    title: str,
    category: str = "Gündem",
    is_special: bool = False,
    is_market: bool = False,
) -> str:
    """18+ takipçili organik büyüme için daima tam 2 adet yüksek aramalı temiz konu etiketi döner."""
    if is_market:
        return "#Dolar #Altın"

    low = (title or "").replace("İ", "i").replace("I", "ı").lower()
    cat_low = (category or "Gündem").replace("İ", "i").replace("I", "ı").strip().lower()
    cat_tag = _X_CAT_HASHTAG_MAP.get(cat_low, "#Gündem")

    topic_tag = ""
    for pat, tag in _X_HASHTAG_RULES:
        if re.search(pat, low, re.I):
            topic_tag = tag
            break
    if not topic_tag:
        topic_tag = cat_tag

    if is_special:
        first = "#Analiz"
        second = topic_tag if topic_tag != first else "#Ekonomi"
        return f"{first} {second}"

    first = "#SonDakika"
    second = topic_tag if topic_tag != first else cat_tag
    if second == first:
        second = "#Türkiye"
    return f"{first} {second}"


def _compose_crisp_x_post(
    title: str,
    candidate_sentences: list,
    category: str = "Gündem",
    is_special: bool = False,
    max_chars: int = 255,
) -> str:
    """
    X algoritmasına uygun, "Daha fazla göster"e takılmayan tek bakışta okunan paylaşım kurar:
    - Başlık üstte (Özel Dosyada 📊, güncel haberde 🔴)
    - Altına başlığı tekrar etmeyen, somut bilgi veren 1-2 tam cümle (asla ... ile yarıda kesilmez)
    - En sonda 2 adet yüksek aramalı konu etiketi (#SonDakika + #Konu).
    """
    clean_title = _clean_x_headline(title)
    icon = "📊" if is_special else "🔴"
    head = f"{icon} {clean_title}" if clean_title else icon
    tags = _build_smart_x_hashtags(clean_title, category=category, is_special=is_special)
    hard_cap = 275
    tags_reserve = (len(tags) + 2) if tags else 0
    eff_limit = min(max_chars, hard_cap - tags_reserve)

    chosen = []
    cur_len = len(head) + 2  # + "\n\n"
    title_low = clean_title.lower()

    for s in candidate_sentences:
        s_clean = strip_all_urls((s or "").strip())
        if not s_clean or _is_ui_noise_paragraph(s_clean):
            continue
        if s_clean.lower() == title_low or (len(s_clean) > 25 and title_low in s_clean.lower()):
            continue
        if not s_clean.endswith((".", "!", "?")):
            s_clean += "."
        add_len = len(s_clean) + (1 if chosen else 0)
        if chosen and (len(chosen) >= 2 or cur_len + add_len > eff_limit):
            break
        if not chosen and cur_len + add_len > eff_limit:
            # 1. cümle biraz uzunsa ama etiketlerle beraber 275'i geçmiyorsa yine de tek cümle olarak al
            if cur_len + add_len + tags_reserve <= hard_cap:
                chosen.append(s_clean)
            break
        chosen.append(s_clean)
        cur_len += add_len

    body = " ".join(chosen).strip()
    post = f"{head}\n\n{body}".strip() if body else head
    hook_q = _maybe_append_discussion_question(clean_title, is_special=is_special)
    if hook_q and len(post) + len(hook_q) + 2 + tags_reserve <= hard_cap:
        post = f"{post}\n\n{hook_q}"
    if tags and len(post) + len(tags) + 2 <= hard_cap:
        post = f"{post}\n\n{tags}"
    return post


def format_x_tweet(title: str, summary: str, site_url: str = "", category: str = "Gündem", is_special: bool = False) -> str:
    """X akışında tek bakışta okunan, 2 akıllı etiketli ve cümleleri tam biten haber metni üretir."""
    sents = smart_sentence_split(strip_all_urls(summary)) if summary else []
    return _compose_crisp_x_post(title, sents, category=category, is_special=is_special, max_chars=255)


_UI_NOISE_PATTERNS = (
    "doğru haber",
    "tarafsız analiz",
    "haberi sesli dinle",
    "sesli olarak dinlemek için",
    "oynat'a basın",
    "tek tıkla tepkinizi seçin",
    "okuyucu nabzına katılın",
    "bu gelişme hakkında ne düşünüyorsunuz",
    "kaynak ve yayın bilgisi",
    "yayın ilkelerimiz çerçevesinde",
    "maddi hata bildirimi",
    "gündemi istediğiniz kanaldan takip edin",
    "7/24 haber & video ihbar",
    "çerez ve gizlilik",
    "gündem analizi ©",
)


def _is_ui_noise_paragraph(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low:
        return True
    return any(pat in low for pat in _UI_NOISE_PATTERNS)


def fetch_full_article_text(site_url: str) -> str:
    """Haberin TAM metnini sitedeki haber sayfasından (article-body) paragraf paragraf çeker.
    Sitenin üst bar, sesli okuma kutusu, tepki anketi ve alt kutuları kesinlikle alınmaz."""
    if not site_url:
        return ""
    try:
        import html as _html
        resp = requests.get(site_url, timeout=20, headers=config.get_internal_bot_headers())
        if resp.status_code != 200:
            return ""
        page = resp.text

        # 1) Öncelikle açık ARTICLE_BODY_START / ARTICLE_BODY_END işaretçilerini kontrol et
        s_marker = page.find("<!-- ARTICLE_BODY_START -->")
        e_marker = page.find("<!-- ARTICLE_BODY_END -->")
        if s_marker >= 0 and e_marker > s_marker:
            seg = page[s_marker + len("<!-- ARTICLE_BODY_START -->"):e_marker]
        else:
            # 2) <style> içindeki .article-body seçicisini ATLA; doğrudan <div class="... article-body"> etiketini bul
            m = re.search(r'<div[^>]*class="[^"]*\barticle-body\b[^"]*"[^>]*>', page, re.I)
            if m:
                seg = page[m.end():]
            else:
                start = page.rfind("article-body")
                if start < 0:
                    return ""
                seg = page[start:]

        for stop in (
            "<!-- ARTICLE_BODY_END -->",
            'id="reader-reaction-box"',
            "OKUYUCU TEPKİ",
            "Bu Gelişme Hakkında Ne Düşünüyorsunuz",
            "GÜNDEM ANALİZİ DEĞERLENDİRMESİ",
            "SIRADAKİ HABER",
            "<!-- SIRADAK",
            "Kaynak ve Yayın Bilgisi",
            "Haber Kaynağı:",
            "Gündemi İstediğiniz Kanaldan Takip Edin",
            "</article>",
        ):
            k = seg.find(stop)
            if k > 0:
                seg = seg[:k]

        paras = []
        for raw in re.findall(r"<p[^>]*>(.*?)</p>", seg, re.S):
            t = _html.unescape(re.sub(r"<[^>]+>", "", raw))
            t = re.sub(r"\s+", " ", t).strip()
            if len(t) >= 25 and not _is_ui_noise_paragraph(t) and t not in paras:
                paras.append(t)
        return "\n\n".join(paras)
    except Exception as e:
        print(f"⚠️ Tam haber metni alınamadı: {e}")
        return ""


def format_x_long_post(title: str, full_text: str, category: str = "Gündem", max_chars: int = 255, is_special: bool = False) -> str:
    """X (Twitter) akışında göz yormayan, 2 akıllı etiketli ve tek bakışta okunan vurucu haber formatı."""
    clean_title = _clean_x_headline(title)
    paras = [strip_all_urls(p).strip() for p in (full_text or "").split("\n\n")]
    paras = [p for p in paras if p and p.lower() != clean_title.lower() and not _is_ui_noise_paragraph(p)]
    lead_sents = smart_sentence_split(paras[0]) if paras else []
    if not lead_sents and len(paras) > 1:
        lead_sents = smart_sentence_split(paras[1])
    return _compose_crisp_x_post(title, lead_sents, category=category, is_special=is_special, max_chars=max_chars)


def _pack_sentences_to_limit(sentences: list, prefix: str = "", suffix: str = "", limit: int = 265, max_sents: int = 2) -> str:
    """Tam cümleleri sınır içinde birleştirir; asla cümle ortasından kesmez."""
    chosen = []
    used = len(prefix) + len(suffix)
    for s in sentences:
        sc = strip_all_urls((s or "").strip())
        if not sc or _is_ui_noise_paragraph(sc):
            continue
        if not sc.endswith((".", "!", "?")):
            sc += "."
        add = len(sc) + (1 if chosen else 0)
        if len(chosen) >= max_sents or used + add > limit:
            break
        chosen.append(sc)
        used += add
    if not chosen:
        return ""
    return f"{prefix}{' '.join(chosen)}{suffix}".strip()


def build_special_dossier_thread(title: str, full_text: str, summary: str = "", category: str = "Gündem") -> list:
    """
    Yalçın Çelik Özel Dosyaları için %100 linksiz & 2 akıllı etiketli 3 tweetlik bilgi zinciri (🧵) üretir.
    Yeterli gövde cümlesi çıkmazsa tek tweetlik liste döner.
    """
    clean_title = _clean_x_headline(title)
    paras = [strip_all_urls(p).strip() for p in (full_text or "").split("\n\n")]
    paras = [p for p in paras if p and p.lower() != clean_title.lower() and not _is_ui_noise_paragraph(p)]

    all_sents = []
    for p in paras:
        for s in smart_sentence_split(p):
            if clean_title.lower() not in s.lower() and s not in all_sents:
                all_sents.append(s)

    if len(all_sents) < 4:
        return [format_x_long_post(clean_title, full_text, category=category, is_special=True) if paras else format_x_tweet(clean_title, summary, category=category, is_special=True)]

    spec_tags = _build_smart_x_hashtags(clean_title, category=category, is_special=True)
    t1_head = f"📊 {clean_title}\n\n"
    t1_tail = f"\n\nÖne çıkan resmi detaylar 🧵👇\n\n{spec_tags}"
    t1 = _pack_sentences_to_limit(all_sents[:2], prefix=t1_head, suffix=t1_tail, limit=275, max_sents=1)
    used_t1_first = bool(t1)
    if not t1:
        fallback_t1 = f"📊 {clean_title}\n\nÖne çıkan resmi detaylar 🧵👇\n\n{spec_tags}"
        if len(fallback_t1) > 275:
            fallback_t1 = f"📊 {clean_title}\n\n{spec_tags}"[:275]
        t1 = fallback_t1

    rest = all_sents[1:] if used_t1_first else all_sents
    t2 = _pack_sentences_to_limit(rest[:3], prefix="1/ ", suffix="", limit=265, max_sents=2)
    if not t2 and rest:
        # Tek cümle 265'i aşıyorsa bir sonraki daha kısa cümleleri dene
        t2 = _pack_sentences_to_limit(rest[1:4], prefix="1/ ", suffix="", limit=265, max_sents=2)

    rem_idx = 2 if (len(rest) >= 4 and len(t2) > 40) else 1
    tail_sents = [s for s in rest[rem_idx:] if s not in t2] or all_sents[-2:]
    t3_suffix = "\n\nİhtiyaç duyduğunuzda dönüp bakmak için kaydedebilirsiniz."
    t3 = _pack_sentences_to_limit(tail_sents, prefix="2/ ", suffix=t3_suffix, limit=270, max_sents=2)
    if not t3:
        t3 = _pack_sentences_to_limit(tail_sents, prefix="2/ ", suffix="", limit=265, max_sents=2)

    if t1 and t2 and t3 and t2 != t3:
        return [strip_all_urls(t) for t in (t1, t2, t3)]
    return [format_x_long_post(clean_title, full_text, category=category, is_special=True)]


def build_market_brief_tweet(slot: str = "open") -> str:
    """
    Canlı /api/market-rates verisiyle %100 linksiz, 2 akıllı etiketli sabah (09:30) / akşam (18:15) piyasa özeti üretir.
    """
    resp = requests.get("https://xn--gndemanalizi-dlb.com.tr/api/market-rates", timeout=12)
    if resp.status_code != 200:
        return ""
    data = resp.json() if resp.content else {}
    rates = {str(r.get("key") or "").lower(): r for r in (data.get("rates") or []) if isinstance(r, dict)}
    if not rates:
        return ""

    def _fmt_line(key: str, icon: str, label: str, suffix: str = " TL") -> str:
        item = rates.get(key)
        if not item or not item.get("price"):
            return ""
        chg = item.get("change")
        chg_str = ""
        try:
            cval = float(chg)
            arrow = "▲" if cval > 0 else ("▼" if cval < 0 else "•")
            chg_str = f" ({arrow} %{abs(cval):.2f}".replace(".", ",") + ")"
        except Exception:
            pass
        val_txt = str(item.get("price")).strip()
        unit = "" if val_txt.startswith("$") else suffix
        return f"{icon} {label}: {val_txt}{unit}{chg_str}"

    lines = [x for x in (
        _fmt_line("dolar", "💵", "Dolar"),
        _fmt_line("euro", "💶", "Euro"),
        _fmt_line("altin", "🪙", "Gram Altın"),
        _fmt_line("btc", "₿", "Bitcoin", suffix=""),
    ) if x]
    if len(lines) < 3:
        return ""

    now_tr = datetime.now(TR_TZ)
    date_lbl = now_tr.strftime("%d.%m.%Y")
    tags = _build_smart_x_hashtags("", is_market=True)
    if slot == "close":
        head = f"🔔 Piyasalar Günü Nasıl Kapattı? ({date_lbl} • 18:15)"
        tail = "Yarın piyasalar sizce nasıl açılır?"
    else:
        head = f"📊 Piyasalarda Güne Başlarken ({date_lbl} • 09:30)"
        tail = "Gün sonu kapanış verileri 18:15'te paylaşılacak."

    body = "\n".join(lines)
    tweet = f"{head}\n\n{body}\n\n{tail}\n\n{tags}"
    if len(tweet) > 275:
        tweet = f"{head}\n\n{body}\n\n{tags}"
    return strip_all_urls(tweet)[:275].strip()


def strip_all_urls(text: str) -> str:
    """X algoritması için tweet metnindeki tüm linkleri tamamen temizler."""
    if not text:
        return ""
    # Detaylar ve link yönlendirme satırlarını temizle
    text = re.sub(r'(?i)(?:🌐|🔗|👉)?\s*(?:detaylar|kaynak|haber|link|tıklayın|oku)[^\r\n:]*:\s*https?://\S+', '', text)
    # http ve https linklerini temizle
    text = re.sub(r'https?://\S+', '', text)
    # www linklerini temizle
    text = re.sub(r'(?i)\bwww\.[a-z0-9\-]+(?:\.[a-z0-9\-]+)+[/\S]*', '', text)
    # com.tr, com vb alan adlarını temizle
    text = re.sub(r'(?i)\b[a-z0-9\-]+\.(?:com\.tr|com|net|org|site|co|io)[/\S]*', '', text)
    # Boşlukları ve gereksiz satırları toparla
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


def post_thread_playwright(tweets: list, media_path: Optional[str] = None, title: str = "", fallback_text: str = "") -> dict:
    """
    Playwright Chromium motoruyla X'te 1 veya 2-3 tweetlik (%100 linksiz) zincir yayınlar.
    Zincir düğmesi bulunamazsa tek tweetlik güvenli paylaşıma düşer.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"status": "error", "reason": "Playwright kurulu değil"}

    clean_tweets = [strip_all_urls(t) for t in (tweets or []) if strip_all_urls(t)]
    if not clean_tweets:
        return {"status": "error", "reason": "Metin boş kalamaz"}
    text = clean_tweets[0]

    try:
        with sync_playwright() as p:
            launch_args = [
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-blink-features=AutomationControlled"
            ]
            try:
                browser = p.chromium.launch(channel="chrome", headless=True, args=launch_args)
            except Exception:
                browser = p.chromium.launch(headless=True, args=launch_args)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 800}
            )
            context.add_cookies([
                {"name": "auth_token", "value": TWITTER_AUTH_TOKEN, "domain": ".x.com", "path": "/", "secure": True, "httpOnly": True},
                {"name": "ct0", "value": TWITTER_CT0, "domain": ".x.com", "path": "/", "secure": True, "httpOnly": False}
            ])
            page = context.new_page()

            # 🛡️ CANLI PROFİL ÇİFT PAYLAŞIM KALKANI
            try:
                page.goto("https://x.com/gndmanalizi", wait_until="domcontentloaded", timeout=20000)
                page.wait_for_timeout(2500)
                tweet_elements = page.locator("article[data-testid='tweet']").all_text_contents()

                def _clean(s: str) -> str:
                    s = s.lower().replace("ı", "i").replace("ğ", "g").replace("ü", "u").replace("ş", "s").replace("ö", "o").replace("ç", "c")
                    return re.sub(r'[^a-z0-9]', '', s)

                clean_body = _clean(text)
                body_prefix = clean_body[:35] if clean_body else ""
                clean_title = _clean(title) if title else ""
                title_prefix = clean_title[:30] if clean_title else ""

                for tw_text in tweet_elements[:6]:
                    norm_tw = _clean(tw_text)
                    if (body_prefix and len(body_prefix) >= 15 and body_prefix in norm_tw) or (clean_body and len(clean_body) > 30 and clean_body[:40] in norm_tw) or (clean_title and len(clean_title) >= 15 and clean_title in norm_tw) or (title_prefix and len(title_prefix) >= 15 and title_prefix in norm_tw):
                        print(f"🛑 [Canlı Kalkan] Bu haber veya metin @gndmanalizi canlı profilinde zaten tespit edildi: {title or text[:30]}")
                        browser.close()
                        return {"status": "already_posted", "reason": "Haber canlı profilde mevcut"}
            except Exception as e:
                print(f"⚠️ Canlı profil kontrol uyarısı: {e}")

            page.goto("https://x.com/compose/post", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)

            editor = page.locator('div[role="textbox"][data-testid="tweetTextarea_0"]')
            if not editor.count():
                editor = page.locator('div[role="textbox"]')

            if not editor.count():
                browser.close()
                return {"status": "error", "reason": "Tweet metin kutusu bulunamadı"}

            # 1. GÖRSEL/VİDEO YÜKLEME KİLİDİ (İlk tweete kesin ekle)
            if not media_path or not os.path.exists(media_path):
                browser.close()
                return {"status": "error", "reason": "Görsel yok - görselsiz tweet atılmaz"}
            file_input = page.locator('input[data-testid="fileInput"]').first
            if not file_input.count():
                browser.close()
                return {"status": "error", "reason": "Görsel yükleme alanı bulunamadı (oturum/çerez sorunu olabilir)"}
            file_input.set_input_files(media_path)
            is_video = media_path.lower().endswith(('.mp4', '.mov', '.avi'))
            print(f"⏳ Medya X'e yükleniyor ({'Video' if is_video else 'Görsel'})...")

            media_ready = False
            for sec in range(1, 45 if is_video else 20):
                page.wait_for_timeout(1000)
                has_img = page.locator('div[data-testid="attachments"] img').count() > 0
                has_remove = page.locator('button[aria-label="Remove media"], div[aria-label="Remove media"], button[data-testid="removeMedia"]').count() > 0
                has_video_preview = is_video and page.locator('div[data-testid="attachments"] video').count() > 0
                if (has_img or has_remove or has_video_preview) and (not is_video or sec >= 6):
                    media_ready = True
                    print(f"✅ Medya başarıyla yüklendi ve doğrulandı ({sec}. saniye).")
                    page.wait_for_timeout(1000)
                    break

            if not media_ready:
                print("❌ KRİTİK: Medya Twitter'a yüklenemedi! Görselsiz tweet atılmaması için işlem İPTAL EDİLDİ.")
                browser.close()
                return {"status": "error", "reason": "Medya yüklemesi başarısız oldu, görselsiz gönderim engellendi"}

            # 2. METİNLERİ DOLDUR (Tekli veya 2-3 Tweetlik Zincir)
            editor.first.click()
            editor.first.fill(text)
            page.wait_for_timeout(1200)

            if len(clean_tweets) > 1:
                for idx, next_txt in enumerate(clean_tweets[1:], start=1):
                    add_btn = page.locator('button[data-testid="addButton"]').last
                    if not add_btn.count():
                        browser.close()
                        fb = strip_all_urls(fallback_text or text)
                        return post_thread_playwright([fb], media_path=media_path, title=title)
                    add_btn.click()
                    page.wait_for_timeout(1000)
                    next_ed = page.locator(f'div[role="textbox"][data-testid="tweetTextarea_{idx}"]')
                    if not next_ed.count():
                        browser.close()
                        fb = strip_all_urls(fallback_text or text)
                        return post_thread_playwright([fb], media_path=media_path, title=title)
                    next_ed.first.click()
                    next_ed.first.fill(next_txt)
                    page.wait_for_timeout(900)
                print(f"🧵 [X Zinciri] {len(clean_tweets)} tweetlik bağlantısız bilgi zinciri hazırlandı.")

            # Tweeti Gönder butonu referansı
            post_btn = page.locator('button[data-testid="tweetButton"]').first
            if not post_btn.count():
                post_btn = page.locator('button[data-testid="tweetButtonInline"]').first

            # 3. SON GÜVENLİK KONTROLÜ: Eğer medya istendiyse ekranda görsel var mı?
            if media_path and os.path.exists(media_path):
                if page.locator('div[data-testid="attachments"]').count() <= 0:
                    print("🛑 KRİTİK KORUMA: Görsel ekten düştü! Görselsiz tweet kesinlikle atılmıyor.")
                    browser.close()
                    return {"status": "error", "reason": "Görsel doğrulanamadı"}

            for _ in range(10):
                aria_dis = post_btn.get_attribute("aria-disabled") if post_btn.count() else "true"
                if aria_dis != "true":
                    break
                page.wait_for_timeout(1000)

            try:
                still_dis = (post_btn.get_attribute("aria-disabled") if post_btn.count() else "true") == "true"
            except Exception:
                still_dis = False
            if still_dis and fallback_text and len(clean_tweets) == 1 and len(text) > 280:
                print("⚠️ Uzun gönderi kabul edilmedi, kısa metinle devam ediliyor.")
                editor.first.click()
                page.keyboard.press("Control+A")
                page.keyboard.press("Delete")
                editor.first.fill(strip_all_urls(fallback_text))
                page.wait_for_timeout(1500)
                for _ in range(10):
                    aria_dis = post_btn.get_attribute("aria-disabled") if post_btn.count() else "true"
                    if aria_dis != "true":
                        break
                    page.wait_for_timeout(1000)

            submit_state = {"sent": 0, "ok": False, "err": False}

            def _on_req(req):
                try:
                    u = (req.url or "").lower()
                    if "createtweet" in u or "create_tweet" in u:
                        submit_state["sent"] += 1
                except Exception:
                    pass

            def _on_resp(resp):
                try:
                    u = (resp.url or "").lower()
                    if "createtweet" in u or "create_tweet" in u:
                        if 200 <= resp.status < 300:
                            submit_state["ok"] = True
                        elif resp.status >= 400:
                            submit_state["err"] = True
                except Exception:
                    pass

            page.on("request", _on_req)
            page.on("response", _on_resp)

            # Yalnızca TEK atışlı gönderim: çift tıklama / Control+Enter çift basımını kesinlikle önle
            clicked_once = False
            try:
                if post_btn.count() and post_btn.is_visible():
                    post_btn.click(timeout=4000)
                    clicked_once = True
            except Exception:
                clicked_once = False

            if not clicked_once:
                try:
                    page.evaluate('''() => {
                        const btn = document.querySelector('button[data-testid="tweetButton"]') || document.querySelector('button[data-testid="tweetButtonInline"]');
                        if (btn) btn.click();
                    }''')
                except Exception:
                    pass

            for _ in range(7):
                page.wait_for_timeout(500)
                if submit_state["sent"] > 0 or submit_state["ok"] or ("/compose/" not in (page.url or "")):
                    break
                try:
                    if not post_btn.count() or not post_btn.is_visible():
                        break
                except Exception:
                    break

            # YALNIZCA CreateTweet isteği hiç gitmemişse ve buton hâlâ aktifse tek yedek kısayol dene
            if submit_state["sent"] == 0 and not submit_state["ok"] and ("/compose/" in (page.url or "")):
                try:
                    btn_vis = bool(post_btn.count() and post_btn.is_visible())
                    btn_dis = (post_btn.get_attribute("aria-disabled") == "true") if btn_vis else True
                    if btn_vis and not btn_dis:
                        page.keyboard.press("Control+Enter")
                except Exception:
                    pass

            for _ in range(24):
                if submit_state["ok"] or submit_state["err"]:
                    break
                if "/compose/" not in (page.url or ""):
                    break
                try:
                    if not post_btn.count() or not post_btn.is_visible():
                        break
                except Exception:
                    break
                page.wait_for_timeout(500)

            page.wait_for_timeout(1000)
            still_open = False
            try:
                still_open = bool(post_btn.count() and post_btn.is_visible()) and ("/compose/" in (page.url or ""))
            except Exception:
                still_open = False
            browser.close()
            if submit_state["ok"] or (not still_open and not submit_state["err"] and submit_state["sent"] > 0):
                return {"status": "success"}
            if not still_open and not submit_state["err"]:
                return {"status": "success"}
            if submit_state["sent"] > 0:
                return {"status": "uncertain", "reason": "CreateTweet isteği gitti ama onay netleşmedi; çift paylaşımı önlemek için tekrarlanmadı"}
            return {"status": "error", "reason": "Gönder tuşu CreateTweet isteğini tetiklemedi"}
    except Exception as e:
        return {"status": "error", "reason": str(e)}


def post_tweet_playwright(text: str, media_path: Optional[str] = None, title: str = "", fallback_text: str = "") -> dict:
    """Playwright Chromium motoruyla X'te tekil tweet yayınlar."""
    return post_thread_playwright([text], media_path=media_path, title=title, fallback_text=fallback_text)


def post_market_brief_to_x(slot: str = "open", force: bool = False) -> dict:
    """Hafta içi 09:30 (açılış) / 18:15 (kapanış) canlı piyasa özetini %100 linksiz olarak X'te paylaşır."""
    if not is_configured():
        return {"status": "skipped", "reason": "X oturum çerezleri eksik."}
    allowed, time_reason = can_post_to_x(force=force)
    if not allowed:
        return {"status": "skipped", "reason": f"Zamanlama: {time_reason}"}

    tweet_text = build_market_brief_tweet(slot=slot)
    if not tweet_text:
        return {"status": "skipped", "reason": "Canlı piyasa verisi alınamadı"}

    base_dir = os.path.dirname(os.path.abspath(__file__))
    img_in = ""
    for cand_rel in ("assets/post_ozel_20261119_tl2.jpg", "assets/post_ozel_20261125_ydo.jpg"):
        p_cand = os.path.join(base_dir, cand_rel)
        if os.path.exists(p_cand) and os.path.getsize(p_cand) >= 8000:
            img_in = p_cand
            break
    if not img_in:
        return {"status": "error", "reason": "Piyasa özeti kart görseli bulunamadı"}

    card_title = "Piyasalarda günün kapanış verileri" if slot == "close" else "Piyasalarda günün açılış verileri"
    final_media = img_in
    try:
        import image_generator
        card_dir = os.path.join(base_dir, "output")
        os.makedirs(card_dir, exist_ok=True)
        card_out = os.path.join(card_dir, f"x_market_{slot}_{int(time.time())}.jpg")
        created_card = image_generator.create_x_editorial_card(
            image_input=img_in,
            title=card_title,
            category="Ekonomi",
            output_path=card_out,
        )
        if created_card and os.path.exists(created_card):
            final_media = created_card
    except Exception as e:
        print(f"⚠️ Piyasa özeti kart oluşturma uyarısı: {e}")

    res = post_tweet_playwright(tweet_text, media_path=final_media, title=card_title)
    if res.get("status") == "success":
        print(f"✅ [X/Twitter] Piyasa özeti ({slot}) paylaşıldı: @gndmanalizi")
        return {"status": "success", "url": "https://x.com/gndmanalizi", "text": tweet_text}
    return res


def _prepare_clean_x_photo(image_path: str) -> str:
    """
    X akışı için ham haber fotoğrafını metin/bant bindirmeden temiz RGB JPEG olarak hazırlar.
    (Büyük X haber hesapları gibi görseli kirletmeden tıklanabilir doğal görünüm sağlar.)
    """
    if not image_path or not os.path.exists(image_path):
        return ""
    try:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, f"x_clean_{int(time.time() * 1000)}.jpg")
        with Image.open(image_path) as img:
            rgb = img.convert("RGB")
            w, h = rgb.size
            if w > 1600:
                new_h = max(1, int(round(h * (1600.0 / float(w)))))
                rgb = rgb.resize((1600, new_h), Image.Resampling.LANCZOS)
            rgb.save(out_path, format="JPEG", quality=92, optimize=True)
        if os.path.exists(out_path) and os.path.getsize(out_path) > 4000:
            return out_path
    except Exception as e:
        print(f"⚠️ X temiz fotoğraf hazırlama istisnası: {e}")
    return image_path


def post_article_to_x(title: str, summary: str, site_url: str, image_path: Optional[str] = None,
                      category: str = "Gündem", force: bool = False, is_special: bool = False) -> dict:
    """
    Sitede yayınlanan bir haberi X (Twitter) hesabına fotoğraflı tweet olarak gönderir.
    - Zaman kilidi ve çöp filtrelerini otomatik kontrol eder.
    - Başarılı olursa son tweet zamanını kaydeder.
    """
    if not is_configured():
        return {"status": "skipped", "reason": "X oturum çerezleri eksik."}

    # 1. Kalite ve Seçicilik Süzgeci
    worthy, reason = is_worthy_for_x(title, summary, category)
    if not worthy and not force:
        return {"status": "skipped", "reason": f"Kalite filtresi: {reason}"}

    # 2. Zaman Kilidi & Gece Kalkanı
    allowed, time_reason = can_post_to_x(force=force)
    if not allowed:
        return {"status": "skipped", "reason": f"Zamanlama: {time_reason}"}

    # 3. Ham Haber Fotoğrafını Temiz JPEG Olarak Hazırla (Üstüne bant/rozet basmadan)
    final_media = _prepare_clean_x_photo(image_path) or image_path

    # 4. Tweet Metnini Hazırla: Özel Dosyalarda 3'lü linksiz zincir, haberlerde tek bakışta vurucu tweet (<= 275 krk)
    short_text = format_x_tweet(title, summary, site_url, category, is_special=is_special)
    full_text = fetch_full_article_text(site_url)
    tweet_text = format_x_long_post(title, full_text, category, is_special=is_special) if len(full_text) > len(summary or "") else short_text

    # 5. Playwright ile Tweet veya Zincir Gönder
    if not final_media or not os.path.exists(final_media):
        return {"status": "error", "reason": "Görsel üretilemedi - görselsiz tweet atılmaz"}
    if is_special and len(full_text) >= 350:
        thread_tweets = build_special_dossier_thread(title, full_text, summary=summary, category=category)
        res = post_thread_playwright(thread_tweets, media_path=final_media, title=title, fallback_text=short_text)
    else:
        res = post_tweet_playwright(tweet_text, media_path=final_media, title=title, fallback_text=short_text)
    if res.get("status") == "success":
        print(f"✅ [X/Twitter] Tweet başarıyla paylaşıldı: @gndmanalizi")
        if site_url:
            try:
                import google_indexer
                google_indexer.notify_google_indexing(site_url)
            except Exception:
                pass
        return {"status": "success", "url": "https://x.com/gndmanalizi"}

    return res


def post_video_to_x(video_path: str, title: str, link: str = "") -> dict:
    """Panelden veya yerelden yüklenen MP4 videoyu X'te paylaşır."""
    if not is_configured():
        return {"status": "error", "reason": "X oturum çerezleri eksik."}

    text = title.strip()
    tweet_text = f"🎥 {text}"

    return post_tweet_playwright(tweet_text, media_path=video_path)
