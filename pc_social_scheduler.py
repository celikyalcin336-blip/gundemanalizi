"""
Gündem Analizi — PC Sosyal Medya Zamanlayıcısı (Konsept C + Gerçek Chrome + Telegram Reels)
- Facebook (@gundemanalizi) + Instagram (@gundem_analiz): PC gerçek Chrome Meta Business Suite
  • Hafta içi 09:35 -> Canlı Piyasa Göstergeleri (Açılış)
  • Her gün 12:30 -> 3-4'lü Konsept C Haber Paketi (veya acil şehit/terör tekli saygılı kart)
  • Her gün 16:30 -> 3-4'lü Konsept C Haber Paketi
  • Hafta içi 18:20 -> Canlı Piyasa Göstergeleri (Kapanış)
  • Her gün 20:30 -> 3-4'lü Konsept C Akşam Haber Paketi
- TikTok (@gundemanalizi):
  • Her gün 22:15 -> Konsept C 9:16 telifsiz fon müzikli Reels videosu + linksiz açıklaması Telegram'a gönderilir.
- 23:00–08:30 TSİ arası Gece Sessiz Modu aktif; PC kapatılıp gündüz açılınca son 150 dk içinde kaçan slotu (>=75 dk boşlukla) telafi eder.
- Meta oturumu kapalıysa içerik boşa gitmez; kartlar + açıklama otomatik Telegram'a yedeklenir.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional

if sys.stdout and getattr(sys.stdout, "encoding", "") != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)

import meta_suite_poster
import social_media_studio as sms
import telegram_social_sender as tg

TR_TZ = timezone(timedelta(hours=3))
STATE_FILE = os.path.join(BASE_DIR, "social_scheduler_state.json")
LOG_FILE = os.path.join(BASE_DIR, "pc_social_bot.log")

# Günlük Slot Takvimi (TSİ / UTC+3)
SLOTS = [
    {"id": "market_open", "hour": 9, "minute": 35, "weekdays_only": True, "kind": "market", "channel": "meta", "label": "Sabah Piyasa Özeti"},
    {"id": "news_noon", "hour": 12, "minute": 30, "weekdays_only": False, "kind": "news", "channel": "meta", "label": "Öğle Haber Paketi"},
    {"id": "news_afternoon", "hour": 16, "minute": 30, "weekdays_only": False, "kind": "news", "channel": "meta", "label": "İkindi Haber Paketi"},
    {"id": "market_close", "hour": 18, "minute": 20, "weekdays_only": True, "kind": "market", "channel": "meta", "label": "Akşam Piyasa Özeti"},
    {"id": "news_evening", "hour": 20, "minute": 30, "weekdays_only": False, "kind": "news", "channel": "meta", "label": "Akşam Haber Paketi"},
    {"id": "daily_reels", "hour": 22, "minute": 15, "weekdays_only": False, "kind": "reels", "channel": "telegram", "label": "TikTok / Reels Video Paketi"},
]

META_MIN_GAP_SEC = 75 * 60
CATCHUP_WINDOW_MIN = 150


def _log(msg: str) -> None:
    now_str = datetime.now(TR_TZ).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{now_str}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {"days": {}, "last_meta_ts": 0.0}


def save_state(state: dict) -> None:
    try:
        # Son 14 günü tut
        days = state.get("days") or {}
        if len(days) > 14:
            for k in sorted(days.keys())[:-14]:
                days.pop(k, None)
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as e:
        _log(f"⚠️ Zamanlayıcı durumu kaydedilemedi: {e}")


def is_quiet_hours(now_tr: Optional[datetime] = None) -> bool:
    """23:00–08:30 TSİ arası Meta paylaşımı yapılmaz."""
    cur = now_tr or datetime.now(TR_TZ)
    hm = cur.hour * 60 + cur.minute
    return hm >= (23 * 60) or hm < (8 * 60 + 30)


def get_due_slots(now_tr: Optional[datetime] = None, state: Optional[dict] = None) -> List[dict]:
    cur = now_tr or datetime.now(TR_TZ)
    st = state if state is not None else load_state()
    day_key = cur.strftime("%Y-%m-%d")
    done_today = set((st.get("days") or {}).get(day_key, {}).keys())
    hm_now = cur.hour * 60 + cur.minute
    is_weekend = cur.weekday() >= 5

    due: List[dict] = []
    for sl in SLOTS:
        if sl["id"] in done_today:
            continue
        if sl["weekdays_only"] and is_weekend:
            continue
        hm_slot = sl["hour"] * 60 + sl["minute"]
        diff_min = hm_now - hm_slot
        if 0 <= diff_min <= CATCHUP_WINDOW_MIN:
            due.append(sl)
    return due


def _mark_slot_done(state: dict, slot_id: str, status: str, now_tr: datetime, is_meta: bool = False) -> None:
    day_key = now_tr.strftime("%Y-%m-%d")
    days = state.setdefault("days", {})
    day_map = days.setdefault(day_key, {})
    day_map[slot_id] = {
        "status": status,
        "at": now_tr.strftime("%H:%M:%S"),
    }
    if is_meta and status == "posted":
        state["last_meta_ts"] = time.time()
    save_state(state)


def execute_slot(slot_def: dict, dry_run: bool = False, state: Optional[dict] = None) -> dict:
    slot_id = slot_def["id"]
    kind = slot_def["kind"]
    now_tr = datetime.now(TR_TZ)
    st = state if state is not None else load_state()

    _log(f"🚀 Slot başlatılıyor: {slot_id} ({slot_def['label']})")
    history = sms.load_social_history()

    if kind == "reels":
        pack = sms.generate_daily_reels_pack(history=history)
        try:
            with open(os.path.join(pack["out_dir"], "aciklama.txt"), "w", encoding="utf-8") as cf:
                cf.write(pack["caption"] + "\n")
        except Exception:
            pass
        if dry_run:
            _log(f"🧪 [DRY RUN] Reels üretildi (Telegram'a atılmadı): {pack['video_path']}")
            return {"status": "dry_run_ok", "video_path": pack["video_path"]}
        tg_res = tg.send_reels_video(
            pack["video_path"],
            pack["caption"],
            header_note="🎬 Günün 9:16 TikTok / Reels Videosu (Konuşma sesi yok, telifsiz müzikli)\n👇 Açıklamayı kopyalayıp TikTok'tan ertesi güne zamanlayabilirsiniz:",
        )
        if tg_res.get("ok"):
            _log(f"✅ Günlük 9:16 Reels Telegram'a gönderildi -> {pack['video_path']}")
            _mark_slot_done(st, slot_id, "sent_telegram", now_tr, is_meta=False)
            return {"status": "sent_telegram", "video_path": pack["video_path"]}
        _log(f"❌ Telegram video gönderimi başarısız: {tg_res}")
        return {"status": "error", "error": tg_res}

    # Meta Business Suite (FB + IG aynı anda): Haber Paketi veya Piyasa Tablosu
    if kind == "market":
        m_slot = "open" if slot_id == "market_open" else "close"
        pack = sms.generate_market_pack(slot=m_slot)
        items_to_record = []
    else:
        pack = sms.generate_news_pack(count=4, history=history)
        items_to_record = pack.get("items") or []

    media_paths = pack["media_paths"]
    caption = pack["caption"]

    if dry_run:
        res = meta_suite_poster.publish_to_meta_suite(media_paths, caption, dry_run=True, headless=False)
        _log(f"🧪 [DRY RUN] Meta Composer sonucu: {res}")
        return res

    # Gerçek Chrome ile Meta Business Suite üzerinden FB + IG yayını
    res = meta_suite_poster.publish_to_meta_suite(media_paths, caption, dry_run=False, headless=False)
    status = res.get("status")

    if status == "posted":
        _log(f"✅ [{slot_id}] Meta Business Suite (FB + IG) yayını tamamlandı! ({len(media_paths)} görsel)")
        if items_to_record:
            sms.record_posted_items(items_to_record, channel="meta", history=history)
        _mark_slot_done(st, slot_id, "posted", now_tr, is_meta=True)
        return res

    # Oturum düşmüş veya beklenmeyen hata -> görselleri + metni Telegram'a yedekle
    err_msg = res.get("error") or str(res)
    _log(f"⚠️ [{slot_id}] Meta paylaşımı yapılamadı ({status}): {err_msg} — Telegram yedeği gönderiliyor...")
    note = (
        f"⚠️ Meta Business Suite oturumu/yayını durakladı ({slot_def['label']}).\n"
        f"Sebep: {err_msg}\n"
        f"👉 PC'de META_GIRIS.bat çalıştırıp girişi yenileyin; şimdilik hazır görseller ve metin aşağıda:"
    )
    tg_res = tg.send_cards_bundle(media_paths, caption, header_note=note)
    if tg_res.get("ok"):
        if items_to_record:
            sms.record_posted_items(items_to_record, channel="telegram_fallback", history=history)
        _mark_slot_done(st, slot_id, f"telegram_fallback:{status}", now_tr, is_meta=False)
    return {"status": f"fallback_{status}", "meta": res, "telegram": tg_res}


def print_status() -> None:
    now_tr = datetime.now(TR_TZ)
    st = load_state()
    day_key = now_tr.strftime("%Y-%m-%d")
    done_today = (st.get("days") or {}).get(day_key, {})
    tg_check = tg.check_telegram_bot()
    meta_ready = meta_suite_poster.is_profile_ready()
    hist = sms.load_social_history()

    print(f"🕒 TSİ Şu An       : {now_tr.strftime('%Y-%m-%d %H:%M:%S')} (Sessiz mod: {is_quiet_hours(now_tr)})")
    print(f"🌐 Meta Chrome     : {'HAZIR' if meta_ready else 'GİRİŞ BEKLİYOR (META_GIRIS.bat çalıştırın)'}")
    print(f"📲 Telegram Bot    : {'BAĞLI (@' + tg_check.get('username', '') + ')' if tg_check.get('ok') else tg_check}")
    print(f"🗂️ Sosyal Geçmiş   : {len(hist)} kayıtlı paylaşım")
    print("📅 Bugünkü Slotlar :")
    for sl in SLOTS:
        sid = sl["id"]
        d_info = done_today.get(sid)
        w_note = " (Hafta içi)" if sl["weekdays_only"] else ""
        if sl["weekdays_only"] and now_tr.weekday() >= 5:
            st_txt = "Hafta sonu pasif"
        elif d_info:
            st_txt = f"TAMAMLANDI ({d_info.get('status')} @ {d_info.get('at')})"
        else:
            st_txt = "Bekliyor"
        print(f"   • {sl['hour']:02d}:{sl['minute']:02d}  {sid:15s} [{sl['channel']:8s}] {sl['label']}{w_note} -> {st_txt}")


def run_daemon() -> None:
    _log("🤖 [Gündem Analizi PC Sosyal Zamanlayıcısı] Başlatıldı. Açık kaldığı sürece saatinde paylaşım yapacak.")
    if not meta_suite_poster.is_profile_ready():
        _log("⚠️ Meta Chrome profili henüz yok! Önce META_GIRIS.bat ile giriş yapmanız önerilir (aksi halde Telegram'a yedek gönderir).")

    while True:
        try:
            now_tr = datetime.now(TR_TZ)
            st = load_state()
            due = get_due_slots(now_tr, st)

            for sl in due:
                if sl["channel"] == "meta":
                    if is_quiet_hours(now_tr):
                        continue
                    last_meta = float(st.get("last_meta_ts") or 0.0)
                    if last_meta > 0 and (time.time() - last_meta) < META_MIN_GAP_SEC:
                        rem_min = int((META_MIN_GAP_SEC - (time.time() - last_meta)) / 60)
                        _log(f"⏳ [{sl['id']}] Meta paylaşımları arası güvenlik boşluğu ({rem_min} dk kaldı), bekleniyor.")
                        continue
                execute_slot(sl, dry_run=False, state=st)
                # Tek döngüde en fazla 1 slot çalıştır ki arka arkaya yükleme binmesin
                break
        except Exception as e:
            _log(f"❌ Zamanlayıcı döngü hatası: {e}")

        time.sleep(60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gündem Analizi PC Sosyal Medya Zamanlayıcısı")
    parser.add_argument("--status", action="store_true", help="Takvim, Meta profil ve Telegram durumunu gösterir")
    parser.add_argument("--daemon", action="store_true", help="7/24 PC arka plan zamanlayıcısını başlatır")
    parser.add_argument("--run-now", type=str, default="", help="Belirtilen slotu hemen çalıştırır (örn. market_open, news_noon, daily_reels)")
    parser.add_argument("--dry-run", action="store_true", help="--run-now ile birlikte gerçek paylaşım yapmadan test eder")
    args = parser.parse_args()

    if args.status:
        print_status()
    elif args.run_now:
        match = next((s for s in SLOTS if s["id"] == args.run_now.strip()), None)
        if not match:
            print(f"❌ Geçersiz slot ID: {args.run_now}. Geçerliler: {[s['id'] for s in SLOTS]}")
            sys.exit(1)
        out = execute_slot(match, dry_run=args.dry_run)
        print("RUN_NOW_RESULT:", json.dumps(out, ensure_ascii=False, default=str))
    else:
        run_daemon()
