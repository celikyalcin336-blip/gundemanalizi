"""
Gündem Analizi — Konsept C (Swiss Broadcast) Sosyal Medya Stüdyosu
- Chromium HTML/CSS tabanlı elit yayın tasarımı (Plus Jakarta Sans + JetBrains Mono).
- 4:5 (1080x1350) sayaçsız, linksiz, soru tuzaksız haber kartları (üstte fotoğraf + kategori kurdelesi, altta saf beyaz alanda kalın başlık + net özet).
- 4:5 (1080x1350) canlı Piyasa Göstergeleri tablosu (/api/market-rates).
- 9:16 (1080x1920) telifsiz yumuşak fon müzikli Swiss Broadcast Reels (sıfır konuşma sesi / sıfır TTS).
"""

import argparse
import base64
import html
import json
import os
import re
import shutil
import sys
import urllib.request
import wave
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple

import numpy as np
import requests
from PIL import Image
from playwright.sync_api import sync_playwright

if sys.stdout and getattr(sys.stdout, "encoding", "") != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
PREVIEW_DIR = os.path.join(BASE_DIR, "output", "social_preview")
LIVE_OUT_DIR = os.path.join(BASE_DIR, "output", "social_live")
TEMP_DIR = os.path.join(PREVIEW_DIR, "_tmp")
SOCIAL_HISTORY_FILE = os.path.join(BASE_DIR, "social_posted_history.json")
ARTIFACT_DIR = r"C:\Users\celik\.gemini\antigravity\brain\64562129-186a-4f17-8783-09966ca8c706"

_SENSITIVE_SOLO_RE = re.compile(
    r"\b(şehit\w*|terör\s+saldırı\w*|bombalı\s+saldırı\w*)\b",
    re.I,
)

TR_TZ = timezone(timedelta(hours=3))

CARD_W, CARD_H = 1080, 1350
REEL_W, REEL_H = 1080, 1920

GOOGLE_FONTS_LINK = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?'
    'family=JetBrains+Mono:wght@500;600;700&'
    'family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">'
)


def _tr_upper(text: str) -> str:
    if not text:
        return ""
    return text.translate(str.maketrans("iışğüöç", "İIŞĞÜÖÇ")).upper()


def _tr_lower(text: str) -> str:
    if not text:
        return ""
    return text.replace("İ", "i").replace("I", "ı").lower()


def _esc(val: str) -> str:
    return html.escape(str(val or ""), quote=True)


def _to_data_uri(path: str, mime: str = "image/jpeg") -> str:
    if not path or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode("ascii")


def _smart_cover_crop(img: Image.Image, target_w: int, target_h: int, top_bias: float = 0.22) -> Image.Image:
    """Fotoğrafı oran bozmadan, yüzleri kesmeyecek şekilde hedef boyuta kırpar."""
    img = img.convert("RGB")
    sw, sh = img.size
    if sw <= 0 or sh <= 0:
        return Image.new("RGB", (target_w, target_h), (15, 23, 42))
    target_ratio = target_w / float(target_h)
    src_ratio = sw / float(sh)
    if src_ratio > target_ratio:
        scale = target_h / float(sh)
        new_w = max(target_w, int(round(sw * scale)))
        resized = img.resize((new_w, target_h), Image.Resampling.LANCZOS)
        left = max(0, (new_w - target_w) // 2)
        return resized.crop((left, 0, left + target_w, target_h))
    scale = target_w / float(sw)
    new_h = max(target_h, int(round(sh * scale)))
    resized = img.resize((target_w, new_h), Image.Resampling.LANCZOS)
    top = int(round(max(0, new_h - target_h) * top_bias))
    return resized.crop((0, top, target_w, top + target_h))


def _clean_card_summary(title: str, summary: str, max_chars: int = 190) -> str:
    """Başlığı tekrar etmeyen, link içermeyen ve cümle ortasında kesilmeyen 1-2 tam açıklayıcı cümle döner."""
    import x_poster

    clean_title = x_poster._clean_x_headline(title)
    raw = re.sub(r"<[^>]+>", " ", summary or "")
    raw = re.sub(r"\s+", " ", raw).strip()
    raw = x_poster.strip_all_urls(raw)
    sents = x_poster.smart_sentence_split(raw)
    if not sents and raw:
        sents = [raw]

    title_low = _tr_lower(clean_title)
    chosen: List[str] = []
    cur_len = 0
    for s in sents:
        s_clean = x_poster.strip_all_urls(s).strip()
        if not s_clean:
            continue
        s_low = _tr_lower(s_clean)
        if s_low == title_low or (len(title_low) > 20 and title_low in s_low and len(s_clean) < len(title_low) + 25):
            continue
        if not s_clean.endswith((".", "!", "?")):
            s_clean += "."
        add = len(s_clean) + (1 if chosen else 0)
        if chosen and cur_len + add > max_chars:
            break
        if not chosen and len(s_clean) > max_chars + 45:
            cut = s_clean[:max_chars].rsplit(" ", 1)[0].rstrip(",;:-") + "."
            chosen.append(cut)
            break
        chosen.append(s_clean)
        cur_len += add
        if len(chosen) >= 2:
            break

    if not chosen:
        return "Gelişmeye ilişkin resmî açıklamalar ve öne çıkan ayrıntılar netleşti."
    return " ".join(chosen)


def _download_article_photo(article: dict, out_path: str) -> Optional[str]:
    slug = (article.get("slug") or "haber")[:24]
    local_candidate = (article.get("image_path") or "").strip()
    if local_candidate:
        rel_asset = os.path.join(ASSETS_DIR, os.path.basename(local_candidate.split("?")[0]))
        if os.path.exists(rel_asset) and os.path.getsize(rel_asset) > 5000:
            with open(rel_asset, "rb") as src, open(out_path, "wb") as dst:
                dst.write(src.read())
            return out_path

    img_url = (article.get("image_url") or "").strip()
    if not img_url:
        return None
    try:
        import config

        resp = requests.get(img_url, timeout=15, headers=config.get_internal_bot_headers())
        if resp.status_code == 200 and len(resp.content) > 5000:
            with open(out_path, "wb") as f:
                f.write(resp.content)
            return out_path
    except Exception as e:
        print(f"⚠️ Görsel indirilemedi ({slug}): {e}")
    return None


def load_social_history() -> list:
    if os.path.exists(SOCIAL_HISTORY_FILE):
        try:
            with open(SOCIAL_HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def save_social_history(history: list) -> None:
    try:
        clean = [h for h in (history or []) if isinstance(h, dict)][-500:]
        with open(SOCIAL_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"⚠️ Sosyal geçmiş kaydedilemedi: {e}")


def record_posted_items(items: List[dict], channel: str = "meta", history: Optional[list] = None) -> list:
    hist = list(history) if history is not None else load_social_history()
    now_ts = time.time()
    for art in items or []:
        hist.append({
            "slug": (art.get("slug") or "").strip(),
            "title": (art.get("clean_title") or art.get("title") or "").strip(),
            "summary": (art.get("card_summary") or art.get("summary") or "")[:240],
            "category": art.get("effective_category") or art.get("category") or "Gündem",
            "channel": channel,
            "status": "posted",
            "ts": now_ts,
        })
    save_social_history(hist)
    return hist


def select_social_pack(
    count: int = 4,
    history: Optional[list] = None,
    include_archive_fallback: bool = True,
    allow_solo: bool = True,
    articles_override: Optional[List[dict]] = None,
) -> List[dict]:
    """
    Canlı siteden sosyal medya kurallarına uygun, gerçek fotoğraflı en güçlü haberleri seçer:
    - Daha önce sosyal medyada paylaşılmış haber/olayları mükerrer kalkanıyla eler.
    - Son 4 saat içinde henüz paylaşılmamış şehit/terör saldırısı varsa bunu diğer konulara karıştırmadan
      tek başına ciddi, saygılı 1 kart ('is_solo_breaking=True') olarak döndürür.
    - Normal paketlerde cüzdan ekonomisi + sıcak asayiş/kara para/vurgun + en fazla 1 Özel Dosya öne alınır.
    """
    import news_fetcher
    import run_x_cycle
    import x_poster

    os.makedirs(TEMP_DIR, exist_ok=True)
    pool = articles_override if articles_override is not None else run_x_cycle.get_latest_articles_pool()
    if not pool:
        return []

    hist = history if history is not None else load_social_history()
    scored: List[dict] = []

    for art in pool:
        title = (art.get("title") or "").strip()
        summary = (art.get("summary") or "").strip()
        slug = (art.get("slug") or "").strip()
        raw_cat = (art.get("category") or "Gündem").strip()
        eff_cat = run_x_cycle.detect_effective_category(title, summary, raw_cat)
        is_special = (art.get("article_source") or "").strip() == "Gündem Analizi Özel"
        age_h = run_x_cycle._article_age_hours(art.get("created_at", ""))

        worthy, _ = x_poster.is_worthy_for_x(title, summary, eff_cat)
        if not worthy:
            continue
        if run_x_cycle._X_BORING_CORP_RE.search(f"{title} {summary}"):
            continue
        if re.search(r"\b(pantone|defile\w*|moda\s+dünyası|rengi\s+olarak|konseptini)\b", f"{title} {summary}", re.I):
            continue

        if hist:
            dup, _ = run_x_cycle.is_duplicate_story(title, summary, slug, hist)
            if dup:
                continue

        sc = news_fetcher.calculate_virality_score(title, summary, eff_cat)
        sc += run_x_cycle._social_priority_adjustment(title, summary)
        if is_special:
            sc += 90
        if age_h <= 2.0:
            sc += 140
        elif age_h <= 6.0:
            sc += 80
        elif age_h <= 18.0:
            sc += 20
        elif not include_archive_fallback:
            continue

        item = dict(art)
        item["effective_category"] = eff_cat
        item["is_special"] = is_special
        item["is_sensitive_solo"] = bool(_SENSITIVE_SOLO_RE.search(f"{title} {summary}"))
        item["age_hours"] = round(age_h, 2)
        item["social_score"] = sc
        scored.append(item)

    scored.sort(key=lambda x: x["social_score"], reverse=True)

    # 1. Şehit / Terör saldırısı varsa (<=4 saat), diğer haberlere karıştırmadan ciddi tek kart yap
    if allow_solo:
        for art in scored:
            if not art.get("is_sensitive_solo") or art.get("age_hours", 99) > 4.5:
                continue
            slug = art.get("slug") or "solo"
            tmp_photo = art.get("local_photo") or os.path.join(TEMP_DIR, f"raw_solo_{slug[:18]}.jpg")
            photo = art.get("local_photo") or _download_article_photo(art, tmp_photo)
            if not photo or (articles_override is None and run_x_cycle.is_placeholder_image(photo)):
                continue
            art["local_photo"] = photo
            art["is_solo_breaking"] = True
            art["clean_title"] = x_poster._clean_x_headline(art["title"])
            art["card_summary"] = _clean_card_summary(art["title"], art["summary"])
            return [art]

    # 2. Normal 3-4'lü paket (şehit/terör haberlerini karma pakete sokma)
    selected: List[dict] = []
    seen_slugs = set()
    cat_counts: Dict[str, int] = {}
    special_count = 0

    for pass_limit, max_spec in ((2, 1), (4, 2)):
        for art in scored:
            if len(selected) >= count:
                break
            if art.get("is_sensitive_solo"):
                continue
            slug = art.get("slug") or ""
            if slug in seen_slugs:
                continue
            if art.get("is_special") and special_count >= max_spec:
                continue
            cat = art.get("effective_category", "Gündem")
            if cat_counts.get(cat, 0) >= pass_limit:
                continue
            tmp_photo = art.get("local_photo") or os.path.join(TEMP_DIR, f"raw_{len(selected)+1}_{slug[:18]}.jpg")
            photo = art.get("local_photo") or _download_article_photo(art, tmp_photo)
            if not photo or (articles_override is None and run_x_cycle.is_placeholder_image(photo)):
                continue
            art["local_photo"] = photo
            art["is_solo_breaking"] = False
            art["clean_title"] = x_poster._clean_x_headline(art["title"])
            art["card_summary"] = _clean_card_summary(art["title"], art["summary"])
            selected.append(art)
            seen_slugs.add(slug)
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            if art.get("is_special"):
                special_count += 1
        if len(selected) >= count:
            break

    return selected


def _fetch_live_market_rows() -> Tuple[str, List[dict]]:
    """Canlı /api/market-rates verisinden 6 ana göstergeyi çıkarır."""
    import config

    req = urllib.request.Request(
        "https://xn--gndemanalizi-dlb.com.tr/api/market-rates",
        headers=config.get_internal_bot_headers(),
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    updated = (data.get("updated_date") or "").strip() or datetime.now(TR_TZ).strftime("%d.%m.%Y %H:%M")

    def _norm_ascii_i(s: str) -> str:
        return _tr_lower(s).replace("ı", "i")

    def _find_by_name(items: list, needle: str) -> Optional[dict]:
        n = _norm_ascii_i(needle)
        for it in items or []:
            code = _norm_ascii_i(str(it.get("code") or ""))
            name = _norm_ascii_i(str(it.get("name") or it.get("short") or it.get("title") or ""))
            if (code and n.replace(" ", "") == code) or (n in name):
                return it
        return None

    rates = data.get("rates") or []
    fx = data.get("fx") or []
    gold = data.get("gold") or []
    indices = data.get("indices") or []

    usd = _find_by_name(rates, "dolar") or _find_by_name(fx, "dolar") or {}
    eur = _find_by_name(rates, "euro") or _find_by_name(fx, "euro") or {}
    gram = _find_by_name(rates, "gram altın") or _find_by_name(gold, "gram altın") or {}
    ceyrek = _find_by_name(gold, "yeni çeyrek") or _find_by_name(gold, "çeyrek") or {}
    bist = _find_by_name(indices, "bist 100") or {}
    btc = _find_by_name(rates, "bitcoin") or {}

    def _fmt_price(item: dict, prefix: str = "", suffix: str = "") -> str:
        raw = str(item.get("price") or item.get("sell") or "-").strip()
        if raw.startswith("$") and prefix == "$":
            return raw
        return f"{prefix}{raw}{suffix}".strip()

    def _pct(item: dict) -> float:
        for k in ("change", "change_pct", "pct"):
            if item.get(k) is not None:
                try:
                    return float(str(item[k]).replace(",", "."))
                except Exception:
                    pass
        return 0.0

    rows = [
        {"name": "Dolar / TL", "sub": "Amerikan Doları (Serbest Piyasa)", "price": _fmt_price(usd, suffix=" TL"), "pct": _pct(usd)},
        {"name": "Euro / TL", "sub": "Avrupa Para Birimi", "price": _fmt_price(eur, suffix=" TL"), "pct": _pct(eur)},
        {"name": "Gram Altın", "sub": "24 Ayar Has Altın", "price": _fmt_price(gram, suffix=" TL"), "pct": _pct(gram)},
        {"name": "Çeyrek Altın", "sub": "Yeni Tarihli Çeyrek", "price": _fmt_price(ceyrek, suffix=" TL"), "pct": _pct(ceyrek)},
        {"name": "BIST 100", "sub": "Borsa İstanbul Ulusal Endeks", "price": _fmt_price(bist, suffix=" Puan"), "pct": _pct(bist)},
        {"name": "Bitcoin", "sub": "Küresel Kripto Piyasa (BTC)", "price": _fmt_price(btc, prefix="$"), "pct": _pct(btc)},
    ]
    return updated, rows


def _pct_text(pct: float) -> str:
    if pct > 0.001:
        return f"+%{pct:.2f}".replace(".", ",")
    if pct < -0.001:
        return f"-%{abs(pct):.2f}".replace(".", ",")
    return "%0,00"


def _sparkline_svg(pct: float, stroke_color: str, fill_id: str, width: int = 260, height: int = 56) -> str:
    if pct > 1.5:
        pts = [(0, 44), (35, 38), (72, 41), (110, 30), (148, 25), (186, 17), (218, 12), (260, 8)]
    elif pct > 0.001:
        pts = [(0, 38), (38, 35), (78, 40), (118, 32), (156, 29), (195, 22), (228, 24), (260, 15)]
    elif pct < -0.001:
        pts = [(0, 14), (38, 18), (78, 15), (118, 26), (156, 24), (195, 35), (228, 39), (260, 45)]
    else:
        pts = [(0, 28), (44, 27), (88, 29), (130, 28), (174, 27), (218, 29), (260, 28)]

    poly = " ".join(f"{x},{y}" for x, y in pts)
    area = f"0,{height} " + poly + f" {width},{height}"
    lx, ly = pts[-1]
    return f"""
    <svg viewBox="0 0 {width} {height}" width="100%" height="{height}" preserveAspectRatio="none" style="display:block;overflow:visible;">
      <defs>
        <linearGradient id="{fill_id}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="{stroke_color}" stop-opacity="0.26"/>
          <stop offset="100%" stop-color="{stroke_color}" stop-opacity="0.0"/>
        </linearGradient>
      </defs>
      <polygon points="{area}" fill="url(#{fill_id})"/>
      <polyline points="{poly}" fill="none" stroke="{stroke_color}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="{lx}" cy="{ly}" r="4.2" fill="{stroke_color}"/>
    </svg>
    """


def _wrap_html(w: int, h: int, css: str, body: str, transparent: bool = False) -> str:
    bg_rule = "background: transparent !important;" if transparent else ""
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
{GOOGLE_FONTS_LINK}
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {w}px;
    height: {h}px;
    overflow: hidden;
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
    {bg_rule}
  }}
  {css}
</style>
</head>
<body>
{body}
</body>
</html>"""


def _dynamic_headline_size(title: str, base_sizes: Tuple[int, int, int] = (50, 44, 38)) -> int:
    n = len((title or "").strip())
    if n <= 62:
        return base_sizes[0]
    if n <= 92:
        return base_sizes[1]
    return base_sizes[2]


def build_swiss_news_card_html(article: dict, photo_uri: str, logo_uri: str) -> str:
    """Konsept C (Swiss Broadcast) 1080x1350 Haber Kartı HTML'i."""
    is_special = bool(article.get("is_special"))
    is_solo = bool(article.get("is_solo_breaking"))
    if is_solo:
        cat_raw = "SON DAKİKA"
    elif is_special:
        cat_raw = "ÖZEL DOSYA"
    else:
        cat_raw = _tr_upper(article.get("effective_category") or "GÜNDEM")
    cat = _esc(cat_raw)
    title = (article.get("clean_title") or article.get("title") or "").strip()
    summary = (article.get("card_summary") or article.get("summary") or "").strip()
    date_tr = datetime.now(TR_TZ).strftime("%d.%m.%Y")
    h_size = _dynamic_headline_size(title, (50, 43, 38))

    css = f"""
      body {{
        background: #FFFFFF;
        color: #0B1120;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        display: flex;
        flex-direction: column;
      }}
      .photo-wrap {{
        width: 100%;
        height: 690px;
        position: relative;
        overflow: hidden;
        background: #0B1120;
      }}
      .photo-wrap img {{
        width: 100%;
        height: 100%;
        object-fit: cover;
        object-position: center 22%;
        display: block;
      }}
      .top-bar {{
        position: absolute;
        top: 34px;
        left: 48px;
        right: 48px;
        display: flex;
        justify-content: space-between;
        align-items: center;
      }}
      .brand-chip {{
        display: inline-flex;
        align-items: center;
        gap: 12px;
        background: rgba(11,17,32,0.90);
        color: #FFFFFF;
        padding: 10px 20px;
        font-size: 18px;
        font-weight: 800;
        letter-spacing: 0.14em;
      }}
      .brand-chip img {{ width: 28px; height: 28px; border-radius: 50%; }}
      .date-chip {{
        background: rgba(255,255,255,0.94);
        color: #0B1120;
        padding: 9px 16px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 16px;
        font-weight: 700;
      }}
      .cat-ribbon {{
        position: absolute;
        bottom: 0;
        left: 56px;
        background: #D90429;
        color: #FFFFFF;
        padding: 14px 28px;
        font-size: 20px;
        font-weight: 800;
        letter-spacing: 0.16em;
        text-transform: uppercase;
      }}
      .body-panel {{
        flex: 1;
        padding: 40px 56px 34px 56px;
        display: flex;
        flex-direction: column;
        background: #FFFFFF;
      }}
      .headline {{
        font-size: {h_size}px;
        font-weight: 800;
        line-height: 1.14;
        letter-spacing: -0.025em;
        color: #0B1120;
        margin-bottom: 22px;
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }}
      .divider {{
        width: 100%;
        height: 2px;
        background: #E2E8F0;
        position: relative;
        margin-bottom: 22px;
      }}
      .divider::before {{
        content: "";
        position: absolute;
        left: 0; top: 0;
        width: 110px;
        height: 2px;
        background: #D90429;
      }}
      .summary {{
        font-size: 30px;
        line-height: 1.48;
        font-weight: 500;
        color: #334155;
        display: -webkit-box;
        -webkit-line-clamp: 4;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }}
      .footer {{
        margin-top: auto;
        padding-top: 18px;
        border-top: 2px solid #0B1120;
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 17px;
        font-weight: 700;
        letter-spacing: 0.12em;
        color: #475569;
      }}
      .footer strong {{ color: #0B1120; font-weight: 800; }}
      .live-mark {{ color: #D90429; font-weight: 800; }}
    """
    body = f"""
      <div class="photo-wrap">
        <img src="{photo_uri}" alt="">
        <div class="top-bar">
          <div class="brand-chip"><img src="{logo_uri}" alt="">GÜNDEM ANALİZİ</div>
          <div class="date-chip">{_esc(date_tr)}</div>
        </div>
        <div class="cat-ribbon">{cat}</div>
      </div>
      <div class="body-panel">
        <h1 class="headline">{_esc(title)}</h1>
        <div class="divider"></div>
        <p class="summary">{_esc(summary)}</p>
        <div class="footer">
          <span><strong>GÜNDEM ANALİZİ</strong> &nbsp;<span class="live-mark">/</span>&nbsp; HABER MERKEZİ</span>
          <span>DOĞRU HABER · TARAFSIZ ANALİZ</span>
        </div>
      </div>
    """
    return _wrap_html(CARD_W, CARD_H, css, body)


def build_swiss_market_card_html(updated: str, rows: List[dict], logo_uri: str) -> str:
    """Konsept C (Swiss Broadcast) 1080x1350 Canlı Piyasa Göstergeleri HTML'i."""
    tags = ["USD / TL", "EUR / TL", "GRAM ALTIN", "ÇEYREK ALTIN", "BIST 100", "BİTCOİN"]

    def _card(it: dict, label: str, idx: int, red_top: bool = False) -> str:
        pct = float(it.get("pct") or 0.0)
        up = pct > 0.001
        dn = pct < -0.001
        clr = "#15803D" if up else ("#D90429" if dn else "#64748B")
        arrow = "▲" if up else ("▼" if dn else "•")
        spark = _sparkline_svg(pct, clr, f"sw_sp_{idx}", width=260, height=56)
        cls = "sw-card red" if red_top else "sw-card"
        price_display = _esc(it["price"]).replace(" Puan", "")
        unit_hint = "Endeks (Puan)" if "Puan" in str(it.get("price", "")) else _esc(it.get("sub", ""))
        return f"""
        <div class="{cls}">
          <div class="sw-tag">{_esc(label)}</div>
          <div class="sw-name">{_esc(it['name'])}</div>
          <div class="sw-sub">{unit_hint}</div>
          <div class="sw-price">{price_display}</div>
          <div class="sw-pct" style="color:{clr};">{arrow} {_esc(_pct_text(pct))}</div>
          <div class="sw-spark">{spark}</div>
        </div>
        """

    css = """
      body {
        background: #F4F6F9;
        color: #0B1120;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        display: flex;
        flex-direction: column;
        padding: 46px 50px 38px 50px;
      }
      .header-band {
        background: #0B1120;
        color: #FFFFFF;
        padding: 32px 36px;
        border-left: 10px solid #D90429;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 26px;
      }
      .h-eyebrow {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 16px;
        font-weight: 800;
        letter-spacing: 0.16em;
        color: #FCA5A5;
        margin-bottom: 8px;
      }
      .h-eyebrow img { width: 24px; height: 24px; border-radius: 50%; }
      .h-title {
        font-size: 46px;
        font-weight: 800;
        letter-spacing: -0.02em;
      }
      .h-time {
        text-align: right;
        font-family: 'JetBrains Mono', monospace;
        font-size: 17px;
        background: rgba(255,255,255,0.08);
        border: 1px solid rgba(255,255,255,0.2);
        padding: 12px 18px;
        color: #E2E8F0;
      }
      .grid-3 {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 18px;
        margin-bottom: 18px;
        flex: 1;
      }
      .sw-card {
        background: #FFFFFF;
        border: 1px solid #DCE3EC;
        border-top: 4px solid #0B1120;
        padding: 26px 24px 20px 24px;
        display: flex;
        flex-direction: column;
      }
      .sw-card.red { border-top: 4px solid #D90429; }
      .sw-tag {
        font-family: 'JetBrains Mono', monospace;
        font-size: 14px;
        font-weight: 700;
        letter-spacing: 0.14em;
        color: #D90429;
        margin-bottom: 10px;
      }
      .sw-name {
        font-size: 25px;
        font-weight: 800;
        color: #0B1120;
        margin-bottom: 4px;
      }
      .sw-sub {
        font-size: 14px;
        font-weight: 500;
        color: #64748B;
        margin-bottom: 20px;
      }
      .sw-price {
        font-family: 'JetBrains Mono', monospace;
        font-size: 36px;
        font-weight: 700;
        letter-spacing: -0.03em;
        color: #0B1120;
        white-space: nowrap;
        margin-bottom: 10px;
      }
      .sw-pct {
        font-family: 'JetBrains Mono', monospace;
        font-size: 22px;
        font-weight: 700;
        margin-bottom: 18px;
      }
      .sw-spark { margin-top: auto; }
      .sub-strip {
        background: #FFFFFF;
        border: 1px solid #DCE3EC;
        padding: 18px 26px;
        margin-bottom: 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 19px;
        font-weight: 600;
        color: #334155;
      }
      .sub-strip strong { color: #D90429; }
      .footer {
        padding-top: 16px;
        border-top: 2px solid #0B1120;
        display: flex;
        justify-content: space-between;
        font-size: 16px;
        font-weight: 700;
        letter-spacing: 0.1em;
        color: #475569;
      }
      .footer strong { color: #0B1120; font-weight: 800; }
    """
    body = f"""
      <div class="header-band">
        <div>
          <div class="h-eyebrow"><img src="{logo_uri}" alt="">GÜNDEM ANALİZİ · EKONOMİ YAYINI</div>
          <div class="h-title">PİYASA GÖSTERGELERİ</div>
        </div>
        <div class="h-time">CANLI · TSİ {_esc(updated)}</div>
      </div>
      <div class="grid-3">
        {_card(rows[0], tags[0], 0, red_top=True)}
        {_card(rows[1], tags[1], 1, red_top=True)}
        {_card(rows[2], tags[2], 2, red_top=True)}
      </div>
      <div class="grid-3">
        {_card(rows[3], tags[3], 3, red_top=False)}
        {_card(rows[4], tags[4], 4, red_top=False)}
        {_card(rows[5], tags[5], 5, red_top=False)}
      </div>
      <div class="sub-strip">
        <span><strong>NOT:</strong> Anlık serbest piyasa, Borsa İstanbul ve küresel kripto verileri derlenmiştir.</span>
        <span>Yatırım tavsiyesi değildir</span>
      </div>
      <div class="footer">
        <span><strong>GÜNDEM ANALİZİ</strong> · EKONOMİ SERVİSİ</span>
        <span>DOĞRU HABER · TARAFSIZ ANALİZ</span>
      </div>
    """
    return _wrap_html(CARD_W, CARD_H, css, body)


def build_swiss_reel_overlay_html(article: dict, logo_uri: str) -> str:
    """
    9:16 (1080x1920) Swiss Broadcast Reels için şeffaf fotoğraf pencereli yayın katmanı:
    - y=0..150: Koyu yayın üst bandı
    - y=150..1030 (height 880px): Şeffaf fotoğraf penceresi (sol altta kırmızı kategori kurdelesi)
    - y=1030..1920: Saf beyaz alt yayın paneli (kalın siyah başlık + kırmızı çizgi + net özet + alt marka bandı)
    """
    is_special = bool(article.get("is_special"))
    cat_raw = "ÖZEL DOSYA" if is_special else _tr_upper(article.get("effective_category") or "GÜNDEM")
    cat = _esc(cat_raw)
    title = (article.get("clean_title") or article.get("title") or "").strip()
    summary = (article.get("card_summary") or article.get("summary") or "").strip()
    date_tr = datetime.now(TR_TZ).strftime("%d.%m.%Y")
    h_size = _dynamic_headline_size(title, (54, 47, 42))

    css = f"""
      body {{
        display: flex;
        flex-direction: column;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        color: #0B1120;
      }}
      .reel-header {{
        height: 150px;
        background: #0B1120;
        border-top: 8px solid #D90429;
        padding: 0 54px;
        display: flex;
        justify-content: space-between;
        align-items: center;
      }}
      .rh-brand {{
        display: inline-flex;
        align-items: center;
        gap: 14px;
        color: #FFFFFF;
        font-size: 22px;
        font-weight: 800;
        letter-spacing: 0.14em;
      }}
      .rh-brand img {{ width: 38px; height: 38px; border-radius: 50%; }}
      .rh-date {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 18px;
        font-weight: 700;
        color: #CBD5E1;
        border: 1px solid rgba(255,255,255,0.22);
        padding: 8px 16px;
      }}
      .photo-window {{
        height: 880px;
        width: 100%;
        background: transparent;
        position: relative;
      }}
      .cat-ribbon {{
        position: absolute;
        bottom: 0;
        left: 56px;
        background: #D90429;
        color: #FFFFFF;
        padding: 15px 30px;
        font-size: 22px;
        font-weight: 800;
        letter-spacing: 0.16em;
        text-transform: uppercase;
      }}
      .reel-body {{
        flex: 1;
        background: #FFFFFF;
        padding: 48px 58px 54px 58px;
        display: flex;
        flex-direction: column;
      }}
      .headline {{
        font-size: {h_size}px;
        font-weight: 800;
        line-height: 1.15;
        letter-spacing: -0.025em;
        color: #0B1120;
        margin-bottom: 28px;
        display: -webkit-box;
        -webkit-line-clamp: 4;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }}
      .divider {{
        width: 100%;
        height: 2px;
        background: #E2E8F0;
        position: relative;
        margin-bottom: 28px;
      }}
      .divider::before {{
        content: "";
        position: absolute;
        left: 0; top: 0;
        width: 120px;
        height: 2px;
        background: #D90429;
      }}
      .summary {{
        font-size: 34px;
        line-height: 1.48;
        font-weight: 500;
        color: #334155;
        display: -webkit-box;
        -webkit-line-clamp: 5;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }}
      .footer {{
        margin-top: auto;
        padding-top: 22px;
        border-top: 2px solid #0B1120;
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 18px;
        font-weight: 700;
        letter-spacing: 0.12em;
        color: #475569;
      }}
      .footer strong {{ color: #0B1120; font-weight: 800; }}
      .live-mark {{ color: #D90429; font-weight: 800; }}
    """
    body = f"""
      <div class="reel-header">
        <div class="rh-brand"><img src="{logo_uri}" alt="">GÜNDEM ANALİZİ</div>
        <div class="rh-date">{_esc(date_tr)}</div>
      </div>
      <div class="photo-window">
        <div class="cat-ribbon">{cat}</div>
      </div>
      <div class="reel-body">
        <h1 class="headline">{_esc(title)}</h1>
        <div class="divider"></div>
        <p class="summary">{_esc(summary)}</p>
        <div class="footer">
          <span><strong>GÜNDEM ANALİZİ</strong> &nbsp;<span class="live-mark">/</span>&nbsp; HABER MERKEZİ</span>
          <span>DOĞRU HABER · TARAFSIZ ANALİZ</span>
        </div>
      </div>
    """
    return _wrap_html(REEL_W, REEL_H, css, body, transparent=True)


def generate_clean_broadcast_music(duration: float, wav_path: str) -> str:
    """
    Konuşma sesi olmadan, yumuşak ve modern haber stüdyosu fon müziği üretir (44100 Hz stereo-benzeri sıcak ton).
    Am7 -> Fmaj7 -> Cmaj7 -> G6 yumuşak piyano/pad akor yürüyüşü + sakin alt nabız.
    """
    sr = 44100
    n_samples = int(sr * duration)
    t = np.linspace(0.0, duration, n_samples, endpoint=False)

    # 4 akorluk sakin haber döngüsü (her akor 2.25 sn -> 9 sn döngü)
    chord_freqs = [
        (220.00, 261.63, 329.63, 392.00),  # Am7
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7
        (196.00, 261.63, 329.63, 493.88),  # Cmaj7
        (196.00, 246.94, 293.66, 329.63),  # G6
    ]
    chord_dur = 2.25
    pad = np.zeros(n_samples, dtype=np.float64)
    arp = np.zeros(n_samples, dtype=np.float64)

    for i, freqs in enumerate(chord_freqs):
        # Her döngüye denk gelen örnek maskeleri
        phase_in_cycle = np.mod(t, chord_dur * len(chord_freqs))
        local_t = phase_in_cycle - i * chord_dur
        mask = (local_t >= 0.0) & (local_t < chord_dur)
        if not np.any(mask):
            continue
        lt = local_t[mask]
        # Yumuşak akor zarfı (tıkırtısız geçiş)
        env = np.sin(np.pi * np.clip(lt / chord_dur, 0.0, 1.0)) ** 0.45
        sig = np.zeros_like(lt)
        for f in freqs:
            sig += (
                0.55 * np.sin(2.0 * np.pi * f * lt)
                + 0.16 * np.sin(2.0 * np.pi * (f * 2.0) * lt)
            )
        pad[mask] += (sig / len(freqs)) * env

        # Yumuşak arpej notaları (her 0.5625 sn'de bir zarif piyano tınısı)
        arp_step = chord_dur / 4.0
        for step_idx, f in enumerate(freqs):
            st_t = lt - step_idx * arp_step
            a_mask = (st_t >= 0.0) & (st_t < arp_step * 1.4)
            if not np.any(a_mask):
                continue
            alt = st_t[a_mask]
            a_env = np.exp(-3.6 * alt) * (1.0 - np.exp(-45.0 * alt))
            tone = (
                0.70 * np.sin(2.0 * np.pi * (f * 2.0) * alt)
                + 0.22 * np.sin(2.0 * np.pi * (f * 4.0) * alt)
            ) * a_env
            idx_global = np.where(mask)[0][a_mask]
            arp[idx_global] += tone * 0.28

    # Sakin derin nabız (her 0.75 sn, yumuşak 58 Hz bas)
    beat_p = 0.75
    bp = np.mod(t, beat_p)
    sub_pulse = 0.28 * np.exp(-12.0 * bp) * (1.0 - np.exp(-80.0 * bp)) * np.sin(2.0 * np.pi * 62.0 * bp)

    mix = 0.62 * pad + 0.36 * arp + sub_pulse
    fade_in = np.clip(t / 0.7, 0.0, 1.0)
    fade_out = np.clip((duration - t) / 1.1, 0.0, 1.0)
    mix = np.clip(mix * fade_in * fade_out * 0.34, -0.92, 0.92)

    pcm = (mix * 32767.0).astype(np.int16)
    with wave.open(wav_path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return wav_path


def render_swiss_reels(items: List[dict], overlay_paths: List[str], out_path: str, duration_per_slide: float = 6.0) -> str:
    """
    Konsept C (Swiss Broadcast) 9:16 Reels videosu üretir (Konuşma sesi YOK, telifsiz yumuşak müzikli).
    """
    from moviepy import AudioFileClip, VideoClip, concatenate_videoclips

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    os.makedirs(TEMP_DIR, exist_ok=True)
    slides = items[:3]
    if len(slides) != len(overlay_paths):
        raise ValueError("Slayt sayısı ile overlay sayısı eşleşmiyor.")

    clips = []
    wav_path = os.path.join(TEMP_DIR, "swiss_broadcast_music.wav")
    win_w, win_h, win_y = REEL_W, 880, 150
    bg_music = None

    try:
        for idx, (art, ov_path) in enumerate(zip(slides, overlay_paths)):
            src = Image.open(art["local_photo"])
            zoom_src = _smart_cover_crop(src, 1200, 980, top_bias=0.22)

            ov_rgba = np.array(Image.open(ov_path).convert("RGBA"), dtype=np.float32)
            ov_alpha = (ov_rgba[:, :, 3:4] / 255.0)
            ov_rgb_premult = ov_rgba[:, :, :3] * ov_alpha
            inv_alpha = 1.0 - ov_alpha

            def _make_clip_fn(z_img, ov_rgb, inv_a, dur, slide_idx):
                def make_frame(t: float):
                    prog = min(1.0, max(0.0, t / max(0.1, dur)))
                    scale = 1.0 + 0.065 * prog
                    zw, zh = z_img.size
                    cw = int(round(win_w / scale))
                    ch = int(round(win_h / scale))
                    cx0 = max(0, (zw - cw) // 2)
                    cy0 = max(0, (zh - ch) // 2)
                    patch = z_img.crop((cx0, cy0, cx0 + cw, cy0 + ch)).resize((win_w, win_h), Image.Resampling.BILINEAR)

                    canvas = np.zeros((REEL_H, REEL_W, 3), dtype=np.float32)
                    canvas[win_y:win_y + win_h, :, :] = np.array(patch, dtype=np.float32)
                    out = ov_rgb + canvas * inv_a

                    # Alt kırmızı ilerleme çubuğu (sayaç rakamı yok!)
                    bar_w = int(round(REEL_W * prog))
                    out[REEL_H - 12:REEL_H, :, :] = [226.0, 232.0, 240.0]
                    if bar_w > 0:
                        out[REEL_H - 12:REEL_H, :bar_w, :] = [217.0, 4.0, 41.0]

                    frame_u8 = np.clip(out, 0, 255).astype(np.uint8)
                    if slide_idx == 0 and abs(t - 1.5) < 0.03:
                        check_p = os.path.join(TEMP_DIR, "reels_frame_check.png")
                        if not os.path.exists(check_p):
                            Image.fromarray(frame_u8).save(check_p, "PNG")
                    return frame_u8

                return make_frame

            fn = _make_clip_fn(zoom_src, ov_rgb_premult, inv_alpha, duration_per_slide, idx)
            clips.append(VideoClip(fn, duration=duration_per_slide))

        video = concatenate_videoclips(clips, method="compose")
        total_dur = float(video.duration)
        generate_clean_broadcast_music(total_dur + 0.25, wav_path)
        bg_music = AudioFileClip(wav_path).subclipped(0, total_dur)
        final_video = video.with_audio(bg_music)
        final_video.write_videofile(
            out_path,
            fps=24,
            codec="libx264",
            audio_codec="aac",
            preset="fast",
            threads=4,
            logger=None,
        )
        return out_path
    finally:
        for c in clips:
            try:
                c.close()
            except Exception:
                pass
        if bg_music is not None:
            try:
                bg_music.close()
            except Exception:
                pass


def build_social_caption(items: List[dict], is_solo: bool = False) -> str:
    """%100 linksiz, soru tuzaksız, ciddi haber bülteni açıklaması üretir."""
    if not items:
        return ""
    if is_solo or (len(items) == 1 and items[0].get("is_solo_breaking")):
        art = items[0]
        title = (art.get("clean_title") or art.get("title") or "").strip()
        summary = (art.get("card_summary") or art.get("summary") or "").strip()
        return f"🔴 {title}\n\n{summary}".strip()

    lines = ["📌 Günün öne çıkan gelişmeleri:", ""]
    for art in items:
        cat = art.get("effective_category") or art.get("category") or "Gündem"
        title = art.get("clean_title") or art.get("title") or ""
        lines.append(f"• [{cat}] {title}")
    return "\n".join(lines).strip()


def generate_news_pack(count: int = 4, history: Optional[list] = None, out_subdir: str = "") -> dict:
    """Canlı yayın için 3-4 adet Konsept C (veya acil şehit/terör tekli) kart + linksiz açıklama üretir."""
    pack = select_social_pack(count=count, history=history, include_archive_fallback=True, allow_solo=True)
    if not pack:
        raise RuntimeError("Paylaşıma uygun yeni haber bulunamadı.")

    is_solo = bool(len(pack) == 1 and pack[0].get("is_solo_breaking"))
    ts_tag = out_subdir or datetime.now(TR_TZ).strftime("%Y%m%d_%H%M%S_news")
    out_dir = os.path.join(LIVE_OUT_DIR, ts_tag)
    os.makedirs(out_dir, exist_ok=True)
    logo_uri = _to_data_uri(os.path.join(ASSETS_DIR, "logo-128.png"), "image/png")

    media_paths: List[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": CARD_W, "height": CARD_H}, device_scale_factor=1)
        for idx, art in enumerate(pack, 1):
            photo_uri = _to_data_uri(art["local_photo"], "image/jpeg")
            card_html = build_swiss_news_card_html(art, photo_uri, logo_uri)
            out_png = os.path.join(out_dir, f"kart_{idx}.png")
            page.set_content(card_html, wait_until="networkidle", timeout=30000)
            page.evaluate("() => document.fonts.ready")
            page.wait_for_timeout(200)
            page.screenshot(path=out_png, type="png")
            media_paths.append(out_png)
        browser.close()

    caption = build_social_caption(pack, is_solo=is_solo)
    return {
        "media_paths": media_paths,
        "caption": caption,
        "items": pack,
        "is_solo": is_solo,
        "out_dir": out_dir,
    }


def generate_market_pack(slot: str = "open", out_subdir: str = "") -> dict:
    """Canlı yayın için Konsept C Piyasa Göstergeleri tablosu + linksiz açıklama üretir."""
    updated, rows = _fetch_live_market_rows()
    ts_tag = out_subdir or datetime.now(TR_TZ).strftime(f"%Y%m%d_%H%M%S_market_{slot}")
    out_dir = os.path.join(LIVE_OUT_DIR, ts_tag)
    os.makedirs(out_dir, exist_ok=True)
    logo_uri = _to_data_uri(os.path.join(ASSETS_DIR, "logo-128.png"), "image/png")

    out_png = os.path.join(out_dir, "piyasa_gostergeleri.png")
    m_html = build_swiss_market_card_html(updated, rows, logo_uri)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": CARD_W, "height": CARD_H}, device_scale_factor=1)
        page.set_content(m_html, wait_until="networkidle", timeout=30000)
        page.evaluate("() => document.fonts.ready")
        page.wait_for_timeout(200)
        page.screenshot(path=out_png, type="png")
        browser.close()

    slot_label = "Sabah Açılışı" if slot == "open" else "Gün Kapanışı"
    summary_lines = [f"📊 Piyasa Özeti ({slot_label} · TSİ {updated})", ""]
    for it in rows:
        summary_lines.append(f"• {it['name']}: {it['price']} ({_pct_text(float(it.get('pct') or 0.0))})")
    return {
        "media_paths": [out_png],
        "caption": "\n".join(summary_lines).strip(),
        "updated": updated,
        "rows": rows,
        "out_dir": out_dir,
    }


def generate_daily_reels_pack(history: Optional[list] = None, out_subdir: str = "") -> dict:
    """TikTok/Reels için günün öne çıkan 3 haberinden Konsept C 9:16 müzikli MP4 üretir."""
    pack = select_social_pack(count=3, history=history, include_archive_fallback=True, allow_solo=False)
    if not pack:
        # Tüm haberler gündüz FB/IG'de paylaşılmışsa son havuzun en yüksek etkileşimli 3 haberini Reels bülteni yap
        pack = select_social_pack(count=3, history=[], include_archive_fallback=True, allow_solo=False)
    if not pack:
        raise RuntimeError("Reels üretimi için haber bulunamadı.")

    ts_tag = out_subdir or datetime.now(TR_TZ).strftime("%Y%m%d_%H%M%S_reels")
    out_dir = os.path.join(LIVE_OUT_DIR, ts_tag)
    os.makedirs(out_dir, exist_ok=True)
    logo_uri = _to_data_uri(os.path.join(ASSETS_DIR, "logo-128.png"), "image/png")

    overlay_paths: List[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page_reel = browser.new_page(viewport={"width": REEL_W, "height": REEL_H}, device_scale_factor=1)
        for idx, art in enumerate(pack[:3], 1):
            ov_html = build_swiss_reel_overlay_html(art, logo_uri)
            ov_png = os.path.join(out_dir, f"_ov_{idx}.png")
            page_reel.set_content(ov_html, wait_until="networkidle", timeout=30000)
            page_reel.evaluate("() => document.fonts.ready")
            page_reel.wait_for_timeout(200)
            page_reel.screenshot(path=ov_png, type="png", omit_background=True)
            overlay_paths.append(ov_png)
        browser.close()

    mp4_path = os.path.join(out_dir, "gundem_analizi_reels.mp4")
    render_swiss_reels(pack, overlay_paths, mp4_path, duration_per_slide=6.0)
    caption = build_social_caption(pack, is_solo=False)
    return {
        "video_path": mp4_path,
        "caption": caption,
        "items": pack,
        "out_dir": out_dir,
    }


def run_preview(cards_only: bool = False) -> dict:
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(TEMP_DIR, exist_ok=True)
    os.makedirs(ARTIFACT_DIR, exist_ok=True)

    print("📡 Canlı siteden öne çıkan haberler seçiliyor...")
    pack = select_social_pack(count=4, include_archive_fallback=True)
    if not pack:
        raise RuntimeError("Canlı siteden uygun görselli haber bulunamadı.")

    updated, rows = _fetch_live_market_rows()
    logo_uri = _to_data_uri(os.path.join(ASSETS_DIR, "logo-128.png"), "image/png")

    card_paths: List[str] = []
    overlay_paths: List[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page_card = browser.new_page(viewport={"width": CARD_W, "height": CARD_H}, device_scale_factor=1)

        for idx, art in enumerate(pack, 1):
            photo_uri = _to_data_uri(art["local_photo"], "image/jpeg")
            card_html = build_swiss_news_card_html(art, photo_uri, logo_uri)
            out_png = os.path.join(PREVIEW_DIR, f"haber_kart_{idx}.png")
            page_card.set_content(card_html, wait_until="networkidle", timeout=30000)
            page_card.evaluate("() => document.fonts.ready")
            page_card.wait_for_timeout(250)
            page_card.screenshot(path=out_png, type="png")
            shutil.copy2(out_png, os.path.join(ARTIFACT_DIR, f"haber_kart_{idx}.png"))
            card_paths.append(out_png)
            print(f"🖼️ Konsept C Kart {idx}: [{art['effective_category']}] {art['clean_title'][:58]} -> {out_png}")

        market_png = os.path.join(PREVIEW_DIR, "piyasa_tablosu.png")
        m_html = build_swiss_market_card_html(updated, rows, logo_uri)
        page_card.set_content(m_html, wait_until="networkidle", timeout=30000)
        page_card.evaluate("() => document.fonts.ready")
        page_card.wait_for_timeout(250)
        page_card.screenshot(path=market_png, type="png")
        shutil.copy2(market_png, os.path.join(ARTIFACT_DIR, "piyasa_tablosu.png"))
        print(f"📊 Konsept C Piyasa Tablosu ({updated}) -> {market_png}")

        if not cards_only:
            page_reel = browser.new_page(viewport={"width": REEL_W, "height": REEL_H}, device_scale_factor=1)
            for idx, art in enumerate(pack[:3], 1):
                ov_html = build_swiss_reel_overlay_html(art, logo_uri)
                ov_png = os.path.join(TEMP_DIR, f"reel_ov_{idx}.png")
                page_reel.set_content(ov_html, wait_until="networkidle", timeout=30000)
                page_reel.evaluate("() => document.fonts.ready")
                page_reel.wait_for_timeout(200)
                page_reel.screenshot(path=ov_png, type="png", omit_background=True)
                overlay_paths.append(ov_png)

        browser.close()

    caption = build_social_caption(pack)
    cap_txt = os.path.join(PREVIEW_DIR, "ornek_aciklama.txt")
    with open(cap_txt, "w", encoding="utf-8") as f:
        f.write(caption + "\n")

    reel_mp4 = os.path.join(PREVIEW_DIR, "reels_swiss_muzikli.mp4")
    if not cards_only and overlay_paths:
        check_p = os.path.join(TEMP_DIR, "reels_frame_check.png")
        if os.path.exists(check_p):
            try:
                os.replace(check_p, check_p + ".bak")
            except Exception:
                pass
        print("🎬 Konsept C 9:16 telifsiz fon müzikli Reels üretiliyor...")
        render_swiss_reels(pack, overlay_paths, reel_mp4, duration_per_slide=6.0)
        if os.path.exists(check_p):
            shutil.copy2(check_p, os.path.join(ARTIFACT_DIR, "reels_frame_check.png"))
        print(f"✅ Konsept C Reels hazır -> {reel_mp4}")

    return {
        "cards": card_paths,
        "market_card": market_png,
        "caption_path": cap_txt,
        "reels_music": reel_mp4 if not cards_only else "",
        "items": [{"category": a["effective_category"], "title": a["clean_title"]} for a in pack],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gündem Analizi Konsept C Sosyal Medya Stüdyosu")
    parser.add_argument("--preview", action="store_true", help="Konsept C test kartları, tablo ve müzikli Reels üretir")
    parser.add_argument("--cards-only", action="store_true", help="Yalnızca Konsept C kartları ve piyasa tablosunu üretir")
    args = parser.parse_args()
    if args.preview or args.cards_only:
        res = run_preview(cards_only=args.cards_only)
        print("PREVIEW_DONE:", json.dumps(res, ensure_ascii=False))
