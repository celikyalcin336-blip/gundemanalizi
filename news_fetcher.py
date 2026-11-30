import calendar
import feedparser
import hashlib
import re
import html
import requests
import socket
import time
from typing import List, Dict, Optional

# RSS veya harici site isteklerinin asla asili kalmamasini garanti eder
socket.setdefaulttimeout(10)
import config
import database

def get_news_hash(title: str, link: str) -> str:
    """Haber için benzersiz bir MD5 özeti üretir."""
    normalized = f"{title.strip().lower()}_{link.strip()}"
    return hashlib.md5(normalized.encode("utf-8")).hexdigest()

def extract_image_url(entry) -> Optional[str]:
    """RSS girdisinden haber görseli URL'sini çıkarmaya çalışır (Enclosures, Links, MediaContent, Og:Image)."""
    # 1. media_content kontrolü
    if "media_content" in entry and len(entry.media_content) > 0:
        url = entry.media_content[0].get("url")
        if url:
            return url

    # 2. enclosures kontrolü
    if "enclosures" in entry and len(entry.enclosures) > 0:
        for enc in entry.enclosures:
            if enc.get("type", "").startswith("image/") or any(ext in enc.get("href", "").lower() for ext in [".jpg", ".jpeg", ".png", ".webp"]):
                return enc.get("href")

    # 3. links kontrolü (Fotomaç, A Spor, Sabah, Milliyet)
    if "links" in entry and len(entry.links) > 0:
        for l in entry.links:
            href = l.get("href", "")
            ltype = l.get("type", "")
            if ltype.startswith("image/") or any(ext in href.lower() for ext in [".jpg", ".jpeg", ".png", ".webp"]):
                return href

    # 4. media_thumbnail
    if "media_thumbnail" in entry and len(entry.media_thumbnail) > 0:
        url = entry.media_thumbnail[0].get("url")
        if url:
            return url

    # 5. description veya summary içindeki <img> etiketini arama
    content = entry.get("summary", "") or entry.get("description", "")
    img_match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', content)
    if img_match:
        return img_match.group(1)

    # Harici site kazıma kaldırıldı (Performans koruması)
    pass

    return None


def clean_html(text: str) -> str:
    """
    HTML etiketlerini temizler ve HTML entity kodlarını (&#350;, &uuml;, &ccedil;, &amp; vb.)
    gerçek Türkçe harflere dönüştürür.
    """
    if not text:
        return ""
    # 1. HTML etiketlerini kaldır (kelimelerin birbirine yapışmaması için boşluk bırak)
    clean = re.sub(r'<[^>]+>', ' ', text)
    # 2. HTML karakter kodlarını çöz (bazı siteler çift encode ettiği için iki kez uygulanır)
    clean = html.unescape(clean)
    clean = html.unescape(clean)
    # 3. Google News ve benzeri RSS'lerin sonuna eklediği diğer kaynak zincirlerini temizle
    clean = re.sub(r'\s+(?:Hürriyet|Milliyet|NTV Haber|Haberler|Sözcü|Sabah|Habertürk|Ensonhaber|Mynet)[A-ZÇĞİÖŞÜ].*$', '', clean)
    clean = re.sub(r'\s+', ' ', clean)
    return clean.strip()

def sanitize_news_text(text: str) -> str:
    """
    Haber metnindeki ajans/site butonlarını, paylaşım çöplerini, borsa bantlarını,
    editör imzalarını, telif uyarılarını ve arama motoru tuzaklarını temizler.
    """
    if not text:
        return ""
    t = text
    # 0. Finans / Borsa canlı ticker yüzdeleri ve kategori kırıntıları (örn: %-0,14 %-2,48 Haberler FİNANS Ekonomi)
    t = re.sub(r'^(?:\s*%\s*[-+]?\d+[\.,]\d+\s*)+(?:Haberler|FİNANS|Ekonomi|Gündem|Son Dakika|\s)*', '', t, flags=re.I)
    t = re.sub(r'\b(?:Haberler\s+FİNANS\s+Ekonomi)\b', '', t, flags=re.I)

    t = re.sub(r'(?:i\s+)?Son\s+Haberler\s+Yapay\s+Zeka.*?(?:Nasıl\s+Yapılır\?|Kategoriler|Haberler)\s*', ' ', t, flags=re.I)
    t = re.sub(r'Donanım\s+Yazılım\s+Android.*?AI\s+ile\s+Özetle\s*', ' ', t, flags=re.I)
    t = re.sub(r'AI\s+ile\s+Özetle\s*', ' ', t, flags=re.I)
    t = re.sub(r'ARA\s+English\s+Version.*?(?:Nasıl\s+Yapılır\?|Kategoriler|Haberler)\s*', ' ', t, flags=re.I)
    t = re.sub(r'English\s+Version\s+Teknoloji\s+Haberleri[^\.\n]*', ' ', t, flags=re.I)

    # 2. Yazar adı ve tarih kırıntısı (Erhan Şencan 24 Ekim 2026, Hakan Hasırcıoğlu 24 Ekim 2026 vb.)
    t = re.sub(r'^[A-ZÇĞİÖŞÜa-zçğıöşü\s]{3,35}\s+\d{1,2}\s+(?:Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\s+\d{4}\s*', '', t, flags=re.I)

    # 1. Yapışık kelimeleri ve noktalama bitişikliklerini ayır
    #    (YouTube, iOS, iPhone, ChatGPT gibi marka adları korunur; aksi halde "You Tube" gibi bozuluyordu)
    import content_quality
    t, _brand_map = content_quality.protect_brands(t)
    t = re.sub(r'([a-zçğıöşü\)])([A-ZÇĞİÖŞÜ])', r'\1 \2', t)
    t = re.sub(r'(\d{2}:\d{2})([A-ZÇĞİÖŞÜ])', r'\1 \2', t)
    t = re.sub(r'([\.!?])([A-ZÇĞİÖŞÜ])', r'\1 \2', t)
    t = content_quality.restore_brands(t, _brand_map)
    t = content_quality.fix_brand_splits(t)
    # Tweet gömme kalıntıları (https://t.co/..., pic.twitter.com/...) haber metnine girmesin
    t = re.sub(r'https?://t\.co/\S+', '', t)
    t = re.sub(r'pic\.twitter\.com/\S+', '', t)

    # 2. Site buton, menü, SEO, borsa bandı ve telif çöplerini kaldır
    junk_patterns = [
        r'ARA\s+English\s+Version.*?(?:Nasıl\s+Yapılır\?|Kategoriler|Haberler)\s*',
        r'English\s+Version\s+Teknoloji\s+Haberleri[^\.\n]*',
        # Mynet / Haber siteleri favori butonları
        r'Favorilerime\s+ekle.*?(?:ekleyebilirsin[i\.]?|ekleyin[i\.]?|kaydet|ikonuna\s+tıklayarak[^\.\n]*)',
        r'Favorilerime\s+ekle\s*\([^\)]*\)[^\.\n]*',
        # Finans / Borsa / Kripto canlı döviz bantları (DOLAR 49,7373 GRAM ALTIN 6.425,77...)
        r'(?:DOLAR|EURO|BİST\s*100|GRAM\s+ALTIN|ALTIN|BİTCOİN|PETROL)\s+[\d\.,]+.*?(?:PETROL|BİTCOİN|EURO|DOLAR|ALTIN|BİST|ÇEYREK)\s+[\d\.,]+',
        # Editör / Yazar / Ajans imzaları (Cansu Çamcı / Mynet Haber / İçerik Editörü...)
        r'[A-ZÇĞİÖŞÜa-zçğıöşü\s]{3,35}/\s*(?:Mynet|Hürriyet|Milliyet|Sabah|DHA|İHA|AA|Ensonhaber)?\s*Haber\s*/\s*İçerik Editörü[^\.\n]*',
        r'(?:Editör|Muhabir|Fotoğraf):\s*[A-ZÇĞİÖŞÜa-zçğıöşü\s]{3,30}',
        # Telif ve Hürriyet / Mynet kopyalama yasak uyarıları
        r'(?:Hurriyet\.com\.tr|Mynet|Milliyet|Sabah|TRT Haber).*?haber içerikleri kaynak gösterilmeden alıntı yapılamaz[^\.\n]*',
        r'Kanuna aykırı ve izinsiz olarak kopyalanamaz[^\.\n]*',
        r'başka yerde yayınlanamaz\.?',
        r'Hürriyet\'in internet haber sitesi hurriyet\.com\.tr;[^\.\n]*',
        r'Tüm hakları saklıdır\.?',
        # SPK, Borsa ve Yatırım Danışmanlığı Yasal Uyarıları (Mynet Finans, Bigpara, Borsa Gündem vb.)
        r"SPK(?:'n[ıi]n)?.*?Resmi\s+Gazete.*?uyar[ıi].*?(?:dayanmaktad[ıi]r|sunulmaktad[ıi]r|de[gğ]ildir|al[ıi]nmal[ıi]d[ıi]r|\.|\n|$)",
        r"Burada\s+yer\s+alan\s+yat[ıi]r[ıi]m\s+bilgi.*?(?:de[gğ]ildir|dayanmaktad[ıi]r|sunulmaktad[ıi]r|al[ıi]nmal[ıi]d[ıi]r|\.|\n|$)",
        r"Yat[ıi]r[ıi]m\s+dan[ıi][sş]manl[ıi][gğ][ıi]\s+hizmeti,?\s*arac[ıi]\s+kurumlar.*?(?:sunulmaktad[ıi]r|dayanmaktad[ıi]r|de[gğ]ildir|\.|\n|$)",
        r"Burada\s+yer\s+alan\s+yorum\s+ve\s+tavsiyeler.*?(?:dayanmaktad[ıi]r|al[ıi]nmal[ıi]d[ıi]r|de[gğ]ildir|\.|\n|$)",
        r"Yasal\s+Uyar[ıi]:\s*Burada\s+yer\s+alan.*?(?:dayanmaktad[ıi]r|de[gğ]ildir|\.|\n|$)",
        r"\bSPK(?:'n[ıi]n)?\s*uyar[ıi]s[ıi]\b[^\.\n]*",
        r"\((?:Mynet Finans|Mynet|AA|İHA|DHA|Haber Global|Ensonhaber|Hürriyet|Milliyet|Sabah)\)",
        r'Ayrıntılar Geliyor\.+',
        r'Detaylar birazdan\.+',
        r'Haberin devamı aşağıdadır\.?',
        # DonanımHaber ve diğer sitelerin yazar biyografisi, içindekiler ve e-ticaret bağlantıları
        r'\bİçindekiler(?:\s+İçindekiler)*\b[^\.\n]*',
        r'Editör Hakkında Diğer Haberleri.*?(?:ilgi duyuyor|imza atmaya çalışıyor|\.|\n|$)',
        r'[A-Za-z0-9_\'\"]+\s*\)\s*\.\s*click\s*\(\s*\)\s*;\s*event\s*\.\s*prevent\s*Default\s*\(\s*\)\s*;\s*[\"\'>]*',
        r'Tam\s+Boyutta\s+Gör',
        r'Oy\s+Ver\s+[A-ZÇĞİÖŞÜa-zçğıöşü\s\?]+',
        r'https?://(?:www\.)?(?:n11|migros|idefix|trendyol|hepsiburada|amazon)\.com[^\s<]*',
        r'\b\d+\s*sa\.\s*önce\s*eklendi\b',
        # Standart buton ve Google promosyon çöpleri
        r'\bHABERLER\b.*?(?:Haberleri|Gündem)',
        r'Font\s*Boyutu.*?Linki\s*Kopyala',
        r'Haberlerimizi\s+Google.*?Haberin\s+Devam[ıi]',
        r'Google(?:\'da|\s+da)\s+tercih\s+edilen.*?ekleyin',
        r'Gelişmelerden\s+anında\s+haberdar\s+olun\.?',
        r'Haberin\s+Devam[ıi]',
        r'\b(?:Güncelleme|Oluşturulma)\s*Tarihi:[^\.\n\r]*?(?:\d{2}:\d{2}|\d{4})',
        r'[A-ZÇĞİÖŞÜ\s]{2,25}/\s+[A-ZÇĞİÖŞÜ\s]{2,25}\s*\([^)]+\)\s*,\s*\([A-ZÇĞİÖŞÜ]+\)',
        r'Fotoğraf:\s*[A-Za-zÇĞİÖŞÜçğıöşü0-9\s/]+',
        r'Paylaş\s*N?Sosyal.*?(?:Flipboard|Kopyala)',
    ]
    for p in junk_patterns:
        t = re.sub(p, ' ', t, flags=re.IGNORECASE)
    t = re.sub(r'\s+', ' ', t).strip()
    return t

def is_valueless_clickbait(title: str, text: str) -> bool:
    """
    Fiyat, zam, indirim veya kur sorgulayan ama içinde hiçbir sayı,
    fiyat (TL, lira, kuruş, $) veya somut bilgi barındırmayan
    kullanıcıyı kandıran arama motoru (SEO) tuzaklarını tespit eder.
    (Örn: 'Benzin ne kadar oldu? Motorin kaç TL?' sorup hiç fiyat vermeyen çöp haberler)
    """
    t_low = (title or "").lower()
    # 1. Biyografi & Magazin Arama Motoru Çöpleri (Örn: 'X kimdir, nereli, kaç yaşında, serveti ne kadar')
    bio_spam_words = ["kimdir", "kaç yaşında", "nereli", "nerelidir", "ne iş yapar", "serveti ne kadar", "serveti kaç", "evli mi", "eşi kim", "sevgilisi kim", "biyografisi", "hangi şirketlerin sahibi"]
    if sum(1 for w in bio_spam_words if w in t_low) >= 2 or ("kimdir" in t_low and any(w in t_low for w in ["nereli", "yaşında", "tutuklandı", "servet", "sahibi"])):
        return True

    # 2. Market Broşür & Aktüel Katalog Çöpleri (BİM, A101, ŞOK katalogları haber değildir)
    catalog_spam = [
        "aktüel", "katalog", "kataloğu", "fırsat kataloğu", "broşür", "aldın aldın",
        "bim 1-", "bim'in yeni", "a101", "şok market", "haftanın fırsatları", "katalogda neler var",
        "indirim kataloğu", "aktüel ürünler", "aktüel kataloğu"
    ]
    if any(cs in t_low for cs in catalog_spam):
        return True

    # 3. Salt Soru Tuzakları ("YKS ne zaman? Saat kaçta?", "Hangi kanalda?" vb. boş SEO başlıkları)
    question_bait = ["saat kaçta", "incelemesi", "yok satar", "alınır mı", "hangi kanalda", "ne zaman yapılacak", "kaç gün kaldı", "nasıl yapılır?", "nedir, ne zaman"]
    if (title or "").count("?") >= 2 or any(qb in t_low for qb in question_bait):
        return True
    if (title or "").strip().endswith("?") and len((title or "").strip()) < 45 and not re.search(r'\b(lösev\w*|lösemi\w*|kanser\w*|verem\w*|tüberküloz\w*|tümör\w*|onkoloji\w*|kemoterapi\w*|diyabet\w*|tansiyon\w*|kolesterol\w*|kalp krizi\w*|inme\w*|felç\w*|alzheimer\w*|demans\w*|parkinson\w*|epilepsi\w*|sma\w*|otizm\w*|koah\w*|astım\w*|zatürre\w*|bronşit\w*|enfeksiyon\w*|virüs\w*|bakteri\w*|kızamık\w*|hepatit\w*|menenjit\w*|tiroid\w*|guatr\w*|anemi\w*|kansızlık\w*|kemik erimesi\w*)\b', f"{t_low} {(text or '').lower()}", re.I):
        return True

    combined = f"{title} {text}".lower()
    price_keywords = [
        "akaryakıt", "benzin", "motorin", "lpg", "altın fiyat", "çeyrek altın",
        "gram altın", "kaç tl", "kaç lira", "fiyatı ne kadar", "ne kadar oldu",
        "zam geldi mi", "indirim var mı", "dolar ne kadar", "euro ne kadar"
    ]
    is_price_topic = any(k in combined for k in price_keywords)
    if not is_price_topic:
        return False

    # İçinde gerçek para/fiyat birimi veya rakam var mı?
    has_prices = bool(re.search(r'\b\d{1,3}(?:[\.,]\d{1,4})?\s*(?:tl|lira|kuruş|dolar|\$|€|euro)\b', text, re.I))
    if not has_prices:
        # 43,50 veya 44.10 gibi ondalıklı fiyat rakamları var mı?
        has_floating_nums = bool(re.search(r'\b\d{2}[\.,]\d{2}\b', text))
        if not has_floating_nums:
            return True

    # Soru döngüsü kontrolü: Cümlelerin yüzde 40'ından fazlası soru işareti içeriyorsa ve bilgi vermiyorsa
    sentences = [s.strip() for s in re.split(r'[\.!\?]\s+', text) if s.strip()]
    if sentences:
        question_count = sum(1 for char in text if char == '?')
        if question_count >= 3 and (question_count / len(sentences)) > 0.4:
            return True

    return False


def fetch_article_details(link: str, max_paragraphs: int = 10) -> dict:
    """
    Haberin orijinal web sayfasına gidip:
    1. Yüksek çözünürlüklü resmi og:image / twitter:image basın görselini ayıklar.
    2. BeautifulSoup ile menü/navigasyon/reklam çöplerini ayıklayarak saf haber paragraflarını çeker.
    """
    if not link or not link.startswith("http"):
        return {"body": "", "images": []}
    try:
        from bs4 import BeautifulSoup
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
        }
        resp = requests.get(link, headers=headers, timeout=8)
        if resp.status_code != 200:
            return {"body": "", "images": []}

        soup = BeautifulSoup(resp.content, "html.parser")

        # Haberin kendi başlığını (konu bütünlüğü kontrolü için) al
        og_t = soup.find("meta", property="og:title") or soup.find("meta", attrs={"name": "twitter:title"})
        h1_el = soup.find("h1")
        page_headline = (og_t.get("content", "").strip() if og_t and og_t.get("content") else (h1_el.get_text(" ", strip=True) if h1_el else ""))

        # 1. Haberin Resmi Editoryal Görseli (OG Image / Twitter Image)
        candidate_images = []
        og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "twitter:image"})
        if og and og.get("content"):
            og_url = og.get("content").strip()
            if og_url.startswith("//"):
                og_url = "https:" + og_url
            if og_url.startswith("http"):
                candidate_images.append(og_url)

        # 2. Sayfa içi çöpleri, sonsuz kaydırma (sıradaki haber) ve ilgili haber kartlarını DOM'dan tamamen temizle
        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "button", "noscript", "iframe"]):
            tag.decompose()
        _JUNK_ATTR_RE = re.compile(
            r"related|ilgili|siradaki|next[-_]?news|next[-_]?article|infinite|recommended|benzer|"
            r"most[-_]?read|cok[-_]?okunan|other[-_]?news|widget|carousel|slider|haber[-_]?kart|"
            r"manset|galeri[-_]?kart|sidebar|comment|yorum|author[-_]?box|newsletter|share[-_]?bar",
            re.I,
        )
        for el in list(soup.find_all(["div", "section", "ul"])):
            try:
                cls_id = " ".join(el.get("class") or []) + " " + (el.get("id") or "")
                if cls_id.strip() and _JUNK_ATTR_RE.search(cls_id):
                    el.decompose()
            except Exception:
                continue

        # Makale gövdesini içeren EN DAR ana kapsayıcıyı bul (Habertürk vb. sitelerde <main> içinde sıradaki haber de
        # yer alabildiği için önce itemprop="articleBody" ve haber metin kutuları, sonra ilk <article> seçilir)
        article_elem = (
            soup.find(attrs={"itemprop": "articleBody"})
            or soup.find("div", class_=re.compile(r"article[-_]?body|news[-_]?body|entry[-_]?content|post[-_]?content|article[-_]?content|content[-_]?body|news[-_]?detail|habermetni|detay[-_]?metin|haber[-_]?detay[-_]?icerik", re.I))
            or soup.find("article")
            or soup.find("main")
            or soup
        )
        # Eğer kapsayıcı içinde birden fazla <article> varsa yalnızca ilkini al (sonsuz kaydırma sızıntısını kes)
        sub_articles = article_elem.find_all("article") if article_elem and getattr(article_elem, "name", "") != "article" else []
        if sub_articles:
            article_elem = sub_articles[0]

        clean_paras = []
        bad_body_phrases = [
            "çerez", "cookie", "telif", "copyright", "kullanım koşulları",
            "gizlilik", "künye", "reklam", "abone", "yayın grubu",
            "tıklayın", "tıklayınız", "indir", "fotoğraf:", "menüyü aç", "tüm hakları saklıdır",
            "font boyutu", "yazıyı büyüt", "yazıyı küçült", "linki kopyala",
            "google'da takip edin", "google'da tercih edilen", "haberin devamı",
            "gelişmelerden anında", "oluşturulma tarihi", "güncelleme tarihi",
            "flipboard", "nsosyal", "yazı boyutu", "paylaş",
            "favorilerime ekle", "ikonuna tıklayarak", "içerik editörü", "haber / içerik",
            "kanuna aykırı ve izinsiz", "kaynak gösterilmeden alıntı yapılamaz", "ayrıntılar geliyor",
            "detaylar birazdan", "hurriyet.com.tr", "mynet haber", "bist 100", "gram altın",
            "whatsapp kanalımıza", "bizi takip edin", "e-bülten", "ayrıntılar için tıklayın",
            "içindekiler", "editör hakkında", "teknoloji editörü", "içerik editörü", "oy ver", "takipçi",
            "scorsese", "donanım haber", "donanimhaber", "tam boyutta gör", "click()", "preventdefault",
            "n11.com", "migros.com", "idefix.com", "trendyol.com", "hepsiburada.com",
            "son haberler", "yapay zeka otomobil", "kategoriler nasıl yapılır", "donanım yazılım android",
            "ai ile özetle", "yorum yap", "yorumlar", "giriş yap", "üye ol",
            "ilginizi çekebilir", "bunları da okuyun", "sıradaki haber", "diğer haberler"
        ]
        _COH_STOP = {
            "düzen", "açıkl", "belir", "ifade", "kayde", "aktar", "bildi", "söyle", "değer", "gerçe",
            "bulun", "olara", "üzeri", "sonra", "içind", "kendi", "birli", "yapıl", "yaptı", "edild",
            "ettiğ", "olduğ", "gelen", "karşı", "arası", "taraf", "konus", "kapsa", "ilişk", "öneml",
            "büyük", "yüzde", "milyo", "milya", "dolar", "liras", "türki", "dünya", "haber", "başka",
            "genel", "resmi", "devam", "ancak", "dahil", "neden", "sonuc", "süreç",
        }

        def _coh_stems(s: str) -> set:
            return {
                w.replace("İ", "i").replace("I", "ı").lower()[:5]
                for w in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]{4,}", s or "")
                if w.replace("İ", "i").replace("I", "ı").lower()[:5] not in _COH_STOP
            }

        anchor_stems = _coh_stems(page_headline)

        for p in article_elem.find_all("p"):
            txt = p.get_text()
            c = clean_html(txt)
            c = sanitize_news_text(c)
            # 40 karakterden uzun, çöp içermeyen ve daha önce listeye eklenmemiş özgün paragraflar
            if len(c) > 40 and not any(b in c.lower() for b in bad_body_phrases):
                if not any(c.lower() in existing.lower() or existing.lower() in c.lower() for existing in clean_paras):
                    p_stems = _coh_stems(c)
                    if len(clean_paras) < 2:
                        anchor_stems |= p_stems
                    elif len(p_stems) >= 5 and anchor_stems and len(p_stems & anchor_stems) == 0:
                        # Önceki paragrafla da hiçbir ortak kök yoksa bu sonsuz kaydırmadan sızan başka bir haberdir -> kes
                        prev_stems = _coh_stems(clean_paras[-1])
                        if len(p_stems & prev_stems) == 0:
                            break
                    clean_paras.append(c)
                    anchor_stems |= (p_stems & anchor_stems)
                    if len(clean_paras) >= max_paragraphs:
                        break

        return {
            "body": "\n\n".join(clean_paras),
            "images": candidate_images
        }
    except Exception as e:
        print(f"fetch_article_details hatası: {e}")
        return {"body": "", "images": []}

def fetch_article_body(link: str, max_paragraphs: int = 4) -> str:
    """Haberin orijinal web sayfasından zengin makale metnini çeker."""
    details = fetch_article_details(link, max_paragraphs)
    return details.get("body", "")

def calculate_virality_score(title: str, summary: str, source: str) -> int:
    """
    X ve Sosyal Medya Algoritmalarına tam uyumlu İnsani Duygu & Virallik Puanlayıcısı:
    - İnsanların en çok reaksiyon verdiği 'Acıma / Merhamet / Vicdan / Can Pazarı' haberlerine devasa öncelik (+65 Puan).
    - Adalet arayışı, isyan, skandal ve pes dedirten olaylara (+55 Puan).
    - Cüzdan, maaş, zam ve hayat pahalılığına (+50 Puan).
    - Flaş son dakika, deprem ve afetlere (+50 Puan).
    """
    text = f"{title} {(summary or '')[:200]}".lower()
    score = 50  # Taban puan

    # 1. DERİN VİCDAN, ACIMA, MERHAMET, CAN PAZARI & İNSAN DRAMI (+65 Puan - En Yüksek Viral Etki!)
    empati_regex = r'\b(bebek\w*|çocuk\w*|evlat\w*|anne\w*|baba\w*|yaşlı\w*|engelli\w*|şehit\w*|gazi\w*|kahraman\w*|kurtardı\w*|kurtarıldı\w*|mucize\w*|yaşam mücadelesi|hayata tutun\w*|can dostu\w*|hayvansever\w*|fedakar\w*)\b'
    if re.search(empati_regex, text, re.I):
        score += 45

    # 2. ADALET, İSYAN, SKANDAL, PES DEDİRTEN OLAYLAR & MAĞDURİYET (+55 Puan)
    isyan_regex = r'\b(skandal\w*|isyan etti\w*|tepki yağdı|pes dedirtti|akılalmaz|şok eden|vurgun\w*|dolandırıcı\w*|dolandırıldı|sahte\w*|mağdur\w*|ihmal\w*|cezasız kalmadı|tutuklandı|tutuklama|haksızlık|ifşa\w*|suçüstü|gözaltı)\b'
    if re.search(isyan_regex, text, re.I):
        score += 55

    # 3. SICAK GÜNDEM, FLAŞ, DEPREM & ACİL AFETLER (+50 Puan)
    gundem_regex = r'\b(son dakika|flaş|acil kod|kaza|kazası|kazada|zincirleme kaza|can kaybı|vefat\w*|cinayet\w*|operasyon\w*|patlama\w*|yangın\w*|deprem\w*|kandilli|afad|sel felaketi|kuvvetli sağanak|fırtına\w*|meteoroloji\w*|sarı kod|turuncu kod|resmi gazete|kararname\w*|yargıtay|danıştay)\b'
    if re.search(gundem_regex, text, re.I):
        score += 50

    # 4. HALKIN CÜZDANI, EKONOMİ, MAAŞ, ZAM & GEÇİM (+50 Puan)
    # Not: Sadece araba modeli tanıtımı/müzayedesi olan haberler içinde dolar/TL geçtiği için çift puan (+50 + +35) almasın
    oto_model_only = bool(re.search(
        r'\b(ferrari|mercedes|bmw|audi|volkswagen|renault|peugeot|fiat|egea|clio|toyota|hyundai|honda|ford|skoda|karoq|volvo|nissan|chery|byd|tesla|porsche|corvette|lexus|suv|otomobil\w*|otomotiv\w*|hibrit)\b',
        text, re.I
    )) and not bool(re.search(
        r'\b(asgari ücret\w*|emekli\w*|maaş\w*|enflasyon\w*|tüfe|tcmb|merkez bankası|faiz\w*|akaryakıt\w*|benzin\w*|motorin\w*|trafik cezası)\b',
        text, re.I
    ))
    cuzdan_regex = r'\b(asgari ücret\w*|emekli\w*|maaş\w*|zam|zammı|zamlandı|ek zam|ikramiye|enflasyon\w*|tüfe|tcmb|merkez bankası|faiz kararı|faiz\w*|altın\w*|dolar\w*|euro\w*|akaryakıt\w*|benzin\w*|motorin\w*|vergi\w*|kira\w*|kredi kartı|konut kredisi|ötv|trafik cezası|fatura\w*|borsa\w*)\b'
    if re.search(cuzdan_regex, text, re.I) and not oto_model_only:
        score += 50

    # 5. SPOR, DERBİ, TRANSFER & SÜPER LİG (+40 Puan)
    spor_regex = r'\b(fenerbahçe\w*|galatasaray\w*|beşiktaş\w*|trabzonspor\w*|süper lig\w*|şampiyonlar ligi\w*|uefa|avrupa ligi\w*|derbi\w*|transfer\w*|a milli|milli takım\w*|mourinho|okan buruk|galibiyet\w*|mağlubiyet\w*|şampiyon\w*|bonservis\w*|teknik direktör\w*)\b'
    if re.search(spor_regex, text, re.I):
        score += 40

    # 6. KÜRESEL GELİŞMELER, DÜNYA & DIŞ POLİTİKA (+35 Puan)
    dunya_regex = r'\b(savaş\w*|füze\w*|hava saldırısı|ateşkes\w*|israil\w*|gazze\w*|iran\w*|lübnan\w*|abd|rusya\w*|ukrayna\w*|çin\w*|trump\w*|putin\w*|nato|pentagon|beyaz saray|avrupa birliği|kktc|birleşmiş milletler)\b'
    if re.search(dunya_regex, text, re.I):
        score += 35

    # 7. DİJİTAL, TEKNOLOJİ & YAPAY ZEKA (+35 Puan)
    tekno_regex = r'\b(yapay zeka\w*|chatgpt|openai|gemini|deepseek|sora|apple|iphone\w*|macbook\w*|ios|samsung\w*|galaxy\w*|android|nvidia|işlemci\w*|siber güvenlik|hacker\w*|akıllı telefon\w*)\b'
    if re.search(tekno_regex, text, re.I):
        score += 35

    # 8. OTOMOBİL & TAŞIT PİYASASI (+35 Puan)
    oto_regex = r'\b(togg|t10x|t10f|sıfır araç|fiyat listesi|ötv|elektrikli araç\w*|elektrikli otomobil\w*|otomobil\w*|chery|byd|tesla\w*|clio|egea|suv|hibrit\w*|şarj\w*|bmw|mercedes|audi|volkswagen|renault|peugeot|fiat|toyota|hyundai|honda|ford|skoda|volvo|nissan|araba\w*|motorlu|kasko|otoyol|araç\w*|yakıt|benzinli|dizel)\b'
    if re.search(oto_regex, text, re.I):
        score += 35

    # 9. SAĞLIK & TIP (+35 Puan)
    saglik_regex = r'\b(sağlık bakanlığı|lösev\w*|lösemi\w*|verem\w*|tüberküloz\w*|onkoloji\w*|kemoterapi\w*|ilik nakli\w*|kök hücre\w*|lenfoma\w*|erken teşhis\w*|sma\w*|otizm\w*|alzheimer\w*|demans\w*|parkinson\w*|epilepsi\w*|inme\w*|felç\w*|koah\w*|astım\w*|zatürre\w*|bronşit\w*|kızamık\w*|hepatit\w*|menenjit\w*|tiroid\w*|guatr\w*|anemi\w*|kansızlık\w*|organ nakli\w*|organ bağışı\w*|kan bağışı\w*|kızılay\w*|yeşilay\w*|salgın\w*|virüs\w*|kanser\w*|tümör\w*|kalp sağlığı|kalp krizi|ilaç\w*|aşı|aşısı|aşılama|tedavi\w*|hastane\w*|ameliyat\w*|bağışıklık\w*|grip\w*|enfeksiyon\w*|hekim\w*|doktor\w*|beslenme|diyabet|tansiyon|vitamin\w*|diyet|obezite|ruh sağlığı|depresyon|hastalık\w*|hasta\w*|sağlık|sağlıklı)\b'
    if re.search(saglik_regex, text, re.I):
        score += 35

    # 10. EĞİTİM, MEB & SINAVLAR (+35 Puan)
    egitim_regex = r'\b(meb|milli eğitim\w*|yusuf tekin|yks|lgs|kpss|dgs|ösym|sınav\w*|üniversite\w*|öğretmen\w*|öğrenci\w*|okul\w*|ara tatil|yarıyıl tatili|karne\w*|müfredat\w*|yerleştirme\w*|tercih\w*|burs\w*|kyk|yurt\w*|atama\w*|ders\w*|eğitim\w*|fakülte\w*|eğitimde)\b'
    if re.search(egitim_regex, text, re.I):
        score += 35

    # Kuru bürokratik protokol cezası (-45 Puan)
    protokol_keywords = [
        "kabul etti", "ziyaret etti", "bir araya geldi", "görüştü",
        "tebrik etti", "basın toplantısı düzenledi", "heyetini ağırladı",
        "tbmm komisyon", "toplantısı sona erdi", "protokol imzalandı"
    ]
    for pk in protokol_keywords:
        if pk in text:
            score -= 45
            break

    return score

def fetch_latest_news(limit_per_feed: int = 12) -> List[Dict]:
    """
    Tanımlı seçkin RSS kaynaklarını tarar ve 'Halkın İlgisi ve Cüzdan Puanı'na göre
    en yüksekten en düşüğe sıralanmış paylaşılmaya hazır haberleri döner.
    Çapraz RSS mükerrerlik koruması ve 5 katmanlı dedup içerir.
    """
    unposted_news = []
    seen_slug_map = {}
    seen_batch_items = []
    import difflib
    try:
        import living_article
        _recent_for_living = database.get_articles(limit=70)
    except Exception:
        living_article = None
        _recent_for_living = []

    for feed_info in config.RSS_FEEDS:
        feed_name = feed_info["name"]
        feed_url = feed_info["url"]

        try:
            parsed = feedparser.parse(feed_url)
            for entry in parsed.entries[:limit_per_feed]:
                title = sanitize_news_text(clean_html(entry.get("title", "")))
                link = entry.get("link", "")
                summary = sanitize_news_text(clean_html(entry.get("summary", "") or entry.get("description", "")))
                image_url = extract_image_url(entry)
                published = entry.get("published", "")

                if not title or not link:
                    continue

                # 36 Saat Tazelik Kalkanı ve Anlık Haber Tazelik Puanı (UTC doğru saat hesabıyla)
                age_hours = 4.0
                if entry.get('published_parsed'):
                    try:
                        pub_ts = calendar.timegm(entry.published_parsed)
                        age_hours = max(0.0, (time.time() - pub_ts) / 3600.0)
                        if age_hours > 36.0:
                            continue
                    except Exception:
                        age_hours = 4.0

                # Somut veri/fiyat içermeyen, yalnızca soru sorup duran arama motoru tuzaklarını baştan ele
                if is_valueless_clickbait(title, summary):
                    continue

                news_hash = get_news_hash(title, link)
                feed_cat = feed_info.get("category", "Gündem")

                # 1. Veritabanı ve Geçmiş Kontrolü (5 Katmanlı Akıllı Dedup: Hash, Link, Başlık, Benzerlik)
                living_target = None
                if database.is_already_posted(news_hash, title=title, link=link):
                    # Birebir aynı hash veya aynı link değilse, son 48 saatteki bir haberin YENİ GELİŞMESİ olabilir (yaşayan haber)
                    if living_article and not database.is_already_posted(news_hash, title="", link=link):
                        try:
                            living_target = living_article.find_living_match(title, summary, feed_cat, _recent_for_living)
                        except Exception:
                            living_target = None
                    if not living_target:
                        continue

                # 2. Aynı Tarama Döngüsünde Başka Bir Kaynak Aynı Haberi Verdi mi? (Çapraz RSS Koruması + Çok Kaynaklı Kardeş Haber Bağlama)
                from database import slugify
                item_slug = slugify(title)
                norm_slug = re.sub(r'-\d+$', '', item_slug)
                feed_cat = feed_info.get("category", "Gündem")
                real_cat = feed_cat

                matched_prev = seen_slug_map.get(norm_slug)
                if not matched_prev:
                    stopwords = {'ve', 'ile', 'bir', 'bu', 'da', 'de', 'icin', 'için', 'yeni', 'son', 'dakika'}
                    w1 = {w for w in re.findall(r'\w+', title.lower()) if len(w) > 2 and w not in stopwords}
                    for prev_it in seen_batch_items:
                        prev_title = prev_it["title"]
                        if difflib.SequenceMatcher(None, title.lower(), prev_title.lower()).ratio() > 0.72:
                            matched_prev = prev_it
                            break
                        w2 = {w for w in re.findall(r'\w+', prev_title.lower()) if len(w) > 2 and w not in stopwords}
                        if len(w1) >= 4 and len(w2) >= 4 and len(w1 & w2) / min(len(w1), len(w2)) >= 0.75:
                            matched_prev = prev_it
                            break

                if matched_prev is not None:
                    # Mükerrer yayınlanmasın ama Çok Kaynaklı Sentez Motoru için kardeş kaynak olarak saklansın
                    sibs = matched_prev.setdefault("siblings", [])
                    if feed_name != matched_prev.get("source") and len(sibs) < 5 and all(s.get("source") != feed_name for s in sibs):
                        sibs.append({
                            "hash": news_hash,
                            "title": title,
                            "summary": summary,
                            "link": link,
                            "image_url": image_url,
                            "source": feed_name,
                            "category": real_cat,
                        })
                    continue

                # Haberin viral/tüketici/cüzdan ilgi puanını hesapla + anlık tazelik desteği
                score = calculate_virality_score(title, summary, feed_name)
                if age_hours <= 2.0:
                    score += 35
                elif age_hours <= 6.0:
                    score += 20
                elif age_hours > 24.0:
                    score -= 40
                elif age_hours > 12.0:
                    score -= 20
                # Görseli olan haberlere +10 avantaj puanı
                if image_url:
                    score += 10

                new_item = {
                    "hash": news_hash,
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "image_url": image_url,
                    "source": feed_name,
                    "category": real_cat,
                    "published": published,
                    "score": score,
                    "siblings": [],
                    "living_target": living_target,
                }
                seen_slug_map[norm_slug] = new_item
                seen_batch_items.append(new_item)
                unposted_news.append(new_item)
        except Exception as e:
            print(f"[{feed_name}] RSS okunurken hata oluştu: {e}")

    # En yüksek puanlı (en çok merak edilen, halkın cebine dokunan) haberi en başa al
    unposted_news.sort(key=lambda x: x.get("score", 0), reverse=True)
    return unposted_news

if __name__ == "__main__":
    news = fetch_latest_news(limit_per_feed=2)
    print(f"Bulunan yeni haber sayısı: {len(news)}")
    for n in news[:3]:
        print(f"- [{n['source']}] {n['title']} (Görsel: {n['image_url']})")