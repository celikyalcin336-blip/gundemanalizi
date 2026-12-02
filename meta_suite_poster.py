"""
Meta Business Suite PC Otomasyonu (Facebook @gundemanalizi + Instagram @gundem_analiz)
- Kullanıcının kendi Windows bilgisayarındaki gerçek Google Chrome profili (meta_chrome_profile/) ile çalışır.
- Dışarıdan API botu değil, kullanıcının kendi ev IP'si ve kalıcı oturumuyla gönderi oluşturur.
- Oturum düşerse içeriği kaybetmez; Telegram'a hazır kartları ve oturum uyarısını gönderir.
"""

import argparse
import json
import os
import sys
import time
from typing import List

if sys.stdout and getattr(sys.stdout, "encoding", "") != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILE_DIR = os.path.join(BASE_DIR, "meta_chrome_profile")
LIVE_DIR = os.path.join(BASE_DIR, "output", "social_live")
COMPOSER_URL = "https://business.facebook.com/latest/composer"


def is_profile_ready() -> bool:
    return os.path.isdir(PROFILE_DIR) and any(os.scandir(PROFILE_DIR))


def _is_login_required(page) -> bool:
    url = (page.url or "").lower()
    if any(k in url for k in ("login", "checkpoint", "two_step", "recover", "auth")):
        return True
    try:
        if page.locator('input[name="email"], input[name="pass"], button[name="login"]').count() > 0:
            return True
    except Exception:
        pass
    return False


def open_login_browser() -> None:
    """
    Tek seferlik görünür Chrome oturumu açar:
    Kullanıcı Facebook/Instagram hesabına giriş yapıp Meta Business Suite Oluştur ekranına geçtiğinde
    oturum kalıcı olarak meta_chrome_profile/ klasörüne kaydedilir.
    """
    os.makedirs(PROFILE_DIR, exist_ok=True)
    print("🌐 Gerçek Google Chrome açılıyor... Lütfen açılan pencerede Meta Business Suite hesabınıza giriş yapın.")
    print("👉 Giriş tamamlanıp Gönderi Oluştur (Composer) ekranı göründüğünde pencereyi kapatabilirsiniz.")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=PROFILE_DIR,
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            viewport={"width": 1366, "height": 900},
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(COMPOSER_URL, wait_until="domcontentloaded", timeout=45000)

        # Kullanıcı pencereyi kapatana kadar bekle (en fazla 15 dakika)
        start = time.time()
        while time.time() - start < 900:
            if not context.pages:
                break
            try:
                _ = context.pages[0].url
            except Exception:
                break
            time.sleep(1.5)

        try:
            context.close()
        except Exception:
            pass
    print(f"✅ Meta Business Suite Chrome profili kaydedildi: {PROFILE_DIR}")


def _ensure_accounts_selected(page) -> None:
    """
    Meta Business Suite Composer'da hem Facebook hem Instagram'ın seçili kalmasını sağlamaya çalışır.
    """
    try:
        # 'Paylaşılacak yer' / 'Post to' açılır butonunu varsa açıp işaretlenmemiş hesapları kontrol et
        for sel in [
            '[aria-label*="Paylaşılacak"]',
            '[aria-label*="Post to"]',
            'div[role="button"]:has-text("Paylaşılacak yer")',
            'div[role="button"]:has-text("Post to")',
        ]:
            loc = page.locator(sel).first
            if loc.count() and loc.is_visible():
                # Açılır kutuda kapalı checkbox varsa işaretle
                loc.click(timeout=2500)
                page.wait_for_timeout(1200)
                checks = page.locator('[role="checkbox"][aria-checked="false"], input[type="checkbox"]:not(:checked)')
                cnt = min(checks.count(), 4)
                for i in range(cnt):
                    try:
                        c = checks.nth(i)
                        if c.is_visible():
                            c.click(force=True, timeout=1500)
                            page.wait_for_timeout(400)
                    except Exception:
                        pass
                # Açılır menüyü kapatmak için boş alana Escape gönder
                page.keyboard.press("Escape")
                page.wait_for_timeout(500)
                break
    except Exception:
        pass


def publish_to_meta_suite(
    media_paths: List[str],
    caption: str,
    dry_run: bool = False,
    headless: bool = False,
) -> dict:
    """
    Meta Business Suite üzerinden tek seferde Facebook + Instagram gönderisi oluşturur ve yayınlar.
    """
    valid_media = [os.path.abspath(p) for p in (media_paths or []) if p and os.path.exists(p)]
    if not valid_media:
        return {"status": "error", "error": "Yüklenecek görsel dosyası bulunamadı."}

    if not is_profile_ready():
        return {"status": "no_profile", "error": "Meta Chrome profili henüz oluşturulmamış. Önce META_GIRIS.bat çalıştırın."}

    os.makedirs(LIVE_DIR, exist_ok=True)
    shot_path = os.path.join(LIVE_DIR, "last_meta_composer.png")

    try:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=PROFILE_DIR,
                channel="chrome",
                headless=headless,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
                viewport={"width": 1366, "height": 900},
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(COMPOSER_URL, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(5500)

            if _is_login_required(page):
                page.screenshot(path=shot_path)
                context.close()
                return {
                    "status": "session_expired",
                    "error": "Meta Business Suite oturumu kapanmış görünüyor. Lütfen META_GIRIS.bat ile tekrar giriş yapın.",
                    "screenshot": shot_path,
                }

            _ensure_accounts_selected(page)

            # Görselleri yükle (1-4 PNG aynı anda)
            file_input = None
            for fi_sel in [
                'input[type="file"][accept*="image"]',
                'input[type="file"]',
            ]:
                loc = page.locator(fi_sel).first
                if loc.count():
                    file_input = loc
                    break

            if not file_input:
                # Önce 'Fotoğraf ekle' / 'Add photo' butonuna basmayı dene
                for add_sel in [
                    'div[role="button"]:has-text("Fotoğraf ekle")',
                    'button:has-text("Fotoğraf ekle")',
                    'div[role="button"]:has-text("Add photo")',
                    'button:has-text("Add photo")',
                ]:
                    btn = page.locator(add_sel).first
                    if btn.count() and btn.is_visible():
                        btn.click(timeout=2500)
                        page.wait_for_timeout(1200)
                        break
                loc = page.locator('input[type="file"]').first
                if loc.count():
                    file_input = loc

            if not file_input:
                page.screenshot(path=shot_path)
                context.close()
                return {
                    "status": "error",
                    "error": "Meta Business Suite görsel yükleme alanı bulunamadı.",
                    "screenshot": shot_path,
                }

            file_input.set_input_files(valid_media)
            wait_ms = int(4500 + len(valid_media) * 3200)
            print(f"⏳ [Meta Suite] {len(valid_media)} görsel yükleniyor ({wait_ms // 1000} sn)...")
            page.wait_for_timeout(wait_ms)

            # Açıklama kutusunu bul ve linksiz metni yaz
            text_written = False
            for tb_sel in [
                'div[role="textbox"][contenteditable="true"]',
                'div[contenteditable="true"][aria-label*="Metin"]',
                'div[contenteditable="true"][aria-label*="Text"]',
                'div[contenteditable="true"]',
            ]:
                tb = page.locator(tb_sel).first
                if tb.count() and tb.is_visible():
                    tb.click(force=True, timeout=3000)
                    page.wait_for_timeout(400)
                    page.keyboard.press("Control+A")
                    page.keyboard.press("Backspace")
                    page.wait_for_timeout(250)
                    page.keyboard.insert_text(caption.strip())
                    page.wait_for_timeout(1200)
                    text_written = True
                    break

            if not text_written:
                print("⚠️ [Meta Suite] Açıklama kutusu bulunamadı, yalnızca görseller yüklendi.")

            page.screenshot(path=shot_path)

            if dry_run:
                context.close()
                return {
                    "status": "dry_run_ok",
                    "media_count": len(valid_media),
                    "screenshot": shot_path,
                }

            # Yayınla / Paylaş butonunu bul ve tıkla
            pub_clicked = False
            for pub_sel in [
                'div[role="button"]:has-text("Yayınla")',
                'button:has-text("Yayınla")',
                'div[role="button"]:has-text("Şimdi paylaş")',
                'button:has-text("Şimdi paylaş")',
                'div[role="button"]:has-text("Paylaş")',
                'button:has-text("Paylaş")',
                'div[role="button"]:has-text("Publish")',
                'button:has-text("Publish")',
            ]:
                locs = page.locator(pub_sel)
                cnt = locs.count()
                if cnt:
                    for idx in range(cnt - 1, -1, -1):
                        cand = locs.nth(idx)
                        try:
                            if cand.is_visible() and cand.get_attribute("aria-disabled") != "true":
                                cand.click(timeout=4000)
                                pub_clicked = True
                                break
                        except Exception:
                            continue
                if pub_clicked:
                    break

            if not pub_clicked:
                page.screenshot(path=shot_path)
                context.close()
                return {
                    "status": "error",
                    "error": "Yayınla / Paylaş butonu bulunamadı veya pasif durumda.",
                    "screenshot": shot_path,
                }

            page.wait_for_timeout(3000)
            # İkinci onay penceresi çıkarsa onayla
            for conf_sel in [
                'div[role="dialog"] button:has-text("Yayınla")',
                'div[role="dialog"] div[role="button"]:has-text("Yayınla")',
                'div[role="dialog"] button:has-text("Publish")',
                'div[role="dialog"] div[role="button"]:has-text("Publish")',
            ]:
                conf = page.locator(conf_sel).first
                if conf.count() and conf.is_visible():
                    conf.click(timeout=3000)
                    break

            page.wait_for_timeout(8000)
            page.screenshot(path=shot_path)
            context.close()
            print("✅ [Meta Suite] Gönderi Facebook ve Instagram'a başarıyla yayınlandı!")
            return {
                "status": "posted",
                "media_count": len(valid_media),
                "screenshot": shot_path,
            }
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Meta Business Suite PC Chrome Yöneticisi")
    parser.add_argument("--login", action="store_true", help="Meta Business Suite oturumu için Chrome açar")
    parser.add_argument("--test-dry-run", action="store_true", help="Önizleme kartlarıyla paylaşmadan yükleme testi yapar")
    args = parser.parse_args()

    if args.login:
        open_login_browser()
    elif args.test_dry_run:
        prev_dir = os.path.join(BASE_DIR, "output", "social_preview")
        imgs = [os.path.join(prev_dir, f"haber_kart_{i}.png") for i in range(1, 5)]
        res = publish_to_meta_suite(imgs, "📌 Test önizleme açıklaması", dry_run=True, headless=False)
        print("DRY_RUN_RESULT:", json.dumps(res, ensure_ascii=False))
    else:
        print("PROFILE_READY:", is_profile_ready(), "DIR:", PROFILE_DIR)
