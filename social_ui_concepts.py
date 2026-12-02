"""
Gündem Analizi — 3 Elit Sosyal Medya Arayüz Konsepti (Playwright Chromium HTML/CSS Renderer)
- Konsept A: Editoryal Dergi / Financial Times (Fildişi kâğıt, Serif manşet, Bordo matbaa çizgisi)
- Konsept B: Obsidian Private Banking / Bloomberg (Mat karbon, Şampanya altın, Bento Grid & Sparkline)
- Konsept C: Swiss Broadcast / Modern TV Haber (Saf beyaz, Keskin yayın kırmızısı, İsviçre ızgarası)
Her konsept için 1080x1350 (4:5) 1 Haber Kartı + 1 Canlı Piyasa Tablosu üretir.
Sıfır sayaç, sıfır dış link, sıfır soru tuzağı, sıfır konuşma sesi.
"""

import base64
import html
import json
import os
import shutil
import sys
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Tuple

if sys.stdout and getattr(sys.stdout, "encoding", "") != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from playwright.sync_api import sync_playwright

import social_media_studio as sms

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONCEPTS_DIR = os.path.join(BASE_DIR, "output", "social_concepts")
ARTIFACT_DIR = r"C:\Users\celik\.gemini\antigravity\brain\64562129-186a-4f17-8783-09966ca8c706"
TR_TZ = timezone(timedelta(hours=3))

GOOGLE_FONTS_LINK = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?'
    'family=JetBrains+Mono:wght@500;600;700&'
    'family=Playfair+Display:ital,wght@0,700;0,800;1,700&'
    'family=Plus+Jakarta+Sans:wght@400;500;600;700;800&'
    'family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet">'
)


def _to_data_uri(path: str, mime: str = "image/jpeg") -> str:
    if not path or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _esc(val: str) -> str:
    return html.escape(str(val or ""), quote=True)


def _pct_text(pct: float) -> str:
    if pct > 0.001:
        return f"+%{pct:.2f}".replace(".", ",")
    if pct < -0.001:
        return f"-%{abs(pct):.2f}".replace(".", ",")
    return "%0,00"


def _sparkline_svg(pct: float, stroke_color: str, fill_id: str, width: int = 240, height: int = 56) -> str:
    """Fiyat yönüne göre zarif, minimal vektör eğri üretir."""
    if pct > 1.5:
        pts = [(0, 44), (35, 38), (72, 41), (110, 30), (148, 25), (186, 17), (218, 12), (240, 8)]
    elif pct > 0.001:
        pts = [(0, 38), (36, 35), (72, 40), (108, 32), (145, 29), (182, 22), (214, 24), (240, 15)]
    elif pct < -0.001:
        pts = [(0, 14), (36, 18), (72, 15), (108, 26), (145, 24), (182, 35), (214, 39), (240, 45)]
    else:
        pts = [(0, 28), (40, 27), (80, 29), (120, 28), (160, 27), (200, 29), (240, 28)]

    poly = " ".join(f"{x},{y}" for x, y in pts)
    area = f"0,{height} " + poly + f" {width},{height}"
    lx, ly = pts[-1]
    return f"""
    <svg viewBox="0 0 {width} {height}" width="100%" height="{height}" preserveAspectRatio="none" style="display:block;overflow:visible;">
      <defs>
        <linearGradient id="{fill_id}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="{stroke_color}" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="{stroke_color}" stop-opacity="0.0"/>
        </linearGradient>
      </defs>
      <polygon points="{area}" fill="url(#{fill_id})"/>
      <polyline points="{poly}" fill="none" stroke="{stroke_color}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="{lx}" cy="{ly}" r="4.2" fill="{stroke_color}"/>
    </svg>
    """


def _wrap_doc(body_css: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
{GOOGLE_FONTS_LINK}
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1350px;
    overflow: hidden;
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
  }}
  {body_css}
</style>
</head>
<body>
{body_html}
</body>
</html>"""


# ==============================================================================
# KONSEPT A — EDİTORYAL DERGİ / FINANCIAL TIMES
# ==============================================================================

def build_concept_a_news(article: dict, photo_uri: str, logo_uri: str) -> str:
    cat = _esc(sms._tr_upper(article.get("effective_category") or "EKONOMİ"))
    title = _esc(article.get("clean_title") or article.get("title") or "")
    summary = _esc(article.get("card_summary") or article.get("summary") or "")
    date_tr = datetime.now(TR_TZ).strftime("%d.%m.%Y")

    css = """
      body {
        background: #F5F1E8;
        color: #141413;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        display: flex;
        flex-direction: column;
        padding: 46px 56px 40px 56px;
        position: relative;
      }
      .top-rule {
        height: 4px;
        background: #141413;
        margin-bottom: 4px;
      }
      .top-rule-thin {
        height: 1px;
        background: #141413;
        margin-bottom: 20px;
      }
      .masthead {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-bottom: 18px;
        border-bottom: 1px solid rgba(20,20,19,0.22);
        margin-bottom: 28px;
      }
      .brand-left {
        display: flex;
        align-items: center;
        gap: 14px;
      }
      .brand-left img {
        width: 38px;
        height: 38px;
        border-radius: 50%;
        border: 1px solid rgba(20,20,19,0.2);
      }
      .brand-word {
        font-family: 'Playfair Display', Georgia, serif;
        font-weight: 800;
        font-size: 28px;
        letter-spacing: 0.04em;
        color: #141413;
      }
      .meta-right {
        display: flex;
        align-items: center;
        gap: 16px;
        font-size: 17px;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
      }
      .cat-tag {
        color: #9B1C1C;
        border-left: 3px solid #9B1C1C;
        padding-left: 12px;
      }
      .date-tag {
        color: #5C5852;
        font-family: 'JetBrains Mono', monospace;
        font-size: 16px;
        letter-spacing: 0.06em;
      }
      .photo-frame {
        width: 100%;
        height: 610px;
        overflow: hidden;
        position: relative;
        border: 1px solid rgba(20,20,19,0.16);
        background: #E7E1D3;
        margin-bottom: 34px;
      }
      .photo-frame img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        object-position: center 25%;
        display: block;
      }
      .headline {
        font-family: 'Playfair Display', Georgia, serif;
        font-weight: 800;
        font-size: 56px;
        line-height: 1.13;
        letter-spacing: -0.015em;
        color: #111110;
        margin-bottom: 24px;
      }
      .accent-line {
        width: 88px;
        height: 4px;
        background: #9B1C1C;
        margin-bottom: 22px;
      }
      .summary {
        font-size: 31px;
        line-height: 1.48;
        font-weight: 500;
        color: #2E2D2A;
        max-width: 940px;
      }
      .footer {
        margin-top: auto;
        padding-top: 18px;
        border-top: 1px solid rgba(20,20,19,0.22);
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 17px;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        color: #5C5852;
        font-weight: 600;
      }
      .footer strong { color: #141413; font-weight: 800; }
    """
    html_body = f"""
      <div class="top-rule"></div>
      <div class="top-rule-thin"></div>
      <div class="masthead">
        <div class="brand-left">
          <img src="{logo_uri}" alt="">
          <span class="brand-word">GÜNDEM ANALİZİ</span>
        </div>
        <div class="meta-right">
          <span class="date-tag">{_esc(date_tr)}</span>
          <span class="cat-tag">{cat}</span>
        </div>
      </div>
      <div class="photo-frame">
        <img src="{photo_uri}" alt="">
      </div>
      <h1 class="headline">{title}</h1>
      <div class="accent-line"></div>
      <p class="summary">{summary}</p>
      <div class="footer">
        <span><strong>GÜNDEM ANALİZİ</strong> &nbsp;·&nbsp; EDİTORYAL BÜLTEN</span>
        <span>DOĞRU HABER &nbsp;·&nbsp; TARAFSIZ ANALİZ</span>
      </div>
    """
    return _wrap_doc(css, html_body)


def build_concept_a_market(updated: str, rows: List[dict], logo_uri: str) -> str:
    # rows: 0=Dolar, 1=Euro, 2=Gram Altın, 3=Çeyrek Altın, 4=BIST 100, 5=Bitcoin
    hero_items = [rows[2], rows[0]]  # Gram Altın & Dolar/TL üst vitrin
    table_items = [rows[1], rows[3], rows[4], rows[5]]

    def _hero_card(it: dict, idx: int) -> str:
        pct = float(it.get("pct") or 0.0)
        up = pct > 0.001
        dn = pct < -0.001
        clr = "#136F43" if up else ("#9B1C1C" if dn else "#5C5852")
        arrow = "▲" if up else ("▼" if dn else "•")
        spark = _sparkline_svg(pct, clr, f"ft_sp_{idx}", width=250, height=54)
        return f"""
        <div class="hero-box">
          <div class="hero-kicker">{_esc(it['sub'])}</div>
          <div class="hero-name">{_esc(it['name'])}</div>
          <div class="hero-price-row">
            <span class="hero-price">{_esc(it['price'])}</span>
            <span class="hero-pct" style="color:{clr};">{arrow} {_esc(_pct_text(pct))}</span>
          </div>
          <div class="hero-spark">{spark}</div>
        </div>
        """

    def _row_html(it: dict) -> str:
        pct = float(it.get("pct") or 0.0)
        up = pct > 0.001
        dn = pct < -0.001
        clr = "#136F43" if up else ("#9B1C1C" if dn else "#5C5852")
        bg = "rgba(19,111,67,0.10)" if up else ("rgba(155,28,28,0.10)" if dn else "rgba(92,88,82,0.10)")
        arrow = "▲" if up else ("▼" if dn else "•")
        return f"""
        <div class="ft-row">
          <div class="ft-left">
            <div class="ft-name">{_esc(it['name'])}</div>
            <div class="ft-sub">{_esc(it['sub'])}</div>
          </div>
          <div class="ft-right">
            <div class="ft-price">{_esc(it['price'])}</div>
            <div class="ft-badge" style="color:{clr};background:{bg};">{arrow} {_esc(_pct_text(pct))}</div>
          </div>
        </div>
        """

    css = """
      body {
        background: #F5F1E8;
        color: #141413;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        display: flex;
        flex-direction: column;
        padding: 46px 56px 40px 56px;
      }
      .top-rule { height: 5px; background: #141413; margin-bottom: 4px; }
      .top-rule-thin { height: 1px; background: #141413; margin-bottom: 20px; }
      .masthead {
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        padding-bottom: 22px;
        border-bottom: 2px solid #141413;
        margin-bottom: 30px;
      }
      .eyebrow {
        font-size: 15px;
        font-weight: 800;
        letter-spacing: 0.18em;
        color: #9B1C1C;
        margin-bottom: 6px;
        display: flex;
        align-items: center;
        gap: 10px;
      }
      .eyebrow img { width: 24px; height: 24px; border-radius: 50%; }
      .title {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 56px;
        font-weight: 800;
        line-height: 1.02;
        letter-spacing: -0.02em;
      }
      .time-box {
        text-align: right;
        font-family: 'JetBrains Mono', monospace;
        font-size: 16px;
        color: #4A4742;
        border: 1px solid rgba(20,20,19,0.28);
        padding: 10px 16px;
        background: rgba(255,255,255,0.45);
      }
      .hero-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 24px;
        margin-bottom: 28px;
      }
      .hero-box {
        background: #FDFBF6;
        border: 1px solid rgba(20,20,19,0.22);
        border-top: 4px solid #9B1C1C;
        padding: 26px 28px 20px 28px;
      }
      .hero-kicker {
        font-size: 15px;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: #6B655D;
        font-weight: 700;
        margin-bottom: 6px;
      }
      .hero-name {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 32px;
        font-weight: 700;
        margin-bottom: 14px;
      }
      .hero-price-row {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        margin-bottom: 14px;
      }
      .hero-price {
        font-family: 'JetBrains Mono', monospace;
        font-size: 40px;
        font-weight: 700;
        letter-spacing: -0.03em;
      }
      .hero-pct {
        font-family: 'JetBrains Mono', monospace;
        font-size: 20px;
        font-weight: 700;
      }
      .table-section-label {
        font-size: 15px;
        font-weight: 800;
        letter-spacing: 0.16em;
        text-transform: uppercase;
        color: #5C5852;
        padding-bottom: 10px;
        border-bottom: 1px solid rgba(20,20,19,0.25);
      }
      .ft-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 24px 4px;
        border-bottom: 1px solid rgba(20,20,19,0.16);
      }
      .ft-name {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 31px;
        font-weight: 700;
        color: #141413;
        margin-bottom: 3px;
      }
      .ft-sub {
        font-size: 18px;
        color: #6B655D;
        font-weight: 500;
      }
      .ft-right {
        display: flex;
        align-items: center;
        gap: 22px;
      }
      .ft-price {
        font-family: 'JetBrains Mono', monospace;
        font-size: 34px;
        font-weight: 700;
        letter-spacing: -0.02em;
      }
      .ft-badge {
        font-family: 'JetBrains Mono', monospace;
        font-size: 20px;
        font-weight: 700;
        padding: 8px 14px;
        min-width: 130px;
        text-align: center;
      }
      .footer {
        margin-top: auto;
        padding-top: 18px;
        border-top: 2px solid #141413;
        display: flex;
        justify-content: space-between;
        font-size: 16px;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #5C5852;
        font-weight: 600;
      }
      .footer strong { color: #141413; font-weight: 800; }
    """
    html_body = f"""
      <div class="top-rule"></div>
      <div class="top-rule-thin"></div>
      <div class="masthead">
        <div>
          <div class="eyebrow"><img src="{logo_uri}" alt="">GÜNDEM ANALİZİ · FİNANS RAPORU</div>
          <div class="title">Piyasa Özeti</div>
        </div>
        <div class="time-box">TSİ {_esc(updated)}</div>
      </div>
      <div class="hero-grid">
        {_hero_card(hero_items[0], 0)}
        {_hero_card(hero_items[1], 1)}
      </div>
      <div class="table-section-label">Döviz, Değerli Maden, Borsa ve Kripto</div>
      {''.join(_row_html(x) for x in table_items)}
      <div class="footer">
        <span>SERBEST PİYASA VERİLERİ · YATIRIM TAVSİYESİ DEĞİLDİR</span>
        <span><strong>GÜNDEM ANALİZİ</strong></span>
      </div>
    """
    return _wrap_doc(css, html_body)


# ==============================================================================
# KONSEPT B — OBSİDİAN PRIVATE BANKING / BLOOMBERG
# ==============================================================================

def build_concept_b_news(article: dict, photo_uri: str, logo_uri: str) -> str:
    cat = _esc(sms._tr_upper(article.get("effective_category") or "EKONOMİ"))
    title = _esc(article.get("clean_title") or article.get("title") or "")
    summary = _esc(article.get("card_summary") or article.get("summary") or "")
    date_tr = datetime.now(TR_TZ).strftime("%d.%m.%Y")

    css = """
      body {
        background: #08080A;
        color: #F8FAFC;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        position: relative;
      }
      .photo-bg {
        position: absolute;
        inset: 0 0 430px 0;
        overflow: hidden;
      }
      .photo-bg img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        object-position: center 22%;
        filter: contrast(1.05) saturate(0.95);
      }
      .photo-vignette {
        position: absolute;
        inset: 0;
        background:
          linear-gradient(180deg, rgba(8,8,10,0.72) 0%, rgba(8,8,10,0.10) 26%, rgba(8,8,10,0.22) 52%, rgba(8,8,10,0.96) 72%, #08080A 100%);
      }
      .dot-grid {
        position: absolute;
        inset: 760px 0 0 0;
        background-image: radial-gradient(rgba(212,175,55,0.12) 1px, transparent 1px);
        background-size: 24px 24px;
        opacity: 0.55;
      }
      .frame {
        position: relative;
        z-index: 2;
        width: 100%;
        height: 100%;
        padding: 48px 58px 42px 58px;
        display: flex;
        flex-direction: column;
      }
      .gold-top-line {
        height: 2px;
        background: linear-gradient(90deg, #D4AF37 0%, rgba(212,175,55,0.2) 100%);
        margin-bottom: 22px;
      }
      .topbar {
        display: flex;
        justify-content: space-between;
        align-items: center;
      }
      .cat-pill {
        display: inline-flex;
        align-items: center;
        gap: 10px;
        border: 1px solid rgba(212,175,55,0.75);
        background: rgba(8,8,10,0.72);
        backdrop-filter: blur(8px);
        padding: 10px 20px;
        font-family: 'Space Grotesk', sans-serif;
        font-size: 18px;
        font-weight: 700;
        letter-spacing: 0.18em;
        color: #E7C86E;
      }
      .cat-dot {
        width: 8px;
        height: 8px;
        background: #D4AF37;
      }
      .brand-right {
        display: inline-flex;
        align-items: center;
        gap: 12px;
        background: rgba(8,8,10,0.72);
        border: 1px solid rgba(255,255,255,0.16);
        padding: 8px 18px;
      }
      .brand-right img { width: 28px; height: 28px; border-radius: 50%; }
      .brand-right span {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 17px;
        font-weight: 700;
        letter-spacing: 0.16em;
        color: #F4F4F5;
      }
      .content {
        margin-top: auto;
      }
      .kicker-row {
        display: flex;
        align-items: center;
        gap: 14px;
        margin-bottom: 18px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 16px;
        letter-spacing: 0.14em;
        color: #D4AF37;
      }
      .kicker-line {
        flex: 1;
        height: 1px;
        background: rgba(212,175,55,0.35);
      }
      .headline {
        font-family: 'Space Grotesk', 'Plus Jakarta Sans', sans-serif;
        font-weight: 700;
        font-size: 56px;
        line-height: 1.12;
        letter-spacing: -0.02em;
        color: #FFFFFF;
        margin-bottom: 28px;
      }
      .summary-box {
        border-left: 3px solid #D4AF37;
        padding: 4px 0 4px 26px;
        margin-bottom: 40px;
      }
      .summary {
        font-size: 31px;
        line-height: 1.48;
        font-weight: 400;
        color: #D4D4D8;
      }
      .footer {
        padding-top: 20px;
        border-top: 1px solid rgba(255,255,255,0.14);
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-family: 'JetBrains Mono', monospace;
        font-size: 15px;
        letter-spacing: 0.14em;
        color: #A1A1AA;
      }
      .footer strong { color: #D4AF37; font-weight: 700; }
    """
    html_body = f"""
      <div class="photo-bg"><img src="{photo_uri}" alt=""></div>
      <div class="photo-vignette"></div>
      <div class="dot-grid"></div>
      <div class="frame">
        <div class="gold-top-line"></div>
        <div class="topbar">
          <div class="cat-pill"><span class="cat-dot"></span>{cat}</div>
          <div class="brand-right"><img src="{logo_uri}" alt=""><span>GÜNDEM ANALİZİ</span></div>
        </div>
        <div class="content">
          <div class="kicker-row">
            <span>ANALİZ RAPORU · {_esc(date_tr)}</span>
            <span class="kicker-line"></span>
          </div>
          <h1 class="headline">{title}</h1>
          <div class="summary-box">
            <p class="summary">{summary}</p>
          </div>
          <div class="footer">
            <span><strong>GÜNDEM ANALİZİ</strong></span>
            <span>DOĞRU HABER · TARAFSIZ ANALİZ</span>
          </div>
        </div>
      </div>
    """
    return _wrap_doc(css, html_body)


def build_concept_b_market(updated: str, rows: List[dict], logo_uri: str) -> str:
    codes = ["USD / TRY", "EUR / TRY", "XAU / TRY", "ÇEYREK / TRY", "XU100 / BIST", "BTC / USD"]

    def _tile(it: dict, idx: int) -> str:
        pct = float(it.get("pct") or 0.0)
        up = pct > 0.001
        dn = pct < -0.001
        clr = "#34D399" if up else ("#F87171" if dn else "#94A3B8")
        arrow = "↗" if up else ("↘" if dn else "—")
        spark = _sparkline_svg(pct, clr, f"obs_sp_{idx}", width=340, height=58)
        return f"""
        <div class="tile">
          <div class="tile-head">
            <span class="tile-code">{codes[idx]}</span>
            <span class="tile-pct" style="color:{clr};">{arrow} {_esc(_pct_text(pct))}</span>
          </div>
          <div class="tile-name">{_esc(it['name'])}</div>
          <div class="tile-price">{_esc(it['price'])}</div>
          <div class="tile-spark">{spark}</div>
        </div>
        """

    css = """
      body {
        background: #070709;
        color: #FAFAFA;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        padding: 48px 54px 40px 54px;
        display: flex;
        flex-direction: column;
        position: relative;
      }
      .glow {
        position: absolute;
        top: -180px;
        right: -120px;
        width: 620px;
        height: 620px;
        background: radial-gradient(circle, rgba(212,175,55,0.14) 0%, rgba(212,175,55,0) 68%);
        pointer-events: none;
      }
      .gold-rule {
        height: 2px;
        background: linear-gradient(90deg, #D4AF37 0%, rgba(212,175,55,0.18) 100%);
        margin-bottom: 24px;
      }
      .header {
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        margin-bottom: 30px;
      }
      .brand-kicker {
        display: flex;
        align-items: center;
        gap: 12px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 16px;
        letter-spacing: 0.18em;
        color: #D4AF37;
        margin-bottom: 10px;
      }
      .brand-kicker img { width: 28px; height: 28px; border-radius: 50%; border: 1px solid rgba(212,175,55,0.5); }
      .title {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 52px;
        font-weight: 700;
        letter-spacing: -0.025em;
        line-height: 1.05;
      }
      .ts-pill {
        font-family: 'JetBrains Mono', monospace;
        font-size: 16px;
        color: #D4AF37;
        border: 1px solid rgba(212,175,55,0.45);
        background: rgba(212,175,55,0.08);
        padding: 10px 18px;
        letter-spacing: 0.08em;
      }
      .bento {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 20px;
        flex: 1;
        margin-bottom: 24px;
      }
      .tile {
        background: linear-gradient(180deg, rgba(24,24,28,0.92) 0%, rgba(14,14,17,0.96) 100%);
        border: 1px solid rgba(255,255,255,0.11);
        padding: 26px 28px 18px 28px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        position: relative;
      }
      .tile::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 2px;
        background: linear-gradient(90deg, rgba(212,175,55,0.75) 0%, rgba(255,255,255,0.05) 100%);
      }
      .tile-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 6px;
      }
      .tile-code {
        font-family: 'JetBrains Mono', monospace;
        font-size: 15px;
        letter-spacing: 0.16em;
        color: #D4AF37;
        font-weight: 600;
      }
      .tile-pct {
        font-family: 'JetBrains Mono', monospace;
        font-size: 20px;
        font-weight: 700;
      }
      .tile-name {
        font-size: 23px;
        font-weight: 600;
        color: #A1A1AA;
        margin-bottom: 6px;
      }
      .tile-price {
        font-family: 'JetBrains Mono', monospace;
        font-size: 42px;
        font-weight: 700;
        letter-spacing: -0.03em;
        color: #FFFFFF;
        margin-bottom: 10px;
      }
      .tile-spark {
        margin-top: auto;
      }
      .footer {
        padding-top: 18px;
        border-top: 1px solid rgba(255,255,255,0.12);
        display: flex;
        justify-content: space-between;
        font-family: 'JetBrains Mono', monospace;
        font-size: 15px;
        letter-spacing: 0.12em;
        color: #71717A;
      }
      .footer strong { color: #D4AF37; }
    """
    html_body = f"""
      <div class="glow"></div>
      <div class="gold-rule"></div>
      <div class="header">
        <div>
          <div class="brand-kicker"><img src="{logo_uri}" alt="">GÜNDEM ANALİZİ · FİNANS TERMİNALİ</div>
          <div class="title">Canlı Piyasa Monitörü</div>
        </div>
        <div class="ts-pill">TSİ {_esc(updated)}</div>
      </div>
      <div class="bento">
        {''.join(_tile(rows[i], i) for i in range(6))}
      </div>
      <div class="footer">
        <span>SERBEST PİYASA VERİLERİ · YATIRIM TAVSİYESİ DEĞİLDİR</span>
        <span><strong>GÜNDEM ANALİZİ</strong></span>
      </div>
    """
    return _wrap_doc(css, html_body)


# ==============================================================================
# KONSEPT C — SWİSS BROADCAST / MODERN TV HABER
# ==============================================================================

def build_concept_c_news(article: dict, photo_uri: str, logo_uri: str) -> str:
    cat = _esc(sms._tr_upper(article.get("effective_category") or "EKONOMİ"))
    title = _esc(article.get("clean_title") or article.get("title") or "")
    summary = _esc(article.get("card_summary") or article.get("summary") or "")
    date_tr = datetime.now(TR_TZ).strftime("%d.%m.%Y")

    css = """
      body {
        background: #FFFFFF;
        color: #0B1120;
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
        display: flex;
        flex-direction: column;
      }
      .photo-wrap {
        width: 100%;
        height: 700px;
        position: relative;
        overflow: hidden;
        background: #0B1120;
      }
      .photo-wrap img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        object-position: center 22%;
        display: block;
      }
      .top-bar {
        position: absolute;
        top: 34px;
        left: 48px;
        right: 48px;
        display: flex;
        justify-content: space-between;
        align-items: center;
      }
      .brand-chip {
        display: inline-flex;
        align-items: center;
        gap: 12px;
        background: rgba(11,17,32,0.88);
        color: #FFFFFF;
        padding: 10px 20px;
        font-size: 18px;
        font-weight: 800;
        letter-spacing: 0.14em;
      }
      .brand-chip img { width: 28px; height: 28px; border-radius: 50%; }
      .date-chip {
        background: rgba(255,255,255,0.92);
        color: #0B1120;
        padding: 9px 16px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 16px;
        font-weight: 700;
      }
      .cat-ribbon {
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
      }
      .body-panel {
        flex: 1;
        padding: 42px 56px 36px 56px;
        display: flex;
        flex-direction: column;
        background: #FFFFFF;
      }
      .headline {
        font-size: 52px;
        font-weight: 800;
        line-height: 1.13;
        letter-spacing: -0.025em;
        color: #0B1120;
        margin-bottom: 24px;
      }
      .divider {
        width: 100%;
        height: 2px;
        background: #E2E8F0;
        position: relative;
        margin-bottom: 24px;
      }
      .divider::before {
        content: "";
        position: absolute;
        left: 0; top: 0;
        width: 110px;
        height: 2px;
        background: #D90429;
      }
      .summary {
        font-size: 31px;
        line-height: 1.48;
        font-weight: 500;
        color: #334155;
      }
      .footer {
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
      }
      .footer strong { color: #0B1120; font-weight: 800; }
      .live-mark { color: #D90429; font-weight: 800; }
    """
    html_body = f"""
      <div class="photo-wrap">
        <img src="{photo_uri}" alt="">
        <div class="top-bar">
          <div class="brand-chip"><img src="{logo_uri}" alt="">GÜNDEM ANALİZİ</div>
          <div class="date-chip">{_esc(date_tr)}</div>
        </div>
        <div class="cat-ribbon">{cat}</div>
      </div>
      <div class="body-panel">
        <h1 class="headline">{title}</h1>
        <div class="divider"></div>
        <p class="summary">{summary}</p>
        <div class="footer">
          <span><strong>GÜNDEM ANALİZİ</strong> &nbsp;<span class="live-mark">/</span>&nbsp; HABER MERKEZİ</span>
          <span>DOĞRU HABER · TARAFSIZ ANALİZ</span>
        </div>
      </div>
    """
    return _wrap_doc(css, html_body)


def build_concept_c_market(updated: str, rows: List[dict], logo_uri: str) -> str:
    top_cards = [rows[0], rows[1], rows[2]]      # Dolar, Euro, Gram Altın
    bot_cards = [rows[3], rows[4], rows[5]]      # Çeyrek, BIST 100, Bitcoin
    tags = ["USD / TL", "EUR / TL", "GRAM ALTIN", "ÇEYREK ALTIN", "BIST 100", "BİTCOİN"]

    def _card(it: dict, label: str, idx: int, dark: bool = False) -> str:
        pct = float(it.get("pct") or 0.0)
        up = pct > 0.001
        dn = pct < -0.001
        clr = "#16A34A" if up else ("#D90429" if dn else "#64748B")
        if dark and up:
            clr = "#15803D"
        if dark and dn:
            clr = "#B91C1C"
        arrow = "▲" if up else ("▼" if dn else "•")
        spark = _sparkline_svg(pct, clr, f"sw_sp_{idx}", width=260, height=56)
        cls = "sw-card dark" if dark else "sw-card"
        price_display = _esc(it['price']).replace(" Puan", "")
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
      .sw-card.dark {
        background: #FFFFFF;
        border-top: 4px solid #D90429;
      }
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
    html_body = f"""
      <div class="header-band">
        <div>
          <div class="h-eyebrow"><img src="{logo_uri}" alt="">GÜNDEM ANALİZİ · EKONOMİ YAYINI</div>
          <div class="h-title">PİYASA GÖSTERGELERİ</div>
        </div>
        <div class="h-time">CANLI · TSİ {_esc(updated)}</div>
      </div>
      <div class="grid-3">
        {_card(top_cards[0], tags[0], 0, dark=True)}
        {_card(top_cards[1], tags[1], 1, dark=True)}
        {_card(top_cards[2], tags[2], 2, dark=True)}
      </div>
      <div class="grid-3">
        {_card(bot_cards[0], tags[3], 3, dark=False)}
        {_card(bot_cards[1], tags[4], 4, dark=False)}
        {_card(bot_cards[2], tags[5], 5, dark=False)}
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
    return _wrap_doc(css, html_body)


def render_all_concepts() -> dict:
    os.makedirs(CONCEPTS_DIR, exist_ok=True)
    os.makedirs(ARTIFACT_DIR, exist_ok=True)

    pack = sms.select_social_pack(count=4, include_archive_fallback=True)
    if not pack:
        raise RuntimeError("Canlı siteden örnek haber alınamadı.")

    # Emeklilik / ekonomi cüzdan haberini özellikle öne seç (varsa)
    sample_art = next((a for a in pack if "emekli" in sms._tr_lower(a.get("title", ""))), pack[0])
    updated, rows = sms._fetch_live_market_rows()

    photo_uri = _to_data_uri(sample_art["local_photo"], "image/jpeg")
    logo_uri = _to_data_uri(os.path.join(BASE_DIR, "assets", "logo-128.png"), "image/png")

    jobs: List[Tuple[str, str]] = [
        ("konsept_A_haber.png", build_concept_a_news(sample_art, photo_uri, logo_uri)),
        ("konsept_A_piyasa.png", build_concept_a_market(updated, rows, logo_uri)),
        ("konsept_B_haber.png", build_concept_b_news(sample_art, photo_uri, logo_uri)),
        ("konsept_B_piyasa.png", build_concept_b_market(updated, rows, logo_uri)),
        ("konsept_C_haber.png", build_concept_c_news(sample_art, photo_uri, logo_uri)),
        ("konsept_C_piyasa.png", build_concept_c_market(updated, rows, logo_uri)),
    ]

    rendered = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        for fname, doc_html in jobs:
            out_path = os.path.join(CONCEPTS_DIR, fname)
            page.set_content(doc_html, wait_until="networkidle", timeout=30000)
            page.evaluate("() => document.fonts.ready")
            page.wait_for_timeout(350)
            page.screenshot(path=out_path, type="png")
            shutil.copy2(out_path, os.path.join(ARTIFACT_DIR, fname))
            rendered.append(out_path)
            print(f"✅ Üretildi: {out_path}")
        browser.close()

    return {
        "article_title": sample_art.get("clean_title") or sample_art.get("title"),
        "market_updated": updated,
        "files": rendered,
    }


if __name__ == "__main__":
    res = render_all_concepts()
    print("CONCEPTS_DONE:", json.dumps(res, ensure_ascii=False))
