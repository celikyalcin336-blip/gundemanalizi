# -*- coding: utf-8 -*-
"""
Gündem Analizi Canlı Piyasa Motoru (Harem Altın + Kripto + Küresel Endeksler + 25 Varlık pSEO Kataloğu)

Özellikler:
- Harem Altın canlı Socket.IO (EIO=4) WebSocket anlık fiyat çekimi (ekstra paket gerektirmez).
- 16 Altın ürünü, 8 Kıymetli Maden, 13 Döviz kuru, 6 Parite doğrudan Harem Altın referansıyla.
- Kripto paralar (Binance Vision + CoinGecko yedeği) ve Küresel Endeksler (Yahoo Finance v8).
- 30 sn arka plan yenileme + PostgreSQL/SQLite kalıcı önbellek (soğuk başlangıçta sahte veri göstermez).
- 25 tekil pSEO varlık sayfası için zengin katalog, dönüşüm tabloları, teknik özellikler ve SSS.
"""

from __future__ import annotations

import base64
import concurrent.futures
import json
import os
import re
import socket
import ssl
import struct
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests

_TR_TZ = timezone(timedelta(hours=3))
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_LOCK = threading.Lock()
_LAST_DB_SAVE_TS = 0.0
_INDICES_CACHE: Dict[str, Any] = {"ts": 0.0, "data": []}
_YAHOO_CACHE: Dict[str, Any] = {"ts": 0.0, "indices": [], "commodities": [], "stocks": []}
_CRYPTO_CACHE: Dict[str, Any] = {"ts": 0.0, "data": []}
_HISTORY_CACHE: Dict[str, Any] = {
    "intraday": {"ts": 0.0, "ttl": 300, "series": {}},
    "hourly": {"ts": 0.0, "ttl": 900, "series": {}},
    "daily": {"ts": 0.0, "ttl": 21600, "series": {}},
    "weekly": {"ts": 0.0, "ttl": 21600, "series": {}},
}
_DAILY_HISTORY_DB_KEY = "market_daily_history_json"


def fmt_tr(val: Any, decimals: int = 2) -> str:
    """Sayıyı Türkçe biçimde (binlik nokta, ondalık virgül) biçimlendirir."""
    try:
        num = float(val)
    except (TypeError, ValueError):
        return "-"
    if decimals <= 0:
        return f"{round(num):,}".replace(",", ".")
    formatted = f"{num:,.{decimals}f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def _to_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("$", "").replace("%", "").replace("TL", "").strip()
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return default


def _now_tr() -> datetime:
    return datetime.now(_TR_TZ)


def fetch_harem_altin_snapshot(timeout: float = 6.0) -> Optional[Dict[str, Any]]:
    """
    wss://hrmsocketonly.haremaltin.com:443/socket.io/?EIO=4&transport=websocket
    üzerinden tek atışta (snapshot) tüm Harem Altın canlı verisini çeker.
    """
    host = "hrmsocketonly.haremaltin.com"
    path = "/socket.io/?EIO=4&transport=websocket"
    ssock = None
    try:
        ctx = ssl.create_default_context()
        raw_sock = socket.create_connection((host, 443), timeout=timeout)
        ssock = ctx.wrap_socket(raw_sock, server_hostname=host)
        ssock.settimeout(timeout)

        ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {ws_key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n"
            f"Origin: https://www.haremaltin.com\r\n"
            f"User-Agent: {_UA}\r\n\r\n"
        )
        ssock.sendall(req.encode("ascii"))

        resp = bytearray()
        while b"\r\n\r\n" not in resp:
            chunk = ssock.recv(4096)
            if not chunk:
                return None
            resp.extend(chunk)
            if len(resp) > 32768:
                return None

        sep_idx = resp.find(b"\r\n\r\n")
        head = bytes(resp[:sep_idx])
        if b"101" not in head.splitlines()[0]:
            return None
        buf = bytearray(resp[sep_idx + 4 :])

        def _send_frame(payload_bytes: bytes, opcode: int = 0x1) -> None:
            mask = os.urandom(4)
            frame = bytearray([0x80 | opcode])
            n = len(payload_bytes)
            if n < 126:
                frame.append(0x80 | n)
            elif n < 65536:
                frame.append(0x80 | 126)
                frame.extend(struct.pack("!H", n))
            else:
                frame.append(0x80 | 127)
                frame.extend(struct.pack("!Q", n))
            frame.extend(mask)
            frame.extend(bytes(b ^ mask[i % 4] for i, b in enumerate(payload_bytes)))
            ssock.sendall(bytes(frame))

        def _recv_exact(n: int) -> bytes:
            while len(buf) < n:
                chunk = ssock.recv(65536)
                if not chunk:
                    raise EOFError("WebSocket closed")
                buf.extend(chunk)
            out = bytes(buf[:n])
            del buf[:n]
            return out

        def _read_message() -> Optional[tuple]:
            msg_buf = bytearray()
            msg_opcode = None
            for _ in range(32):
                b1, b2 = _recv_exact(2)
                fin = bool(b1 & 0x80)
                opcode = b1 & 0x0F
                masked = bool(b2 & 0x80)
                length = b2 & 0x7F
                if length == 126:
                    length = struct.unpack("!H", _recv_exact(2))[0]
                elif length == 127:
                    length = struct.unpack("!Q", _recv_exact(8))[0]
                if length > 2_000_000:
                    return None
                mask_key = _recv_exact(4) if masked else b""
                payload = _recv_exact(length)
                if masked:
                    payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))

                if opcode == 0x9:  # ping -> pong
                    _send_frame(payload, opcode=0xA)
                    continue
                if opcode == 0x8:  # close
                    return (0x8, b"")
                if opcode != 0x0:
                    msg_opcode = opcode
                msg_buf.extend(payload)
                if fin:
                    return (msg_opcode or opcode, bytes(msg_buf))
            return None

        deadline = time.time() + timeout
        for _ in range(12):
            if time.time() > deadline:
                break
            msg = _read_message()
            if not msg:
                break
            op, payload = msg
            if op == 0x8:
                break
            if op != 0x1:
                continue
            txt = payload.decode("utf-8", errors="ignore")
            if txt.startswith("0{"):
                _send_frame(b"40", opcode=0x1)
            elif txt == "2":
                _send_frame(b"3", opcode=0x1)
            elif txt.startswith("42["):
                try:
                    ev = json.loads(txt[2:])
                except Exception:
                    continue
                if isinstance(ev, list) and len(ev) >= 2 and ev[0] == "price_changed":
                    body = ev[1] if isinstance(ev[1], dict) else {}
                    data = body.get("data") if isinstance(body.get("data"), dict) else body
                    if isinstance(data, dict) and ("KULCEALTIN" in data or "USDTRY" in data):
                        return {"meta": body.get("meta") or {}, "data": data}
        return None
    except Exception:
        return None
    finally:
        if ssock is not None:
            try:
                ssock.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Harem Altın Sembol Tanımları
# ---------------------------------------------------------------------------
_GOLD_DEFS = [
    ("KULCEALTIN", "Gram Altın (24 Ayar)", "Gram Altın", "TL", 2, "/altin-fiyatlari/gram-altin"),
    ("ALTIN", "Has Altın (999)", "Has Altın", "TL", 2, "/altin-fiyatlari/has-altin"),
    ("AYAR22", "22 Ayar Bilezik", "22 Ayar", "TL", 2, "/altin-fiyatlari/22-ayar-bilezik"),
    ("CEYREK_YENI", "Yeni Çeyrek Altın", "Çeyrek (Yeni)", "TL", 0, "/altin-fiyatlari/ceyrek-altin"),
    ("CEYREK_ESKI", "Eski Çeyrek Altın", "Çeyrek (Eski)", "TL", 0, "/altin-fiyatlari/ceyrek-altin"),
    ("YARIM_YENI", "Yeni Yarım Altın", "Yarım (Yeni)", "TL", 0, "/altin-fiyatlari/yarim-altin"),
    ("YARIM_ESKI", "Eski Yarım Altın", "Yarım (Eski)", "TL", 0, "/altin-fiyatlari/yarim-altin"),
    ("TEK_YENI", "Yeni Tam (Ziynet) Altın", "Tam (Yeni)", "TL", 0, "/altin-fiyatlari/tam-altin"),
    ("TEK_ESKI", "Eski Tam (Ziynet) Altın", "Tam (Eski)", "TL", 0, "/altin-fiyatlari/tam-altin"),
    ("ATA_YENI", "Yeni Ata (Cumhuriyet) Altını", "Cumhuriyet (Yeni)", "TL", 0, "/altin-fiyatlari/cumhuriyet-altini"),
    ("ATA_ESKI", "Eski Ata Altını", "Cumhuriyet (Eski)", "TL", 0, "/altin-fiyatlari/cumhuriyet-altini"),
    ("ATA5_YENI", "Yeni Ata 5'li (Beşli)", "Ata 5'li", "TL", 0, "/altin-fiyatlari/ata-5li"),
    ("GREMESE_YENI", "Yeni Gremse Altın", "Gremse (Yeni)", "TL", 0, "/altin-fiyatlari/gremse-altin"),
    ("GREMESE_ESKI", "Eski Gremse Altın", "Gremse (Eski)", "TL", 0, "/altin-fiyatlari/gremse-altin"),
    ("AYAR14", "14 Ayar Altın", "14 Ayar", "TL", 2, "/altin-fiyatlari/14-ayar-altin"),
    ("ONS", "Ons Altın (XAU/USD)", "Ons Altın", "$", 1, "/altin-fiyatlari/ons-altin"),
]

_METALS_DEFS = [
    ("GUMUSTRY", "Gram Gümüş (TL)", "Gümüş TL", "TL", 2, "/altin-fiyatlari/gram-gumus"),
    ("XAGUSD", "Gümüş Ons (XAG/USD)", "Gümüş Ons", "$", 2, ""),
    ("GUMUSUSD", "Gümüş (USD/KG)", "Gümüş USD", "$", 2, ""),
    ("XAUXAG", "Altın / Gümüş Rasyosu", "XAU/XAG", "", 2, ""),
    ("XPTUSD", "Platin Ons (XPT/USD)", "Platin Ons", "$", 2, ""),
    ("XPDUSD", "Paladyum Ons (XPD/USD)", "Paladyum Ons", "$", 2, ""),
    ("USDKG", "Altın (USD/KG)", "Altın USD/KG", "$", 0, ""),
    ("EURKG", "Altın (EUR/KG)", "Altın EUR/KG", "€", 0, ""),
]

_FX_DEFS = [
    ("USDTRY", "Amerikan Doları", "USD/TRY", "💵", "TL", 2, "/doviz-kurlari/dolar"),
    ("EURTRY", "Euro", "EUR/TRY", "💶", "TL", 2, "/doviz-kurlari/euro"),
    ("GBPTRY", "İngiliz Sterlini", "GBP/TRY", "💷", "TL", 2, "/doviz-kurlari/sterlin"),
    ("CHFTRY", "İsviçre Frangı", "CHF/TRY", "🇨🇭", "TL", 2, "/doviz-kurlari/isvicre-frangi"),
    ("SARTRY", "Suudi Arabistan Riyali", "SAR/TRY", "🇸🇦", "TL", 3, "/doviz-kurlari/suudi-arabistan-riyali"),
    ("CADTRY", "Kanada Doları", "CAD/TRY", "🇨🇦", "TL", 2, "/doviz-kurlari/kanada-dolari"),
    ("AUDTRY", "Avustralya Doları", "AUD/TRY", "🇦🇺", "TL", 2, "/doviz-kurlari/avustralya-dolari"),
    ("JPYTRY", "Japon Yeni", "JPY/TRY", "🇯🇵", "TL", 4, "/doviz-kurlari/japon-yeni"),
    ("DKKTRY", "Danimarka Kronu", "DKK/TRY", "🇩🇰", "TL", 3, ""),
    ("NOKTRY", "Norveç Kronu", "NOK/TRY", "🇳🇴", "TL", 3, ""),
    ("SEKTRY", "İsveç Kronu", "SEK/TRY", "🇸🇪", "TL", 3, ""),
    ("KWDTRY", "Kuveyt Dinarı", "KWD/TRY", "🇰🇼", "TL", 2, ""),
    ("OMRTRY", "Umman Riyali", "OMR/TRY", "🇴🇲", "TL", 2, ""),
]

_PARITY_DEFS = [
    ("EURUSD", "EUR / USD Paritesi", "EUR/USD", "💱", "", 4, "/doviz-kurlari/eur-usd"),
    ("GBPUSD", "GBP / USD Paritesi", "GBP/USD", "💱", "", 4, ""),
    ("USDJPY", "USD / JPY Paritesi", "USD/JPY", "💱", "", 2, ""),
    ("USDCHF", "USD / CHF Paritesi", "USD/CHF", "💱", "", 4, ""),
    ("USDCAD", "USD / CAD Paritesi", "USD/CAD", "💱", "", 4, ""),
    ("AUDUSD", "AUD / USD Paritesi", "AUD/USD", "💱", "", 4, ""),
]


def _normalize_harem_item(
    raw: Dict[str, Any],
    code: str,
    name: str,
    short: str,
    unit: str,
    decimals: int,
    url: str = "",
    icon: str = "",
) -> Dict[str, Any]:
    alis = _to_float(raw.get("alis"))
    satis = _to_float(raw.get("satis"))
    kapanis = _to_float(raw.get("kapanis"))
    dusuk = _to_float(raw.get("dusuk"))
    yuksek = _to_float(raw.get("yuksek"))

    if kapanis > 0 and satis > 0:
        chg = round(((satis - kapanis) / kapanis) * 100.0, 2)
    else:
        chg = 0.0

    dir_info = raw.get("dir") if isinstance(raw.get("dir"), dict) else {}
    satis_dir = (dir_info.get("satis_dir") or "").lower()
    if chg > 0:
        direction = "up"
    elif chg < 0:
        direction = "down"
    else:
        direction = "down" if satis_dir == "down" else "up"

    spread = max(0.0, satis - alis) if (satis > 0 and alis > 0) else 0.0
    spread_pct = round((spread / alis) * 100.0, 2) if alis > 0 else 0.0

    # Küçük kurlarda (ör. 50.8160) tablo için hassasiyet koru
    tbl_dec = decimals
    if unit == "TL" and code in ("USDTRY", "EURTRY", "GBPTRY", "CHFTRY", "CADTRY", "AUDTRY"):
        tbl_dec = 4 if satis < 100 else 2

    return {
        "code": code,
        "name": name,
        "short": short,
        "icon": icon,
        "unit": unit,
        "url": url,
        "buy_num": round(alis, 4),
        "sell_num": round(satis, 4),
        "close_num": round(kapanis, 4),
        "low_num": round(dusuk, 4),
        "high_num": round(yuksek, 4),
        "spread_num": round(spread, 4),
        "buy": fmt_tr(alis, tbl_dec),
        "sell": fmt_tr(satis, tbl_dec),
        "price": fmt_tr(satis, decimals),
        "close": fmt_tr(kapanis, tbl_dec) if kapanis > 0 else "-",
        "low": fmt_tr(dusuk, tbl_dec) if dusuk > 0 else "-",
        "high": fmt_tr(yuksek, tbl_dec) if yuksek > 0 else "-",
        "spread": fmt_tr(spread, decimals if spread < 100 else 2),
        "spread_pct": spread_pct,
        "change": chg,
        "direction": direction,
        "time": str(raw.get("tarih") or ""),
    }


# ---------------------------------------------------------------------------
# Kripto (Binance Vision + CoinGecko Yedeği) ve Küresel Endeksler / Emtia / BIST (Yahoo v8)
# ---------------------------------------------------------------------------
_CRYPTO_META = [
    ("BTCUSDT", "BTC", "Bitcoin", "₿", "bitcoin", 0),
    ("ETHUSDT", "ETH", "Ethereum", "♦", "ethereum", 2),
    ("BNBUSDT", "BNB", "BNB", "◈", "binancecoin", 2),
    ("SOLUSDT", "SOL", "Solana", "◎", "solana", 2),
    ("XRPUSDT", "XRP", "Ripple (XRP)", "✕", "ripple", 4),
    ("DOGEUSDT", "DOGE", "Dogecoin", "Ð", "dogecoin", 4),
    ("ADAUSDT", "ADA", "Cardano", "₳", "cardano", 4),
    ("AVAXUSDT", "AVAX", "Avalanche", "▲", "avalanche-2", 2),
    ("TRXUSDT", "TRX", "TRON", "◈", "tron", 4),
    ("LINKUSDT", "LINK", "Chainlink", "⬡", "chainlink", 2),
]

_CRYPTO_URLS = {
    "BTC": "/piyasalar/bitcoin",
    "ETH": "/piyasalar/ethereum",
    "BNB": "/piyasalar/bnb",
    "SOL": "/piyasalar/solana",
    "XRP": "/piyasalar/ripple-xrp",
    "DOGE": "/piyasalar/dogecoin",
    "ADA": "/piyasalar/cardano",
    "AVAX": "/piyasalar/avalanche",
    "TRX": "/piyasalar/tron",
    "LINK": "/piyasalar/chainlink",
}


def fetch_crypto_rates(usd_try: float) -> List[Dict[str, Any]]:
    now = time.time()
    out: List[Dict[str, Any]] = []
    # 1. Binance Vision (Global erişilebilir)
    try:
        syms = json.dumps([m[0] for m in _CRYPTO_META], separators=(",", ":"))
        url = f"https://data-api.binance.vision/api/v3/ticker/24hr?symbols={syms}"
        r = requests.get(url, headers={"User-Agent": _UA}, timeout=5)
        if r.status_code == 200:
            rows_map = {x.get("symbol"): x for x in r.json() if isinstance(x, dict)}
            for bsym, code, name, icon, _cg_id, dec in _CRYPTO_META:
                item = rows_map.get(bsym)
                if not item:
                    continue
                p_usd = _to_float(item.get("lastPrice"))
                chg = round(_to_float(item.get("priceChangePercent")), 2)
                hi = _to_float(item.get("highPrice"))
                lo = _to_float(item.get("lowPrice"))
                p_try = p_usd * usd_try if usd_try > 0 else 0.0
                out.append({
                    "code": code,
                    "symbol": f"{code}/USD",
                    "name": name,
                    "icon": icon,
                    "url": _CRYPTO_URLS.get(code, ""),
                    "unit": "$",
                    "price_usd_num": p_usd,
                    "price_try_num": p_try,
                    "price_usd": "$" + fmt_tr(p_usd, dec),
                    "price_try": fmt_tr(p_try, 0 if p_try >= 100 else 2) + " TL",
                    "high": "$" + fmt_tr(hi, dec),
                    "low": "$" + fmt_tr(lo, dec),
                    "change": chg,
                    "direction": "up" if chg >= 0 else "down",
                })
            if len(out) >= 3:
                _CRYPTO_CACHE["ts"] = now
                _CRYPTO_CACHE["data"] = out
                return out
    except Exception:
        pass

    # 2. Yedek: CoinGecko
    try:
        ids = ",".join(m[4] for m in _CRYPTO_META)
        url = (
            f"https://api.coingecko.com/api/v3/simple/price?"
            f"ids={ids}&vs_currencies=usd,try&include_24hr_change=true"
        )
        r = requests.get(url, headers={"User-Agent": _UA}, timeout=5)
        if r.status_code == 200:
            cg = r.json()
            for _bsym, code, name, icon, cg_id, dec in _CRYPTO_META:
                d = cg.get(cg_id) or {}
                p_usd = _to_float(d.get("usd"))
                if p_usd <= 0:
                    continue
                p_try = _to_float(d.get("try")) or (p_usd * usd_try)
                chg = round(_to_float(d.get("usd_24h_change")), 2)
                out.append({
                    "code": code,
                    "symbol": f"{code}/USD",
                    "name": name,
                    "icon": icon,
                    "url": _CRYPTO_URLS.get(code, ""),
                    "unit": "$",
                    "price_usd_num": p_usd,
                    "price_try_num": p_try,
                    "price_usd": "$" + fmt_tr(p_usd, dec),
                    "price_try": fmt_tr(p_try, 0 if p_try >= 100 else 2) + " TL",
                    "high": "-",
                    "low": "-",
                    "change": chg,
                    "direction": "up" if chg >= 0 else "down",
                })
            if out:
                _CRYPTO_CACHE["ts"] = now
                _CRYPTO_CACHE["data"] = out
                return out
    except Exception:
        pass

    return list(_CRYPTO_CACHE.get("data") or [])


_INDEX_DEFS = [
    ("XU100.IS", "BIST100", "BIST 100 Endeksi", "📈", "Puan", 2, "/piyasalar/bist-100"),
    ("XU030.IS", "BIST30", "BIST 30 Endeksi", "📈", "Puan", 2, "/piyasalar/bist-30"),
    ("^GSPC", "SP500", "S&P 500 (ABD)", "🏛️", "Puan", 2, "/piyasalar/sp-500"),
    ("^IXIC", "NASDAQ", "NASDAQ Composite", "🏛️", "Puan", 2, "/piyasalar/nasdaq"),
    ("^GDAXI", "DAX", "DAX (Almanya)", "🏛️", "Puan", 2, "/piyasalar/dax"),
    ("DX-Y.NYB", "DXY", "Dolar Endeksi (DXY)", "🌐", "", 2, "/piyasalar/dolar-endeksi"),
]

_COMMODITY_DEFS = [
    ("BZ=F", "BRENT", "Brent Petrol (Varil)", "🛢️", "$", 2, "/piyasalar/brent-petrol"),
    ("CL=F", "WTI", "Ham Petrol (WTI)", "🛢️", "$", 2, "/piyasalar/ham-petrol"),
    ("HG=F", "COPPER", "Bakır (Vadeli)", "🧱", "$", 2, "/piyasalar/bakir"),
    ("NG=F", "NATGAS", "Doğalgaz (Vadeli)", "🔥", "$", 2, "/piyasalar/dogalgaz"),
]

_BIST_STOCK_DEFS = [
    ("THYAO.IS", "THYAO", "Türk Hava Yolları", "✈️", "TL", 2, "/piyasalar/thyao"),
    ("ASELS.IS", "ASELS", "Aselsan", "🛡️", "TL", 2, "/piyasalar/asels"),
    ("GARAN.IS", "GARAN", "Garanti BBVA", "🏦", "TL", 2, "/piyasalar/garan"),
    ("AKBNK.IS", "AKBNK", "Akbank", "🏦", "TL", 2, "/piyasalar/akbnk"),
    ("ISCTR.IS", "ISCTR", "İş Bankası (C)", "🏦", "TL", 2, "/piyasalar/isctr"),
    ("EREGL.IS", "EREGL", "Ereğli Demir Çelik", "🏭", "TL", 2, "/piyasalar/eregl"),
    ("TUPRS.IS", "TUPRS", "Tüpraş", "⛽", "TL", 2, "/piyasalar/tuprs"),
    ("KCHOL.IS", "KCHOL", "Koç Holding", "🏢", "TL", 2, "/piyasalar/kchol"),
    ("BIMAS.IS", "BIMAS", "BİM Mağazalar", "🛒", "TL", 2, "/piyasalar/bimas"),
    ("SAHOL.IS", "SAHOL", "Sabancı Holding", "🏢", "TL", 2, "/piyasalar/sahol"),
    ("SISE.IS", "SISE", "Şişecam", "🏭", "TL", 2, "/piyasalar/sise"),
    ("FROTO.IS", "FROTO", "Ford Otosan", "🚗", "TL", 2, "/piyasalar/froto"),
]


def _fetch_single_yahoo_quote(defn: tuple) -> Optional[Dict[str, Any]]:
    ysym, code, name, icon, unit, dec, url = defn
    try:
        api = f"https://query1.finance.yahoo.com/v8/finance/chart/{ysym}?interval=1d&range=5d"
        r = requests.get(api, headers={"User-Agent": _UA}, timeout=4)
        if r.status_code != 200:
            return None
        meta = ((r.json().get("chart") or {}).get("result") or [{}])[0].get("meta") or {}
        price = _to_float(meta.get("regularMarketPrice"))
        prev = _to_float(meta.get("chartPreviousClose") or meta.get("previousClose"))
        if price <= 0:
            return None
        chg = round(((price - prev) / prev) * 100.0, 2) if prev > 0 else 0.0
        day_hi = _to_float(meta.get("regularMarketDayHigh"))
        day_lo = _to_float(meta.get("regularMarketDayLow"))
        return {
            "code": code,
            "name": name,
            "icon": icon,
            "unit": unit,
            "url": url,
            "price_num": round(price, dec),
            "price": (f"${fmt_tr(price, dec)}" if unit == "$" else fmt_tr(price, dec)),
            "prev": (f"${fmt_tr(prev, dec)}" if (prev > 0 and unit == "$") else (fmt_tr(prev, dec) if prev > 0 else "-")),
            "high": (f"${fmt_tr(day_hi, dec)}" if (day_hi > 0 and unit == "$") else (fmt_tr(day_hi, dec) if day_hi > 0 else "-")),
            "low": (f"${fmt_tr(day_lo, dec)}" if (day_lo > 0 and unit == "$") else (fmt_tr(day_lo, dec) if day_lo > 0 else "-")),
            "change": chg,
            "direction": "up" if chg >= 0 else "down",
        }
    except Exception:
        return None


def fetch_yahoo_bundle(force: bool = False) -> Dict[str, List[Dict[str, Any]]]:
    now = time.time()
    if not force and _YAHOO_CACHE["indices"] and (now - float(_YAHOO_CACHE["ts"])) < 300:
        return {
            "indices": list(_YAHOO_CACHE["indices"]),
            "commodities": list(_YAHOO_CACHE["commodities"]),
            "stocks": list(_YAHOO_CACHE["stocks"]),
        }

    all_defs = (
        [("indices", d) for d in _INDEX_DEFS]
        + [("commodities", d) for d in _COMMODITY_DEFS]
        + [("stocks", d) for d in _BIST_STOCK_DEFS]
    )
    grouped: Dict[str, List[Dict[str, Any]]] = {"indices": [], "commodities": [], "stocks": []}
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            results = list(ex.map(lambda pair: (pair[0], _fetch_single_yahoo_quote(pair[1])), all_defs))
        for grp, item in results:
            if item:
                grouped[grp].append(item)
    except Exception:
        pass

    if any(grouped.values()):
        _YAHOO_CACHE["ts"] = now
        for grp in ("indices", "commodities", "stocks"):
            if grouped[grp]:
                _YAHOO_CACHE[grp] = grouped[grp]
            else:
                grouped[grp] = list(_YAHOO_CACHE.get(grp) or [])
        _INDICES_CACHE["ts"] = now
        _INDICES_CACHE["data"] = list(_YAHOO_CACHE["indices"])
        return grouped

    return {
        "indices": list(_YAHOO_CACHE.get("indices") or _INDICES_CACHE.get("data") or []),
        "commodities": list(_YAHOO_CACHE.get("commodities") or []),
        "stocks": list(_YAHOO_CACHE.get("stocks") or []),
    }


def fetch_global_indices(force: bool = False) -> List[Dict[str, Any]]:
    return fetch_yahoo_bundle(force=force)["indices"]


# ---------------------------------------------------------------------------
# Birleştirilmiş Piyasa Önbelleği + Kalıcı DB Yedeği
# ---------------------------------------------------------------------------
DEFAULT_MARKET_RATES = [
    {"key": "altin", "name": "Gram Altın", "symbol": "GRAM / TL", "icon": "🪙", "price": "6.184,38", "buy": "6.113,65", "sell": "6.184,38", "unit": "TL", "change": 2.08, "direction": "up"},
    {"key": "dolar", "name": "Dolar", "symbol": "USD/TRY", "icon": "💵", "price": "50,82", "buy": "50,81", "sell": "50,82", "unit": "TL", "change": 0.04, "direction": "up"},
    {"key": "euro", "name": "Euro", "symbol": "EUR/TRY", "icon": "💶", "price": "55,42", "buy": "55,30", "sell": "55,42", "unit": "TL", "change": -0.37, "direction": "down"},
    {"key": "btc", "name": "Bitcoin", "symbol": "BTC/USD", "icon": "₿", "price": "$60.047", "buy": "$60.047", "sell": "$60.047", "unit": "", "change": 1.36, "direction": "up"},
]

MARKET_CACHE: Dict[str, Any] = {
    "ts": 0.0,
    "data": {
        "ok": True,
        "source": "Serbest Piyasa",
        "updated_at": "Canlı",
        "updated_date": "",
        "market_time": "",
        "rates": DEFAULT_MARKET_RATES,
        "hero_cards": [],
        "gold": [],
        "metals": [],
        "fx": [],
        "parities": [],
        "commodities": [],
        "crypto": [],
        "indices": [],
        "stocks": [],
    },
}


def init_market_cache_from_db() -> bool:
    """Soğuk başlangıçta veritabanındaki son piyasa verisini RAM'e yükler."""
    try:
        import database
        saved = database.get_setting("harem_market_cache_json", "")
        if saved and "harem" not in saved.lower():
            parsed = json.loads(saved)
            if isinstance(parsed, dict) and parsed.get("gold") and parsed.get("rates"):
                parsed.setdefault("commodities", [])
                parsed.setdefault("stocks", [])
                with _LOCK:
                    MARKET_CACHE["data"] = parsed
                    MARKET_CACHE["ts"] = time.time() - 25.0
                return True
    except Exception:
        pass
    return False


def build_market_payload(harem_raw: Dict[str, Any]) -> Dict[str, Any]:
    data = harem_raw.get("data") or {}
    gold: List[Dict[str, Any]] = []
    for code, name, short, unit, dec, url in _GOLD_DEFS:
        if code in data:
            gold.append(_normalize_harem_item(data[code], code, name, short, unit, dec, url=url, icon="🪙"))

    metals: List[Dict[str, Any]] = []
    for code, name, short, unit, dec, url in _METALS_DEFS:
        if code in data:
            metals.append(_normalize_harem_item(data[code], code, name, short, unit, dec, url=url, icon="⚪"))

    fx: List[Dict[str, Any]] = []
    for code, name, short, icon, unit, dec, url in _FX_DEFS:
        if code in data:
            fx.append(_normalize_harem_item(data[code], code, name, short, unit, dec, url=url, icon=icon))

    parities: List[Dict[str, Any]] = []
    for code, name, short, icon, unit, dec, url in _PARITY_DEFS:
        if code in data:
            parities.append(_normalize_harem_item(data[code], code, name, short, unit, dec, url=url, icon=icon))

    by_code: Dict[str, Dict[str, Any]] = {
        item["code"]: item for item in (gold + metals + fx + parities)
    }

    usd_item = by_code.get("USDTRY")
    usd_try = usd_item["sell_num"] if usd_item and usd_item.get("sell_num") else 50.80
    crypto = fetch_crypto_rates(usd_try)
    yahoo_bundle = fetch_yahoo_bundle()
    indices = yahoo_bundle["indices"]
    commodities = yahoo_bundle["commodities"]
    stocks = yahoo_bundle["stocks"]

    gram_item = by_code.get("KULCEALTIN") or by_code.get("ALTIN") or {}
    eur_item = by_code.get("EURTRY") or {}
    btc_item = next((c for c in crypto if c.get("code") == "BTC"), None) or {}

    rates = [
        {
            "key": "altin",
            "name": "Gram Altın",
            "symbol": "GRAM / TL",
            "icon": "🪙",
            "price": gram_item.get("price") or DEFAULT_MARKET_RATES[0]["price"],
            "buy": gram_item.get("buy") or "",
            "sell": gram_item.get("sell") or gram_item.get("price") or "",
            "unit": "TL",
            "change": gram_item.get("change", 0.0),
            "direction": gram_item.get("direction", "up"),
        },
        {
            "key": "dolar",
            "name": "Dolar",
            "symbol": "USD/TRY",
            "icon": "💵",
            "price": usd_item.get("price") if usd_item else DEFAULT_MARKET_RATES[1]["price"],
            "buy": usd_item.get("buy") if usd_item else "",
            "sell": usd_item.get("sell") if usd_item else "",
            "unit": "TL",
            "change": usd_item.get("change", 0.0) if usd_item else 0.0,
            "direction": usd_item.get("direction", "up") if usd_item else "up",
        },
        {
            "key": "euro",
            "name": "Euro",
            "symbol": "EUR/TRY",
            "icon": "💶",
            "price": eur_item.get("price") or DEFAULT_MARKET_RATES[2]["price"],
            "buy": eur_item.get("buy") or "",
            "sell": eur_item.get("sell") or "",
            "unit": "TL",
            "change": eur_item.get("change", 0.0),
            "direction": eur_item.get("direction", "up"),
        },
        {
            "key": "btc",
            "name": "Bitcoin",
            "symbol": "BTC/USD",
            "icon": "₿",
            "price": btc_item.get("price_usd") or DEFAULT_MARKET_RATES[3]["price"],
            "buy": btc_item.get("price_usd") or "",
            "sell": btc_item.get("price_usd") or "",
            "unit": "",
            "change": btc_item.get("change", 0.0),
            "direction": btc_item.get("direction", "up"),
        },
    ]

    eur_item = by_code.get("EURTRY") or {}
    bist_item = next((x for x in indices if x.get("code") == "BIST100"), None) or {}

    hero_cards = [
        {"title": "Gram Altın", "sub": "24 Ayar · TL", "icon": "🪙", "url": "/altin-fiyatlari/gram-altin", "price": gram_item.get("sell") or "-", "buy": gram_item.get("buy") or "-", "buy_label": "Alış", "unit": "TL", "change": gram_item.get("change", 0.0), "direction": gram_item.get("direction", "up"), "low": gram_item.get("low", "-"), "high": gram_item.get("high", "-")},
        {"title": "Dolar", "sub": "USD / TRY", "icon": "💵", "url": "/doviz-kurlari/dolar", "price": usd_item.get("sell") if usd_item else "-", "buy": usd_item.get("buy") if usd_item else "-", "buy_label": "Alış", "unit": "TL", "change": usd_item.get("change", 0.0) if usd_item else 0.0, "direction": usd_item.get("direction", "up") if usd_item else "up", "low": usd_item.get("low", "-") if usd_item else "-", "high": usd_item.get("high", "-") if usd_item else "-"},
        {"title": "Euro", "sub": "EUR / TRY", "icon": "💶", "url": "/doviz-kurlari/euro", "price": eur_item.get("sell") or "-", "buy": eur_item.get("buy") or "-", "buy_label": "Alış", "unit": "TL", "change": eur_item.get("change", 0.0), "direction": eur_item.get("direction", "up"), "low": eur_item.get("low", "-"), "high": eur_item.get("high", "-")},
        {"title": "BIST 100", "sub": "Borsa İstanbul", "icon": "📈", "url": "/piyasalar/bist-100", "price": bist_item.get("price") or "-", "buy": bist_item.get("prev") or "-", "buy_label": "Kapanış", "unit": "Puan", "change": bist_item.get("change", 0.0), "direction": bist_item.get("direction", "up"), "low": bist_item.get("low", "-"), "high": bist_item.get("high", "-")},
        {"title": "Bitcoin", "sub": "BTC / USD", "icon": "₿", "url": "/piyasalar/bitcoin", "price": btc_item.get("price_usd") or "-", "buy": btc_item.get("price_try") or "-", "buy_label": "TL", "unit": "", "change": btc_item.get("change", 0.0), "direction": btc_item.get("direction", "up"), "low": btc_item.get("low", "-"), "high": btc_item.get("high", "-")},
    ]

    now_tr = _now_tr()
    return {
        "ok": True,
        "source": "Serbest Piyasa",
        "updated_at": now_tr.strftime("%H:%M:%S"),
        "updated_date": now_tr.strftime("%d.%m.%Y %H:%M"),
        "market_time": str((data.get("KULCEALTIN") or {}).get("tarih") or ""),
        "rates": rates,
        "hero_cards": hero_cards,
        "gold": gold,
        "metals": metals,
        "fx": fx,
        "parities": parities,
        "commodities": commodities,
        "crypto": crypto,
        "indices": indices,
        "stocks": stocks,
    }


def refresh_market_cache(force: bool = False) -> Dict[str, Any]:
    """Harem Altın canlı akışını, kripto ve küresel endeksleri çekip RAM ve DB önbelleğini günceller."""
    global _LAST_DB_SAVE_TS
    now = time.time()
    if not force and MARKET_CACHE.get("ts", 0.0) > 0 and (now - float(MARKET_CACHE["ts"])) < 25:
        return MARKET_CACHE["data"]

    harem = fetch_harem_altin_snapshot(timeout=6.0)
    if harem and harem.get("data"):
        payload = build_market_payload(harem)
        with _LOCK:
            MARKET_CACHE["data"] = payload
            MARKET_CACHE["ts"] = now
        if now - _LAST_DB_SAVE_TS >= 300:
            try:
                import database
                database.set_setting("harem_market_cache_json", json.dumps(payload, ensure_ascii=False))
                record_daily_snapshot(payload)
                _LAST_DB_SAVE_TS = now
            except Exception:
                pass
        return payload

    # Harem Altın anlık olarak erişilemezse sadece kripto + endeksleri tazele, Harem Altın verisini koru
    with _LOCK:
        cur = dict(MARKET_CACHE["data"])
    if not cur.get("gold"):
        init_market_cache_from_db()
        with _LOCK:
            cur = dict(MARKET_CACHE["data"])
    return cur


def get_market_cache() -> Dict[str, Any]:
    with _LOCK:
        return MARKET_CACHE["data"]


# ---------------------------------------------------------------------------
# 7 / 30 Günlük Fiyat Trendi + Günlük Kapanış Kaydı (Saf SVG Grafik Beslemesi)
# ---------------------------------------------------------------------------
_TR_MONTHS_SHORT = (
    "Oca", "Şub", "Mar", "Nis", "May", "Haz",
    "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara",
)
_HISTORY_YAHOO_SYMS = (
    "TRY=X", "EURTRY=X", "GBPTRY=X", "CHFTRY=X", "EURUSD=X",
    "GC=F", "SI=F", "BZ=F", "XU100.IS", "BTC-USD", "ETH-USD",
)
_SNAPSHOT_CODES = {
    "KULCEALTIN", "ALTIN", "AYAR22", "CEYREK_YENI", "YARIM_YENI", "TEK_YENI",
    "ATA_YENI", "GUMUSTRY", "ONS", "USDTRY", "EURTRY", "GBPTRY", "CHFTRY",
    "EURUSD", "BTC", "ETH", "BIST100", "BRENT",
}
_GOLD_TL_CODES = {
    "KULCEALTIN", "ALTIN", "AYAR22", "AYAR14", "CEYREK_YENI",
    "YARIM_YENI", "TEK_YENI", "ATA_YENI", "ATA5_YENI", "GREMESE_YENI",
}
_DIRECT_HISTORY_MAP = {
    "ONS": "GC=F",
    "XAGUSD": "SI=F",
    "USDTRY": "TRY=X",
    "EURTRY": "EURTRY=X",
    "GBPTRY": "GBPTRY=X",
    "CHFTRY": "CHFTRY=X",
    "EURUSD": "EURUSD=X",
    "BRENT": "BZ=F",
    "WTI": "CL=F",
    "COPPER": "HG=F",
    "NATGAS": "NG=F",
    "BIST100": "XU100.IS",
    "BIST30": "XU030.IS",
    "SP500": "^GSPC",
    "NASDAQ": "^IXIC",
    "DAX": "^GDAXI",
    "DXY": "DX-Y.NYB",
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "BNB": "BNB-USD",
    "SOL": "SOL-USD",
    "XRP": "XRP-USD",
    "DOGE": "DOGE-USD",
    "ADA": "ADA-USD",
    "AVAX": "AVAX-USD",
    "TRX": "TRX-USD",
    "LINK": "LINK-USD",
    "THYAO": "THYAO.IS",
    "ASELS": "ASELS.IS",
    "GARAN": "GARAN.IS",
    "AKBNK": "AKBNK.IS",
    "ISCTR": "ISCTR.IS",
    "EREGL": "EREGL.IS",
    "TUPRS": "TUPRS.IS",
    "KCHOL": "KCHOL.IS",
    "BIMAS": "BIMAS.IS",
    "SAHOL": "SAHOL.IS",
    "SISE": "SISE.IS",
    "FROTO": "FROTO.IS",
}
_CRYPTO_CODES_24_7 = {"BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "ADA", "AVAX", "TRX", "LINK"}


def record_daily_snapshot(payload: Dict[str, Any]) -> None:
    """Önemli varlıkların günlük referans değerlerini veritabanında son 60 gün olarak biriktirir."""
    try:
        import database
        day_str = _now_tr().strftime("%Y-%m-%d")
        raw = database.get_setting(_DAILY_HISTORY_DB_KEY, "")
        hist = json.loads(raw) if raw else {}
        if not isinstance(hist, dict):
            hist = {}

        snap: Dict[str, float] = {}
        for grp in ("gold", "metals", "fx", "parities", "commodities", "indices"):
            for it in (payload.get(grp) or []):
                c = it.get("code")
                if c in _SNAPSHOT_CODES:
                    v = _to_float(it.get("sell_num") if "sell_num" in it else it.get("price_num"))
                    if v > 0:
                        snap[c] = round(v, 4)
        for it in (payload.get("crypto") or []):
            c = it.get("code")
            if c in _SNAPSHOT_CODES:
                v = _to_float(it.get("price_usd_num"))
                if v > 0:
                    snap[c] = round(v, 4)

        if not snap:
            return
        hist[day_str] = snap
        keys_sorted = sorted(hist.keys())[-60:]
        trimmed = {k: hist[k] for k in keys_sorted}
        database.set_setting(_DAILY_HISTORY_DB_KEY, json.dumps(trimmed, ensure_ascii=False))
    except Exception:
        pass


def _load_db_history() -> Dict[str, Dict[str, float]]:
    try:
        import database
        raw = database.get_setting(_DAILY_HISTORY_DB_KEY, "")
        parsed = json.loads(raw) if raw else {}
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _fetch_single_yahoo_history(ysym: str, rng: str = "2y", interval: str = "1d") -> tuple:
    try:
        api = f"https://query1.finance.yahoo.com/v8/finance/chart/{ysym}?interval={interval}&range={rng}"
        r = requests.get(api, headers={"User-Agent": _UA}, timeout=6)
        if r.status_code != 200:
            return ysym, []
        res = ((r.json().get("chart") or {}).get("result") or [{}])[0]
        ts_list = res.get("timestamp") or []
        q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
        opens = q.get("open") or []
        highs = q.get("high") or []
        lows = q.get("low") or []
        closes = q.get("close") or []
        is_subday = interval in ("15m", "1h")
        by_key: Dict[str, Dict[str, Any]] = {}
        for i, ts_v in enumerate(ts_list):
            if ts_v is None or i >= len(closes) or closes[i] is None:
                continue
            c_v = float(closes[i])
            if c_v <= 0:
                continue
            o_raw = opens[i] if i < len(opens) else None
            h_raw = highs[i] if i < len(highs) else None
            l_raw = lows[i] if i < len(lows) else None
            o_v = float(o_raw) if (o_raw is not None and float(o_raw) > 0) else c_v
            h_v = float(h_raw) if (h_raw is not None and float(h_raw) > 0) else max(o_v, c_v)
            l_v = float(l_raw) if (l_raw is not None and float(l_raw) > 0) else min(o_v, c_v)
            h_v = max(h_v, o_v, c_v)
            l_v = min(l_v, o_v, c_v)

            dt = datetime.fromtimestamp(int(ts_v), tz=_TR_TZ)
            key = dt.strftime("%Y-%m-%d %H:%M") if is_subday else dt.strftime("%Y-%m-%d")
            d_str = dt.strftime("%Y-%m-%d")
            iso = dt.isocalendar()
            if interval == "15m":
                lbl = dt.strftime("%H:%M")
            elif interval == "1h":
                lbl = f"{dt.day:02d} {_TR_MONTHS_SHORT[dt.month - 1]} {dt.strftime('%H:%M')}"
            elif interval == "1wk":
                lbl = f"{_TR_MONTHS_SHORT[dt.month - 1]} {dt.year}"
            else:
                lbl = f"{dt.day:02d} {_TR_MONTHS_SHORT[dt.month - 1]} {str(dt.year)[2:]}"
            by_key[key] = {
                "key": key,
                "date": d_str,
                "wk": f"{iso[0]}-W{iso[1]:02d}",
                "label": lbl,
                "o": o_v,
                "h": h_v,
                "lo": l_v,
                "val": c_v,
            }
        pts = [by_key[k] for k in sorted(by_key.keys())]
        return ysym, pts
    except Exception:
        return ysym, []


_POOL_PARAMS = {
    "intraday": ("1d", "15m"),
    "hourly": ("5d", "1h"),
    "daily": ("2y", "1d"),
    "weekly": ("10y", "1wk"),
}


def fetch_yahoo_history_pool(pool: str = "daily", force: bool = False) -> Dict[str, List[Dict[str, Any]]]:
    p_key = pool if pool in _POOL_PARAMS else "daily"
    rng, interval = _POOL_PARAMS[p_key]
    bucket = _HISTORY_CACHE[p_key]
    ttl = int(bucket.get("ttl") or 21600)
    now = time.time()
    if not force and bucket["series"] and (now - float(bucket["ts"])) < ttl:
        return dict(bucket["series"])

    out: Dict[str, List[Dict[str, Any]]] = {}
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            results = list(ex.map(lambda s: _fetch_single_yahoo_history(s, rng, interval), _HISTORY_YAHOO_SYMS))
            for sym, pts in results:
                if pts:
                    out[sym] = pts
    except Exception:
        pass

    if out:
        bucket["ts"] = now
        bucket["series"] = out
        return out
    return dict(bucket.get("series") or {})


def fetch_yahoo_history_map(force: bool = False) -> Dict[str, List[Dict[str, Any]]]:
    return fetch_yahoo_history_pool("daily", force=force)


_VALID_RANGES = ("1g", "1h", "1a", "3a", "6a", "ybb", "1y", "5y", "10y")


def _rolling_sma(vals: List[float], win: int, dec: int) -> List[Optional[float]]:
    if win <= 1:
        return [None for _ in vals]
    out: List[Optional[float]] = []
    run_sum = 0.0
    for idx, v in enumerate(vals):
        run_sum += v
        if idx >= win:
            run_sum -= vals[idx - win]
        out.append(round(run_sum / win, dec) if idx >= win - 1 else None)
    return out


def get_asset_history(
    code: str,
    current_price: float,
    unit: str = "TL",
    range_key: str = "1y",
) -> Dict[str, Any]:
    """Varlığın seçilen dönem (1G..10Y) için gerçek OHLC serisini ve MA50/MA200 ortalamalarını üretir."""
    if not current_price or current_price <= 0:
        return {}
    rk = (range_key or "1y").lower()
    if rk not in _VALID_RANGES:
        rk = "1y"

    if rk == "1g":
        pool = "intraday"
    elif rk == "1h":
        pool = "hourly"
    elif rk in ("5y", "10y"):
        pool = "weekly"
    else:
        pool = "daily"

    hmap = fetch_yahoo_history_pool(pool)
    pts_raw: List[Dict[str, Any]] = []
    needs_scale = False

    if code in _GOLD_TL_CODES or code == "GUMUSTRY":
        base_sym = "SI=F" if code == "GUMUSTRY" else "GC=F"
        metal = hmap.get(base_sym) or []
        usd = hmap.get("TRY=X") or []
        usd_by_key = {p["key"]: p["val"] for p in usd}
        usd_by_hr = {p["key"][:13]: p["val"] for p in usd}
        usd_by_day = {p["date"]: p["val"] for p in usd}
        usd_by_wk = {p.get("wk"): p["val"] for p in usd if p.get("wk")}
        fallback_usd = usd[-1]["val"] if usd else 50.8
        for p in metal:
            u = (
                usd_by_key.get(p["key"])
                or usd_by_hr.get(p["key"][:13])
                or usd_by_day.get(p["date"])
                or usd_by_wk.get(p.get("wk"))
                or fallback_usd
            )
            pts_raw.append({
                "key": p["key"],
                "date": p["date"],
                "wk": p.get("wk", ""),
                "label": p["label"],
                "o": p["o"] * u,
                "h": p["h"] * u,
                "lo": p["lo"] * u,
                "val": p["val"] * u,
            })
        needs_scale = True
    elif code in _DIRECT_HISTORY_MAP:
        pts_raw = _get_symbol_series(_DIRECT_HISTORY_MAP[code], pool, hmap)
    else:
        pts_raw = [dict(p) for p in (hmap.get("TRY=X") or [])]
        needs_scale = True

    if not pts_raw:
        return {}

    if needs_scale and pts_raw[-1]["val"] > 0:
        ratio = current_price / pts_raw[-1]["val"]
        for p in pts_raw:
            p["o"] = p["o"] * ratio
            p["h"] = p["h"] * ratio
            p["lo"] = p["lo"] * ratio
            p["val"] = p["val"] * ratio

    by_key: Dict[str, Dict[str, Any]] = {p["key"]: p for p in pts_raw}
    if pool == "daily":
        db_hist = _load_db_history()
        for d_str, snap in db_hist.items():
            if isinstance(snap, dict) and code in snap and _to_float(snap[code]) > 0:
                v = float(snap[code])
                if d_str in by_key:
                    by_key[d_str]["val"] = v
                    by_key[d_str]["h"] = max(by_key[d_str]["h"], v)
                    by_key[d_str]["lo"] = min(by_key[d_str]["lo"], v)
                else:
                    dt = datetime.strptime(d_str, "%Y-%m-%d")
                    by_key[d_str] = {
                        "key": d_str,
                        "date": d_str,
                        "label": f"{dt.day:02d} {_TR_MONTHS_SHORT[dt.month - 1]} {str(dt.year)[2:]}",
                        "o": v,
                        "h": v,
                        "lo": v,
                        "val": v,
                    }

    all_keys = sorted(by_key.keys())
    all_pts = [by_key[k] for k in all_keys]

    today_dt = _now_tr()
    today_str = today_dt.strftime("%Y-%m-%d")
    live_v = float(current_price)
    if pool in ("intraday", "hourly"):
        all_pts[-1]["val"] = live_v
        all_pts[-1]["h"] = max(all_pts[-1]["h"], live_v)
        all_pts[-1]["lo"] = min(all_pts[-1]["lo"], live_v)
    elif today_str in by_key:
        by_key[today_str]["val"] = live_v
        by_key[today_str]["h"] = max(by_key[today_str]["h"], live_v)
        by_key[today_str]["lo"] = min(by_key[today_str]["lo"], live_v)
    else:
        prev_c = all_pts[-1]["val"]
        lbl_t = f"{_TR_MONTHS_SHORT[today_dt.month - 1]} {today_dt.year}" if pool == "weekly" else f"{today_dt.day:02d} {_TR_MONTHS_SHORT[today_dt.month - 1]} {str(today_dt.year)[2:]}"
        all_pts.append({
            "key": today_str,
            "date": today_str,
            "label": lbl_t,
            "o": prev_c,
            "h": max(prev_c, live_v),
            "lo": min(prev_c, live_v),
            "val": live_v,
        })

    if len(all_pts) < 4:
        return {}

    dec = 4 if current_price < 5 else (0 if current_price >= 10000 else 2)

    vals_all = [float(p["val"]) for p in all_pts]
    if pool == "daily":
        ma50_all = _rolling_sma(vals_all, 50, dec)
        ma200_all = _rolling_sma(vals_all, 200, dec)
    elif pool == "weekly":
        ma50_all = _rolling_sma(vals_all, 10, dec)
        ma200_all = _rolling_sma(vals_all, 40, dec)
    else:
        ma50_all = [None for _ in vals_all]
        ma200_all = [None for _ in vals_all]

    is_24_7 = code in _CRYPTO_CODES_24_7
    if rk in ("1g", "1h"):
        start_i = max(0, len(all_pts) - 120)
    elif rk == "ybb":
        ytd_prefix = f"{today_dt.year}-01-01"
        start_i = 0
        for idx, p in enumerate(all_pts):
            if p["date"] >= ytd_prefix:
                start_i = idx
                break
    elif rk == "5y":
        start_i = max(0, len(all_pts) - 260)
    elif rk == "10y":
        start_i = 0
    elif rk == "1a":
        start_i = max(0, len(all_pts) - (30 if is_24_7 else 23))
    elif rk == "3a":
        start_i = max(0, len(all_pts) - (90 if is_24_7 else 65))
    elif rk == "6a":
        start_i = max(0, len(all_pts) - (180 if is_24_7 else 126))
    else:  # 1y
        start_i = max(0, len(all_pts) - (365 if is_24_7 else 252))

    sliced_pts = all_pts[start_i:]
    sliced_ma50 = ma50_all[start_i:]
    sliced_ma200 = ma200_all[start_i:]

    clean_pts = [
        {
            "d": p["key"],
            "l": p["label"],
            "o": round(float(p["o"]), dec),
            "h": round(float(p["h"]), dec),
            "lo": round(float(p["lo"]), dec),
            "v": round(float(p["val"]), dec),
            "ma50": m50,
            "ma": m200,
        }
        for p, m50, m200 in zip(sliced_pts, sliced_ma50, sliced_ma200)
    ]

    min_v = min(p["lo"] for p in clean_pts)
    max_v = max(p["h"] for p in clean_pts)
    first_v = clean_pts[0]["v"]
    last_v = clean_pts[-1]["v"]
    chg_pct = round(((last_v - first_v) / first_v) * 100.0, 2) if first_v > 0 else 0.0

    ma50_last = clean_pts[-1]["ma50"]
    ma200_last = clean_pts[-1]["ma"]
    ma200_diff_pct = round(((last_v - ma200_last) / ma200_last) * 100.0, 2) if ma200_last and ma200_last > 0 else None

    prefix = "$" if unit == "$" else ""
    suffix = f" {unit}" if unit in ("TL", "Puan") else ""
    fmt_p = lambda x: f"{prefix}{fmt_tr(x, dec)}{suffix}" if x is not None else "-"
    return {
        "range": rk,
        "points": clean_pts,
        "min_val": min_v,
        "max_val": max_v,
        "min_str": fmt_p(min_v),
        "max_str": fmt_p(max_v),
        "high_str": fmt_p(max_v),
        "low_str": fmt_p(min_v),
        "open_first": clean_pts[0]["o"],
        "ma50_last": ma50_last,
        "ma50_str": fmt_p(ma50_last),
        "ma200_last": ma200_last,
        "ma200_str": fmt_p(ma200_last),
        "ma200_diff_pct": ma200_diff_pct,
        "change_pct": chg_pct,
        "days": len(clean_pts),
        "decimals": dec,
        "unit": unit,
        "has_ma": pool in ("daily", "weekly"),
    }


CORE_INDEXABLE_ASSET_SLUGS = frozenset({
    "gram-altin", "ceyrek-altin", "cumhuriyet-altini", "ons-altin", "gram-gumus",
    "dolar", "euro", "sterlin",
    "bist-100", "brent-petrol", "bitcoin", "ethereum",
})

# ---------------------------------------------------------------------------
# Tekil Varlık pSEO Kataloğu (/altin-fiyatlari/{slug}, /doviz-kurlari/{slug}, /piyasalar/{slug})
# ---------------------------------------------------------------------------
PSEO_ASSETS: List[Dict[str, Any]] = [
    # --- 12 ALTIN & MADEN ---
    {
        "section": "altin-fiyatlari", "slug": "gram-altin", "code": "KULCEALTIN", "pair_code": "ALTIN",
        "name": "Gram Altın (24 Ayar)", "short_name": "Gram Altın", "unit": "TL", "icon": "🪙",
        "search_keyword": "gram altın", "qty_label": "Gram",
        "multipliers": [1, 2, 5, 10, 20, 50, 100, 250, 500, 1000],
        "specs": [("Saflık / Ayar", "24 Ayar (995 / 999 Milyem)"), ("Birim Ağırlık", "1,00 Gram"), ("Piyasa Referansı", "Kapalıçarşı & Serbest Piyasa"), ("Fiyat Yapısı", "Has Altın + İşçilik/Piyasa Makası")],
        "intro_p": "24 ayar gram altın (995/999 milyem), Türkiye'de fiziki birikimden banka altın hesaplarına kadar tüm piyasanın ana referans birimidir. Yurt içi gram fiyatı; Londra spot ons altının (XAU/USD) 31,1035 gram sabit katsayısına bölünmesi ve serbest piyasa USD/TRY satış kuruyla çarpılmasının ardından Borsa İstanbul Kıymetli Madenler priminin eklenmesiyle oluşur. Rafineriler tarafından seri numaralı özel güvenlik ambalajıyla üretilen paketli 24 ayar gram altınlar, her kuyumcuda kolayca doğrulanabildiği için nakde çevirmede yüksek güven sağlar. Sayfamızdaki alış rakamı kuyumcu bozdurma değerini, satış rakamı ise fiziki alım fiyatını yansıtır.",
        "faqs": [
            ("Serbest piyasa gram altın fiyatı ile bankalar neden farklıdır?", "Bankalar mesai dışı saatlerde makası genişletirken serbest piyasa fiziki teslimatlı arz-talebe göre anlık fiyat üretir."),
            ("Gram altın bozdururken alış mı satış mı uygulanır?", "Kuyumcuya gram altın satarken (bozdururken) alış fiyatı, kuyumcudan satın alırken satış fiyatı esas alınır."),
            ("24 ayar gram altın ile has altın arasındaki fark nedir?", "Has altın 999,9 saflıktaki ham referans altını, külçe/gram altın ise 995 veya 999,9 ayar paketli perakende gram ürünü ifade eder."),
            ("1 gram sertifikalı paketli altın ile kesme altın arasında ne fark vardır?", "Paketli sertifikalı gram altınlar rafineri ambalajı ve seri numarasıyla satılırken kesme altın düşük ambalaj maliyetiyle işlem görür."),
            ("Banka altın hesabındaki gram altın ile fiziki gram altın birebir aynı mıdır?", "Bankadaki kaydî gram altın 999,9/1000 saflık üzerinden değerlenir, fiziki çekim yapılmak istendiğinde işçilik veya teslimat komisyonu eklenebilir."),
            ("Ons altın düşerken gram altın neden yükselebilir?", "Gram altın TL hem küresel ons altından hem de Dolar/TL kurundan beslendiği için döviz kurundaki yükseliş onstaki geri çekilmeyi telafi edebilir."),
            ("Paketli 24 ayar gram altının ambalajı açılırsa değer kaybı olur mu?", "Ambalajlı rafineri gram altınlarında güvenlik sertifikası paket üzerinde yer alır; paketin açılması halinde kuyumcu mihenk taşı veya XRF analiziyle ayar kontrolü yapabilir."),
            ("0,25 gr, 0,50 gr ve 1 gram paketli altınlarda birim maliyet neden değişir?", "Küçük gramajlı (çeyrek veya yarım gram) ürünlerde rafineri basım ve paketleme maliyeti sabit kaldığı için birim gram fiyatı 5 veya 10 gramlık külçelere göre biraz daha yüksektir."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "has-altin", "code": "ALTIN", "pair_code": "KULCEALTIN",
        "name": "Has Altın (999)", "short_name": "Has Altın", "unit": "TL", "icon": "✨",
        "search_keyword": "altın", "qty_label": "Gram",
        "multipliers": [1, 5, 10, 50, 100, 250, 500, 1000],
        "specs": [("Saflık / Ayar", "24 Ayar Saf Altın (0.9999 Milyem)"), ("Kullanım", "Kuyumculuk ve Toptan Altın Referansı"), ("Piyasa Referansı", "Serbest Piyasa (ALTIN)")],
        "intro_p": "Has altın, Kapalıçarşı ve kuyumculuk sektöründe tüm ziynet, bilezik ve paketli gram altınların hesaplanmasında temel alınan saf 24 ayar altın fiyatıdır.",
        "faqs": [
            ("Has altın fiyatı nasıl hesaplanır?", "Uluslararası ons altın fiyatı 31,1035'e bölünerek dolar/gram bulunur ve serbest piyasa USD/TRY kuruyla çarpılıp yurt içi prim eklenerek TL bazlı has altın fiyatı oluşur."),
            ("Has altın fiziki olarak alınabilir mi?", "Toptan kuyumculukta çekili/kesme veya sertifikalı 999,9 külçe olarak işlem görür."),
            ("Diğer altın türleri neden has altına göre fiyatlanır?", "Çeyrek, yarım, tam ve 22 ayar bilezik fiyatları sabit has altın gram karşılığına göre hesaplanır."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "22-ayar-bilezik", "code": "AYAR22", "pair_code": "KULCEALTIN",
        "name": "22 Ayar Bilezik", "short_name": "22 Ayar Bilezik", "unit": "TL", "icon": "💍",
        "search_keyword": "altın", "qty_label": "Gram",
        "multipliers": [1, 5, 10, 15, 20, 25, 30, 50, 100],
        "specs": [("Saflık / Ayar", "22 Ayar (916 Milyem - %91,6 Saf Altın)"), ("Yaygın Gramajlar", "10 gr, 15 gr, 20 gr, 25 gr, 30 gr"), ("Piyasa Referansı", "Serbest Piyasa (AYAR22)")],
        "intro_p": "22 ayar bilezik, hem düğün ve hediyelik takı olarak hem de uzun vadeli birikim aracı olarak en çok tercih edilen 916 milyem altın türüdür. İşçilik maliyeti modele (burma, mega, ajda vb.) göre değişebilir.",
        "faqs": [
            ("20 gram 22 ayar bilezik fiyatı nasıl hesaplanır?", "Tablodaki 1 gram 22 ayar satış veya alış fiyatını 20 ile çarparak anlık tutarı görebilirsiniz; model işçiliği alımda kuyumcuya göre eklenebilir."),
            ("22 ayar bilezik bozdururken neden değer kaybı olur?", "Satın alma sırasında ödenen model işçiliği geri alımda düşülür ve 916 milyem hurda/bozdurma alış kuru uygulanır."),
            ("Ajda ve burma bilezikte hangisi daha az işçiliklidir?", "Klasik üçlü burma ve standart kalın düz bilezikler genellikle taşlı veya özel tasarım modellere göre daha düşük işçilik farkına sahiptir."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "ceyrek-altin", "code": "CEYREK_YENI", "pair_code": "CEYREK_ESKI",
        "name": "Çeyrek Altın", "short_name": "Çeyrek Altın", "unit": "TL", "icon": "🏅",
        "search_keyword": "çeyrek altın", "qty_label": "Adet",
        "multipliers": [1, 2, 3, 5, 10, 20, 50, 100],
        "specs": [("Saflık / Ayar", "22 Ayar (916 Milyem)"), ("Toplam Ağırlık", "1,75 Gram (1,605 gr Has Altın)"), ("Çap", "18 mm (Kulpsuz)"), ("Basım", "T.C. Darphane ve Damga Matbaası")],
        "intro_p": "Çeyrek altın, T.C. Darphane ve Damga Matbaası tarafından 22 ayar (0,916 milyem) saflıkta ve kulpsuz 1,75 gram brüt ağırlıkta basılan klasik yatırım ve hediyelik ziynet altınıdır. İçerisinde yaklaşık 1,605 gram saf has altın barındıran çeyrek altın, 18 milimetre çapındaki kompakt yapısıyla düğün, sünnet ve özel gün geleneğinin merkezinde yer alırken; küçük ölçekli fiziki birikimde likiditesi en yüksek altın türlerinden biridir. Basım yılına göre piyasa ekranlarında yeni tarihli ve eski tarihli olarak ayrı listelense de her iki kategorinin gramajı, ayarı ve eritme değeri birebir eşittir. Takı amaçlı kulp eklendiğinde kulbun ayrı ayar veya ağırlıkta olabilmesi bozdurma sırasında kuyumcularca ayrıca değerlendirilebilir; bu nedenle yatırım odaklı alıcılarda genellikle kulpsuz veya standart Darphane basımı tercih edilir.",
        "faqs": [
            ("Yeni çeyrek ile eski çeyrek altın arasındaki fark nedir?", "Altın miktarı ve ayarı tamamen aynıdır (1,75 gr 22 ayar). Yalnızca üzerinde içinde bulunulan yılın tarihi yazanlar 'yeni', önceki yıllar 'eski' olarak fiyatlanır."),
            ("Bozdururken yeni ve eski çeyrek arasında fark var mı?", "Alış fiyatında çoğu kuyumcuda yeni ile eski arasında çok küçük veya sıfır fark bulunur; uzun vadeli birikim yapanlar genelde alış makası dar olduğu için eski çeyreği tercih eder."),
            ("Çeyrek altının kaç gram has altına denk gelir?", "Bir çeyrek altın brüt 1,75 gramdır ve %91,6 saflıkla yaklaşık 1,605 gram saf altın içerir."),
            ("Çeyrek altına kulp takılması satış veya bozdurma fiyatını değiştirir mi?", "Darphane'den kulpsuz çıkan çeyrek altına takılan kulp genelde 14 veya 22 ayar halkadan oluşur; kuyumcular kulpsuz ağırlık veya ayar farkını bozdurmada dikkate alabilir."),
            ("Düğün sezonunda çeyrek altın işçilik makası neden artabilir?", "Bahar ve yaz aylarında fiziki hediyelik talebinin yoğunlaşmasıyla Darphane arzına bağlı olarak çeyrek altın primleri gram altına kıyasla geçici olarak açılabilir."),
            ("Yarım, Tam ve Çeyrek altın arasındaki ağırlık oranı nedir?", "2 adet Çeyrek altın 1 Yarım altına (3,50 gr), 4 adet Çeyrek altın ise 1 Tam Ziynet altına (7,00 gr) tam olarak eşittir."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "yarim-altin", "code": "YARIM_YENI", "pair_code": "YARIM_ESKI",
        "name": "Yarım Altın", "short_name": "Yarım Altın", "unit": "TL", "icon": "🏅",
        "search_keyword": "altın", "qty_label": "Adet",
        "multipliers": [1, 2, 3, 5, 10, 20, 50],
        "specs": [("Saflık / Ayar", "22 Ayar (916 Milyem)"), ("Toplam Ağırlık", "3,50 Gram (3,21 gr Has Altın)"), ("Eşdeğeri", "2 Adet Çeyrek Altın")],
        "intro_p": "Yarım altın, iki çeyrek altın değerine ve 3,50 gram brüt ağırlığa sahip Darphane basımı 22 ayar ziynet altınıdır.",
        "faqs": [
            ("1 yarım altın kaç çeyrek altın eder?", "Ağırlık ve has altın oranı bakımından 1 yarım altın tam olarak 2 çeyrek altına eşittir."),
            ("Yarım altın yatırımı avantajlı mı?", "Alış-satış makası yüzdesel olarak gram ve çeyrek altınla benzerdir; fiziki saklama açısından iki çeyrek yerine tek parça avantajı sunar."),
            ("Yeni ve eski yarım altın farkı nedir?", "Üretim yılı dışında gramaj ve ayar bakımından hiçbir fark yoktur."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "tam-altin", "code": "TEK_YENI", "pair_code": "TEK_ESKI",
        "name": "Tam (Ziynet) Altın", "short_name": "Tam Altın", "unit": "TL", "icon": "🥇",
        "search_keyword": "altın", "qty_label": "Adet",
        "multipliers": [1, 2, 3, 5, 10, 20, 50],
        "specs": [("Saflık / Ayar", "22 Ayar (916 Milyem)"), ("Toplam Ağırlık", "7,00 Gram (6,42 gr Has Altın)"), ("Eşdeğeri", "4 Çeyrek / 2 Yarım Altın")],
        "intro_p": "Tam altın (Büyük Ziynet), 7,00 gram toplam ağırlığı ve 30 mm çapıyla 4 çeyrek altına denk gelen, düğünlerde ve yüksek tutarlı birikimlerde tercih edilen Darphane altınıdır.",
        "faqs": [
            ("Tam altın ile Cumhuriyet (Ata) altını aynı mı?", "Hayır. Tam ziynet altını 7,00 gram, Cumhuriyet (Ata) altını ise 7,216 gramdır. Cumhuriyet altını %3 civarında daha ağırdır."),
            ("Tam altın kaç gramdır?", "Kulpsuz net ağırlığı 7,00 gram olup yaklaşık 6,42 gram saf altın içerir."),
            ("Tam altın bozdururken makas oranı nedir?", "Canlı alış-satış tablosunda tam altının anlık TL makası ve yüzdelik farkı görüntülenmektedir."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "cumhuriyet-altini", "code": "ATA_YENI", "pair_code": "ATA_ESKI",
        "name": "Cumhuriyet (Ata) Altını", "short_name": "Cumhuriyet Altını", "unit": "TL", "icon": "🏛️",
        "search_keyword": "cumhuriyet altını", "qty_label": "Adet",
        "multipliers": [1, 2, 3, 5, 10, 20, 50],
        "specs": [("Saflık / Ayar", "22 Ayar (916 Milyem)"), ("Toplam Ağırlık", "7,216 Gram (6,61 gr Has Altın)"), ("Çap ve Tip", "22 mm · Meskuk (Kenarı Tırtıklı Sikke)"), ("Basım Yetkisi", "T.C. Darphane ve Damga Matbaası")],
        "intro_p": "Cumhuriyet altını (piyasadaki adıyla Ata Lira), 22 ayar saflıkta ve 7,216 gram standart meskuk ağırlıkta basıldığı için 7,00 gramlık Tam Ziynet altınından yaklaşık 0,216 gram daha ağırdır. İçerisinde yaklaşık 6,61 gram saf has altın bulunan Cumhuriyet sikkesi, 1951 tarihli Türkiye Büyük Millet Meclisi kararıyla boyut, ağırlık ve basım kuralları kanunlaştırılmış resmî sikke niteliği taşır. Kulpsuz ve kenarı tırtıklı yapısı, takı işçiliği barındırmaması, ön yüzünde Atatürk rölyefi ile basım yılının ve arka yüzünde 'Türkiye Cumhuriyeti' yazısının yer almasıyla yüksek likidite sunar; dar alış-satış makası sayesinde uzun vadeli fiziki birikim yapan yatırımcıların öncelikli tercihlerindendir.",
        "faqs": [
            ("Cumhuriyet altını neden Tam altından pahalıdır?", "Cumhuriyet altını 7,216 gram iken Tam ziynet altını 7,00 gramdır; aradaki ~0,216 gram fazla altın nedeniyle fiyatı daha yüksektir."),
            ("Ata Lira ile Cumhuriyet altını aynı şey mi?", "Piyasada genellikle meskuk 7,216 gramlık Cumhuriyet Sikkesi için Ata Lira veya Cumhuriyet Altını ifadeleri birlikte kullanılır."),
            ("Kulpsuz olması yatırım için daha mı iyidir?", "Evet, Cumhuriyet altınları genellikle kulpsuz sikke formundadır ve alım-satım makası dar olduğu için uzun vadeli birikimde tercih edilir."),
            ("Meskuk ile ziynet altını bozdururken değer kaybı oluşur mu?", "Darphane sikkesi olduğu için kulpsuz Cumhuriyet altını, işçiliksiz standart alış kurundan çok düşük makasla nakde çevrilebilir."),
            ("Yeni tarihli ve eski tarihli Ata altını arasında gramaj farkı var mıdır?", "Hayır, basım yılı ne olursa olsun Darphane damgalı her Cumhuriyet altını 22 ayar ve 7,216 gram standart ağırlıktadır."),
            ("Cumhuriyet altını alırken neden darphane damgası ve tırtıklı kenar kontrol edilmelidir?", "TBMM kanunuyla sadece T.C. Darphane ve Damga Matbaası Genel Müdürlüğü tarafından basılan bu sikkelerde tırtıklı kenar ve Atatürk portresi özgünlük güvencesi sunar."),
            ("Reşat ve Hamit altını ile Cumhuriyet altını arasında ne fark vardır?", "Reşat ve Hamit altınları da 22 ayar ve yaklaşık 7,20 gram ağırlığındaki tarihi Osmanlı sikkeleridir; ancak piyasada yeni resmi basımı yalnızca T.C. Darphane Cumhuriyet Sikkesi olarak devam etmektedir."),
            ("Cumhuriyet altınına takı amaçlı kulp takılırsa fiyatı nasıl etkilenir?", "Standart meskuk Cumhuriyet altınına kuyumcuda kulp takılması durumunda bozdurma esnasında kulp ağırlığı veya kulp sökme işçiliği fiyatlandırmada ayrıca dikkate alınabilir."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "ata-5li", "code": "ATA5_YENI", "pair_code": "ATA5_ESKI",
        "name": "Ata 5'li (Beşli) Altın", "short_name": "Ata 5'li", "unit": "TL", "icon": "👑",
        "search_keyword": "altın", "qty_label": "Adet",
        "multipliers": [1, 2, 3, 5, 10],
        "specs": [("Saflık / Ayar", "22 Ayar (916 Milyem)"), ("Toplam Ağırlık", "36,08 Gram (33,07 gr Has Altın)"), ("Çap", "45 mm")],
        "intro_p": "Ata Beşli (5'i Bir Yerde), beş adet Cumhuriyet altını ağırlığına (36,08 gram) sahip büyük boy Darphane sikkesidir.",
        "faqs": [
            ("Ata 5'li kaç gramdır?", "Yaklaşık 36,08 gram brüt ağırlığa ve 33,07 gram saf altına sahiptir."),
            ("Beşi bir yerde ile Ata 5'li farkı nedir?", "Meskuk Ata 5'li 36,08 gr, Reşat/Ziynet Beşli 35,00–36,00 gr aralığında basılır; ikisi de yüksek tutarlı fiziki birikim aracıdır."),
            ("Kuyumcularda her zaman bulunur mu?", "Büyük tutarlı bir sikke olduğu için kuyumculardan önceden siparişle veya Kapalıçarşı'dan temin edilir."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "gremse-altin", "code": "GREMESE_YENI", "pair_code": "GREMESE_ESKI",
        "name": "Gremse Altın (2,5'luk)", "short_name": "Gremse Altın", "unit": "TL", "icon": "🪙",
        "search_keyword": "altın", "qty_label": "Adet",
        "multipliers": [1, 2, 3, 5, 10],
        "specs": [("Saflık / Ayar", "22 Ayar (916 Milyem)"), ("Toplam Ağırlık", "17,50 Gram (16,05 gr Has Altın)"), ("Eşdeğeri", "10 Çeyrek / 2,5 Tam Altın")],
        "intro_p": "Gremse altın (2,5'luk ziynet), tam olarak 2,5 adet tam altına veya 10 adet çeyrek altına eşit olan 17,50 gram ağırlığındaki büyük ziynet altınıdır.",
        "faqs": [
            ("1 gremse altın kaç çeyrek altın eder?", "Bir gremse altın tam olarak 10 çeyrek altına veya 5 yarım altına denktir."),
            ("Gremse altının ağırlığı nedir?", "Brüt 17,50 gram ağırlığında olup yaklaşık 16,05 gram 24 ayar has altın içerir."),
            ("Gremse yeni ve eski arasında fark var mı?", "Basım yılı dışında gramaj ve milyem özelliği aynıdır."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "14-ayar-altin", "code": "AYAR14", "pair_code": "AYAR22",
        "name": "14 Ayar Altın", "short_name": "14 Ayar Altın", "unit": "TL", "icon": "💎",
        "search_keyword": "altın", "qty_label": "Gram",
        "multipliers": [1, 5, 10, 15, 20, 30, 50, 100],
        "specs": [("Saflık / Ayar", "14 Ayar (585 Milyem - %58,5 Saf Altın)"), ("Kullanım", "Günlük Takı, Yüzük, Kolye, Küpe"), ("Piyasa Referansı", "Serbest Piyasa (AYAR14)")],
        "intro_p": "14 ayar altın (%58,5 saf altın oranı), sert yapısı sayesinde günlük takı ve mücevher tasarımında en çok kullanılan altın ayarıdır.",
        "faqs": [
            ("14 ayar altın alış ve satış makası neden geniştir?", "Takı mücevherlerde tasarım, taş ve işçilik payı yüksek olduğu için hurda 585 milyem alış fiyatı satış fiyatının altında oluşur."),
            ("14 ayar altın kararır mı?", "Gerçek 585 milyem 14 ayar altın kararmaz; ancak yoğun kimyasalla temas matlaşmaya yol açabilir."),
            ("Yatırım için 14 ayar mı 22/24 ayar mı uygundur?", "Yatırım ve düşük makas için 24 ayar gram veya 22 ayar Darphane ürünleri çok daha avantajlıdır."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "ons-altin", "code": "ONS", "pair_code": "USDKG",
        "name": "Ons Altın (XAU/USD)", "short_name": "Ons Altın", "unit": "$", "icon": "🌍",
        "search_keyword": "ons altın", "qty_label": "Ons",
        "multipliers": [1, 2, 5, 10, 25, 50, 100],
        "specs": [("Ağırlık Birimi", "1 Troy Ons = 31,1034768 Gram"), ("Fiyat Birimi", "Amerikan Doları ($ / XAU)"), ("Etkileyenler", "Fed Faiz Kararları, ABD Enflasyonu, DXY")],
        "intro_p": "Ons altın (XAU/USD), uluslararası Londra Külçe Piyasası Birliği (LBMA) tezgâhüstü spot işlemleri ile New York COMEX vadeli kontratlarında 1 troy ons yani tam olarak 31,1034768 gram saf altının Amerikan Doları cinsinden küresel referans fiyatını gösterir. Küresel altın fiyatının yönü ağırlıklı olarak ABD Merkez Bankası (Fed) FOMC faiz patikası, ABD 10 yıllık enflasyona endeksli tahvillerin reel getirisi (TIPS), Dolar Endeksi (DXY) ve Dünya Altın Konseyi (WGC) raporlarında izlenen merkez bankalarının fiziki rezerv alımlarıyla şekillenir. Türkiye'deki tüm TL altın fiyatları da doğrudan XAU/USD ons değerinin USD/TRY kuruyla çarpılıp 31,1035'e bölünmesiyle türetildiği için ons altın yerli kuyumcu piyasasının ana temelini oluşturur.",
        "faqs": [
            ("1 troy ons altın tam olarak kaç gramdır?", "Uluslararası kıymetli maden standardında 1 troy ons 31,1034768 gram saf (999,9) altına eşittir."),
            ("Ons altın Türkiye'deki gram altını nasıl etkiler?", "Gram altın TL fiyatı, Ons Altın dolar fiyatının 31,1035'e bölünüp Dolar/TL kuruyla çarpılmasına paralel hareket eder."),
            ("ABD 10 yıllık reel faizleri ve DXY ons altını neden etkiler?", "Altın faiz getirisi olmayan bir varlık olduğu için ABD reel tahvil faizleri yükseldiğinde elde tutma maliyeti artar, düştüğünde ise ons altın genellikle destek bulur."),
            ("Ons altın hafta sonu işlem görür mü?", "Küresel spot XAU/USD piyasası Cuma gece kapanır ve Pazar gece yarısı Asya seansıyla TSİ yeniden açılır."),
            ("Merkez bankalarının altın alımları XAU/USD fiyatını nasıl şekillendirir?", "Gelişmekte olan ülke merkez bankalarının rezerv çeşitlendirme amaçlı net tonaj alımları küresel fiziki talebe yapısal bir taban oluşturur."),
            ("Londra LBMA fiksing fiyatı ile COMEX vadeli fiyatı neden küçük fark gösterir?", "LBMA anlık fiziki teslimat spot piyasasını, COMEX ise ileri vade faiz ve depolama maliyetini içeren vadeli sözleşmeleri fiyatlar."),
        ],
    },
    {
        "section": "altin-fiyatlari", "slug": "gram-gumus", "code": "GUMUSTRY", "pair_code": "XAGUSD",
        "name": "Gram Gümüş", "short_name": "Gram Gümüş", "unit": "TL", "icon": "⚪",
        "search_keyword": "gümüş", "qty_label": "Gram",
        "multipliers": [1, 10, 50, 100, 250, 500, 1000, 5000],
        "specs": [("Saflık / Ayar", "999,9 Saf Gümüş"), ("Küresel Referans", "XAG/USD Ons Gümüş"), ("Piyasa Referansı", "Serbest Piyasa (GUMUSTRY)")],
        "intro_p": "999,9 saflıktaki gram gümüş, bir yandan enflasyondan korunma amaçlı kıymetli maden talebine diğer yandan güneş panelleri (fotovoltaik hücreler), elektrikli araç güç elektronikleri ve yarı iletken üretimi gibi endüstriyel tüketim döngülerine duyarlı çift karakterli bir emtiadır. Yurt içi gram gümüş TL fiyatı, uluslararası XAG/USD ons gümüş fiyatının 31,1035 grama bölünüp serbest piyasa USD/TRY kuruyla çarpılmasıyla hesaplanır; altın-gümüş rasyosu (bir ons altının kaç ons gümüş ettiği) yatırımcılara gümüşün altına kıyasla tarihsel olarak ucuz veya pahalı kaldığı dönemleri izleme imkânı verir. Türkiye'de fiziki külçe gümüş alımında KDV ve işçilik maliyetleri banka gümüş hesaplarına kıyasla farklı makas oluşturabilir.",
        "faqs": [
            ("Gram gümüş nasıl hesaplanır?", "Uluslararası gümüş ons (XAG/USD) fiyatı 31,1035'e bölünerek dolar kuruyla çarpılır ve yurt içi arz-talep makası eklenir."),
            ("Altın/Gümüş rasyosu ne anlama gelir?", "1 ons altın almak için kaç ons gümüş gerektiğini gösterir; rasyo düştüğünde gümüş altından daha hızlı değer kazanmış olur."),
            ("Gümüş fiziki olarak satılır mı?", "Evet, 10 gr, 50 gr, 100 gr ve 1 kg sertifikalı 999,9 külçe gümüş olarak alınıp satılabilir."),
            ("Güneş enerjisi ve teknoloji sektörü gümüş fiyatını neden etkiler?", "Yüksek elektrik iletkenliği nedeniyle küresel gümüş talebinin yarısından fazlası güneş paneli, elektronik ve sanayi üretiminde kullanılır."),
            ("Banka gümüş hesabı ile fiziki külçe gümüş arasında fark var mıdır?", "Kaydî banka gümüşü saklama ve KDV maliyeti olmadan dijital işlem sağlarken fiziki külçe gümüşte darphane/rafineri basım farkı oluşabilir."),
        ],
    },
    # --- 9 DÖVİZ & PARİTE ---
    {
        "section": "doviz-kurlari", "slug": "dolar", "code": "USDTRY", "pair_code": "EURTRY",
        "name": "Amerikan Doları (USD/TRY)", "short_name": "Dolar", "unit": "TL", "icon": "💵",
        "search_keyword": "dolar", "qty_label": "Dolar ($)",
        "multipliers": [1, 10, 50, 100, 250, 500, 1000, 5000, 10000, 100000],
        "specs": [("ISO Kodu", "USD / TRY"), ("Merkez Bankası", "FED (ABD Merkez Bankası)"), ("Piyasa Referansı", "Serbest Piyasa (USDTRY)")],
        "intro_p": "Amerikan Doları (USD/TRY), Türkiye ekonomisinde ham petrol ve doğal gaz başta olmak üzere enerji ithalatı, sanayi hammadde maliyetleri, dış borç servisi ve yurt içi fiyatlama davranışları açısından başat rezerv para birimidir. Sayfamızda sunulan serbest piyasa alış ve satış kotasyonları, TCMB'nin iş günleri saat 15:30'da açıkladığı gösterge döviz kurundan farklı olarak 24 saat işleyen bankalararası piyasa ile Kapalıçarşı fiziki likidite arz-talebine göre anlık oluşur. TCMB brüt ve net döviz rezervleri, Para Politikası Kurulu faiz kararları, cari işlemler dengesi ve küresel DXY Dolar Endeksi USD/TRY görünümünün temel belirleyicileri arasında yer alır; bankalar mesai saatleri dışında veya hafta sonu makas aralığını genişletebilir.",
        "faqs": [
            ("Dolar alış ve satış kuru arasındaki fark nedir?", "Döviz bürosuna veya bankaya elinizdeki doları satarken Alış kuru, TL ödeyip dolar satın alırken Satış kuru uygulanır."),
            ("Serbest piyasa dolar kuru TCMB kurundan neden farklıdır?", "TCMB gösterge kuru belirli saatlerde saptanan resmî referanstır; Kapalıçarşı ve serbest piyasa kuru ise arz-talebe göre kesintisiz güncellenir."),
            ("TCMB politika faizi ve cari denge dolar kurunu nasıl etkiler?", "Yüksek TL mevduat getirisi ve daralan cari açık döviz likiditesini desteklerken, artan ithalat talebi veya küresel DXY yükselişi kur üzerinde baskı oluşturabilir."),
            ("Bankalarda hafta sonu ve gece dolar makası neden açılır?", "Borsa İstanbul ve Londra/New York ana likidite seansları kapalı olduğunda bankalar ani kur riskini dengelemek için alış-satış marjını geniş tutar."),
            ("100 Dolar ve 1.000 Dolar ne kadar eder?", "Aşağıdaki hazır dönüşüm tablosunda güncel alış ve satış kurlarından anlık TL karşılıkları otomatik listelenmiştir."),
            ("Fiziki dolar alımında yeni seri banknot veya deformasyon kontrolü önemli midir?", "Piyasada yırtık, lekeli veya eski basım dolar banknotlarında döviz büroları değişim veya komisyon farkı uygulayabilmektedir."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "euro", "code": "EURTRY", "pair_code": "EURUSD",
        "name": "Euro (EUR/TRY)", "short_name": "Euro", "unit": "TL", "icon": "💶",
        "search_keyword": "euro", "qty_label": "Euro (€)",
        "multipliers": [1, 10, 50, 100, 250, 500, 1000, 5000, 10000],
        "specs": [("ISO Kodu", "EUR / TRY"), ("Merkez Bankası", "ECB (Avrupa Merkez Bankası)"), ("Piyasa Referansı", "Serbest Piyasa (EURTRY)")],
        "intro_p": "Euro (EUR/TRY), Avrupa Birliği Gümrük Birliği ticaret hacmi, sanayi ihracat gelirleri ve turizm döviz girdileri nedeniyle Türkiye ekonomisinde Amerikan Doları ile birlikte ana rezerv para birimidir. Euro/TL kuru yalnızca yurt içi USD/TRY hareketine değil, aynı anda Frankfurt merkezli Avrupa Merkez Bankası (ECB) mevduat faizi adımları ile ABD Fed politikalarının şekillendirdiği küresel EUR/USD ana paritesine bağlıdır. Euro Bölgesi çekirdek enflasyonu (HICP), Almanya PMI sanayi verileri ve ECB toplantı tutanakları EUR/USD paritesini yukarı taşıdığında Euro, Türk Lirası karşısında da ilave değer kazanır.",
        "faqs": [
            ("Euro/TL fiyatını neler belirler?", "Yurt içi USD/TRY hareketi ile küresel EUR/USD paritesinin çarpımı Euro/TL kurunun ana yönünü çizer."),
            ("EUR/USD paritesi yükselirse Euro/TL ne olur?", "Dolar/TL sabit kalırken EUR/USD paritesi yükselirse Euro/TL kuru da yukarı yönlü hareket eder."),
            ("Avrupa Merkez Bankası (ECB) faiz kararları Euro'yu nasıl etkiler?", "ECB'nin faiz artırması veya sıkı para politikası sinyali vermesi Euro Bölgesi tahvil getirilerini destekleyerek Euro talebini güçlendirebilir."),
            ("Euro bozdururken hangi fiyat geçerlidir?", "Elinizdeki Euro'yu Türk Lirasına çevirirken tabloda yer alan güncel Alış kuru kullanılır."),
            ("İhracatçı ve ithalatçılar için EUR/USD paritesi neden önemlidir?", "Geliri Euro, hammadde maliyeti Dolar olan Türk sanayi şirketleri parite yükseldiğinde kur avantajı elde eder."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "sterlin", "code": "GBPTRY", "pair_code": "GBPUSD",
        "name": "İngiliz Sterlini (GBP/TRY)", "short_name": "Sterlin", "unit": "TL", "icon": "💷",
        "search_keyword": "sterlin", "qty_label": "Sterlin (£)",
        "multipliers": [1, 10, 50, 100, 500, 1000, 5000, 10000],
        "specs": [("ISO Kodu", "GBP / TRY"), ("Merkez Bankası", "BoE (İngiltere Merkez Bankası)"), ("Piyasa Referansı", "Serbest Piyasa (GBPTRY)")],
        "intro_p": "İngiliz Sterlini (GBP/TRY), Londra City küresel finans merkezi, FTSE-100 hisse senedi piyasası ve İngiltere Merkez Bankası (BoE) Para Politikası Komitesi kararlarının etkisiyle majör rezerv paralar arasında birim değeri en yüksek para birimidir. Türkiye ile Birleşik Krallık arasında yürürlükte olan Serbest Ticaret Anlaşması (STA) kapsamında otomotiv, beyaz eşya, tekstil ve mühendislik hizmetleri ticareti nedeniyle yakından izlenen GBP/TRY kotasyonu, yurt içi USD/TRY kuru ile Londra merkezli uluslararası GBP/USD (Cable) paritesinin eşanlı çarpımına göre serbest piyasada fiyatlanır. İngiltere TÜFE enflasyonu, ücret artışları ve BoE faiz adımları Sterlin'in Dolar ve Euro karşısındaki görece gücünü doğrudan tayin eder.",
        "faqs": [
            ("1 Sterlin kaç TL ve kaç Dolar eder?", "Sterlin alış-satış TL fiyatını üst kartta, GBP/USD çapraz paritesini ise döviz pariteleri tablosunda anlık görebilirsiniz."),
            ("Sterlin neden Dolar ve Euro'dan birim olarak daha yüksektir?", "İngiltere ekonomisinin köklü finans merkezi konumu, tarihsel altın standardı mirası ve görece sınırlı para birimi bölünmesi birim değerini yüksek tutar."),
            ("İngiltere Merkez Bankası (BoE) kararları GBP/TRY kurunu nasıl etkiler?", "BoE politika faizini yükselttiğinde veya şahin mesaj verdiğinde GBP/USD paritesi güçlenebilir ve Türkiye'deki Sterlin/TL kurunu yukarı taşıyabilir."),
            ("Türkiye–Birleşik Krallık ticaretinde Sterlin neden kritik öneme sahiptir?", "İngiltere Türkiye'nin önde gelen ihracat pazarlarından biri olduğu için otomotiv, tekstil ve makine ihracatçıları kur riskini GBP üzerinden yönetir."),
            ("İngiliz Sterlini haftanın hangi günleri en hareketlidir?", "Londra seansı TSİ 10:00–18:30 arasında en yüksek likiditeye ulaşır; küresel FX piyasası Pazartesi 00:00'dan Cuma 23:59'a kadar açıktır."),
            ("İskoç veya Kuzey İrlanda banknotları ile İngiltere Bankası Sterlini arasında fark var mı?", "Resmî değerleri aynı olmakla birlikte Türkiye'deki döviz büroları genellikle üzerinde Bank of England ibaresi bulunan polimer banknotları tercih etmektedir."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "isvicre-frangi", "code": "CHFTRY", "pair_code": "USDCHF",
        "name": "İsviçre Frangı (CHF/TRY)", "short_name": "İsviçre Frangı", "unit": "TL", "icon": "🇨🇭",
        "search_keyword": "döviz", "qty_label": "CHF",
        "multipliers": [1, 10, 50, 100, 500, 1000, 5000, 10000],
        "specs": [("ISO Kodu", "CHF / TRY"), ("Merkez Bankası", "SNB (İsviçre Ulusal Bankası)"), ("Özelliği", "Küresel Güvenli Liman Para Birimi")],
        "intro_p": "İsviçre Frangı (CHF/TRY), küresel piyasalarda belirsizlik dönemlerinin güvenli liman para birimi olarak kabul edilir.",
        "faqs": [
            ("İsviçre Frangı neden güvenli liman sayılır?", "İsviçre'nin düşük enflasyonu, yüksek finansal istikrarı ve altın destekli güçlü rezervleri frangı korur."),
            ("CHF/TRY kuru nasıl takip edilir?", "Sayfamız anlık CHF/TRY alış-satış serbest piyasa verisiyle her 30 saniyede güncellenir."),
            ("Eski İsviçre Frangı banknotları geçerli mi?", "Bazı eski seri frank banknotları sadece İsviçre Ulusal Bankası gişelerinde değiştirilebilmektedir; alım yaparken güncel 9. seri olmasına dikkat edilmelidir."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "suudi-arabistan-riyali", "code": "SARTRY", "pair_code": "USDTRY",
        "name": "Suudi Arabistan Riyali (SAR/TRY)", "short_name": "Riyal", "unit": "TL", "icon": "🇸🇦",
        "search_keyword": "döviz", "qty_label": "SAR",
        "multipliers": [1, 10, 50, 100, 500, 1000, 5000, 10000],
        "specs": [("ISO Kodu", "SAR / TRY"), ("Sabit Kur", "1 USD ≈ 3,75 SAR"), ("Kullanım", "Hac, Umre ve Körfez Ticareti")],
        "intro_p": "Suudi Arabistan Riyali (SAR/TRY), Hac ve Umre seyahatleri ile Körfez ticaretinde en sık ihtiyaç duyulan para birimidir.",
        "faqs": [
            ("Suudi Riyali neden dolara paralel hareket eder?", "Suudi Arabistan Riyali 1 USD = 3,75 SAR seviyesinde dolara sabitlenmiştir; bu nedenle TL karşılığı doğrudan USD/TRY'ye bağlıdır."),
            ("Umre ve Hac için Riyal alırken nelere dikkat edilmeli?", "Döviz bürolarında SAR banknot bulunabilirliği ve makas oranını alış-satış tablosundan karşılaştırabilirsiniz."),
            ("1000 Riyal kaç TL eder?", "Aşağıdaki hazır dönüşüm tablosunda 1.000 Riyal ve diğer tutarların güncel TL karşılığı anlık hesaplanır."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "kanada-dolari", "code": "CADTRY", "pair_code": "USDCAD",
        "name": "Kanada Doları (CAD/TRY)", "short_name": "Kanada Doları", "unit": "TL", "icon": "🇨🇦",
        "search_keyword": "döviz", "qty_label": "CAD",
        "multipliers": [1, 10, 50, 100, 500, 1000, 5000],
        "specs": [("ISO Kodu", "CAD / TRY"), ("Merkez Bankası", "Bank of Canada (BoC)"), ("Piyasa Referansı", "Serbest Piyasa (CADTRY)")],
        "intro_p": "Kanada Doları (CAD/TRY) güncel alış, satış ve gün içi değişim verileri serbest piyasa akışından anlık sağlanır.",
        "faqs": [
            ("Kanada Doları petrol fiyatlarından etkilenir mi?", "Kanada büyük bir enerji ihracatçısı olduğu için Brent petrol fiyatlarındaki yükseliş CAD değerini destekleyebilir."),
            ("1 CAD kaç Amerikan Dolarıdır?", "Güncel parite verisini döviz pariteleri bölümünden ve hesaplayıcıdan takip edebilirsiniz."),
            ("CAD/TRY bozdurma kuru nereden belirlenir?", "Serbest piyasa CADTRY alış kuru üzerinden hesaplanır."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "avustralya-dolari", "code": "AUDTRY", "pair_code": "AUDUSD",
        "name": "Avustralya Doları (AUD/TRY)", "short_name": "Avustralya Doları", "unit": "TL", "icon": "🇦🇺",
        "search_keyword": "döviz", "qty_label": "AUD",
        "multipliers": [1, 10, 50, 100, 500, 1000, 5000],
        "specs": [("ISO Kodu", "AUD / TRY"), ("Merkez Bankası", "Reserve Bank of Australia (RBA)"), ("Piyasa Referansı", "Serbest Piyasa (AUDTRY)")],
        "intro_p": "Avustralya Doları (AUD/TRY), Asya-Pasifik ticaretinin ve emtia piyasalarının önemli göstergesi olup canlı yayınlanır.",
        "faqs": [
            ("Avustralya Doları neden emtia para birimi sayılır?", "Demir cevheri, kömür ve altın ihracatı nedeniyle AUD küresel emtia döngülerine duyarlıdır."),
            ("AUD/TRY alış satış farkı ne kadardır?", "Üstteki canlı özet kutusundan anlık TL ve yüzdelik makası görebilirsiniz."),
            ("Avustralya'ya gönderim veya eğitim ödemelerinde hangi kur baz alınır?", "Banka veya transfer aracısı kendi satış kuru ve komisyonunu uygular; buradaki kur serbest piyasa referansıdır."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "japon-yeni", "code": "JPYTRY", "pair_code": "USDJPY",
        "name": "Japon Yeni (JPY/TRY)", "short_name": "Japon Yeni", "unit": "TL", "icon": "🇯🇵",
        "search_keyword": "döviz", "qty_label": "JPY",
        "multipliers": [100, 500, 1000, 5000, 10000, 50000, 100000],
        "specs": [("ISO Kodu", "JPY / TRY"), ("Merkez Bankası", "Bank of Japan (BoJ)"), ("Not", "1 JPY bazında fiyatlanır")],
        "intro_p": "Japon Yeni (JPY/TRY), Asya piyasalarının ve küresel carry-trade işlemlerinin merkezindeki para birimi olup 1 Japon Yeni bazında canlı sunulur.",
        "faqs": [
            ("Neden bazı yerlerde 100 Japon Yeni yazıyor?", "1 Japon Yeni küçük değerli olduğu için TCMB tabloyu 100 JPY üzerinden, serbest piyasa ekranları ise 1 JPY (örn. 0,318 TL) üzerinden gösterir."),
            ("10.000 Japon Yeni kaç TL eder?", "Aşağıdaki dönüşüm tablosunda 10.000 ve 100.000 JPY karşılıkları anlık gösterilmektedir."),
            ("Japon Yeni küresel piyasalarda neden önemlidir?", "Düşük faiz geçmişi ve yüksek likiditesi nedeniyle küresel fon akışlarında önemli bir göstergedir."),
        ],
    },
    {
        "section": "doviz-kurlari", "slug": "eur-usd", "code": "EURUSD", "pair_code": "GBPUSD",
        "name": "EUR / USD Paritesi", "short_name": "EUR/USD", "unit": "", "icon": "💱",
        "search_keyword": "euro", "qty_label": "Euro (€)",
        "multipliers": [1, 10, 100, 500, 1000, 5000, 10000],
        "specs": [("Parite", "1 Euro karşılığı Amerikan Doları"), ("Piyasa Referansı", "Küresel Parite (EURUSD)"), ("Önemi", "Dünyanın En Yüksek Hacimli Döviz Paritesi")],
        "intro_p": "EUR/USD paritesi, 1 Euro'nun kaç Amerikan Doları ettiğini gösteren ve dünyanın en yüksek işlem hacmine sahip döviz paritesidir.",
        "faqs": [
            ("EUR/USD paritesi yükselince ne olur?", "Euro, Amerikan Doları karşısında değer kazanmış olur. Örneğin 1,09'dan 1,12'ye çıkması Euro'nun güçlendiğini gösterir."),
            ("Parite makası ne ifade eder?", "Alış ve satış parite makası, eldeki dövizin doğrudan dolara veya euroya dönüşüm maliyetini gösterir."),
            ("Fed ve ECB kararları pariteyi nasıl etkiler?", "Fed faiz indirdiğinde veya ECB şahin durduğunda genellikle EUR/USD yukarı yönlü tepki verir."),
        ],
    },
    # --- 4 KRİPTO & ENDEKS ---
    {
        "section": "piyasalar", "slug": "bitcoin", "code": "BTC", "pair_code": "ETH",
        "name": "Bitcoin (BTC/USD & TL)", "short_name": "Bitcoin", "unit": "$", "icon": "₿",
        "search_keyword": "bitcoin", "qty_label": "BTC",
        "multipliers": [0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10],
        "specs": [("Ağ", "Bitcoin Blokzinciri"), ("Maksimum Arz", "21.000.000 BTC"), ("İşlem Saatleri", "7 Gün 24 Saat Kesintisiz")],
        "intro_p": "Bitcoin (BTC), en fazla 21 milyon adetle kod düzeyinde sınırlandırılmış maksimum arz yapısı, SHA-256 tabanlı Proof-of-Work (İş İspatı) madenciliği ve yaklaşık her 210.000 blokta (dört yılda bir) blok ödülünü yarıya indiren halving mekanizmasıyla kripto ekosisteminin piyasa hakimiyetini (Bitcoin Dominance) belirleyen öncü dijital varlıktır. Küresel hashrate ve madencilik zorluğu ağ güvenliğini yansıtırken, ABD borsalarında işlem gören Spot Bitcoin ETF fon giriş-çıkışları kurumsal talebin önemli bir göstergesi olarak izlenir. Geleneksel borsalardan farklı olarak hafta sonu ve resmî tatiller dahil 7 gün 24 saat kesintisiz çalışan BTC/USD spot kotasyonunun güncel USD/TRY satış kuruyla çarpımı, Türkiye'deki anlık Bitcoin TL değerini verir; uzun vadeli yatırımcılar varlıklarını donanım cüzdanları (cold storage) ile kendi saklama sorumluluklarında da tutabilmektedir.",
        "faqs": [
            ("Bitcoin neden 21 milyon adetle sınırlıdır ve halving nedir?", "Satoshi Nakamoto'nun protokolüne göre toplam arz 21.000.000 BTC'yi aşamaz; yaklaşık 4 yılda bir gerçekleşen halving yeni üretilen blok ödülünü %50 azaltarak arz enflasyonunu düşürür."),
            ("Spot Bitcoin ETF fonları BTC fiyatını nasıl etkiler?", "ABD borsalarında listelenen spot ETF'lere gelen net kurumsal nakit girişleri doğrudan fiziki/saklamalı BTC talebi yaratır."),
            ("Bitcoin 7/24 işlem görür mü?", "Evet, geleneksel hisse borsalarından farklı olarak küresel Bitcoin ağ ve borsa piyasası tatil ve hafta sonu olmadan 7 gün 24 saat açıktır."),
            ("Bitcoin TL fiyatı nasıl hesaplanır?", "Küresel borsalardaki canlı BTC/USD spot fiyatı, güncel serbest piyasa USD/TRY satış kuru ile çarpılarak TL karşılığı bulunur."),
            ("Bitcoin Dominance (Piyasa Hakimiyeti) oranı ne anlama gelir?", "Bitcoin'in toplam kripto para piyasa değeri içindeki yüzdesel payını gösterir; yükselmesi sermayenin Bitcoin'e yoğunlaştığına işaret eder."),
            ("Soğuk cüzdan (hardware wallet) ile borsa saklaması arasındaki fark nedir?", "Özel anahtarların internete bağlı olmayan donanım cüzdanda tutulması, borsa kaynaklı karşı taraf riskini azaltır."),
        ],
    },
    {
        "section": "piyasalar", "slug": "ethereum", "code": "ETH", "pair_code": "BTC",
        "name": "Ethereum (ETH/USD & TL)", "short_name": "Ethereum", "unit": "$", "icon": "♦",
        "search_keyword": "kripto", "qty_label": "ETH",
        "multipliers": [0.1, 0.25, 0.5, 1, 2, 5, 10, 25, 50],
        "specs": [("Ağ", "Ethereum (ERC-20 / Proof of Stake)"), ("Kullanım", "Akıllı Sözleşmeler, DeFi, NFT"), ("İşlem Saatleri", "7/24")],
        "intro_p": "Ethereum (ETH), Ethereum Sanal Makinesi (EVM) üzerinde akıllı sözleşmelerin, merkeziyetsiz finans (DeFi) kredi ve likidite havuzlarının (TVL), ERC-20 token standartlarının ve Layer-2 ölçekleme çözümlerinin (Arbitrum, Optimism, Base) çalıştığı en büyük programlanabilir blokzincir ağıdır. Proof-of-Stake (Hisse İspatı) mutabakat modelinde doğrulayıcılar (validator) ağ güvenliğini ETH kilitleyerek (staking) sağlar ve yıllık staking getirisi elde ederken, EIP-1559 protokol güncellemesiyle her işlemde ödenen taban gas ücretinin yakılması ağ aktivitesinin yüksek olduğu dönemlerde ETH arz artışını yavaşlatabilir veya net deflasyon yaratabilir. Dencun ve blob veri kapasitesi güncellemeleriyle Layer-2 işlem maliyetlerini düşüren Ethereum'un spot ETH/USD fiyatı ile USD/TRY çarpımı aşağıda anlık sunulmaktadır.",
        "faqs": [
            ("Ethereum Proof-of-Stake (Staking) sistemi nasıl çalışır?", "Madencilik yerine doğrulayıcıların ağa ETH kilitleyip blok onaylayarak protokol ödülü kazandığı enerji verimli mutabakat mekanizmasıdır."),
            ("EIP-1559 ücret yakma (burn) mekanizması ETH arzını nasıl etkiler?", "Ağdaki her transfer ve akıllı sözleşme çağrısında taban gas ücreti kalıcı olarak dolaşımdan silinir; yoğun dönemlerde yakılan miktar yeni ihraç edilen ETH'yi aşabilir."),
            ("Layer-2 (L2) rollup ağları Ethereum için neden önemlidir?", "Arbitrum, Optimism ve Base gibi ikinci katman ağlar işlemleri topluca ana Ethereum ağına işleyerek kullanıcı ücretlerini düşürür ve saniyede işlem kapasitesini artırır."),
            ("Gas ücreti (Gwei) nedir ve neden dalgalanır?", "Ethereum ağında bir akıllı sözleşme veya ERC-20 transferi gerçekleştirmek için doğrulayıcılara ödenen ağ yoğunluğuna bağlı işlem maliyetidir."),
            ("Ethereum ile Bitcoin arasındaki temel mimari fark nedir?", "Bitcoin sınırlı 21 milyon arzlı bir dijital değer saklama ağıyken Ethereum akıllı sözleşme, DeFi ve tokenizasyon çalıştıran programlanabilir bir platformdur."),
            ("Spot ETH/USD ve TL fiyatı ne sıklıkla güncellenir?", "Küresel piyasalardan alınan ETH/USD kotasyonu ve serbest piyasa USD/TRY verisi her 30 saniyede bir güncellenir."),
        ],
    },
    {
        "section": "piyasalar", "slug": "bist-100", "code": "BIST100", "pair_code": "BRENT",
        "name": "BIST 100 Endeksi (Borsa İstanbul)", "short_name": "BIST 100", "unit": "Puan", "icon": "📈",
        "search_keyword": "borsa", "qty_label": "Endeks",
        "multipliers": [],
        "specs": [("Borsa", "Borsa İstanbul A.Ş. (XU100)"), ("İşlem Saatleri", "Hafta İçi 10:00 – 18:10 (TSİ)"), ("Kapsam", "En Yüksek Piyasa Değerli 100 Şirket")],
        "intro_p": "BIST 100 Endeksi (XU100), Borsa İstanbul Yıldız Pazar'da işlem gören piyasa değeri ve fiili dolaşım likiditesi en yüksek 100 şirketin bileşik performansını ölçen ana borsa göstergesidir. Bankacılık, holding, havacılık, savunma ve sanayi hisselerinin ağırlığını taşıyan endeks; hafta içi TSİ 10:00–18:10 seans saatlerinde fiyatlanır ve TCMB faiz kararları, enflasyon muhasebesi, bilançolar ile yabancı fon girişlerine duyarlıdır.",
        "faqs": [
            ("BIST 100 saat kaçta açılır ve kapanır?", "Sürekli işlem seansı TSİ 10:00'da başlar, 18:00'de kapanır; 18:01-18:05 arası kapanış fiyatı belirlenir."),
            ("BIST 100 endeksini en çok hangi faktörler etkiler?", "TCMB politika faizi, enflasyon beklentileri, şirket bilançoları ve yabancı yatırımcı girişleri temel belirleyicilerdir."),
            ("Hafta sonu BIST 100 değişir mi?", "Hayır, hafta sonu ve resmi tatillerde Borsa İstanbul kapalıdır ve son kapanış puanı gösterilir."),
        ],
    },
    {
        "section": "piyasalar", "slug": "brent-petrol", "code": "BRENT", "pair_code": "BIST100",
        "name": "Brent Petrol (Varil Fiyatı)", "short_name": "Brent Petrol", "unit": "$", "icon": "🛢️",
        "search_keyword": "akaryakıt", "qty_label": "Varil",
        "multipliers": [1, 10, 50, 100, 500, 1000],
        "specs": [("Sembol", "ICE Brent (BZ=F)"), ("Birim", "1 Varil (158,99 Litre) Ham Petrol"), ("Türkiye Etkisi", "Benzin, Motorin ve LPG Pompa Fiyatları")],
        "intro_p": "Brent ham petrol (ICE BZ=F), Kuzey Denizi ve uluslararası deniz taşımacılığı için belirlenen 1 varil (158,99 litre) ham petrolün küresel referans fiyatıdır. Türkiye'de rafineri çıkışlı benzin, motorin ve LPG pompa fiyatları Akdeniz ürün piyasası (CIF) fiyatları ile günlük USD/TRY kuru baz alınarak hesaplandığı için Brent petrol varil fiyatındaki değişimler enflasyon beklentilerini ve akaryakıt maliyetlerini doğrudan etkiler.",
        "faqs": [
            ("Brent petrol düşünce Türkiye'de akaryakıt neden hemen düşmez?", "Türkiye pompa fiyatları Akdeniz ürün piyasası CIF fiyatları + Dolar/TL + ÖTV/KDV bileşimiyle belirlenir; dolar yükselirse Brent düşüşü dengelenebilir."),
            ("1 varil Brent petrol kaç litredir?", "1 standart petrol varili yaklaşık 158,99 litre ham petrole karşılık gelir."),
            ("Brent petrol ile WTI farkı nedir?", "Brent Kuzey Denizi ve Avrupa/Asya referansı, WTI ise ABD kara petrolü referansıdır."),
        ],
    },
]

_EXTRA_INDEX_COMMODITY_ASSETS: List[Dict[str, Any]] = [
    {"section": "piyasalar", "slug": "bist-30", "code": "BIST30", "pair_code": "BIST100", "name": "BIST 30 Endeksi", "short_name": "BIST 30", "unit": "Puan", "icon": "📈", "search_keyword": "borsa", "qty_label": "Endeks", "multipliers": [],
     "specs": [("Borsa", "Borsa İstanbul (XU030)"), ("Kapsam", "En Yüksek Hacimli 30 Şirket"), ("İşlem Saatleri", "Hafta İçi 10:00 – 18:10 (TSİ)")],
     "intro_p": "BIST 30 (XU030), Borsa İstanbul'da piyasa değeri ve işlem hacmi en yüksek 30 büyük şirketin performansını izleyen ana gösterge endeksidir.",
     "faqs": [("BIST 30 ile BIST 100 farkı nedir?", "BIST 30 en likit 30 hisseyi, BIST 100 ise BIST 30 dahil en büyük 100 şirketi kapsar."), ("VİOP kontratları hangi endeksi baz alır?", "Borsa İstanbul Vadeli İşlem ve Opsiyon Piyasası'nda endeks vadeli işlemleri BIST 30 üzerine kuruludur.")]},
    {"section": "piyasalar", "slug": "sp-500", "code": "SP500", "pair_code": "NASDAQ", "name": "S&P 500 Endeksi (ABD)", "short_name": "S&P 500", "unit": "Puan", "icon": "🏛️", "search_keyword": "abd borsaları", "qty_label": "Endeks", "multipliers": [],
     "specs": [("Borsa", "NYSE / NASDAQ (^GSPC)"), ("Kapsam", "ABD'nin En Büyük 500 Halka Açık Şirketi"), ("Referans", "Küresel Hisse Senedi Gösterge Endeksi")],
     "intro_p": "S&P 500, ABD borsalarında işlem gören en büyük 500 şirketin piyasa değerine göre ağırlıklandırılmış küresel gösterge hisse senedi endeksidir.",
     "faqs": [("S&P 500 neden dünya piyasalarını etkiler?", "Teknoloji, finans, sağlık ve sanayi devlerini barındırdığı için küresel risk iştahının ana göstergesidir."), ("Türkiye saatiyle kaçta açılır?", "ABD borsaları yaz/kış saatine göre genellikle TSİ 16:30 veya 17:30'da açılır.")]},
    {"section": "piyasalar", "slug": "nasdaq", "code": "NASDAQ", "pair_code": "SP500", "name": "NASDAQ Composite (ABD Teknoloji)", "short_name": "NASDAQ", "unit": "Puan", "icon": "🏛️", "search_keyword": "teknoloji", "qty_label": "Endeks", "multipliers": [],
     "specs": [("Borsa", "NASDAQ (^IXIC)"), ("Ağırlık", "Teknoloji, Yapay Zeka ve Yarı İletkenler"), ("İşlem", "TSİ Akşam Seansı")],
     "intro_p": "NASDAQ Composite, başta büyük teknoloji ve yapay zeka şirketleri olmak üzere binlerce büyüme odaklı şirketin performansını ölçen ABD teknoloji endeksidir.",
     "faqs": [("NASDAQ neden faiz kararlarına duyarlıdır?", "Büyüme ve teknoloji hisselerinin değerlemeleri uzun vadeli nakit akışına dayandığından Fed faiz beklentilerine hızlı tepki verir."), ("NASDAQ ve S&P 500 arasındaki fark nedir?", "NASDAQ teknoloji ağırlıklı iken S&P 500 tüm sektörlere dengeli dağılır.")]},
    {"section": "piyasalar", "slug": "dax", "code": "DAX", "pair_code": "EURUSD", "name": "DAX 40 Endeksi (Almanya)", "short_name": "DAX 40", "unit": "Puan", "icon": "🏛️", "search_keyword": "avrupa", "qty_label": "Endeks", "multipliers": [],
     "specs": [("Borsa", "Frankfurt Menkul Kıymetler Borsası (^GDAXI)"), ("Kapsam", "Almanya'nın En Büyük 40 Şirketi"), ("Para Birimi", "Euro")],
     "intro_p": "DAX 40, Frankfurt Borsası'nda işlem gören Almanya'nın sanayi, otomotiv, finans ve teknoloji alanındaki en büyük 40 şirketini ölçen Avrupa gösterge endeksidir.",
     "faqs": [("DAX endeksi neden Türkiye ekonomisiyle yakından izlenir?", "Almanya Türkiye'nin en büyük ihracat pazarı olduğu için DAX ve Euro bölgesi sanayi verileri ihracat beklentilerini doğrudan etkiler."), ("DAX ne zaman işlem görür?", "Frankfurt Xetra seansı Avrupa saatine göre hafta içi 09:00–17:30 arasında işler.")]},
    {"section": "piyasalar", "slug": "dolar-endeksi", "code": "DXY", "pair_code": "USDTRY", "name": "Dolar Endeksi (DXY)", "short_name": "DXY Endeksi", "unit": "", "icon": "🌐", "search_keyword": "dolar", "qty_label": "Endeks", "multipliers": [],
     "specs": [("Sembol", "ICE U.S. Dollar Index (DX-Y.NYB)"), ("Sepet", "EUR (%57,6), JPY, GBP, CAD, SEK, CHF"), ("Anlam", "ABD Dolarının Küresel Gücü")],
     "intro_p": "Dolar Endeksi (DXY), Amerikan Dolarının Euro, Japon Yeni ve Sterlin başta olmak üzere altı büyük gelişmiş ülke para birimi karşısındaki küresel değerini gösterir.",
     "faqs": [("DXY yükselince altın ve gelişen ülke paraları nasıl etkilenir?", "Küresel dolar güçlendiğinde genellikle ons altın, Euro ve gelişen ülke para birimleri üzerinde baskı oluşur."), ("DXY neden 100 civarında konuşulur?", "Endeksin başlangıç taban değeri 100 kabul edilir; 100 üzeri doların baz döneme göre güçlü olduğunu ifade eder.")]},
    {"section": "piyasalar", "slug": "ham-petrol", "code": "WTI", "pair_code": "BRENT", "name": "Ham Petrol (WTI / Varil)", "short_name": "Ham Petrol WTI", "unit": "$", "icon": "🛢️", "search_keyword": "petrol", "qty_label": "Varil", "multipliers": [1, 10, 50, 100, 500],
     "specs": [("Sembol", "NYMEX WTI Crude (CL=F)"), ("Birim", "1 Varil (158,99 Litre)"), ("Bölge", "ABD Teksas Referansı")],
     "intro_p": "West Texas Intermediate (WTI), ABD enerji piyasasının ana ham petrol referans fiyatıdır ve küresel Brent petrol fiyatıyla paralel hareket eder.",
     "faqs": [("WTI ile Brent arasındaki fark neden oluşur?", "Lojistik, kükürt oranı ve taşıma maliyetleri nedeniyle Brent genellikle WTI'dan birkaç dolar farklı işlem görür."), ("WTI yükselişi enerji maliyetlerini etkiler mi?", "Evet, küresel petrol dengesi üzerinde doğrudan etkilidir.")]},
    {"section": "piyasalar", "slug": "bakir", "code": "COPPER", "pair_code": "ONS", "name": "Bakır (Vadeli İşlem)", "short_name": "Bakır", "unit": "$", "icon": "🧱", "search_keyword": "emtia", "qty_label": "Lb", "multipliers": [1, 10, 100, 500, 1000],
     "specs": [("Sembol", "COMEX Copper (HG=F)"), ("Kullanım", "Elektrik, İnşaat, Yenilenebilir Enerji"), ("Ekonomik Rol", "Küresel Büyüme Göstergesi")],
     "intro_p": "Bakır, sanayi üretimi, elektrik şebekeleri ve elektrikli araç batarya altyapısında kritik rol oynadığı için küresel ekonomik büyümenin öncü göstergesi kabul edilir.",
     "faqs": [("Bakıra neden 'Doktor Bakır' denir?", "Sanayi ve inşaat talebine duyarlılığı sayesinde ekonomik yavaşlama ve toparlanma sinyallerini önceden vermesiyle bilinir."), ("Bakır fiyatı neden dolar bazındadır?", "Uluslararası emtia borsalarında vadeli kontratlar ABD Doları cinsinden fiyatlanır.")]},
    {"section": "piyasalar", "slug": "dogalgaz", "code": "NATGAS", "pair_code": "BRENT", "name": "Doğalgaz (Vadeli / MMBtu)", "short_name": "Doğalgaz", "unit": "$", "icon": "🔥", "search_keyword": "doğalgaz", "qty_label": "MMBtu", "multipliers": [1, 10, 100, 500, 1000],
     "specs": [("Sembol", "Henry Hub Natural Gas (NG=F)"), ("Birim", "MMBtu (ABD Doları)"), ("Etkenler", "Kış Talebi, LNG İhracatı, Stoklar")],
     "intro_p": "Henry Hub Doğalgaz vadeli fiyatı, küresel enerji maliyetleri ve LNG piyasaları açısından temel gösterge olarak izlenir.",
     "faqs": [("Doğalgaz fiyatları kış aylarında neden sert dalgalanır?", "Isınma ve elektrik santrali tüketiminin mevsimsel artışına ve yeraltı stok seviyelerine bağlı olarak volatilite yükselir."), ("Doğalgaz birimi MMBtu nedir?", "1 milyon İngiliz Isı Birimini (British Thermal Unit) ifade eden uluslararası enerji fiyatlama birimidir.")]},
]

_CRYPTO_EXTRA_SPECS = [
    ("bnb", "BNB", "BNB (Binance Coin)", "BNB", "◈"),
    ("solana", "SOL", "Solana (SOL)", "Solana", "◎"),
    ("ripple-xrp", "XRP", "Ripple (XRP)", "XRP", "✕"),
    ("dogecoin", "DOGE", "Dogecoin (DOGE)", "Dogecoin", "Ð"),
    ("cardano", "ADA", "Cardano (ADA)", "Cardano", "₳"),
    ("avalanche", "AVAX", "Avalanche (AVAX)", "Avalanche", "▲"),
    ("tron", "TRX", "TRON (TRX)", "TRON", "◈"),
    ("chainlink", "LINK", "Chainlink (LINK)", "Chainlink", "⬡"),
]
_EXTRA_CRYPTO_ASSETS: List[Dict[str, Any]] = [
    {
        "section": "piyasalar", "slug": c_slug, "code": c_code, "pair_code": "BTC",
        "name": f"{c_name} Fiyatı", "short_name": c_short, "unit": "$", "icon": c_icon,
        "search_keyword": "kripto", "qty_label": c_code, "multipliers": [1, 5, 10, 25, 50, 100, 500],
        "specs": [("Kod", f"{c_code} / USD & TL"), ("Piyasa", "7/24 Küresel Spot Kripto"), ("Referans", "Binance Vision + Canlı USD/TRY")],
        "intro_p": f"{c_name} güncel USD fiyatı, canlı USD/TRY kuruyla çarpılmış TL karşılığı ve 10 yıla kadar teknik fiyat grafiği bu sayfada anlık izlenebilir.",
        "faqs": [
            (f"{c_short} TL fiyatı nasıl hesaplanır?", f"Canlı {c_code}/USD spot fiyatı serbest piyasa USD/TRY kuruyla çarpılarak anlık TL değeri üretilir."),
            (f"{c_short} 7/24 işlem görür mü?", "Evet, kripto para piyasaları hafta sonu ve resmî tatiller dahil kesintisiz 7 gün 24 saat açıktır."),
            ("Grafikteki 1G–10Y dönemleri nasıl okunur?", "Üstteki dönem butonlarıyla gün içinden 10 yıllık haftalık trende kadar alan veya mum grafik açabilirsiniz."),
        ],
    }
    for c_slug, c_code, c_name, c_short, c_icon in _CRYPTO_EXTRA_SPECS
]

_BIST_STOCK_PROFILES = [
    ("THYAO", "Türk Hava Yolları", "Ulaştırma & Havacılık", "✈️"),
    ("ASELS", "Aselsan", "Savunma Sanayii & Elektronik", "🛡️"),
    ("GARAN", "Garanti BBVA", "Bankacılık & Finans", "🏦"),
    ("AKBNK", "Akbank", "Bankacılık & Finans", "🏦"),
    ("ISCTR", "İş Bankası (C)", "Bankacılık & Finans", "🏦"),
    ("EREGL", "Ereğli Demir Çelik", "Metal & Sanayi", "🏭"),
    ("TUPRS", "Tüpraş", "Enerji & Rafineri", "⛽"),
    ("KCHOL", "Koç Holding", "Holding & Yatırım", "🏢"),
    ("BIMAS", "BİM Mağazalar", "Perakende Ticaret", "🛒"),
    ("SAHOL", "Sabancı Holding", "Holding & Yatırım", "🏢"),
    ("SISE", "Şişecam", "Cam & Sanayi", "🏭"),
    ("FROTO", "Ford Otosan", "Otomotiv & İhracat", "🚗"),
]
_EXTRA_BIST_ASSETS: List[Dict[str, Any]] = [
    {
        "section": "piyasalar", "slug": st_code.lower(), "code": st_code, "pair_code": "BIST100",
        "name": f"{st_name} ({st_code}) Hisse", "short_name": f"{st_name} ({st_code})", "unit": "TL", "icon": st_icon,
        "search_keyword": st_name.split()[0].lower(), "qty_label": "Lot",
        "multipliers": [1, 10, 50, 100, 250, 500, 1000],
        "specs": [("Borsa Kodu", f"{st_code} · Borsa İstanbul (BIST)"), ("Sektör", st_sector), ("İşlem Saatleri", "Hafta İçi 10:00 – 18:10 (TSİ)"), ("Not", "1 Lot = 1 Adet Hisse · 15 dk gecikmeli")],
        "intro_p": f"{st_name} ({st_code}) hisse senedi güncel fiyatı, önceki kapanış farkı, gün içi en düşük/yüksek bandı ve 1 günden 10 yıla kadar MA50/MA200 teknik grafiğiyle canlı takip edilir.",
        "faqs": [
            (f"{st_code} hissesi hangi saatlerde işlem görür?", "Borsa İstanbul pay piyasasında sürekli işlem seansı hafta içi TSİ 10:00'da açılır, 18:00'de kapanır; 18:01–18:05 kapanış fiyatıyla gün tamamlanır."),
            (f"1 lot {st_code} hissesi kaç adettir?", "Borsa İstanbul'da 1 lot tam olarak 1 adet hisse senedine karşılık gelir; aşağıdaki dönüşüm tablosundan lot değerlerini görebilirsiniz."),
            (f"{st_code} 50 günlük ve 200 günlük ortalama ne gösterir?", "Grafik üzerindeki MA50 kısa/orta vadeli trendi, MA200 ise uzun vadeli ana yönü izlemek için kullanılan teknik göstergelerdir."),
        ],
    }
    for st_code, st_name, st_sector, st_icon in _BIST_STOCK_PROFILES
]

PSEO_ASSETS.extend(_EXTRA_INDEX_COMMODITY_ASSETS + _EXTRA_CRYPTO_ASSETS + _EXTRA_BIST_ASSETS)

PSEO_BY_KEY: Dict[str, Dict[str, Any]] = {
    f"{a['section']}/{a['slug']}": a for a in PSEO_ASSETS
}

_BIST_STOCK_CODE_SET = {x[1] for x in _BIST_STOCK_DEFS}
_INDEX_CODE_SET = {x[1] for x in _INDEX_DEFS}
_COMMODITY_CODE_SET = {x[1] for x in _COMMODITY_DEFS}


def _asset_group_tag(asset: Dict[str, Any]) -> str:
    sec = asset.get("section") or ""
    c = asset.get("code") or ""
    if sec == "altin-fiyatlari":
        return "gold"
    if sec == "doviz-kurlari":
        return "fx"
    if c in _BIST_STOCK_CODE_SET or c in ("BIST100", "BIST30") or c in _INDEX_CODE_SET:
        return "bist"
    if c in _CRYPTO_CODES_24_7:
        return "crypto"
    if c in _COMMODITY_CODE_SET:
        return "commodity"
    return "other"


def get_asset_page_data(section: str, slug: str, payload: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Tekil pSEO varlık sayfası için canlı fiyatları, dönüşüm satırlarını ve çapraz linkleri derler."""
    key = f"{(section or '').strip().lower()}/{(slug or '').strip().lower()}"
    meta = PSEO_BY_KEY.get(key)
    if not meta:
        return None

    m = payload or get_market_cache()
    by_code: Dict[str, Dict[str, Any]] = {}
    for grp in ("gold", "metals", "fx", "parities", "commodities", "indices", "stocks"):
        for item in (m.get(grp) or []):
            by_code[item["code"]] = item
    for item in (m.get("crypto") or []):
        by_code[item["code"]] = item

    code = meta["code"]
    live = by_code.get(code)
    usd_try = (by_code.get("USDTRY") or {}).get("sell_num") or 50.80
    eur_try = (by_code.get("EURTRY") or {}).get("sell_num") or 55.40
    gram_try = (by_code.get("KULCEALTIN") or {}).get("sell_num") or 6180.0

    if not live:
        return None

    # Normalleştirilmiş aktif fiyat alanları (altın/döviz/kripto/endeks ortak arayüzü)
    if "buy_num" in live and "sell_num" in live:
        price_mode = "bid_ask"
        buy_num = float(live["buy_num"])
        sell_num = float(live["sell_num"])
        buy_str = live["buy"]
        sell_str = live["sell"]
        spread_str = live.get("spread") or "-"
        spread_pct = live.get("spread_pct", 0.0)
        close_str = live.get("close") or "-"
        low_str = live.get("low") or "-"
        high_str = live.get("high") or "-"
        is_usd_priced = (meta["unit"] == "$")
        is_parity = (meta["unit"] == "")
        try_per_unit_buy = buy_num * usd_try if is_usd_priced else (buy_num if not is_parity else 0.0)
        try_per_unit_sell = sell_num * usd_try if is_usd_priced else (sell_num if not is_parity else 0.0)
    elif "price_usd_num" in live:  # Kripto
        price_mode = "crypto"
        buy_num = float(live["price_try_num"])
        sell_num = float(live["price_try_num"])
        buy_str = live["price_usd"]
        sell_str = live["price_try"]
        spread_str = "7/24 Spot"
        spread_pct = 0.0
        close_str = live["price_usd"]
        low_str = live.get("low") or "-"
        high_str = live.get("high") or "-"
        try_per_unit_buy = buy_num
        try_per_unit_sell = sell_num
    else:  # Borsa Hissesi / Endeks / Emtia
        price_mode = "market"
        p_num = float(live["price_num"])
        buy_num = p_num * usd_try if meta["unit"] == "$" else p_num
        sell_num = buy_num
        buy_str = live["price"]
        sell_str = live["price"]
        spread_str = "-"
        spread_pct = 0.0
        close_str = live.get("prev") or "-"
        low_str = live.get("low") or "-"
        high_str = live.get("high") or "-"
        try_per_unit_buy = buy_num
        try_per_unit_sell = sell_num

    # Hazır adet/gram dönüşüm tablosu (SSR)
    conversions = []
    for qty in meta.get("multipliers") or []:
        q_fmt = fmt_tr(qty, 2 if isinstance(qty, float) and qty < 1 else 0)
        if meta["code"] == "EURUSD":
            val_usd = qty * sell_num
            val_try = val_usd * usd_try
            conversions.append({
                "qty": q_fmt,
                "buy_tl": f"${fmt_tr(qty * buy_num, 2)}",
                "sell_tl": f"${fmt_tr(val_usd, 2)}",
                "alt_tl": fmt_tr(val_try, 0) + " TL",
            })
        else:
            b_tl = qty * try_per_unit_buy
            s_tl = qty * try_per_unit_sell
            dec_b = 0 if b_tl >= 1000 else 2
            dec_s = 0 if s_tl >= 1000 else 2
            conversions.append({
                "qty": q_fmt,
                "buy_tl": fmt_tr(b_tl, dec_b) + " TL",
                "sell_tl": fmt_tr(s_tl, dec_s) + " TL",
                "alt_tl": f"${fmt_tr(s_tl / usd_try, 2)}",
            })

    pair_item = by_code.get(meta.get("pair_code") or "")
    my_grp = _asset_group_tag(meta)
    siblings = [
        {
            "name": a["short_name"],
            "icon": a["icon"],
            "href": f"/{a['section']}/{a['slug']}",
            "active": (a["slug"] == meta["slug"] and a["section"] == meta["section"]),
        }
        for a in PSEO_ASSETS
        if _asset_group_tag(a) == my_grp
    ]

    page_title = f"{meta['short_name']} Fiyatı ve Canlı Grafik"
    if sell_str and sell_str != "-" and meta["unit"] == "TL":
        page_title = f"{meta['short_name']} ({sell_str} TL) Canlı Grafik"

    if "price_usd_num" in live:
        hist_price = float(live["price_usd_num"])
    elif "price_num" in live:
        hist_price = float(live["price_num"])
    else:
        hist_price = sell_num
    history = get_asset_history(code, hist_price, meta.get("unit", "TL"), range_key="1y")

    _asset_md = f"Anlık {meta['name']} alış ({buy_str}), satış ({sell_str}) fiyatı, gün içi en düşük/yüksek verileri ve hesaplama tablosu."
    if len(_asset_md) > 155:
        _asset_md = f"Canlı {meta['short_name']} alış ({buy_str}), satış ({sell_str}) fiyatı, gün içi veriler ve hesaplama tablosu."

    return {
        "asset": meta,
        "live": live,
        "price_mode": price_mode,
        "group_tag": my_grp,
        "page_title": page_title,
        "meta_desc": _asset_md,
        "canonical_url": f"https://xn--gndemanalizi-dlb.com.tr/{meta['section']}/{meta['slug']}",
        "buy_str": buy_str,
        "sell_str": sell_str,
        "buy_num": buy_num,
        "sell_num": sell_num,
        "try_per_unit_buy": round(try_per_unit_buy, 4),
        "try_per_unit_sell": round(try_per_unit_sell, 4),
        "usd_try": usd_try,
        "eur_try": eur_try,
        "gram_try": gram_try,
        "spread_str": spread_str,
        "spread_pct": spread_pct,
        "close_str": close_str,
        "low_str": low_str,
        "high_str": high_str,
        "change": live.get("change", 0.0),
        "direction": live.get("direction", "up"),
        "conversions": conversions,
        "pair_item": pair_item,
        "siblings": siblings,
        "history": history,
        "updated_at": m.get("updated_at") or "Canlı",
        "updated_date": m.get("updated_date") or "",
        "market_time": m.get("market_time") or "",
    }


# ---------------------------------------------------------------------------
# 10 Yıllık Yatırım Kıyaslayıcı & Canlı Piyasa Karnesi Motorları
# ---------------------------------------------------------------------------
_EXTRA_HIST_CACHE: Dict[str, Dict[str, Any]] = {}
_EXTRA_HIST_LOCK = threading.Lock()
_SCORECARD_CACHE: Dict[str, Any] = {"ts": 0.0, "ttl": 3600, "data": None}
_SCORECARD_LOCK = threading.Lock()
_SCORECARD_REFRESHING = False
_SCORECARD_DB_KEY = "market_scorecard_cache_v2_json"
_COMPARE_CACHE: Dict[tuple, Dict[str, Any]] = {}
_COMPARE_LOCK = threading.Lock()
_COMPARE_REFRESHING: set = set()

COMPARE_RANGES = ("1a", "3a", "6a", "ybb", "1y", "3y", "5y", "10y")

COMPARE_CATALOG: List[Dict[str, Any]] = [
    {"code": "KULCEALTIN", "name": "Gram Altın", "short": "Gram Altın", "group": "Altın", "color": "#d97706", "url": "/altin-fiyatlari/gram-altin", "default": True, "kind": "gold_tl", "ysym": "GC=F"},
    {"code": "USDTRY", "name": "Amerikan Doları", "short": "Dolar (USD)", "group": "Döviz", "color": "#16a34a", "url": "/doviz-kurlari/dolar", "default": True, "kind": "direct", "ysym": "TRY=X"},
    {"code": "EURTRY", "name": "Euro", "short": "Euro (EUR)", "group": "Döviz", "color": "#2563eb", "url": "/doviz-kurlari/euro", "default": True, "kind": "direct", "ysym": "EURTRY=X"},
    {"code": "BIST100", "name": "BIST 100 Endeksi", "short": "BIST 100", "group": "Borsa", "color": "#dc2626", "url": "/piyasalar/bist-100", "default": True, "kind": "direct", "ysym": "XU100.IS"},
    {"code": "BTC_TL", "name": "Bitcoin (TL)", "short": "Bitcoin (TL)", "group": "Kripto", "color": "#7c3aed", "url": "/piyasalar/bitcoin", "default": True, "kind": "usd_to_tl", "ysym": "BTC-USD"},
    {"code": "GUMUSTRY", "name": "Gram Gümüş (TL)", "short": "Gram Gümüş", "group": "Emtia", "color": "#64748b", "url": "/altin-fiyatlari/gram-gumus", "default": False, "kind": "silver_tl", "ysym": "SI=F"},
    {"code": "ETH_TL", "name": "Ethereum (TL)", "short": "Ethereum (TL)", "group": "Kripto", "color": "#0891b2", "url": "/piyasalar/ethereum", "default": False, "kind": "usd_to_tl", "ysym": "ETH-USD"},
    {"code": "GBPTRY", "name": "İngiliz Sterlini", "short": "Sterlin (GBP)", "group": "Döviz", "color": "#0d9488", "url": "/doviz-kurlari/sterlin", "default": False, "kind": "direct", "ysym": "GBPTRY=X"},
    {"code": "SP500_TL", "name": "S&P 500 (TL Bazlı)", "short": "S&P 500 (TL)", "group": "Küresel", "color": "#db2777", "url": "/piyasalar/sp-500", "default": False, "kind": "usd_to_tl", "ysym": "^GSPC"},
    {"code": "THYAO", "name": "Türk Hava Yolları", "short": "THYAO", "group": "BIST", "color": "#ea580c", "url": "/piyasalar/thyao", "default": False, "kind": "direct", "ysym": "THYAO.IS"},
    {"code": "ASELS", "name": "Aselsan", "short": "ASELS", "group": "BIST", "color": "#0284c7", "url": "/piyasalar/asels", "default": False, "kind": "direct", "ysym": "ASELS.IS"},
    {"code": "GARAN", "name": "Garanti BBVA", "short": "GARAN", "group": "BIST", "color": "#15803d", "url": "/piyasalar/garan", "default": False, "kind": "direct", "ysym": "GARAN.IS"},
    {"code": "TUPRS", "name": "Tüpraş", "short": "TUPRS", "group": "BIST", "color": "#b91c1c", "url": "/piyasalar/tuprs", "default": False, "kind": "direct", "ysym": "TUPRS.IS"},
    {"code": "BIMAS", "name": "BİM Mağazalar", "short": "BIMAS", "group": "BIST", "color": "#4f46e5", "url": "/piyasalar/bimas", "default": False, "kind": "direct", "ysym": "BIMAS.IS"},
    {"code": "KCHOL", "name": "Koç Holding", "short": "KCHOL", "group": "BIST", "color": "#9333ea", "url": "/piyasalar/kchol", "default": False, "kind": "direct", "ysym": "KCHOL.IS"},
]
_COMPARE_META_MAP: Dict[str, Dict[str, Any]] = {x["code"]: x for x in COMPARE_CATALOG}


def _get_symbol_series(ysym: str, pool: str = "daily", hmap: Optional[Dict[str, List[Dict[str, Any]]]] = None) -> List[Dict[str, Any]]:
    p_key = pool if pool in _POOL_PARAMS else "daily"
    if hmap is None:
        hmap = fetch_yahoo_history_pool(p_key)
    if ysym in hmap and hmap[ysym]:
        return [dict(p) for p in hmap[ysym]]
    ttl_map = {"intraday": 300, "hourly": 900, "daily": 21600, "weekly": 21600}
    ttl = ttl_map.get(p_key, 21600)
    cache_key = f"{p_key}:{ysym}"
    now = time.time()
    with _EXTRA_HIST_LOCK:
        hit = _EXTRA_HIST_CACHE.get(cache_key)
        if hit and hit.get("pts") and (now - float(hit.get("ts") or 0.0)) < ttl:
            return [dict(p) for p in hit["pts"]]
    rng, interval = _POOL_PARAMS[p_key]
    _, pts = _fetch_single_yahoo_history(ysym, rng, interval)
    if pts:
        with _EXTRA_HIST_LOCK:
            if len(_EXTRA_HIST_CACHE) >= 64:
                expired = [k for k, v in _EXTRA_HIST_CACHE.items() if (now - float(v.get("ts") or 0.0)) > 21600]
                for k in expired:
                    _EXTRA_HIST_CACHE.pop(k, None)
                if len(_EXTRA_HIST_CACHE) >= 64:
                    oldest_k = min(_EXTRA_HIST_CACHE.keys(), key=lambda k: float(_EXTRA_HIST_CACHE[k].get("ts") or 0.0))
                    _EXTRA_HIST_CACHE.pop(oldest_k, None)
            _EXTRA_HIST_CACHE[cache_key] = {"ts": now, "pts": pts}
        return [dict(p) for p in pts]
    with _EXTRA_HIST_LOCK:
        hit = _EXTRA_HIST_CACHE.get(cache_key)
        return [dict(p) for p in (hit.get("pts") if hit else [])]


def _live_price_tl_map(mdata: Dict[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for grp in ("gold", "metals", "fx", "parities"):
        for it in (mdata.get(grp) or []):
            v = _to_float(it.get("sell_num") or it.get("price_num"))
            if v > 0 and it.get("code"):
                out[it["code"]] = v
    usd_try = out.get("USDTRY") or 50.8
    for it in (mdata.get("crypto") or []):
        c = it.get("code")
        v_tl = _to_float(it.get("price_try_num")) or (_to_float(it.get("price_usd_num")) * usd_try)
        if c and v_tl > 0:
            out[f"{c}_TL"] = v_tl
            out[c] = _to_float(it.get("price_usd_num"))
    for grp in ("indices", "commodities", "stocks"):
        for it in (mdata.get(grp) or []):
            c = it.get("code")
            v = _to_float(it.get("price_num"))
            if not c or v <= 0:
                continue
            if it.get("unit") == "$":
                out[f"{c}_TL"] = v * usd_try
                out[c] = v
            else:
                out[c] = v
    return out


def _convert_series_to_tl(
    meta: Dict[str, Any],
    base_pts: List[Dict[str, Any]],
    usd_pts: List[Dict[str, Any]],
    live_tl: float,
) -> List[Dict[str, Any]]:
    if not base_pts:
        return []
    kind = meta.get("kind") or "direct"
    if kind in ("gold_tl", "silver_tl", "usd_to_tl"):
        usd_by_date = {p["date"]: float(p["val"]) for p in usd_pts if float(p.get("val") or 0) > 0}
        usd_by_wk = {p.get("wk"): float(p["val"]) for p in usd_pts if p.get("wk") and float(p.get("val") or 0) > 0}
        usd_dates = sorted(usd_by_date.keys())
        fallback_usd = usd_pts[-1]["val"] if usd_pts else 50.8
        last_u = fallback_usd
        usd_cursor = 0
        out: List[Dict[str, Any]] = []
        for p in base_pts:
            d = p["date"]
            u = usd_by_date.get(d) or usd_by_wk.get(p.get("wk"))
            if not u and usd_dates:
                while usd_cursor < len(usd_dates) and usd_dates[usd_cursor] <= d:
                    last_u = usd_by_date[usd_dates[usd_cursor]]
                    usd_cursor += 1
                u = last_u
            u = u or fallback_usd
            out.append({
                "date": d,
                "label": p["label"],
                "val": float(p["val"]) * float(u),
            })
        if live_tl > 0 and out and out[-1]["val"] > 0 and kind in ("gold_tl", "silver_tl"):
            ratio = live_tl / out[-1]["val"]
            for p in out:
                p["val"] *= ratio
    else:
        out = [{"date": p["date"], "label": p["label"], "val": float(p["val"])} for p in base_pts if float(p.get("val") or 0) > 0]

    if out and live_tl > 0:
        today_str = _now_tr().strftime("%Y-%m-%d")
        lbl = f"{_TR_MONTHS_SHORT[_now_tr().month - 1]} {_now_tr().year}"
        if out[-1]["date"] == today_str:
            out[-1]["val"] = live_tl
        else:
            out.append({"date": today_str, "label": lbl, "val": live_tl})
    return out


def _range_cutoff_date(range_key: str) -> str:
    now = _now_tr()
    if range_key == "ybb":
        return f"{now.year}-01-01"
    days_map = {"1a": 31, "3a": 92, "6a": 183, "1y": 366, "3y": 1096, "5y": 1827, "10y": 3655}
    delta = days_map.get(range_key, 1827)
    return (now - timedelta(days=delta)).strftime("%Y-%m-%d")


def get_compare_bundle(codes: Optional[List[str]] = None, range_key: str = "5y") -> Dict[str, Any]:
    """Seçilen yatırım araçlarının TL bazlı geçmiş performansını ortak zaman ekseninde kıyaslar (SWR RAM önbellekli)."""
    rk = (range_key or "5y").lower()
    if rk not in COMPARE_RANGES:
        rk = "5y"
    wanted: List[str] = []
    for c in (codes or []):
        cu = str(c or "").strip().upper()
        if cu in _COMPARE_META_MAP and cu not in wanted:
            wanted.append(cu)
        if len(wanted) >= 6:
            break
    if not wanted:
        wanted = [x["code"] for x in COMPARE_CATALOG if x.get("default")]

    cache_key = (tuple(wanted), rk)
    now = time.time()
    stale_data = None
    with _COMPARE_LOCK:
        entry = _COMPARE_CACHE.get(cache_key)
        if entry:
            age = now - float(entry.get("ts") or 0.0)
            if age < 3600:
                return entry["data"]
            if age < 86400:
                stale_data = entry["data"]

    if stale_data is not None:
        with _COMPARE_LOCK:
            should_spawn = cache_key not in _COMPARE_REFRESHING
            if should_spawn:
                _COMPARE_REFRESHING.add(cache_key)
        if should_spawn:
            def _bg_cmp():
                try:
                    fresh = _compute_compare_bundle(wanted, rk)
                    if fresh and fresh.get("items"):
                        with _COMPARE_LOCK:
                            if len(_COMPARE_CACHE) >= 24:
                                oldest = min(_COMPARE_CACHE, key=lambda k: float(_COMPARE_CACHE[k].get("ts") or 0.0))
                                _COMPARE_CACHE.pop(oldest, None)
                            _COMPARE_CACHE[cache_key] = {"ts": time.time(), "data": fresh}
                except Exception:
                    pass
                finally:
                    with _COMPARE_LOCK:
                        _COMPARE_REFRESHING.discard(cache_key)
            threading.Thread(target=_bg_cmp, daemon=True).start()
        return stale_data

    fresh = _compute_compare_bundle(wanted, rk)
    if fresh and fresh.get("items"):
        with _COMPARE_LOCK:
            if len(_COMPARE_CACHE) >= 24:
                oldest = min(_COMPARE_CACHE, key=lambda k: float(_COMPARE_CACHE[k].get("ts") or 0.0))
                _COMPARE_CACHE.pop(oldest, None)
            _COMPARE_CACHE[cache_key] = {"ts": time.time(), "data": fresh}
    return fresh


def _compute_compare_bundle(wanted: List[str], rk: str = "5y") -> Dict[str, Any]:
    """Kıyaslayıcı verisini hesaplar."""
    pool = "weekly" if rk in ("3y", "5y", "10y") else "daily"

    mdata = get_market_cache()
    if not mdata or not mdata.get("gold"):
        refresh_market_cache(force=False)
        mdata = get_market_cache()
    live_map = _live_price_tl_map(mdata)

    hmap = fetch_yahoo_history_pool(pool)
    usd_pts = hmap.get("TRY=X") or _get_symbol_series("TRY=X", pool, hmap)

    extra_syms = [
        _COMPARE_META_MAP[c]["ysym"]
        for c in wanted
        if _COMPARE_META_MAP[c]["ysym"] not in hmap
    ]
    if extra_syms:
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
                list(ex.map(lambda s: _get_symbol_series(s, pool, hmap), extra_syms))
        except Exception:
            pass

    cutoff = _range_cutoff_date(rk)
    series_by_code: Dict[str, List[Dict[str, Any]]] = {}
    for code in wanted:
        meta = _COMPARE_META_MAP[code]
        raw_pts = _get_symbol_series(meta["ysym"], pool, hmap)
        tl_pts = _convert_series_to_tl(meta, raw_pts, usd_pts, live_map.get(code, 0.0))
        sliced = [p for p in tl_pts if p["date"] >= cutoff]
        if len(sliced) < 3:
            sliced = tl_pts[-min(len(tl_pts), 12):]
        if len(sliced) >= 2:
            series_by_code[code] = sliced

    if not series_by_code:
        return {"range": rk, "pool": pool, "aligned_dates": [], "aligned_labels": [], "items": [], "catalog": COMPARE_CATALOG}

    common_start = max(pts[0]["date"] for pts in series_by_code.values())
    all_dates_set = set()
    for pts in series_by_code.values():
        for p in pts:
            if p["date"] >= common_start:
                all_dates_set.add(p["date"])
    aligned_dates = sorted(all_dates_set)
    if len(aligned_dates) < 2:
        aligned_dates = sorted({p["date"] for pts in series_by_code.values() for p in pts})

    # Ortak eksen etiketleri
    aligned_labels: List[str] = []
    for d in aligned_dates:
        try:
            dt = datetime.strptime(d, "%Y-%m-%d")
            if pool == "weekly":
                aligned_labels.append(f"{_TR_MONTHS_SHORT[dt.month - 1]} {dt.year}")
            else:
                aligned_labels.append(f"{dt.day:02d} {_TR_MONTHS_SHORT[dt.month - 1]} {str(dt.year)[2:]}")
        except Exception:
            aligned_labels.append(d)

    items: List[Dict[str, Any]] = []
    for code, pts in series_by_code.items():
        meta = _COMPARE_META_MAP[code]
        by_d = {p["date"]: float(p["val"]) for p in pts}
        raw_vals: List[float] = []
        last_val = float(pts[0]["val"])
        for d in aligned_dates:
            if d in by_d:
                last_val = by_d[d]
            else:
                # common_start öncesi değer varsa ilk uygun noktayı yakala
                for p in pts:
                    if p["date"] <= d:
                        last_val = float(p["val"])
                    else:
                        break
            raw_vals.append(round(last_val, 4))

        start_v = raw_vals[0] if raw_vals[0] > 0 else 1.0
        end_v = raw_vals[-1]
        norm_vals = [round((v / start_v) * 100.0, 2) for v in raw_vals]
        ret_pct = round(((end_v - start_v) / start_v) * 100.0, 2)
        mult = round(end_v / start_v, 2)

        try:
            d0 = datetime.strptime(aligned_dates[0], "%Y-%m-%d")
            d1 = datetime.strptime(aligned_dates[-1], "%Y-%m-%d")
            span_days = max(1, (d1 - d0).days)
        except Exception:
            span_days = 1
        cagr_pct = round(((end_v / start_v) ** (365.25 / span_days) - 1.0) * 100.0, 1) if span_days >= 300 and end_v > 0 else None

        dec_p = 2 if end_v < 1000 else 0
        items.append({
            "code": code,
            "name": meta["name"],
            "short": meta["short"],
            "group": meta["group"],
            "color": meta["color"],
            "url": meta["url"],
            "start_price": round(start_v, 4),
            "end_price": round(end_v, 4),
            "start_price_str": fmt_tr(start_v, 2 if start_v < 1000 else 0) + " TL",
            "end_price_str": fmt_tr(end_v, dec_p) + " TL",
            "return_pct": ret_pct,
            "multiplier": mult,
            "cagr_pct": cagr_pct,
            "norm_vals": norm_vals,
            "raw_vals": raw_vals,
        })

    items.sort(key=lambda x: x["return_pct"], reverse=True)
    for idx, it in enumerate(items, 1):
        it["rank"] = idx

    return {
        "range": rk,
        "pool": pool,
        "start_date": aligned_dates[0] if aligned_dates else "",
        "end_date": aligned_dates[-1] if aligned_dates else "",
        "start_label": aligned_labels[0] if aligned_labels else "",
        "end_label": aligned_labels[-1] if aligned_labels else "",
        "aligned_dates": aligned_dates,
        "aligned_labels": aligned_labels,
        "items": items,
        "selected_codes": [it["code"] for it in items],
        "catalog": COMPARE_CATALOG,
        "updated_at": mdata.get("updated_at") or "Canlı",
    }


def _pct_from_lookback(pts: List[Dict[str, Any]], live_v: float, target_date: str) -> Optional[float]:
    if not pts or live_v <= 0:
        return None
    ref = None
    for p in pts:
        if p["date"] <= target_date:
            ref = float(p["val"])
        else:
            break
    if ref is None:
        # En erken nokta hedef tarihten biraz sonraysa (ör. YBB ilk işlem günü)
        for p in pts:
            if p["date"] >= target_date:
                ref = float(p["val"])
                break
    if not ref or ref <= 0:
        return None
    return round(((live_v - ref) / ref) * 100.0, 2)


def get_market_scorecard(force: bool = False) -> Dict[str, Any]:
    """27 varlığın 1G, 1H, 1A, YBB, 1Y performansını ve 52H bant konumunu hesaplar (1 saat taze, 24 saat SWR önbellek + DB yedek)."""
    global _SCORECARD_REFRESHING
    now = time.time()
    stale_data = None
    with _SCORECARD_LOCK:
        cached = _SCORECARD_CACHE.get("data")
        if cached:
            age = now - float(_SCORECARD_CACHE.get("ts") or 0.0)
            ttl = int(_SCORECARD_CACHE.get("ttl") or 3600)
            if not force and age < ttl:
                return cached
            if not force and age < 86400:
                stale_data = cached

    if not force and stale_data is None:
        try:
            import database
            saved = database.get_setting(_SCORECARD_DB_KEY, "")
            if saved:
                parsed = json.loads(saved)
                if isinstance(parsed, dict) and parsed.get("rows"):
                    saved_ts = float(parsed.get("_ts") or 0.0)
                    db_age = now - saved_ts
                    if db_age < 86400:
                        with _SCORECARD_LOCK:
                            _SCORECARD_CACHE["data"] = parsed
                            _SCORECARD_CACHE["ts"] = saved_ts
                        if db_age < 3600:
                            return parsed
                        stale_data = parsed
        except Exception:
            pass

    if not force and stale_data is not None:
        should_spawn = False
        with _SCORECARD_LOCK:
            if not _SCORECARD_REFRESHING:
                _SCORECARD_REFRESHING = True
                should_spawn = True
        if should_spawn:
            def _bg_sc():
                global _SCORECARD_REFRESHING
                try:
                    get_market_scorecard(force=True)
                except Exception:
                    pass
                finally:
                    with _SCORECARD_LOCK:
                        _SCORECARD_REFRESHING = False
            threading.Thread(target=_bg_sc, daemon=True).start()
        return stale_data

    mdata = get_market_cache()
    if not mdata or not mdata.get("gold"):
        refresh_market_cache(force=False)
        mdata = get_market_cache()

    hmap = fetch_yahoo_history_pool("daily")
    usd_pts = hmap.get("TRY=X") or []

    # Eksik BIST hisseleri ve küresel endeksler için tek seferde paralel geçmiş çek
    scorecard_syms = [
        "^GSPC", "^IXIC", "^GDAXI",
        "THYAO.IS", "ASELS.IS", "GARAN.IS", "AKBNK.IS", "ISCTR.IS", "EREGL.IS",
        "TUPRS.IS", "KCHOL.IS", "BIMAS.IS", "SAHOL.IS", "SISE.IS", "FROTO.IS",
    ]
    missing = [s for s in scorecard_syms if s not in hmap]
    if missing:
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
                list(ex.map(lambda s: _get_symbol_series(s, "daily", hmap), missing))
        except Exception:
            pass

    live_by_code: Dict[str, Dict[str, Any]] = {}
    for grp in ("gold", "metals", "fx", "parities", "commodities", "indices", "stocks", "crypto"):
        for it in (mdata.get(grp) or []):
            if it.get("code"):
                live_by_code[it["code"]] = dict(it)

    now_tr = _now_tr()
    d_w1 = (now_tr - timedelta(days=7)).strftime("%Y-%m-%d")
    d_m1 = (now_tr - timedelta(days=30)).strftime("%Y-%m-%d")
    d_ytd = f"{now_tr.year}-01-01"
    d_y1 = (now_tr - timedelta(days=365)).strftime("%Y-%m-%d")

    specs = [
        ("KULCEALTIN", "Gram Altın", "Altın & Emtia", "🪙", "/altin-fiyatlari/gram-altin", "TL", "gold_tl", "GC=F"),
        ("CEYREK_YENI", "Çeyrek Altın", "Altın & Emtia", "🏅", "/altin-fiyatlari/ceyrek-altin", "TL", "gold_tl", "GC=F"),
        ("ONS", "Ons Altın", "Altın & Emtia", "🪙", "/altin-fiyatlari/ons-altin", "$", "direct", "GC=F"),
        ("GUMUSTRY", "Gram Gümüş", "Altın & Emtia", "⚪", "/altin-fiyatlari/gram-gumus", "TL", "silver_tl", "SI=F"),
        ("BRENT", "Brent Petrol", "Altın & Emtia", "🛢️", "/piyasalar/brent-petrol", "$", "direct", "BZ=F"),
        ("USDTRY", "Dolar / TL", "Döviz", "💵", "/doviz-kurlari/dolar", "TL", "direct", "TRY=X"),
        ("EURTRY", "Euro / TL", "Döviz", "💶", "/doviz-kurlari/euro", "TL", "direct", "EURTRY=X"),
        ("GBPTRY", "Sterlin / TL", "Döviz", "💷", "/doviz-kurlari/sterlin", "TL", "direct", "GBPTRY=X"),
        ("CHFTRY", "İsviçre Frangı", "Döviz", "🇨🇭", "/doviz-kurlari/isvicre-frangi", "TL", "direct", "CHFTRY=X"),
        ("BIST100", "BIST 100", "Endeks & Kripto", "📈", "/piyasalar/bist-100", "Puan", "direct", "XU100.IS"),
        ("SP500", "S&P 500", "Endeks & Kripto", "🏛️", "/piyasalar/sp-500", "Puan", "direct", "^GSPC"),
        ("NASDAQ", "NASDAQ", "Endeks & Kripto", "🏛️", "/piyasalar/nasdaq", "Puan", "direct", "^IXIC"),
        ("DAX", "DAX 40", "Endeks & Kripto", "🏛️", "/piyasalar/dax", "Puan", "direct", "^GDAXI"),
        ("BTC", "Bitcoin", "Endeks & Kripto", "₿", "/piyasalar/bitcoin", "$", "direct", "BTC-USD"),
        ("ETH", "Ethereum", "Endeks & Kripto", "♦", "/piyasalar/ethereum", "$", "direct", "ETH-USD"),
    ] + [
        (code, name, "BIST Hisseleri", icon, st_url or f"/piyasalar/{code.lower()}", "TL", "direct", ysym)
        for ysym, code, name, icon, _u, _d, st_url in _BIST_STOCK_DEFS
    ]

    rows: List[Dict[str, Any]] = []
    for code, name, cat, icon, url, unit, kind, ysym in specs:
        it = live_by_code.get(code)
        if not it:
            continue
        if "price_usd_num" in it:
            live_v = _to_float(it.get("price_usd_num"))
            price_str = it.get("price_usd") or "-"
        elif "sell_num" in it:
            live_v = _to_float(it.get("sell_num"))
            price_str = f"{it.get('sell') or it.get('price') or '-'} {unit}".strip() if unit == "TL" else f"${it.get('sell') or '-'}"
        else:
            live_v = _to_float(it.get("price_num"))
            price_str = f"{it.get('price') or '-'} {unit}".strip() if unit in ("TL", "Puan") else str(it.get("price") or "-")

        if live_v <= 0:
            continue

        raw_pts = _get_symbol_series(ysym, "daily", hmap)
        if kind in ("gold_tl", "silver_tl") and raw_pts:
            pts = _convert_series_to_tl({"kind": kind}, raw_pts, usd_pts, live_v)
        else:
            pts = [{"date": p["date"], "val": float(p["val"])} for p in raw_pts if float(p.get("val") or 0) > 0]

        d1 = round(_to_float(it.get("change")), 2)
        w1 = _pct_from_lookback(pts, live_v, d_w1)
        m1 = _pct_from_lookback(pts, live_v, d_m1)
        ytd = _pct_from_lookback(pts, live_v, d_ytd)
        y1 = _pct_from_lookback(pts, live_v, d_y1)

        pts_52 = [float(p["val"]) for p in pts if p["date"] >= d_y1] or [live_v]
        pts_52.append(live_v)
        lo52 = min(pts_52)
        hi52 = max(pts_52)
        pos52 = int(round(((live_v - lo52) / (hi52 - lo52)) * 100)) if hi52 > lo52 else 50
        pos52 = max(0, min(100, pos52))
        dec = 4 if live_v < 10 else (0 if live_v >= 10000 else 2)

        rows.append({
            "code": code,
            "name": name,
            "category": cat,
            "icon": icon,
            "url": url,
            "unit": unit,
            "price_num": live_v,
            "price": price_str,
            "d1": d1,
            "w1": w1,
            "m1": m1,
            "ytd": ytd,
            "y1": y1,
            "lo52_str": fmt_tr(lo52, dec),
            "hi52_str": fmt_tr(hi52, dec),
            "pos52": pos52,
        })

    leaders: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for pk in ("d1", "w1", "m1", "ytd", "y1"):
        valid = [r for r in rows if r.get(pk) is not None]
        sorted_desc = sorted(valid, key=lambda x: x[pk], reverse=True)
        sorted_asc = sorted(valid, key=lambda x: x[pk])
        leaders[pk] = {
            "gainers": sorted_desc[:5],
            "losers": sorted_asc[:5],
        }

    result = {
        "_ts": now,
        "updated_at": mdata.get("updated_at") or now_tr.strftime("%H:%M:%S"),
        "updated_date": mdata.get("updated_date") or now_tr.strftime("%d.%m.%Y %H:%M"),
        "count": len(rows),
        "rows": rows,
        "leaders": leaders,
    }
    if rows:
        with _SCORECARD_LOCK:
            _SCORECARD_CACHE["data"] = result
            _SCORECARD_CACHE["ts"] = now
        try:
            import database
            database.set_setting(_SCORECARD_DB_KEY, json.dumps(result, ensure_ascii=False))
        except Exception:
            pass
    return result

