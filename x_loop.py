"""
X (Twitter) 45 Dakikalık Kesintisiz Paylaşım Döngüsü (@gndmanalizi)

GitHub Actions'ın zamanlayıcısı (cron) güvenilmez: "her 10 dakikada bir" yazılsa bile
pratikte ~1 saatte bir, bazen 1.5 saatte bir çalışıyor. Bu yüzden 45 dakikalık ritim
cron'a bırakılmaz; bu script tek bir Actions işi içinde ~5.5 saat ayakta kalır ve
paylaşımları kendisi zamanlar:

  1. Başlar başlamaz: son paylaşımın üzerinden 45 dk geçtiyse HEMEN paylaşır.
  2. Her paylaşımdan sonra x_posted_history.json'u anında repoya push eder
     (bir sonraki çalıştırma kaldığı yeri bilir -> mükerrer paylaşım olmaz).
  3. Bir sonraki paylaşım zamanına kadar uyur (son paylaşım + 45 dk).
  4. Paylaşım başarısız olursa 5 dk sonra tekrar dener.
  5. Süresi dolunca çıkar; workflow kendini yeniden başlatır.

Her turun sonucu x_bot_status.json dosyasına yazılır ve push edilir (uzaktan teşhis için).
"""
import io
import json
import os
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

INTERVAL_MIN = float(os.getenv("X_INTERVAL_MINUTES", "60"))
RETRY_MIN = float(os.getenv("X_RETRY_MINUTES", "5"))
MAX_RUNTIME_MIN = float(os.getenv("X_LOOP_MAX_MINUTES", "335"))
PUSH_ENABLED = os.getenv("X_LOOP_PUSH", "1") == "1"

HISTORY_FILE = os.path.join(BASE_DIR, "x_posted_history.json")
STATUS_FILE = os.path.join(BASE_DIR, "x_bot_status.json")
TR_TZ = timezone(timedelta(hours=3))

START = float(os.getenv("X_LOOP_START") or time.time())
os.environ["X_LOOP_START"] = str(START)  # yeniden başlatmada süre sınırı korunur


def tr(ts: float) -> str:
    return datetime.fromtimestamp(ts, TR_TZ).strftime("%Y-%m-%d %H:%M:%S")


def last_posted_ts() -> float:
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            hist = json.load(f)
        ts = [float(h.get("ts", 0)) for h in hist if isinstance(h, dict) and h.get("status") == "posted"]
        return max(ts) if ts else 0.0
    except Exception:
        return 0.0


def git(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=BASE_DIR, capture_output=True, text=True)


def push_state(message: str) -> bool:
    """Geçmiş ve durum dosyasını repoya kaydeder (çakışmaya karşı 4 deneme). Başarılıysa True."""
    if not PUSH_ENABLED:
        return True
    git("add", "x_posted_history.json", "x_bot_status.json")
    if git("diff", "--staged", "--quiet").returncode == 0:
        return git("status", "-sb").stdout.find("ahead") == -1
    git("commit", "-m", f"{message} [skip ci] [skip render]")
    for attempt in range(1, 5):
        git("pull", "--rebase", "--autostash", "-X", "theirs", "origin", "main")
        r = git("push", "origin", "HEAD:main")
        if r.returncode == 0:
            print(f"💾 Geçmiş repoya kaydedildi ({message}).")
            return True
        print(f"⚠️ Push denemesi {attempt} başarısız: {r.stderr.strip()[:200]}")
        time.sleep(5 * attempt)
    print("❌ Geçmiş push edilemedi!")
    return False


def write_status(result: str, log_tail: str, next_ts: float):
    data = {
        "last_check": tr(time.time()),
        "result": result,
        "last_post": tr(last_posted_ts()) if last_posted_ts() else None,
        "next_planned": tr(next_ts) if next_ts else None,
        "runner": "github-actions" if os.getenv("GITHUB_ACTIONS") else "local",
        "log_tail": log_tail[-3000:],
    }
    with open(STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


class Tee(io.TextIOBase):
    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            try:
                st.write(s)
            except Exception:
                pass
        return len(s)

    def flush(self):
        for st in self.streams:
            try:
                st.flush()
            except Exception:
                pass


def run_one_cycle() -> tuple:
    import run_x_cycle
    buf = io.StringIO()
    real = sys.stdout
    sys.stdout = Tee(real, buf)
    ok = False
    try:
        # Zamanlamayı bu döngü yönetiyor -> force=True (cooldown kilidini atla).
        # Kalite filtresi, mükerrer kalkanı ve görsel zorunluluğu run_cycle içinde aynen çalışır.
        ok = bool(run_x_cycle.run_cycle(force=True, max_attempts=3))
    except Exception as e:
        print(f"❌ Döngü istisnası: {e}")
    finally:
        sys.stdout = real
    return ok, buf.getvalue()


_LAST_ORIGIN_PING_TS = 0.0


def _ping_render_origin():
    """GitHub Actions üzerinden Render origin'e dışarıdan hafif /health isteği atar; sabaha karşı uykuya geçmeyi önler."""
    global _LAST_ORIGIN_PING_TS
    now = time.time()
    if now - _LAST_ORIGIN_PING_TS < 480:
        return
    _LAST_ORIGIN_PING_TS = now
    try:
        import urllib.request
        import config as _cfg
        hdrs = {"User-Agent": "GundemAnalizi-KeepAlive/1.0"}
        try:
            hdrs.update(_cfg.get_internal_bot_headers())
        except Exception:
            pass
        req = urllib.request.Request("https://gundemanalizi.onrender.com/health", headers=hdrs)
        with urllib.request.urlopen(req, timeout=12) as _:
            pass
    except Exception:
        pass


def sleep_until(target_ts: float, allow_flash: bool = False):
    import x_poster as _xp_sleep
    last_flash_check = time.time()
    while True:
        _ping_render_origin()
        now_s = time.time()
        remaining = target_ts - now_s
        if remaining <= 0:
            return
        if allow_flash and not _xp_sleep.is_quiet_hours() and (now_s - last_flash_check) >= 600:
            last_flash_check = now_s
            last = last_posted_ts()
            elapsed = now_s - last
            if elapsed >= 25 * 60:
                try:
                    import run_x_cycle as _rxc
                    has_market = bool(_rxc._due_market_slot(_rxc.load_history()))
                    if has_market or (elapsed >= 35 * 60 and _rxc.has_flash_breaking_candidate()):
                        print("⚡ [X Flaş Şerit] Sıcak kırılma / piyasa bülteni tespit edildi, bekleme kesiliyor.")
                        return
                except Exception:
                    pass
        time.sleep(min(remaining, 60))


def main():
    deadline = START + MAX_RUNTIME_MIN * 60
    print(f"🚀 [X 45dk Döngüsü] Başladı: {tr(START)} | Aralık: {INTERVAL_MIN} dk | Bitiş: {tr(deadline)}")
    if not os.getenv("TWITTER_AUTH_TOKEN") or not os.getenv("TWITTER_CT0") or os.getenv("TWITTER_AUTH_TOKEN", "").startswith("2a76b6"):
        print("🔑 Eski konteynerde güncel TWITTER_AUTH_TOKEN/CT0 yok; yeni GitHub Secrets ile iş başlatılıyor...")
        return

    while True:
        import x_poster as _xp_loop
        now_tr = datetime.now(TR_TZ)
        if _xp_loop.is_quiet_hours(now_tr):
            wake_tr = now_tr.replace(hour=7, minute=30, second=0, microsecond=0)
            wake_ts = min(wake_tr.timestamp(), deadline)
            if wake_ts > time.time():
                print(f"🌙 Gece sessiz modu (01:00–07:30 TSİ): {tr(wake_ts)} tarihine kadar bekleniyor.")
                sleep_until(wake_ts)
            if time.time() >= deadline:
                break

        last = last_posted_ts()
        jitter_sec = random.uniform(-300.0, 300.0)
        due = (last + INTERVAL_MIN * 60 + jitter_sec) if last else time.time()
        if due > time.time():
            if due > deadline:
                print(f"⏹️ Sonraki paylaşım ({tr(due)}) bu çalıştırmanın süresini aşıyor; devir teslim ediliyor.")
                break
            print(f"😴 Sonraki paylaşım zamanı: {tr(due)} (son paylaşım: {tr(last)})")
            sleep_until(due, allow_flash=True)

        if time.time() > deadline:
            break

        # Kendini güncelle: repoda bot kodu değiştiyse yeni kodla yeniden başla
        if PUSH_ENABLED:
            before = git("rev-parse", "HEAD:x_loop.py", "HEAD:run_x_cycle.py", "HEAD:x_poster.py").stdout
            git("pull", "--rebase", "--autostash", "origin", "main")
            after = git("rev-parse", "HEAD:x_loop.py", "HEAD:run_x_cycle.py", "HEAD:x_poster.py").stdout
            if before and after and before != after:
                if not os.getenv("TWITTER_AUTH_TOKEN") or not os.getenv("TWITTER_CT0"):
                    print("🔑 Yeni GitHub Secrets anahtarlarını yüklemek için temiz iş başlatılıyor...")
                    break
                print("🔄 Bot kodu güncellendi; yeni kodla yeniden başlatılıyor...")
                sys.stdout.flush()
                os.execv(sys.executable, [sys.executable, "-u", os.path.abspath(__file__)])
            # Başka bir kaynak bu arada paylaşım yaptıysa zamanlamayı yeniden hesapla
            if last_posted_ts() > last:
                continue

        ok, log = run_one_cycle()
        if ok:
            next_ts = last_posted_ts() + INTERVAL_MIN * 60
            write_status("posted", log, next_ts)
            if not push_state("chore: x posted (gündüz akışı)"):
                # GÜVENLİK: Paylaşım geçmişi kaydedilemediyse ASLA yeni tweet atma
                # (aksi halde bir sonraki çalıştırma aynı haberi tekrar paylaşabilir).
                print("🛑 Geçmiş kaydedilemedi; mükerrer paylaşımı önlemek için döngü durduruldu.")
                sys.exit(1)
            continue

        retry_ts = time.time() + RETRY_MIN * 60
        write_status("no_post", log, retry_ts)
        push_state("chore: x bot status")
        if "Tweet metin kutusu bulunamadı" in log:
            print("🔑 Oturum çerezi yenilenmiş; taze GitHub Secrets anahtarlarını yüklemek için bu iş sonlandırılıyor...")
            break
        if retry_ts > deadline:
            break
        print(f"🔁 Paylaşım yapılamadı, {RETRY_MIN} dk sonra tekrar denenecek ({tr(retry_ts)}).")
        sleep_until(retry_ts)

    print(f"🏁 [X Gündüz Akışı] Bitti: {tr(time.time())}")


if __name__ == "__main__":
    main()
