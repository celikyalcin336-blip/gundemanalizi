import os
import sys
import time
import argparse
from datetime import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

import config
import database
import news_fetcher
import ai_writer
import image_generator
import telegram_notifier
import threading

_BOT_PROCESS_LOCK = threading.Lock()
_LAST_HOT_CHECK_TS = 0.0

def process_single_news(item: dict, pool: list = None, hot_only: bool = False) -> bool:
    """
    Tek bir haberi işler:
    1. AI veya şablon ile metin ve hashtag üretir.
    2. Instagram/Facebook için haber kartı görseli oluşturur.
    3. Facebook ve Instagram'a gönderir (veya Dry Run modunda simüle eder).
    4. Başarılı olursa veritabanına kaydeder.
    """
    title = item["title"]
    source = item["source"]
    link = item["link"]
    image_url = item.get("image_url")
    news_hash = item["hash"]
    living_target = item.get("living_target")

    # 🛡️ ÇELİK MÜKERRER KALKANI: Önce daha önce yayınlanıp yayınlanmadığını kontrol et
    if living_target:
        # Birebir aynı hash/link gelirse yine engelle
        if database.is_already_posted(news_hash, title="", link=link):
            return False
    elif database.is_already_posted(news_hash, title=title, link=link):
        print(f"⚠️ [Mükerrer Paylaşım Engellendi] '{title[:50]}' daha önce yayınlanmış. Atlanıyor.")
        return False

    # 🔴 YAŞAYAN HABER: Son 48 saatteki haberin yeni gelişmesi ise yeni sayfa açmak yerine mevcut haberi büyüt
    if living_target and living_target.get("id") and living_target.get("slug"):
        try:
            import living_article
            det_lv = news_fetcher.fetch_article_details(link) or {}
            body_lv = det_lv.get("body", "")
            summ_lv = body_lv if len(body_lv) > len(item.get("summary", "")) else item.get("summary", "")
            upd = living_article.generate_update_block(living_target, title, summ_lv, source, link)
            database.claim_news_for_processing(news_hash, title=title, source=source, link=link)
            if not upd:
                print(f"⏩ [Yaşayan Haber] '{title[:45]}' mevcut habere yeni somut bilgi katmadı; atlandı.")
                return False
            if database.append_article_update(int(living_target["id"]), upd["html"]):
                database.mark_as_posted(news_hash=news_hash, title=title, source=source, link=link)
                site_article_url = f"{config.SITE_URL}/haber/{living_target['slug']}"
                print(f"🔴 [Yaşayan Haber Güncellendi] {site_article_url} <- {upd['headline']}")
                try:
                    import google_indexer
                    google_indexer.notify_google_indexing(site_article_url)
                except Exception:
                    pass
                return True
        except Exception as _lv_e:
            print(f"⚠️ [Yaşayan Haber] hata: {_lv_e}")
        return False

    print("\n" + "="*60)
    print(f"🔥 İşlenen Haber: {title}")
    print(f"📌 Kaynak: {source}")
    print("="*60)

    # 1. ÖNCE GERÇEK FOTOĞRAF KALKANI (Görseli olmayan haber için AI kotası harcanmaz ve ASLA yayınlanmaz!)
    print("🎨 [Kesin Emir 1] Önce haberin gerçek ve yüksek çözünürlüklü fotoğrafı doğrulanıyor...")
    raw_summary = item.get("summary", "")
    article_details = news_fetcher.fetch_article_details(link)
    scraped_body = article_details.get("body", "")
    summary = scraped_body if (scraped_body and len(scraped_body) > len(raw_summary)) else raw_summary

    candidate_images = article_details.get("images", [])
    if image_url and image_url not in candidate_images:
        candidate_images.append(image_url)

    if not candidate_images:
        database.claim_news_for_processing(news_hash, title=title, source=source, link=link)
        print(f"⛔ [KESİN EMİR - GÖRSELSİZ HABER ENGELLENDİ] '{title[:50]}' kaynağında hiç fotoğraf adayı yok! Yayınlanmadı.")
        return False

    img_filename = f"post_{news_hash[:10]}.jpg"
    visual_path = image_generator.create_news_visual(
        candidate_urls=candidate_images,
        output_filename=img_filename,
        title=title,
        category=item.get("category") or "Gündem"
    )
    if (
        not visual_path
        or not os.path.exists(visual_path)
        or os.path.getsize(visual_path) < 8000
        or image_generator.is_synthetic_card_image(visual_path)
    ):
        database.claim_news_for_processing(news_hash, title=title, source=source, link=link)
        print(f"⛔ [KESİN EMİR - GÖRSEL KALİTE KALKANI] '{title[:50]}' için gerçek ve net haber fotoğrafı doğrulanamadı; görselsiz/kartlı paylaşım kesinlikle engellendi!")
        return False
    print(f"   ✅ [Gerçek Fotoğraf Doğrulandı: {visual_path} ({os.path.getsize(visual_path) // 1024} KB)]")

    # 2. Özgün Analitik Makale ve Başlık Üretimi (Kesin Emir 2: En az 250 kelime ve alt başlıklı yapı)
    import content_quality
    item_category = item.get("category")
    article_data = None
    # 2.a Yeni çok kaynaklı format (aynı olayı anlatan farklı kaynakları birleştirir)
    ms_reason = ""
    try:
        import multisource
        ms_category = item_category if item_category in {"Gündem", "Ekonomi", "Eğitim", "Otomobil", "Teknoloji", "Sağlık", "Spor", "Dünya"} else ai_writer.classify_article(title, summary, item_category)
        article_data = multisource.build_article(item, summary, pool or [], category=ms_category, mode="news")
        ms_reason = getattr(multisource, "LAST_REJECT_REASON", "") if not article_data else ""
    except Exception as _ms_e:
        print(f"⚠️ [Çok Kaynaklı] Hata, yedek akışa dönülüyor: {_ms_e}")
        article_data = None
        ms_reason = "ai_failed"
    # Kaynak yetersizse haber şişirilmez: yedek akışa da gönderilmez, bir daha denenmemek üzere işaretlenir
    if not article_data and ms_reason in ("thin_source", "too_short"):
        database.claim_news_for_processing(news_hash, title=title, source=source, link=link)
        print(f"⏩ [Kaynak Yeterliliği] '{title[:50]}' için yeterli kaynak bilgisi yok; yayınlanmadı, sıradaki habere geçiliyor.")
        return False
    # 2.b Yedek: yalnızca yapay zekâ servisi hata verdiğinde tek kaynaklı yazım akışı
    if not article_data:
        article_data = ai_writer.generate_full_article(title, summary, source, force_category=item_category, min_source_words=90)
    if not article_data:
        print(f"⛔ [KESİN EMİR - METİN KALİTE KALKANI] '{title[:50]}' için özgün makale üretilemedi; yayınlanmadı.")
        return False

    clean_t = content_quality.clean_title_text(article_data.get("title") or title)
    clean_s = content_quality.clean_summary_text(article_data.get("summary") or "", clean_t)
    clean_c = content_quality.clean_article_html(article_data.get("content") or "")
    category = database.normalize_category_name(article_data.get("category") or item_category or "Gündem") or "Gündem"

    _ms_thresh = 200 if 'class="ga-multi"' in clean_c else 220
    _is_thin_pub = content_quality.is_thin_article(clean_c, title=clean_t, summary=clean_s, threshold=_ms_thresh)
    if len(clean_t) < 15 or content_quality.visible_word_count(clean_c) < 140:
        print(f"⛔ [KESİN EMİR - YETERSİZ İÇERİK ENGELLENDİ] '{clean_t[:50]}' kelime/başlık barajını geçemedi; yayınlanmadı.")
        return False
    if _is_thin_pub:
        print(f"ℹ️ [Kısa Akış Notu] '{clean_t[:50]}' saf gövde barajının altında; akış için yayında tutulup vitrin/dizinde geri planda kalacak.")

    # Makale ve görsel tam hazır olduğunda atomik olarak rezerve et
    if not database.claim_news_for_processing(news_hash, title=title, source=source, link=link):
        print(f"⚠️ [Mükerrer Paylaşım Engellendi] '{title[:50]}' başka bir işlem tarafından rezerve edilmiş. Atlanıyor.")
        return False

    article_data["title"] = clean_t
    article_data["summary"] = clean_s
    article_data["content"] = clean_c
    final_title = clean_t
    ms_bullets = [b.strip() for b in (article_data.get("bullets") or []) if len((b or "").strip()) >= 25]
    if len(ms_bullets) >= 3:
        telegram_caption = f"{final_title}\n\n" + "\n".join(f"— {b}" for b in ms_bullets[:4])
    else:
        telegram_caption = ai_writer.generate_telegram_post(final_title, summary, source)
    print(f"   [Kategori: {category} | {content_quality.visible_word_count(clean_c)} Kelime Özgün Makale Hazır]")

    # 2.5. DOĞAL YAYIN TEMPOSU: gündüz sık, gece seyrek; hot_only sıcak şeritte 12 dk taban kilidi
    TARGET_MINUTES = 12.0 if hot_only else get_publish_interval_minutes()
    while True:
        mins_now = get_minutes_since_last_article()
        if mins_now >= TARGET_MINUTES:
            break
        wait_sec = min(10.0, max(1.0, (TARGET_MINUTES - mins_now) * 60.0))
        print(f"⏱️ [Yayın Temposu] Haber hazır; {round(TARGET_MINUTES, 1)} dk aralık için {round(wait_sec, 1)} sn bekleniyor (Geçen: {round(mins_now, 1)} dk)...")
        time.sleep(wait_sec)

    # 3. Web Sitesinde Yayınlama (Yazısız, saf ve kristal netliğinde görsel)
    print("🌐 Kendi sitemizde yayınlanıyor...")
    slug, is_created = database.save_article(
        title=article_data["title"],
        summary=article_data["summary"],
        content=article_data["content"],
        image_path=visual_path,
        source=source,
        category=category,
        return_status=True
    )
    if not is_created:
        print(f"⚠️ [Mükerrer Haber Engellendi] '{title[:50]}' sitemizde zaten mevcut ({slug}). İkinci kez eklenmedi ve Telegram'a bildirim GÖNDERİLMEDİ.")
        return False
    _now_pub = time.time()
    _LAST_AUTO_ART_CACHE["epoch"] = _now_pub
    _LAST_AUTO_ART_CACHE["fetched_ts"] = _now_pub

    # Çok kaynaklı birleştirmede kullanılan kardeş kaynak haberleri de işlenmiş işaretle (sonraki döngüde aynı olayı tekrar yazmasın)
    for _sib in (article_data.get("sibling_items") or []):
        try:
            if _sib.get("hash"):
                database.claim_news_for_processing(
                    _sib["hash"],
                    title=_sib.get("title", ""),
                    source=_sib.get("source", ""),
                    link=_sib.get("link", ""),
                )
        except Exception:
            pass

    site_article_url = f"{config.SITE_URL}/haber/{slug}"
    print(f"   [Haber Linki: {site_article_url}]")

    # 3.1. Google Indexing API - Anlık Google Bot İndeksleme Çağrısı
    try:
        import google_indexer
        google_indexer.notify_google_indexing(site_article_url)
    except Exception as e:
        print(f"⚠️ Google Indexing API atlandı: {e}")

    # 4. Telegram Bildirimi (Rakiplerin formatında: Net fotoğraf / 2'li kolaj + Maddeli özet)
    print("📲 Telegram kanalına profesyonel maddeli formatla gönderiliyor...")
    telegram_notifier.send_telegram_news(visual_path, telegram_caption, site_article_url)

    # 5. Otomatik Hikaye (Story) Kalkanı:
    # Kullanıcı talebi gereğince Facebook & Instagram sayfalarını spamdan korumak için devre dışı bırakıldı.
    pass

    fb_id = None
    ig_id = None

    # 4. Veritabanına kaydet
    database.mark_as_posted(
        news_hash=news_hash,
        title=title,
        source=source,
        link=link,
        fb_id=fb_id,
        ig_id=ig_id
    )
    print("💾 Haber veritabanına kaydedildi (tekrar paylaşılmayacak).")
    return True

_COMMODITY_PATTERNS = [
    # Şans oyunu sonuçları
    r"say[ıi]sal loto", r"s[üu]per loto", r"[şs]ans topu", r"on numara.*(sonu[çc]|[çc]ekili[şs])", r"milli piyango.*(sonu[çc]|[çc]ekili[şs])",
    r"loto.*sonu[çc]", r"[çc]ekili[şs] sonu[çc]lar[ıi]",
    # Yayın / izleme rehberleri
    r"hangi kanalda", r"saat ka[çc]ta.*(ma[çc]|kanal)", r"(ma[çc]|kanal).*saat ka[çc]ta", r"canl[ıi] izle", r"[şs]ifresiz",
    r"nereden izlenir", r"yay[ıi]n ak[ıi][şs][ıi]",
    # Burç / fal
    r"bur[çc] yorum", r"g[üu]nl[üu]k bur[çc]", r"haftal[ıi]k bur[çc]",
    # Rutin vakit ve fiyat listeleri (sitede kendi canlı sayfalarımız var)
    r"namaz vakit", r"imsakiye", r"iftar saati", r"sahur saati",
    r"alt[ıi]n fiyatlar[ıi].*(bug[üu]n|g[üu]ncel|canl[ıi])", r"(gram|[çc]eyrek) alt[ıi]n ka[çc] (tl|lira)",
    r"(dolar|euro) ka[çc] (tl|lira)", r"d[öo]viz kurlar[ıi] bug[üu]n",
    r"n[öo]bet[çc]i eczane", r"son depremler listesi", r"deprem mi oldu",
]
_COMMODITY_RE = __import__("re").compile("|".join(_COMMODITY_PATTERNS), __import__("re").I)

def is_commodity_news(title: str) -> bool:
    """Loto sonucu, maç yayın saati, burç, günlük altın listesi gibi her sitede aynı olan haberleri tespit eder."""
    t = (title or "").replace("İ", "i").replace("I", "ı").lower()
    # Hava durumu: rutin tahminler atlanır, resmi uyarılar (turuncu/kırmızı kod, fırtına, sel) haberdir
    if "hava durumu" in t and not __import__("re").search(r"uyar|turuncu|k[ıi]rm[ıi]z[ıi]|f[ıi]rt[ıi]na|sel|kar ya[ğg][ıi][şs][ıi]|[çc]ığ", t):
        return True
    return bool(_COMMODITY_RE.search(t))

def get_publish_interval_minutes() -> float:
    """
    Sıcağı sıcağına haber temposu (Türkiye saati):
    - 07:00-23:59 arası ~22 dk (gündüz yoğun akış)
    - 00:00-06:59 arası ~40 dk (gece dengeli akış)
    Not: Google Trends TR veya >=2 kaynakta patlayan taze haberlerde 12 dk sıcak şerit devreye girer.
    """
    import random
    now_tr = datetime.now(database.TR_TZ)
    base = 40.0 if now_tr.hour < 7 else 22.0
    jitter = random.Random(now_tr.strftime("%Y%m%d%H")).uniform(-2.0, 2.0)
    return base + jitter


_LAST_AUTO_ART_CACHE = {"epoch": None, "fetched_ts": 0.0}


def get_minutes_since_last_article() -> float:
    """
    Veritabanındaki en son yayınlanan OTONOM BOT haberinin üzerinden kaç dakika geçtiğini hesaplar.
    (Panelden manuel yüklenen videolar veya son dakika girişleri otonom 15 dk sayacını sıfırlamaz!)
    """
    now_mono = time.time()
    cached_ep = _LAST_AUTO_ART_CACHE.get("epoch")
    if cached_ep is not None and (now_mono - float(_LAST_AUTO_ART_CACHE.get("fetched_ts") or 0.0)) < 180.0:
        return max(0.0, (now_mono - float(cached_ep)) / 60.0)
    try:
        articles = database.get_articles(limit=6, include_content=False)
        if not articles:
            return 999.0
        target_art = None
        for a in articles:
            src = (a.get("source") or "").strip().lower()
            img_p = (a.get("image_path") or "").strip().lower()
            # Panelden yüklenen videoların kapak resmi viral_ ile başlar veya kaynağı Gündem Analizi'dir
            if "viral_" in img_p or src in ("gündem analizi", "özel", "sosyal medya"):
                continue
            target_art = a
            break
        if not target_art:
            target_art = articles[0]
        val = target_art.get("created_at")
        if not val:
            return 999.0
        clean_str = str(val).split(".")[0].replace("T", " ")[:19]
        dt = datetime.strptime(clean_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=database.TR_TZ)
        now_tr = datetime.now(database.TR_TZ)
        diff_sec = (now_tr - dt).total_seconds()
        _LAST_AUTO_ART_CACHE["epoch"] = now_mono - max(0.0, diff_sec)
        _LAST_AUTO_ART_CACHE["fetched_ts"] = now_mono
        return max(0.0, diff_sec / 60.0)
    except Exception as e:
        print(f"Son haber zamanı kontrolü hatası: {e}")
    return 999.0

def run_bot(max_items: int = 1, force: bool = False):
    """
    Doğal tempoda (gündüz ~32 dk, gece ~60 dk) uyanıp en önemli haberi önceden hazırlar ve yayınlar.
    Seçim: önem puanı (kaynak sayısı + okur ilgisi), kategori dengesi ikinci kriter.
    """
    global _BOT_PROCESS_LOCK
    if not _BOT_PROCESS_LOCK.acquire(blocking=False):
        print("⏳ [Bot Kilitli] Başka bir haber işleme süreci şu an aktif. Çakışmayı önlemek için bu çağrı atlandı.")
        return 0
    try:
        return _run_bot_internal(max_items=max_items, force=force)
    finally:
        _BOT_PROCESS_LOCK.release()

def _is_hot_fastlane_candidate(item: dict) -> bool:
    """Son 2.5 saat içinde Google Trends TR veya >=2 kaynakta öne çıkan AdSense-güvenli sıcak haber mi?"""
    try:
        age_h = float(item.get("age_hours", 99.0))
    except Exception:
        return False
    if age_h > 2.5:
        return False
    is_hot = bool(item.get("is_trending")) or (1 + len(item.get("siblings") or [])) >= 2
    if not is_hot:
        return False
    blob = f"{item.get('title', '')} {item.get('summary', '')}"
    return not bool(news_fetcher._UNSAFE_PRIORITY_RE.search(blob))


def _run_bot_internal(max_items: int = 1, force: bool = False):
    global _LAST_HOT_CHECK_TS
    hot_only = False
    if not force:
        prep_start_minute = max(12.0, get_publish_interval_minutes() - 3.0)
        minutes_passed = get_minutes_since_last_article()
        if minutes_passed < 12.0:
            remaining = round(12.0 - minutes_passed, 1)
            print(f"⏳ [Zaman Kilidi] Son haber {round(minutes_passed, 1)} dk önce paylaşıldı. Sıcak şerit için {remaining} dk bekleniyor.")
            return 0
        if minutes_passed < prep_start_minute:
            now_ts = time.time()
            if (now_ts - _LAST_HOT_CHECK_TS) < 600.0:
                return 0
            _LAST_HOT_CHECK_TS = now_ts
            hot_only = True

    mode_label = "🔥 [Sıcak Şerit]" if hot_only else "🔍"
    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {mode_label} Güncel haberler taranıyor...")
    news_items = news_fetcher.fetch_latest_news(limit_per_feed=10)

    if not news_items:
        print("ℹ️  Yeni paylaşılacak haber bulunamadı. Tüm haberler güncel.")
        return 0

    fresh_news = [item for item in news_items if item.get("living_target") or not database.is_already_posted(item["hash"], title=item["title"], link=item["link"])]

    # Her sitede birebir aynı olan, özgün değer katılamayan "sıradan" haberleri atla
    # (yayın aralığı değişmez: bot sıradaki gerçek habere geçer)
    _before = len(fresh_news)
    fresh_news = [item for item in fresh_news if not is_commodity_news(item.get("title", ""))]
    if _before != len(fresh_news):
        print(f"🧹 [İçerik Filtresi] {_before - len(fresh_news)} sıradan haber (loto sonucu, maç yayın saati, burç vb.) atlandı.")
    if hot_only:
        fresh_news = [item for item in fresh_news if _is_hot_fastlane_candidate(item)]
        if not fresh_news:
            return 0
    if not fresh_news:
        print("ℹ️  Tüm haberler daha önce paylaşılmış. Yeni taze haber bekleniyor.")
        return 0

    print(f"📡 Paylaşılmaya hazır {len(fresh_news)} adet taze ve benzersiz haber tespit edildi.")

    # 🎯 TAZELİK + ÖNEM PUANI İLE HABER SEÇİMİ ("Sıcağı Sıcağına" Öncelik Kuralı)
    recent_arts = database.get_articles(limit=24)
    recent_cats = [a.get("category", "") for a in recent_arts if a.get("category")]
    last_cat = recent_cats[0] if recent_cats else ""
    last8 = recent_cats[:8]

    def importance(item) -> float:
        cat = item.get("category", "Gündem")
        coverage = 1 + len(item.get("siblings") or [])
        imp = float(item.get("score", 0))
        imp += 65.0 * min(coverage - 1, 4)          # her ek kaynak: +65 (en fazla +260)
        if cat not in recent_cats:
            imp += 30.0                             # kategori dengesi yalnızca hafif destek; tazeliği ezmez
        elif cat not in last8:
            imp += 12.0
        if cat == last_cat:
            imp -= 15.0
        if last8.count(cat) >= 3:
            imp -= 15.0
        return imp

    for _it in fresh_news:
        _it["importance"] = importance(_it)
    selected_pool = sorted(fresh_news, key=lambda x: x.get("importance", 0), reverse=True)
    print(f"📋 Son Yayınlanan: [{last_cat or 'Yok'}] | Önem sırası ilk 5: " + " | ".join(
        f"[{i.get('category')}] {i.get('title', '')[:35]} ({round(i.get('importance', 0))}, {1 + len(i.get('siblings') or [])} kaynak)"
        for i in selected_pool[:5]))

    processed_count = 0
    tried_count = 0
    MAX_CANDIDATE_ATTEMPTS = 8
    for item in selected_pool:
        if processed_count >= max_items or tried_count >= MAX_CANDIDATE_ATTEMPTS:
            break
        tried_count += 1
        title_snippet = item.get('title', '')[:45]
        cat = item.get('category', 'Gündem')
        score = round(item.get('importance', 0))
        print(f"🎯 [Otonom Bot] Önem sırasına göre seçilen haber ({tried_count}/{MAX_CANDIDATE_ATTEMPTS}): [{cat}] {title_snippet}... (Önem: {score})")
        try:
            success = process_single_news(item, pool=news_items, hot_only=hot_only)
            if success:
                processed_count += 1
                database.set_setting("last_bot_category", cat)
                time.sleep(1)
                break
            else:
                print(f"⚠️ Haber atlandı ({title_snippet}...), sıradaki deneniyor...")
        except Exception as e:
            print(f"❌ Haber ({title_snippet}...) işlenirken hata oluştu: {e}, sıradaki taze haber deneniyor...")
            continue

    return processed_count

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gündem Analizi Otonom Haber Botu")
    parser.add_argument("--max-items", type=int, default=1, help="Paylaşılacak maksimum haber sayısı")
    args = parser.parse_args()
    count = run_bot(max_items=args.max_items)
    print(f"🏁 Bot çalışması tamamlandı. İşlenen haber: {count}")
