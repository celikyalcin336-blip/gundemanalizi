# -*- coding: utf-8 -*-
"""
Gündem Analizi - Doğruluk ve Üslup Kalkanı (fact_guard.py)

1) Sayı koruması: Yapay zekânın yazdığı metindeki her sayı kaynak metinlerde aranır.
   Kaynakta olmayan sayı = uydurma riski -> metin yeniden yazdırılır veya o cümle çıkarılır.
2) Abartı koruması: "tarihi, dev, şok, rekor..." gibi kelimeler kaynakta yoksa başlıkta kullanılamaz.
3) Türkçe başlık düzeni: İngilizce "Her Kelimesi Büyük" başlıkları Türk basını usulü cümle düzenine çevirir
   (özel isimler kaynakta büyük harfle geçtiği için korunur).
4) Kaynak çöpü temizliği: Kaynak sitelerden sızan borsa bandı vb. ("%-0,09 %-0,46 e geldi.") satır başı kalıntıları.
"""
import re
from typing import Iterable, List, Set, Tuple

_ALWAYS_OK_YEARS = {"2025", "2026", "2027"}

_BIN_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*bin\s*(\d{1,3})?(?!\d)", re.I)


def _variants(raw: str) -> Set[str]:
    """Bir sayının olası yazımlarını üretir: 1.500 -> 1500 ; 21,2 -> 21.2 ; 28.075 -> 28075"""
    r = raw.strip()
    out = {r}
    no_thousands = r.replace(".", "")
    out.add(no_thousands)
    out.add(no_thousands.replace(",", "."))
    out.add(r.replace(",", "."))
    # 21,0 -> 21 ; 3.50 -> 3.5
    for v in list(out):
        if re.fullmatch(r"\d+\.\d+", v):
            out.add(v.rstrip("0").rstrip("."))
    return {v for v in out if v}


def extract_numbers(text: str) -> List[str]:
    t = text or ""
    found = []
    for m in re.finditer(r"\d+(?:[.,]\d+)*", t):
        found.append(m.group(0).strip(".,"))
    return [f for f in found if f]


def source_number_set(texts: Iterable[str]) -> Set[str]:
    allowed: Set[str] = set()
    for t in texts:
        t = t or ""
        for n in extract_numbers(t):
            allowed |= _variants(n)
        # "28 bin 75" -> 28075 ; "36 bin" -> 36000 ; "1,5 bin" -> 1500
        for m in _BIN_RE.finditer(t):
            try:
                base = float(m.group(1).replace(",", "."))
                tail = int(m.group(2)) if m.group(2) else 0
                val = int(round(base * 1000)) + tail
                allowed |= _variants(str(val))
                allowed |= _variants(f"{val:,}".replace(",", "."))
            except Exception:
                pass
    return allowed


def unverified_numbers(text: str, allowed: Set[str]) -> List[str]:
    bad = []
    for n in extract_numbers(text):
        vs = _variants(n)
        if vs & allowed:
            continue
        if n in _ALWAYS_OK_YEARS:
            continue
        # 0-10 arası küçük sayılar (sıra, adet anlatımı) yazıyla/rakamla karışık geçebilir
        try:
            if float(n.replace(".", "").replace(",", ".")) <= 10 and len(n) <= 2:
                continue
        except Exception:
            pass
        bad.append(n)
    # tekrarı kaldır, sırayı koru
    seen, out = set(), []
    for b in bad:
        if b not in seen:
            seen.add(b)
            out.append(b)
    return out


def drop_unverified_sentences(text: str, allowed: Set[str]) -> str:
    """Kaynakta olmayan sayı içeren cümleleri metinden çıkarır (son çare kurtarma)."""
    if not text:
        return text
    parts = re.split(r"(?<=[.!?])\s+", text)
    kept = [p for p in parts if not unverified_numbers(p, allowed)]
    return " ".join(kept).strip()


# ---------------------------------------------------------------------------
# Abartı kelimeleri
# ---------------------------------------------------------------------------
_HYPE_WORDS = [
    "tarihi", "tarihsel", "dev", "şok", "şoke", "sarsıcı", "sarstı", "sarsıldı", "rekor", "bomba",
    "flaş", "kritik", "deprem etkisi", "çılgın", "inanılmaz", "olay yaratan", "herkesi şaşırttı",
    "felaket", "kıyamet", "efsane",
]


def _tr_lower(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def hype_violations(title: str, source_text: str) -> List[str]:
    tl = _tr_lower(title)
    sl = _tr_lower(source_text)
    bad = []
    for w in _HYPE_WORDS:
        if re.search(rf"(?<![a-zçğıöşü]){re.escape(w)}", tl) and not re.search(rf"(?<![a-zçğıöşü]){re.escape(w)}", sl):
            bad.append(w)
    return bad


# ---------------------------------------------------------------------------
# Türkçe başlık ve ara başlık imla motoru (cümle düzeni + özel isim/kısaltma koruması)
# ---------------------------------------------------------------------------
def _tr_upper(s: str) -> str:
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def _tr_lower_word(w: str) -> str:
    if not w:
        return w
    return _tr_lower(w[0]) + _tr_lower(w[1:])


def _tr_cap_word(w: str) -> str:
    if not w:
        return w
    return _tr_upper(w[0]) + _tr_lower(w[1:])


def title_case_ratio(title: str) -> float:
    words = [w for w in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü][\wçğıöşüÇĞİÖŞÜ'’\-]*", title or "") if len(w) > 3]
    if len(words) < 3:
        return 0.0
    return sum(1 for w in words[1:] if w[0].isupper()) / max(1, len(words) - 1)


_ALWAYS_ACRONYMS = {
    "ABD", "AB", "TBMM", "TCMB", "TÜİK", "KPSS", "ÖSYM", "YKS", "LGS", "ALES", "DGS", "YDS", "YÖKDİL",
    "MEB", "YÖK", "SGK", "GSS", "EYT", "BES", "KYK", "AFAD", "NATO", "BM", "UNESCO", "UNICEF", "IMF",
    "FED", "ECB", "FDA", "DSÖ", "WHO", "UEFA", "FIFA", "TFF", "PFDK", "MHK", "FIBA", "ATP", "WTA", "NBA", "UFC",
    "BDDK", "SPK", "EPDK", "RTÜK", "BTK", "KVKK", "TMSF", "MASAK", "THY", "TCDD", "PTT", "TOKİ", "İBB", "ABB",
    "EGO", "İETT", "İSKİ", "ASKİ", "DMM", "MİT", "TSK", "MSB", "EGM", "KGM", "MGM", "İŞKUR", "KOSGEB",
    "TÜBİTAK", "ASELSAN", "ROKETSAN", "TUSAŞ", "HAVELSAN", "BAYKAR", "TOGG", "BYD", "BMW", "SUV", "KDV",
    "ÖTV", "MTV", "GSYH", "TÜFE", "ÜFE", "BIST", "DXY", "OPEC", "BRICS", "APEC", "G7", "G20", "KAAN",
    "İHA", "SİHA", "TİHA", "TCK", "CMK", "TMK", "HSK", "AYM", "AİHM", "PKK", "YPG", "PYD", "DEAŞ", "IŞİD",
    "FETÖ", "CIA", "FBI", "BBC", "CNN", "TRT", "AA", "DHA", "İHA", "ANKA", "RT", "AP", "AFP", "LNG", "LPG",
    "DNA", "RNA", "MR", "BT", "KOAH", "SMA", "AIDS", "HIV", "HPV", "USB", "SSD", "RAM", "GPU", "CPU", "AI",
    "CEO", "CFO", "CTO", "IPO", "ETF", "NFT", "KKTC", "BAE", "Katar",
    "TÜMBİFED", "TOBB", "TÜSİAD", "MÜSİAD", "TESK", "DİSK", "PAGEV",
}
_ACRONYM_ASCII_FIX = {
    "tuik": "TÜİK", "osym": "ÖSYM", "yok": None, "iskur": "İŞKUR", "tubitak": "TÜBİTAK",
    "rtuk": "RTÜK", "dso": "DSÖ", "toki": "TOKİ", "ibb": "İBB", "mit": "MİT",
    "siha": "SİHA", "tiha": "TİHA", "aihm": "AİHM", "feto": "FETÖ", "kdv": "KDV", "otv": "ÖTV", "tufe": "TÜFE",
    "tumbifed": "TÜMBİFED", "tümbifed": "TÜMBİFED", "tusiad": "TÜSİAD", "musiad": "MÜSİAD", "tobb": "TOBB", "tesk": "TESK", "pagev": "PAGEV",
}
# "AB", "BM", "AA", "AP", "BT", "MR", "AI", "RT" gibi çok kısa kısaltmalar küçük yazıldığında Türkçe kelime/ek ile
# karışabileceği için ("ab" nadir ama "mr", "ai") yalnızca net olanları zorla büyüt:
_SAFE_LOWER_TO_UPPER_ACR = _ALWAYS_ACRONYMS - {"AA", "AP", "BT", "MR", "AI", "RT", "YÖK", "Katar", "GS"}


_NON_ACRONYM_COMMON = {
    "petrol", "deprem", "dolar", "euro", "altın", "gümüş", "emekli", "memur", "asgari", "ücret",
    "bakan", "kredi", "faiz", "vergi", "ceza", "okul", "sınav", "sağlık", "ekonomi", "gündem",
    "dünya", "spor", "futbol", "kadın", "erkek", "çocuk", "bebek", "yerli", "milli", "genel",
    "özel", "kritik", "büyük", "küçük", "yeni", "eski", "son", "ilk", "hava", "su", "gaz",
    "enerji", "fiyat", "fiyatı", "zam", "indirim", "yüzer", "durum", "acil", "resmi", "resmî",
}


def restore_acronyms(title: str, source_text: str = "") -> str:
    """Kaynakta büyük geçen veya bilinen kısaltmaları (ABD, FED, TCMB, NATO, KPSS, MG7) başlıkta da büyük yazar."""
    if not title:
        return title
    acr = set(_SAFE_LOWER_TO_UPPER_ACR)
    if source_text:
        clean_src = re.sub(r"<h[1-6][^>]*>.*?</h[1-6]>", " ", source_text, flags=re.I | re.S)
        clean_src = re.sub(r"<[^>]+>", " ", clean_src)
        toks = clean_src.split()
        for i, tk in enumerate(toks):
            stem = re.split(r"['’.,:;!?()\"]", tk)[0]
            if not re.fullmatch(r"[A-ZÇĞİÖŞÜ]{2,6}", stem) or _tr_lower(stem) in _NON_ACRONYM_COMMON:
                continue
            prev_ok = i > 0 and re.search(r"[a-zçğıöşü]", toks[i - 1])
            next_ok = i + 1 < len(toks) and re.search(r"[a-zçğıöşü]", toks[i + 1])
            if prev_ok or next_ok:
                acr.add(stem)

    def fix(m):
        w = m.group(1)
        suf = m.group(2) or ""
        lw = _tr_lower(w)
        if lw in _NON_ACRONYM_COMMON:
            return m.group(0)
        if lw in _ACRONYM_ASCII_FIX and _ACRONYM_ASCII_FIX[lw]:
            return _ACRONYM_ASCII_FIX[lw] + _tr_lower(suf)
        u = _tr_upper(w)
        if u in acr:
            return u + (_tr_lower(suf) if suf else "")
        # Model kodları: Mg7 -> MG7, Gt3 -> GT3, Id.4 -> ID.4, F-35 -> F-35
        if re.fullmatch(r"[A-Za-z]{1,3}\d{1,3}[A-Za-z]?", w):
            return w.upper() + (_tr_lower(suf) if suf else "")
        return m.group(0)

    out = re.sub(
        r"(?<![\wçğıöşüÇĞİÖŞÜ])([A-Za-zÇĞİÖŞÜçğıöşü]{2,9}|[A-Za-z]{1,3}\d{1,3}[A-Za-z]?)(['’][A-Za-zÇĞİÖŞÜçğıöşü]+)?(?![\wçğıöşüÇĞİÖŞÜ])",
        fix,
        title,
    )
    # Tireli model kodları: x-T6 -> X-T6, f-35 -> F-35, e-t16 -> E-T16 (normal Türkçe kelimelere dokunmaz)
    return re.sub(
        r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9])([A-Za-z])-([A-Za-z]\d{1,3}|\d{1,3}[A-Za-z]?)(?![A-Za-z0-9çğıöşüÇĞİÖŞÜ])",
        lambda m: f"{m.group(1).upper()}-{m.group(2).upper()}",
        out,
    )


# Her koşulda özel isim olan (küçük yazılsa bile büyütülmesi güvenli olan) kelimeler:
_UNAMBIGUOUS_PROPER = {
    # Ülkeler, kıtalar, bölgeler, şehirler
    "Türkiye", "Türk", "İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Adana", "Konya", "Gaziantep",
    "Şanlıurfa", "Kocaeli", "Mersin", "Diyarbakır", "Hatay", "Manisa", "Kayseri", "Samsun", "Balıkesir",
    "Kahramanmaraş", "Van", "Denizli", "Sakarya", "Tekirdağ", "Muğla", "Eskişehir", "Mardin", "Trabzon",
    "Malatya", "Erzurum", "Ordu", "Afyonkarahisar", "Sivas", "Zonguldak", "Çanakkale", "Osmaniye", "Giresun",
    "Rize", "Edirne", "Bolu", "Düzce", "Yalova", "Hakkari", "Şırnak", "Tunceli", "Bingöl", "Muş", "Bitlis",
    "Ağrı", "Kars", "Iğdır", "Ardahan", "Artvin", "Gümüşhane", "Bayburt", "Athena", "Kıbrıs", "Balkan", "Balkanlar",
    "Anadolu", "Trakya", "Ege", "Akdeniz", "Karadeniz", "Marmara",
    "Avrupa", "Asya", "Afrika", "Amerika", "Almanya", "Fransa", "İngiltere", "İtalya", "İspanya", "Hollanda",
    "Belçika", "Avusturya", "İsviçre", "İsveç", "Norveç", "Danimarka", "Finlandiya", "Polonya", "Macaristan",
    "Romanya", "Çekya", "Portekiz", "Yunanistan", "Bulgaristan", "Sırbistan", "Bosna", "Hersek", "Arnavutluk",
    "Kosova", "Karadağ", "Hırvatistan", "Rusya", "Ukrayna", "Belarus", "Moldova", "Çin", "Japonya", "Kore",
    "Hindistan", "Pakistan", "Endonezya", "Malezya", "Tayland", "Vietnam", "Filipinler", "Avustralya", "Kanada",
    "Meksika", "Brezilya", "Arjantin", "Şili", "Kolombiya", "Venezuela", "İran", "Irak", "Suriye", "İsrail",
    "Filistin", "Gazze", "Lübnan", "Ürdün", "Mısır", "Suudi", "Arabistan", "Katar", "Kuveyt", "Umman", "Yemen",
    "Libya", "Tunus", "Cezayir", "Fas", "Sudan", "Somali", "Nijerya", "Azerbaycan", "Gürcistan", "Ermenistan",
    "Kazakistan", "Özbekistan", "Türkmenistan", "Kırgızistan", "Tacikistan", "Afganistan",
    "Krakow", "Okinawa", "Washington", "Moskova", "Brüksel", "Londra", "Paris", "Berlin", "Roma", "Madrid",
    "Atina", "Sofya", "Varşova", "Budapeşte", "Viyana", "Cenevre", "Zürih", "Amsterdam", "Stockholm", "Tahran",
    "Bağdat", "Şam", "Beyrut", "Kudüs", "Kahire", "Riyad", "Doha", "Bakü", "Tiflis", "Erivan", "Pekin",
    "Tokyo", "Seul", "Şanghay", "Shenzhen", "Tayvan", "Kırım", "Donbas",
    # Ulus / uyruk / dil adları (TDK kuralı: büyük harfle başlar)
    "Alman", "Fransız", "İngiliz", "İtalyan", "İspanyol", "Hollandalı", "Rus", "Rusyalı", "Ukraynalı",
    "Çinli", "Japon", "Koreli", "Hintli", "İranlı", "Iraklı", "Suriyeli", "İsrailli", "Filistinli", "Lübnanlı",
    "Ürdünlü", "Mısırlı", "Libyalı", "Yunan", "Bulgar", "Polonyalı", "Macar", "Amerikalı", "Amerikan", "Avrupalı",
    "İngilizce", "Türkçe", "Almanca", "Fransızca", "Arapça", "Rusça",
    # Liderler, siyasetçiler, sık geçen özel kişiler
    "Atatürk", "Erdoğan", "Recep", "Tayyip", "Şimşek", "Fidan", "Cevdet", "Yusuf", "Memişoğlu", "Özgür",
    "Bahçeli", "Devlet", "İmamoğlu", "Ekrem", "Mansur", "Trump", "Donald", "Putin", "Vladimir", "Zelenski",
    "Biden", "Macron", "Scholz", "Merz", "Starmer", "Meloni", "Orban", "Tusk", "Netanyahu", "Pezeşkiyan",
    "Hamaney", "Şara", "Dibeybe", "Hafter", "Sisi", "Miçotakis", "Aliyev", "Paşinyan", "Modi", "Jinping",
    "Witkoff", "Kushner", "Lavrov", "Rubio", "Musk", "Elon", "Markle", "Rutte", "Guterres",
    # Spor kulüpleri, ligler, sporcular, teknik direktörler
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor", "Başakşehir", "Samsunspor", "Göztepe", "Eyüpspor",
    "Konyaspor", "Antalyaspor", "Alanyaspor", "Sivasspor", "Kasımpaşa", "Rizespor", "Gaziantepspor", "Kayserispor",
    "Bodrumspor", "Hatayspor", "Adana", "Bursaspor", "Ankaragücü", "Gençlerbirliği", "Kocaelispor", "Sakaryaspor",
    "Erzurumspor", "Barcelona", "Manchester", "United", "Brentford", "Slavia", "Prag", "Real", "Madrid",
    "Belözoğlu", "Kılıçdaroğlu", "Karahan", "Bayraktar", "Tahir", "Elçi", "Kaliforniya",
    "Euroleague", "EuroLeague", "Premier", "Bundesliga", "Serie", "Liga", "Wimbledon", "Wushu",
    "Mourinho", "Jose", "Osimhen", "Icardi", "Immobile", "Skriniar", "Talisca", "Dzeko", "Tadic", "Muslera",
    "Montella", "Ancelotti", "Guardiola", "Mbappe", "Haaland", "Salah", "Ronaldo", "Messi",
    # Teknoloji, otomobil ve küresel şirket markaları
    "Google", "Apple", "Microsoft", "Meta", "Amazon", "Tesla", "Nvidia", "Samsung", "Xiaomi", "Redmi", "Poco",
    "Huawei", "Honor", "Oppo", "Vivo", "Realme", "Intel", "AMD", "Qualcomm", "Broadcom", "Oracle", "Cisco",
    "IBM", "Sony", "Nintendo", "Netflix", "Spotify", "Uber", "Airbnb", "Adobe", "Salesforce", "Anthropic",
    "Claude", "Gemini", "Android", "Windows", "Linux", "Java4Shell",
    "Volkswagen", "Mercedes", "Benz", "Toyota", "Hyundai", "Kia", "Renault", "Peugeot", "Citroen", "Opel",
    "Fiat", "Alfa", "Romeo", "Skoda", "Seat", "Cupra", "Volvo", "Polestar", "Nissan", "Honda", "Mazda",
    "Suzuki", "Subaru", "Mitsubishi", "Chery", "Omoda", "Jaecoo", "Geely", "Zeekr", "Lexus", "Porsche",
    "Ferrari", "Lamborghini", "Maserati", "Bentley", "Bugatti", "Audi", "Ford", "Chevrolet", "Buick", "Electra",
    "Cadillac", "Jeep", "Dacia", "Tofaş", "Corvette", "UniCredit", "Commerzbank", "Siemens", "Stellantis",
    "Nokia", "Ericsson", "Boeing", "Airbus", "SpaceX", "Starlink", "Bitcoin", "Ethereum", "Brent", "Habertürk",
    "Trugo", "Kızılelma", "Zelenskiy",
}
_UNAMBIGUOUS_PROPER = {w.strip() for w in _UNAMBIGUOUS_PROPER if w.strip() and w.strip()[0].isupper()}

# Büyük yazıldığında korunan ama küçük yazıldığında cins isim de olabilen (otomatik büyütülmeyen) kelimeler:
_CONTEXTUAL_PROPER = {
    "Aydın", "ordu", "Süper", "Lig", "Ligi", "Şampiyonlar", "Merkez", "Bankası", "Yargıtay", "Danıştay",
    "Anayasa", "Mahkemesi", "Sayıştay", "Meclis", "Resmî", "Resmi", "Gazete", "Bakanlığı", "Bakanı",
    "Başbakanı", "Cumhurbaşkanı", "Cumhurbaşkanlığı", "Üniversitesi", "Belediyesi", "Dairesi", "Kurumu",
    "Kurulu", "Fonu", "Örgütü", "Birliği", "Senatosu", "Kongresi", "Mehmet", "Hakan", "Yılmaz", "Tekin",
    "Kurum", "Murat", "Kemal", "Ali", "Ahmet", "Mustafa", "Fatih", "Emre", "Arda", "Güler", "Kenan", "Yıldız",
    "Okan", "Buruk", "Şenol", "Güneş", "Sergen", "Yalçın", "Derya", "Baykal", "İlayda", "Yaşar", "Thomas", "Reis",
    "General", "Motors", "Solar", "Roof", "Dolar", "Euro", "Lira", "Lirası",
}
_CONTEXTUAL_PROPER = {w for w in _CONTEXTUAL_PROPER if w[0].isupper()}

_MONTHS_CAP = {"Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"}
_MONTHS_LOW_TO_CAP = {_tr_lower(m): m for m in _MONTHS_CAP}

# Küçük harfle yazıldığında hem cins isim hem özel ad olabilen kelimeler (prose_proper yüzünden yanlış büyütülmesin):
_AMBIGUOUS_LOWER_WORDS = {
    "altın", "demir", "kaya", "güneş", "yıldız", "ay", "dünya", "barış", "savaş", "zafer", "umut", "güven",
    "özgür", "hayat", "deniz", "ırmak", "pazar", "cuma", "salı", "başkan", "başkanı", "bakan", "bakanı",
    "başbakan", "başbakanı", "merkez", "birlik", "birliği", "kurum", "kurumu", "kurul", "kurulu", "mahkeme",
    "mahkemesi", "üniversite", "üniversitesi", "belediye", "belediyesi", "devlet", "milli", "ulusal", "küresel",
    "uluslararası", "genel", "özel", "yüksek", "büyük", "yeni", "eski", "ilk", "son", "orta", "doğu", "batı",
    "kuzey", "güney", "anadolu", "avrupa'da", "ordu", "aydın", "ümit", "ışık", "çiçek", "toprak", "bulut",
    "şahin", "doğan", "kartal", "aslan", "koç", "polat", "çelik", "akın", "eren", "emre", "can", "cem",
}

# Türkçe'de cümle ortasında asla özel isim olmayan yaygın haber kelimeleri (kaynakta yanlışlıkla büyük geçse bile küçültülür):
_COMMON_NON_PROPER_LOWER = {
    "dinlenme", "destek", "sınavı", "sınav", "erken", "odaklı", "sınır", "yerel", "servis", "rüşvet", "diyabet",
    "enflasyon", "organize", "seri", "hakikat", "hukuki", "yürütülen", "soruşturma", "soruşturması", "gücü",
    "piyasasında", "piyasası", "uyarısı", "uyarı", "hamlesi", "kararı", "karar", "açıklaması", "açıklama",
    "operasyonu", "operasyon", "krizi", "kriz", "projesi", "projesinde", "sistemi", "sistemleri", "bütçe",
    "teklifi", "ekipler", "ekibi", "engel", "kolaylığı", "yolsuzluk", "hastalığı", "hastalığıyla", "tahmini",
    "tahminini", "suç", "örgütü", "elebaşı", "galibiyet", "galibiyetlerle", "arayışı", "arayışına", "federal",
    "gözaltı", "gözaltına", "tutuklama", "indirim", "zam", "artış", "düşüş", "yükseliş", "rekor", "tarihi",
    "kritik", "önemli", "büyük", "küçük", "resmi", "yeni", "güncel", "son", "ilk", "ortaöğretim", "ilköğretim",
    "yükseköğretim", "başvuru", "başvuruları", "sonuçları", "takvimi", "rehberi", "tablosu", "listesi", "raporu",
    "verisi", "verileri", "oranı", "oranları", "fiyatı", "fiyatları", "maaş", "maaşı", "ücret", "ücreti",
    "emekli", "memur", "işçi", "çalışan", "vatandaş", "uzman", "uzmanlar", "uzmanlardan", "doktor", "hekim",
    "mahkeme", "mahkemeden", "polis", "jandarma", "asker", "askeri", "ekonomi", "ekonomik", "siyasi", "sosyal",
    "dijital", "teknoloji", "otomobil", "araç", "model", "modeli", "şirket", "şirketi", "banka", "bankası",
    "kredi", "faiz", "vergi", "ceza", "yasası", "kanunu", "yönetmelik", "tebliğ", "genelge",
    "iklim", "zirvesi", "zirvesinde", "komisyonu", "oturumu",
    "tatiller", "tatil", "masası", "konferansı", "konferans", "forumu",
    "kongresi", "fuarı", "sempozyumu", "festivali", "resmî",
    "düzeyinde", "düzeyde", "düzeyi", "düzey", "yüzer", "futbolcular", "futbolcu", "rafinerisinde",
    "ayı", "ayında", "ayına", "ayından", "yönetmeliği", "kazanın", "kazası",
}

# Çok kelimeli kurumsal / coğrafi özel ad kalıpları (ASCII yazım hataları dahil düzeltilir):
_COMPOUND_PROPER_SUBS = [
    (re.compile(r"\bavrupa\s+birli[gğ]i['’]?nden\b", re.I), "Avrupa Birliği'nden"),
    (re.compile(r"\bavrupa\s+birli[gğ]i['’]?ne\b", re.I), "Avrupa Birliği'ne"),
    (re.compile(r"\bavrupa\s+birli[gğ]i['’]?nin\b", re.I), "Avrupa Birliği'nin"),
    (re.compile(r"\bavrupa\s+birli[gğ]i['’]?nde\b", re.I), "Avrupa Birliği'nde"),
    (re.compile(r"\bavrupa\s+birli[gğ]i\b", re.I), "Avrupa Birliği"),
    (re.compile(r"\bbirleşmiş\s+milletler\b", re.I), "Birleşmiş Milletler"),
    (re.compile(r"\buluslararası\s+para\s+fonu\b", re.I), "Uluslararası Para Fonu"),
    (re.compile(r"\bdünya\s+sağlık\s+örgütü\b", re.I), "Dünya Sağlık Örgütü"),
    (re.compile(r"\bdünya\s+bankası\b", re.I), "Dünya Bankası"),
    (re.compile(r"\bmerkez\s+bankası\b", re.I), "Merkez Bankası"),
    (re.compile(r"\bresm[iî]\s+gazete\b", re.I), "Resmî Gazete"),
    (re.compile(r"\bdezenformasyonla\s+mücadele\s+merkezi\b", re.I), "Dezenformasyonla Mücadele Merkezi"),
    (re.compile(r"\bABD\s+gıda\s+ve\s+ilaç\s+dairesi(\w*)\b", re.I), r"ABD Gıda ve İlaç Dairesi\1"),
    (re.compile(r"\bsüper\s+lig(['’]\w+)?\b", re.I), lambda m: "Süper Lig" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bşampiyonlar\s+ligi(['’]\w+)?\b", re.I), lambda m: "Şampiyonlar Ligi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bkonferans\s+ligi(['’]\w+)?\b", re.I), lambda m: "Konferans Ligi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\borta\s+doğu\b", re.I), "Orta Doğu"),
    (re.compile(r"\buzak\s+doğu\b", re.I), "Uzak Doğu"),
    (re.compile(r"\bkuzey\s+kore\b", re.I), "Kuzey Kore"),
    (re.compile(r"\bgüney\s+kore\b", re.I), "Güney Kore"),
    (re.compile(r"\bgüney\s+afrika\b", re.I), "Güney Afrika"),
    (re.compile(r"\bsuudi\s+arabistan\b", re.I), "Suudi Arabistan"),
    (re.compile(r"\bbirleşik\s+krallık\b", re.I), "Birleşik Krallık"),
    (re.compile(r"\bbirleşik\s+arap\s+emirlikleri\b", re.I), "Birleşik Arap Emirlikleri"),
    (re.compile(r"\bdışişleri\s+bakanı\b", re.I), "Dışişleri Bakanı"),
    (re.compile(r"\biçişleri\s+bakanı\b", re.I), "İçişleri Bakanı"),
    (re.compile(r"\badalet\s+bakanı\b", re.I), "Adalet Bakanı"),
    (re.compile(r"\bsağlık\s+bakanı\b", re.I), "Sağlık Bakanı"),
    (re.compile(r"\bmilli\s+eğitim\s+bakanı\b", re.I), "Milli Eğitim Bakanı"),
    (re.compile(r"\bmilli\s+savunma\s+bakanı\b", re.I), "Milli Savunma Bakanı"),
    (re.compile(r"\bhazine\s+ve\s+maliye\s+bakanı\b", re.I), "Hazine ve Maliye Bakanı"),
    (re.compile(r"\bmaçı\s+sonrasi\b", re.I), "maçı sonrası"),
    (re.compile(r"\bsatış\s+sonrasi\b", re.I), "satış sonrası"),
    (re.compile(r"\bistanbul\s+fuar\s+merkezi", re.I), "İstanbul Fuar Merkezi"),
    (re.compile(r"\basgari\s+ücret\s+tespit\s+komisyonu\b", re.I), "Asgari Ücret Tespit Komisyonu"),
    (re.compile(r"\btbmm\s+genel\s+kurulu\b", re.I), "TBMM Genel Kurulu"),
    (re.compile(r"\bbakanlar\s+kurulu\b", re.I), "Bakanlar Kurulu"),
    (re.compile(r"\bmilli\s+güvenlik\s+kurulu\b", re.I), "Milli Güvenlik Kurulu"),
    (re.compile(r"\bgolf\s+gti\b", re.I), "Golf GTI"),
    (re.compile(r"\bserbest\s+ticaret\s+anlaşması\b", re.I), "Serbest Ticaret Anlaşması"),
    (re.compile(r"\bkuzeydoğu\s+anadolu\b", re.I), "Kuzeydoğu Anadolu"),
    (re.compile(r"\bgüneydoğu\s+anadolu\b", re.I), "Güneydoğu Anadolu"),
    (re.compile(r"\bdoğu\s+anadolu\b", re.I), "Doğu Anadolu"),
    (re.compile(r"\b[İi]ç\s+anadolu\b", re.I), "İç Anadolu"),
    (re.compile(r"\borta\s+doğu\b", re.I), "Orta Doğu"),
    (re.compile(r"\bavrupa\s+birliği\b", re.I), "Avrupa Birliği"),
    (re.compile(r"\bbirleşmiş\s+milletler\b", re.I), "Birleşmiş Milletler"),
    (re.compile(r"\bsermaye\s+piyasası\s+kurulu(['’]\w+)?\b", re.I), lambda m: "Sermaye Piyasası Kurulu" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bbankacılık\s+düzenleme\s+ve\s+denetleme\s+kurumu(['’]\w+)?\b", re.I), lambda m: "Bankacılık Düzenleme ve Denetleme Kurumu" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\benerji\s+piyasası\s+düzenleme\s+kurumu(['’]\w+)?\b", re.I), lambda m: "Enerji Piyasası Düzenleme Kurumu" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\brekabet\s+kurumu(['’]\w+)?\b", re.I), lambda m: "Rekabet Kurumu" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bsosyal\s+güvenlik\s+kurumu(['’]\w+)?\b", re.I), lambda m: "Sosyal Güvenlik Kurumu" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bgelir\s+idaresi\s+başkanlığı(['’]\w+)?\b", re.I), lambda m: "Gelir İdaresi Başkanlığı" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\banayasa\s+mahkemesi(['’]\w+)?\b", re.I), lambda m: "Anayasa Mahkemesi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bcumhuriyet\s+halk\s+partisi(['’]\w+)?\b", re.I), lambda m: "Cumhuriyet Halk Partisi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\badalet\s+ve\s+kalkınma\s+partisi(['’]\w+)?\b", re.I), lambda m: "Adalet ve Kalkınma Partisi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bmilliyetçi\s+hareket\s+partisi(['’]\w+)?\b", re.I), lambda m: "Milliyetçi Hareket Partisi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bhalk\s+partisi(['’]\w+)?\b", re.I), lambda m: "Halk Partisi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bişçi\s+partisi(['’]\w+)?\b", re.I), lambda m: "İşçi Partisi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bkim\s+jong[- ]un(['’]\w+)?\b", re.I), lambda m: "Kim Jong-un" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bdeportivo\s+la\s+coru[nñ][ao](['’]\w+)?\b", re.I), lambda m: "Deportivo La Coruna" + ({"'yu": "'yı", "’yu": "’yı", "'ya": "'ya"}.get(_tr_lower(m.group(1) or ""), _tr_lower(m.group(1) or "")))),
    (re.compile(r"\b(savunma|içişleri|dışişleri|adalet|sağlık|ticaret)\s+bakanlığı((?:['’]\w+)|(?:n(?:dan|den|da|de|na|ne|nın|nin|nı|ni)))?\b", re.I), lambda m: _tr_cap_word(m.group(1)) + " Bakanlığı" + _tr_lower(m.group(2) or "")),
    (re.compile(r"\b(mill[iî]\s+eğitim|hazine\s+ve\s+maliye|çalışma\s+ve\s+sosyal\s+güvenlik|ulaştırma\s+ve\s+altyapı|tarım\s+ve\s+orman|sanayi\s+ve\s+teknoloji|kültür\s+ve\s+turizm|aile\s+ve\s+sosyal\s+hizmetler|gençlik\s+ve\s+spor|enerji\s+ve\s+tabii\s+kaynaklar)\s+bakanlığı((?:['’]\w+)|(?:n(?:dan|den|da|de|na|ne|nın|nin|nı|ni)))?\b", re.I), lambda m: " ".join("ve" if w.lower() == "ve" else _tr_cap_word(w) for w in m.group(1).split()) + " Bakanlığı" + _tr_lower(m.group(2) or "")),
    (re.compile(r"\bgrand\s+prix(['’]?\w*)\b", re.I), lambda m: "Grand Prix" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bcinayet\s+masası((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: "Cinayet Masası" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\b[uü]luslararas[ıi]\s+dayan[ıi][şs]ma\s+g[üu]n[üu](['’]\w+)?\b", re.I), lambda m: "Uluslararası Dayanışma Günü" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bbakanlar\s+d[üu]zeyinde\b", re.I), "bakanlar düzeyinde"),
    (re.compile(r"\b(\d+)\s*hz\b", re.I), r"\1 Hz"),
    (re.compile(r"\b(ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)\s+Ayı(n[daıuü]*)?\b"), lambda m: f"{m.group(1)} ayı{m.group(2) or ''}"),
    (re.compile(r"(?<=\s)resm[iî]\s+tatil(?:ler)?\b", re.I), lambda m: m.group(0).lower()),
    (re.compile(r"\bizleme\s+komisyonu((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: "İzleme Komisyonu" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bön\s+aldığı\s+(erken\s+genel\s+seçim\w*)\b", re.I), r"öne aldığı \1"),
    (re.compile(r"\bözgür\s+özel(['’]\w+)?\b", re.I), lambda m: "Özgür Özel" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\btoplu\s+konut\s+idaresi((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: "Toplu Konut İdaresi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bNATO\s+dışişleri\s+bakanları\s+toplantısı((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: "NATO Dışişleri Bakanları Toplantısı" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\bdışişleri\s+bakanları\b", re.I), "Dışişleri Bakanları"),
    (re.compile(r"\b[uü]luslararas[ıi]\s+ceza\s+mahkemesi((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: "Uluslararası Ceza Mahkemesi" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\b[uü]luslararas[ıi]\s+adalet\s+divan[ıi]((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: "Uluslararası Adalet Divanı" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\b[uü]luslararas[ıi]\s+para\s+fonu((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: "Uluslararası Para Fonu" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\b(NATO|BM)\s+genel\s+sekreteri((?:['’]\w+)|(?:n\w+))?\b", re.I), lambda m: _tr_upper(m.group(1)) + " Genel Sekreteri" + _tr_lower(m.group(2) or "")),
    (re.compile(r"\bvaşington((?:['’]\w+)?)\b", re.I), lambda m: "Washington" + _tr_lower(m.group(1) or "")),
    (re.compile(r"\byirmibir\s+(milyon\w*|milyar\w*|bin\w*|kişi\w*|euro\w*|dolar\w*|lira\w*)\b", re.I), r"21 \1"),
]

_INSTITUTION_TAIL_STEMS = {
    "partisi", "kurulu", "kurumu", "bakanlığı", "başkanlığı", "müdürlüğü",
    "üniversitesi", "mahkemesi", "belediyesi", "valiliği", "federasyonu",
    "komisyonu", "borsası", "bankası",
}


def _extract_prose_proper_nouns(source_text: str) -> Set[str]:
    """
    Kaynak metindeki <p> düz yazı cümlelerinin ORTASINDA büyük harfle geçen, aynı metinde küçük harfle
    hiç geçmeyen gerçek özel isimleri (Tusk, Dibeybe, Alihan, Kuriş, Wushu, Electra vb.) çıkarır.
    <h3> ara başlıkları ve Her Kelimesi Büyük (TitleCase) satırlar bilerek dışlanır.
    """
    if not source_text:
        return set()
    # Ara başlıkları ve kaynak kutularını çıkar ki TitleCase ara başlık kelimeleri özel isim sanılmasın
    s = re.sub(r"<h[1-6][^>]*>.*?</h[1-6]>", ". ", source_text, flags=re.I | re.S)
    s = re.sub(r'<div[^>]*class="[^"]*ga-box-title[^"]*"[^>]*>.*?</div>', ". ", s, flags=re.I | re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return set()

    lower_seen = {
        _tr_lower(m.group(0))
        for m in re.finditer(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü])[a-zçğıöşü]{3,}(?![A-Za-zÇĞİÖŞÜçğıöşü])", s)
    }
    found: Set[str] = set()
    for sent in re.split(r"[.!?]+\s+|\n+", s):
        words = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü][\wçğıöşüÇĞİÖŞÜ'’\-]*", sent)
        if len(words) < 4:
            continue
        # Eğer cümledeki kelimelerin %70'inden fazlası büyük harfle başlıyorsa bu bir TitleCase başlıktır -> atla
        cap_cnt = sum(1 for w in words[1:] if w[0].isupper())
        if len(words) >= 5 and cap_cnt / max(1, len(words) - 1) > 0.70:
            continue
        # Cümle ortasında küçük harfli kelimeden veya virgülden sonra gelen Büyük Harfli kelimeleri topla
        for m in re.finditer(r"(?<=[a-zçğıöşü0-9,;)\"”’']\s)([A-ZÇĞİÖŞÜ][a-zçğıöşü]{2,})(?=['’\s,.:;!?)]|$)", sent):
            cand = m.group(1)
            cl = _tr_lower(cand)
            if cl in lower_seen or cl in _COMMON_NON_PROPER_LOWER:
                continue
            found.add(cand)
    return found


def _match_unambiguous_proper(stem_low: str, proper_map: dict) -> str:
    """Türkçe çekim eki almış ülke/şehir/kişi adlarını ('rusyadan' -> 'Rusyadan', 'yargıtaydan' -> 'Yargıtaydan') yakalar."""
    if stem_low in proper_map:
        return proper_map[stem_low]
    return ""


def to_turkish_sentence_case(title: str, source_text: str = "") -> str:
    """
    Tüm başlıkları ve ara başlıkları (oran şartı olmaksızın) Türk basını cümle düzenine getirir:
    - Kısaltmaları (ABD, FED, TCMB, MG7...) büyük yazar.
    - Kaynak düz yazısında veya özel isim sözlüğünde geçen kişi/ülke/kurum adlarını (Donald Tusk, Putin, Alihan Kuriş)
      küçük yazılmış olsalar bile büyük harfle başlatır.
    - Cümle ortasında yanlışlıkla büyük kalan cins isimleri ('ve Dinlenme uyarısı', 'iş Gücü') küçültür.
    """
    if not title:
        return title
    title = restore_acronyms(title.strip(), source_text or "")
    prose_proper = _extract_prose_proper_nouns(source_text or "")

    # Birebir küçük->Büyük eşleme tablosu (yalnızca anlam karışıklığı olmayan net özel isimler için)
    force_cap_map = {_tr_lower(w): w for w in _UNAMBIGUOUS_PROPER}
    for w in prose_proper:
        wl = _tr_lower(w)
        if wl not in _AMBIGUOUS_LOWER_WORDS and wl not in _COMMON_NON_PROPER_LOWER:
            force_cap_map.setdefault(wl, w)

    keep_if_already_cap = _UNAMBIGUOUS_PROPER | _CONTEXTUAL_PROPER | prose_proper

    tokens = re.split(r"(\s+)", title)
    non_space_indices = [i for i, t in enumerate(tokens) if t and not t.isspace()]
    out = list(tokens)

    first_word_done = False
    after_punct_break = False

    for pos, idx in enumerate(non_space_indices):
        tok = tokens[idx]
        m_lead = re.match(r'^([\"“‘(\[]*)(.*?)([\"”’)\],.:;!?]*)$', tok)
        lead, core, trail = (m_lead.group(1), m_lead.group(2), m_lead.group(3)) if m_lead else ("", tok, "")
        if not core:
            continue

        has_apostrophe = ("'" in core or "’" in core)
        parts_ap = re.split(r"(['’])", core, maxsplit=1)
        stem = parts_ap[0]
        ap_sep = parts_ap[1] if len(parts_ap) > 1 else ""
        ap_suf = parts_ap[2] if len(parts_ap) > 2 else ""
        stem_low = _tr_lower(stem)

        # Yanında gün veya yıl rakamı var mı? (TDK: "14 Aralık", "Ocak 2027", "3-9 Kasım" büyük; "kasım ayında" küçük)
        prev_tok = tokens[non_space_indices[pos - 1]] if pos > 0 else ""
        next_tok = tokens[non_space_indices[pos + 1]] if pos + 1 < len(non_space_indices) else ""
        adj_has_num = bool(re.search(r"\d", prev_tok) or re.search(r"\d", next_tok))

        new_core = None

        # 1) Kısaltma / tam büyük kelime / iç büyük harfli marka (ABD, TÜİK, iPhone, YouTube, T-Roc, Java4Shell)
        if len(stem) > 1 and stem.isupper() and (stem_low in _NON_ACRONYM_COMMON or stem_low in _COMMON_NON_PROPER_LOWER):
            if not first_word_done or after_punct_break:
                new_core = _tr_cap_word(stem) + (ap_sep + _tr_lower(ap_suf) if has_apostrophe else "")
            else:
                new_core = _tr_lower_word(stem) + (ap_sep + _tr_lower(ap_suf) if has_apostrophe else "")
        # 1.b) Tamamı büyük yazılmış bilinen kişi/yer adı (ARDA -> Arda, İSTANBUL -> İstanbul); kısaltmalara dokunmaz
        elif (
            len(stem) >= 4
            and stem.isalpha()
            and stem.isupper()
            and _tr_cap_word(stem) in (_UNAMBIGUOUS_PROPER | _CONTEXTUAL_PROPER)
        ):
            new_core = _tr_cap_word(stem) + (ap_sep + _tr_lower(ap_suf) if has_apostrophe else "")
        elif len(stem) > 1 and (
            stem.isupper()
            or sum(1 for c in stem if c.isupper()) >= 2
            or any(ch.isdigit() for ch in stem)
            or (stem[0].islower() and any(c.isupper() for c in stem[1:]))
        ):
            new_core = stem + (ap_sep + _tr_lower(ap_suf) if has_apostrophe else "")
        # 2) Kesme işareti alan özel isim (Osmaniye'de, BBC'den, EYT'lilerin)
        elif has_apostrophe and len(stem) >= 2:
            fixed_stem = force_cap_map.get(stem_low) or (stem if stem[0].isupper() else _tr_cap_word(stem))
            new_core = fixed_stem + ap_sep + _tr_lower(ap_suf)
        # 3) Ay adları: yanında sayı varsa Büyük, yoksa (cümle başı değilse) küçük
        elif stem_low in _MONTHS_LOW_TO_CAP:
            if not first_word_done or after_punct_break or adj_has_num:
                new_core = _MONTHS_LOW_TO_CAP[stem_low]
            else:
                new_core = stem_low
        # 4) Cümle başı veya ':', '.', '!', '?' sonrası ilk kelime
        elif not first_word_done or after_punct_break:
            if stem_low in force_cap_map:
                new_core = force_cap_map[stem_low]
            elif stem and stem[0].islower():
                new_core = _tr_cap_word(stem)
            else:
                new_core = stem
        # 5) Cümle ortası kelimeler
        else:
            matched_prop = _match_unambiguous_proper(stem_low, force_cap_map)
            if matched_prop:
                new_core = matched_prop
            elif stem_low in _COMMON_NON_PROPER_LOWER:
                new_core = _tr_lower_word(stem)
            elif "-" in stem:
                # ABD-Japonya, T-Roc, Bağ-Kur, Jong-un gibi tireli yapılar
                h_parts = stem.split("-")
                fixed_h = []
                for i_h, hp in enumerate(h_parts):
                    hpl = _tr_lower(hp)
                    if hpl in force_cap_map:
                        fixed_h.append(force_cap_map[hpl])
                    elif hp.isupper() or hp in keep_if_already_cap:
                        fixed_h.append(hp)
                    elif i_h == 0 and hp and hp[0].isupper() and hpl not in _COMMON_NON_PROPER_LOWER:
                        fixed_h.append(hp)
                    else:
                        fixed_h.append(_tr_lower_word(hp))
                new_core = "-".join(fixed_h) + (ap_sep + _tr_lower(ap_suf) if has_apostrophe else "")
            elif stem and stem[0].isupper() and (
                stem in keep_if_already_cap
                or (
                    stem_low in _INSTITUTION_TAIL_STEMS
                    and pos > 0
                    and out[non_space_indices[pos - 1]][:1].isupper()
                )
            ):
                new_core = stem + (ap_sep + _tr_lower(ap_suf) if has_apostrophe else "")
            else:
                new_core = _tr_lower_word(stem) if stem else core

        out[idx] = f"{lead}{new_core}{trail}"
        first_word_done = True
        is_ordinal_dot = (trail == "." and core.isdigit())
        after_punct_break = bool(trail and not is_ordinal_dot and any(p in trail for p in (":", ".", "!", "?")))

    res = "".join(out).strip()
    for rx, repl in _COMPOUND_PROPER_SUBS:
        res = rx.sub(repl, res)
    # Ülke/Devlet adından hemen sonra gelen "Başbakanı / Cumhurbaşkanı / Devlet Başkanı / Merkez Bankası" unvanlarını koru
    res = re.sub(
        r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)\s+(başbakanı|cumhurbaşkanı|kralı|prensi)(\s+[A-ZÇĞİÖŞÜ])",
        lambda m: f"{m.group(1)} {_tr_cap_word(m.group(2))}{m.group(3)}",
        res,
    )
    # Cümlenin en ilk harfinin her zaman büyük kalmasını garanti et
    if res and res[0].islower():
        res = _tr_upper(res[0]) + res[1:]
    return res


# ---------------------------------------------------------------------------
# Kaynak çöpü
# ---------------------------------------------------------------------------
_TICKER_HEAD_RE = re.compile(r"^\s*(?:(?:%\s*[-+]?\d+[.,]\d+|[-+]?\d+[.,]\d+\s*%)\s*){2,}")


def strip_source_junk(text: str) -> str:
    """Metin başındaki borsa bandı kalıntısını ('%-0,09 %-0,46 e geldi. ...') temizler."""
    if not text:
        return text
    s = text.lstrip()
    m = _TICKER_HEAD_RE.match(s)
    if not m:
        return text
    rest = s[m.end():]
    dot = rest.find(". ")
    if 0 <= dot <= 30:
        rest = rest[dot + 2:]
    return rest.strip() or text


_TR_WORD_NUM_DAYS = {
    "bir": "1", "birinci": "1", "iki": "2", "üç": "3", "dört": "4", "beş": "5",
    "altı": "6", "yedi": "7", "sekiz": "8", "dokuz": "9", "on": "10",
    "on bir": "11", "on iki": "12", "on üç": "13", "on dört": "14", "on beş": "15",
    "on altı": "16", "on yedi": "17", "on sekiz": "18", "on dokuz": "19", "yirmi": "20",
    "yirmi bir": "21", "yirmi iki": "22", "yirmi üç": "23", "yirmi dört": "24", "yirmi beş": "25",
    "yirmi altı": "26", "yirmi yedi": "27", "yirmi sekiz": "28", "yirmi dokuz": "29", "otuz": "30", "otuz bir": "31",
}
_TR_MONTH_LOC_RE = re.compile(
    r"\b(" + "|".join(sorted(_TR_WORD_NUM_DAYS.keys(), key=len, reverse=True)) + r")\s+"
    r"(ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)(ta|te|da|de|tan|ten|dan|den|ı|i|a|e)?\b",
    re.I,
)


_TR_YEAR_WORD_DIGITS = {
    "sıfır": "0", "bir": "1", "iki": "2", "üç": "3", "dört": "4",
    "beş": "5", "altı": "6", "yedi": "7", "sekiz": "8", "dokuz": "9",
}
_TR_YEAR_202X_RE = re.compile(
    r"\b(?:yirmi\s+yirmi|iki\s+bin\s+yirmi)\s+(sıfır|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)\b",
    re.I,
)
_TR_YEAR_201X_RE = re.compile(
    r"\biki\s+bin\s+on\s+(sıfır|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)\b",
    re.I,
)

_TR_ONES_GT1 = {
    "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
}
_TR_ALL_ONES = {"bir": 1, **_TR_ONES_GT1}
_TR_TENS = {
    "on": 10, "yirmi": 20, "otuz": 30, "kırk": 40,
    "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90,
}
_TR_HUNDREDS_RE = re.compile(
    r"\b(?:(?P<hmult>iki|üç|dört|beş|altı|yedi|sekiz|dokuz)\s+)?yüz"
    r"(?:\s+(?P<tens>on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan))?"
    r"(?:\s+(?P<ones>bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz))?\b",
    re.I,
)
_TR_SPELLED_NUMS = {}
for _k1, _v1 in _TR_ONES_GT1.items():
    _TR_SPELLED_NUMS[_k1] = str(_v1)
for _kt, _vt in _TR_TENS.items():
    _TR_SPELLED_NUMS[_kt] = str(_vt)
    for _k1, _v1 in _TR_ALL_ONES.items():
        _TR_SPELLED_NUMS[f"{_kt} {_k1}"] = str(_vt + _v1)

_TR_QUANT_NUM_RE = re.compile(
    r"(?P<prev>\b(?:yüz|bin|milyon|milyar|\d+)\s+)?"
    r"\b(" + "|".join(sorted(_TR_SPELLED_NUMS.keys(), key=len, reverse=True)) + r")\s+"
    r"(bin\w*|milyon\w*|milyar\w*|kişi\w*|turist\w*|yatırım\w*|fon\w*|şüpheli\w*|"
    r"gözaltı\w*|tutuklu\w*|yaralı\w*|ölü\b|yıl\w*|koltuk\w*|ekran\w*|araç\w*|"
    r"uçak\w*|maç\w*|gol\w*|puan\w*|derece\w*|lira\w*|dolar\w*|euro\w*|il\b|ilde\b|ilin\b|ilçe\w*)\b",
    re.I,
)
_TR_JOINED_TENS_RE = re.compile(
    r"\b(yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan)(bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)\b",
    re.I,
)


def sanitize_ai_translation_leaks(text: str) -> str:
    """AI çeviri/kalıp kalıntılarını ('BM büromuzun', 'ofisimiz', 'iki aralıkta', nicelik rakamları/yıllar) doğal Türkçeye düzeltir."""
    if not text:
        return text
    s = text
    s = re.sub(r"\bvaşington(?=['’\s,.:;!?)]|$)", "Washington", s, flags=re.I)
    s = re.sub(r"\bBM\s+büromuzun\b", "BM ofisinin", s, flags=re.I)
    s = re.sub(r"\b([a-zçğıöşüA-ZÇĞİÖŞÜ]+)\s+büromuzun\b", r"\1 ofisinin", s, flags=re.I)
    s = re.sub(r"\bbüromuzun\b", "kurumun", s, flags=re.I)
    s = re.sub(r"\bbüromuz\b", "kurum", s, flags=re.I)
    s = re.sub(r"\bofisimizin\b", "ilgili ofisin", s, flags=re.I)
    s = re.sub(r"\bajansımızın\b", "ajansın", s, flags=re.I)

    # 1) Yazıyla açılmış yılları önce tam sayıya çevir (örn. 'yirmi yirmi beş' -> '2025')
    s = _TR_YEAR_202X_RE.sub(lambda m: f"202{_TR_YEAR_WORD_DIGITS.get(_tr_lower(m.group(1)), '')}", s)
    s = _TR_YEAR_201X_RE.sub(lambda m: f"201{_TR_YEAR_WORD_DIGITS.get(_tr_lower(m.group(1)), '')}", s)

    # 2) Açık çok-kelimelik yüzlük sayıları çevir (çıplak tek 'yüz' korunur)
    def _repl_hundred(m):
        hm = _tr_lower(m.group("hmult") or "")
        tm = _tr_lower(m.group("tens") or "")
        om = _tr_lower(m.group("ones") or "")
        if not hm and not tm and not om:
            return m.group(0)
        val = (_TR_ONES_GT1.get(hm, 1) * 100) + _TR_TENS.get(tm, 0) + _TR_ALL_ONES.get(om, 0)
        return str(val)

    s = _TR_HUNDREDS_RE.sub(_repl_hundred, s)

    def _repl_day(m):
        num_w = _tr_lower(m.group(1))
        mon_w = _tr_lower(m.group(2))
        suf = _tr_lower(m.group(3) or "")
        day_num = _TR_WORD_NUM_DAYS.get(num_w)
        mon_cap = _MONTHS_LOW_TO_CAP.get(mon_w, _tr_cap_word(mon_w))
        if not day_num:
            return m.group(0)
        return f"{day_num} {mon_cap}'{suf}" if suf else f"{day_num} {mon_cap}"

    s = _TR_MONTH_LOC_RE.sub(_repl_day, s)

    def _repl_quant(m):
        if m.group("prev"):
            return m.group(0)
        num_w = _tr_lower(m.group(2))
        digit = _TR_SPELLED_NUMS.get(num_w)
        if not digit:
            return m.group(0)
        # "iki il", "üç ilçe" gibi küçük sayılar yazıyla kalır; "on dokuz il" -> "19 il"
        if _tr_lower(m.group(3)).startswith("il") and int(digit) < 10:
            return m.group(0)
        return f"{digit} {m.group(3)}"

    # Bitişik yazılmış onluk+birlik sayıları ayır ("yirmibir milyon" -> "yirmi bir milyon" -> "21 milyon")
    s = _TR_JOINED_TENS_RE.sub(lambda m: f"{m.group(1)} {m.group(2)}", s)
    s = _TR_QUANT_NUM_RE.sub(_repl_quant, s)
    return s
