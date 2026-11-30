/* Gündem Analizi — Finans Kanalı Standardı HiDPI Canvas Grafik Terminali
   (1G/1H/1A/3A/6A/YBB/1Y/5Y/10Y · Alan & Mum OHLC · MA50 & MA200 · Crosshair) */
(function () {
    "use strict";

    const RANGES = ["1g", "1h", "1a", "3a", "6a", "ybb", "1y", "5y", "10y"];
    const PERIOD_LABELS = {
        "1g": "Gün İçi (15 dk)",
        "1h": "Son 1 Hafta (Saatlik)",
        "1a": "Son 1 Ay",
        "3a": "Son 3 Ay",
        "6a": "Son 6 Ay",
        "ybb": "Yıl Başından Bugüne",
        "1y": "Son 1 Yıl",
        "5y": "Son 5 Yıl (Haftalık)",
        "10y": "Son 10 Yıl (Haftalık)",
    };

    function fmtNum(val, dec) {
        return new Intl.NumberFormat("tr-TR", {
            minimumFractionDigits: dec,
            maximumFractionDigits: dec,
        }).format(val);
    }

    function fmtAxisPrice(val, unit, dec) {
        if (val == null || isNaN(val)) return "-";
        const d = val >= 1000 && dec > 2 ? 2 : dec;
        return (unit === "$" ? "$" : "") + fmtNum(val, d);
    }

    function fmtFullPrice(val, unit, dec) {
        if (val == null || isNaN(val)) return "-";
        if (unit === "$") return "$" + fmtNum(val, dec);
        if (unit === "TL" || unit === "Puan") return fmtNum(val, dec) + " " + unit;
        return fmtNum(val, dec);
    }

    window.initGaProChart = function initGaProChart(opts) {
        const canvas = document.getElementById("ga-pro-chart");
        const box = document.getElementById("ga-pro-chart-box");
        const tip = document.getElementById("ga-chart-tip");
        if (!canvas || !box || !opts || !opts.initialHistory) return;

        const code = opts.code;
        const unit = opts.unit || "TL";
        const cache = {};
        const initHist = opts.initialHistory;
        cache[initHist.range || "1y"] = initHist;

        let activeRange = initHist.range || "1y";
        let currentHist = initHist;
        let chartMode = "area"; // "area" | "candle"
        let showMa50 = true;
        let showMa200 = true;
        let hoverIdx = -1;
        let lastCoords = [];

        function updateOhlcBar(pt, dec, hasMa) {
            if (!pt) return;
            const dEl = document.getElementById("ohlc-date");
            const oEl = document.getElementById("ohlc-o");
            const hEl = document.getElementById("ohlc-h");
            const lEl = document.getElementById("ohlc-l");
            const cEl = document.getElementById("ohlc-c");
            const m50El = document.getElementById("ohlc-ma50");
            const m200El = document.getElementById("ohlc-ma200");

            if (dEl) dEl.innerText = pt.l || pt.d || "";
            if (oEl) oEl.innerText = fmtAxisPrice(pt.o !== undefined ? pt.o : pt.v, unit, dec);
            if (hEl) hEl.innerText = fmtAxisPrice(pt.h !== undefined ? pt.h : pt.v, unit, dec);
            if (lEl) lEl.innerText = fmtAxisPrice(pt.lo !== undefined ? pt.lo : pt.v, unit, dec);
            if (cEl) {
                const isUpCandle = pt.v >= (pt.o !== undefined ? pt.o : pt.v);
                cEl.innerText = fmtFullPrice(pt.v, unit, dec);
                cEl.className = "font-extrabold " + (isUpCandle ? "text-emerald-700" : "text-red-700");
            }
            if (m50El) m50El.innerText = (hasMa && showMa50 && pt.ma50 != null) ? fmtAxisPrice(pt.ma50, unit, dec) : "-";
            if (m200El) m200El.innerText = (hasMa && showMa200 && pt.ma != null) ? fmtAxisPrice(pt.ma, unit, dec) : "-";
        }

        function updateSummaryUi(h) {
            const chg = Number(h.change_pct || 0);
            const badge = document.getElementById("chart-chg-badge");
            if (badge) {
                badge.className = "ga-delta " + (chg >= 0 ? "ga-delta-up" : "ga-delta-down");
                badge.innerText = (chg >= 0 ? "▲ %" : "▼ %") + Math.abs(chg).toFixed(2);
            }
            const minEl = document.getElementById("chart-min");
            const maxEl = document.getElementById("chart-max");
            const ma50El = document.getElementById("chart-ma50");
            const maEl = document.getElementById("chart-ma200");
            const maDiffEl = document.getElementById("chart-ma-diff");
            const periodEl = document.getElementById("chart-period-lbl");

            if (minEl) minEl.innerText = h.min_str || "-";
            if (maxEl) maxEl.innerText = h.max_str || "-";
            if (ma50El) ma50El.innerText = h.ma50_str || "-";
            if (maEl) maEl.innerText = h.ma200_str || "-";
            if (maDiffEl) {
                if (h.ma200_diff_pct !== null && h.ma200_diff_pct !== undefined) {
                    const df = Number(h.ma200_diff_pct);
                    maDiffEl.innerText = (df >= 0 ? " (+" : " (") + df.toFixed(1) + "%)";
                    maDiffEl.className = "text-[11px] font-bold " + (df >= 0 ? "text-emerald-700" : "text-red-700");
                } else {
                    maDiffEl.innerText = "";
                }
            }
            if (periodEl) {
                periodEl.innerText = (PERIOD_LABELS[activeRange] || "Son 1 Yıl") + " · " + (h.days || 0) + " mum/veri";
            }
            const pts = h.points || [];
            if (pts.length) {
                const dec = h.decimals !== undefined ? h.decimals : 2;
                updateOhlcBar(pts[pts.length - 1], dec, Boolean(h.has_ma));
            }
        }

        function drawMaLine(ctx, coords, key, color, dashed) {
            ctx.save();
            ctx.beginPath();
            let started = false;
            for (let i = 0; i < coords.length; i++) {
                const y = coords[i][key];
                if (y === null || y === undefined) continue;
                if (!started) { ctx.moveTo(coords[i].x, y); started = true; }
                else ctx.lineTo(coords[i].x, y);
            }
            if (started) {
                if (dashed) ctx.setLineDash([6, 4]);
                ctx.strokeStyle = color;
                ctx.lineWidth = dashed ? 1.8 : 1.5;
                ctx.stroke();
            }
            ctx.restore();
        }

        function draw() {
            const h = currentHist;
            const pts = (h && h.points) || [];
            if (pts.length < 2) return;

            const rect = box.getBoundingClientRect();
            const W = Math.max(280, Math.floor(rect.width));
            const H = Math.max(220, Math.floor(rect.height));
            const dpr = Math.min(2.5, window.devicePixelRatio || 1);

            if (canvas.width !== Math.floor(W * dpr) || canvas.height !== Math.floor(H * dpr)) {
                canvas.width = Math.floor(W * dpr);
                canvas.height = Math.floor(H * dpr);
            }
            const ctx = canvas.getContext("2d");
            if (!ctx) return;

            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            ctx.clearRect(0, 0, W, H);

            const dec = h.decimals !== undefined ? h.decimals : 2;
            const isMobile = W < 520;
            const padL = isMobile ? 8 : 12;
            const padR = isMobile ? 64 : 78;
            const padT = 16;
            const padB = 26;
            const plotW = W - padL - padR;
            const plotH = H - padT - padB;
            const useMa = Boolean(h.has_ma);

            let minV = Infinity;
            let maxV = -Infinity;
            for (let i = 0; i < pts.length; i++) {
                const p = pts[i];
                const pLo = (chartMode === "candle" && p.lo !== undefined) ? p.lo : p.v;
                const pHi = (chartMode === "candle" && p.h !== undefined) ? p.h : p.v;
                if (pLo < minV) minV = pLo;
                if (pHi > maxV) maxV = pHi;
                if (useMa && showMa50 && p.ma50 != null) {
                    if (p.ma50 < minV) minV = p.ma50;
                    if (p.ma50 > maxV) maxV = p.ma50;
                }
                if (useMa && showMa200 && p.ma != null) {
                    if (p.ma < minV) minV = p.ma;
                    if (p.ma > maxV) maxV = p.ma;
                }
            }
            const rawSpan = maxV - minV;
            const padVal = rawSpan > 0 ? rawSpan * 0.08 : (maxV * 0.02 || 1);
            minV = Math.max(0, minV - padVal);
            maxV = maxV + padVal;
            const span = (maxV - minV) || 1;
            const yOf = (val) => padT + (1 - (val - minV) / span) * plotH;

            const isUpPeriod = pts[pts.length - 1].v >= pts[0].v;
            const periodColor = isUpPeriod ? "#059669" : "#dc2626";
            const gradTop = isUpPeriod ? "rgba(5, 150, 105, 0.22)" : "rgba(220, 38, 38, 0.20)";

            // 1. Yatay kılavuz çizgileri + Sağ Y-ekseni cetveli
            const steps = 4;
            ctx.font = "600 11px Inter, -apple-system, sans-serif";
            ctx.textBaseline = "middle";
            ctx.textAlign = "left";
            for (let s = 0; s <= steps; s++) {
                const ratio = s / steps;
                const y = padT + ratio * plotH;
                const val = maxV - ratio * span;
                ctx.save();
                ctx.strokeStyle = s === steps ? "#e2e8f0" : "#f1f5f9";
                ctx.lineWidth = 1;
                if (s < steps) ctx.setLineDash([4, 4]);
                ctx.beginPath();
                ctx.moveTo(padL, y);
                ctx.lineTo(padL + plotW, y);
                ctx.stroke();
                ctx.restore();
                ctx.fillStyle = "#64748b";
                ctx.fillText(fmtAxisPrice(val, unit, dec), padL + plotW + 8, y);
            }

            // 2. X-ekseni tarih etiketleri
            const tickCount = isMobile ? 4 : 6;
            ctx.font = "600 10.5px Inter, -apple-system, sans-serif";
            ctx.fillStyle = "#64748b";
            ctx.textBaseline = "top";
            for (let t = 0; t < tickCount; t++) {
                const idx = Math.round((t / (tickCount - 1)) * (pts.length - 1));
                const x = padL + (idx / (pts.length - 1)) * plotW;
                ctx.textAlign = t === 0 ? "left" : (t === tickCount - 1 ? "right" : "center");
                ctx.fillText(pts[idx].l || "", x, padT + plotH + 8);
            }

            // 3. Nokta koordinatları
            const candlePadX = chartMode === "candle" ? Math.max(4, Math.min(12, plotW / (pts.length * 2))) : 0;
            const innerW = Math.max(10, plotW - candlePadX * 2);
            lastCoords = pts.map((p, i) => ({
                x: padL + candlePadX + (i / (pts.length - 1)) * innerW,
                y: yOf(p.v),
                oY: yOf(p.o !== undefined ? p.o : p.v),
                hY: yOf(p.h !== undefined ? p.h : p.v),
                lY: yOf(p.lo !== undefined ? p.lo : p.v),
                ma50Y: (p.ma50 != null) ? yOf(p.ma50) : null,
                ma200Y: (p.ma != null) ? yOf(p.ma) : null,
                p,
            }));

            // 4. ALAN veya MUM çizimi
            if (chartMode === "candle") {
                const slot = innerW / Math.max(1, pts.length);
                const bodyW = Math.max(1.5, Math.min(10, slot * 0.68));
                for (let i = 0; i < lastCoords.length; i++) {
                    const c = lastCoords[i];
                    const up = c.p.v >= (c.p.o !== undefined ? c.p.o : c.p.v);
                    const col = up ? "#059669" : "#dc2626";
                    ctx.strokeStyle = col;
                    ctx.fillStyle = col;
                    ctx.lineWidth = Math.max(1, Math.min(1.8, bodyW * 0.25));
                    // Fitil
                    ctx.beginPath();
                    ctx.moveTo(c.x, c.hY);
                    ctx.lineTo(c.x, c.lY);
                    ctx.stroke();
                    // Gövde
                    const topY = Math.min(c.oY, c.y);
                    const boxH = Math.max(1.5, Math.abs(c.y - c.oY));
                    ctx.fillRect(c.x - bodyW / 2, topY, bodyW, boxH);
                }
            } else {
                const grad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
                grad.addColorStop(0, gradTop);
                grad.addColorStop(1, "rgba(255,255,255,0)");
                ctx.beginPath();
                for (let i = 0; i < lastCoords.length; i++) {
                    if (i === 0) ctx.moveTo(lastCoords[i].x, lastCoords[i].y);
                    else ctx.lineTo(lastCoords[i].x, lastCoords[i].y);
                }
                ctx.lineTo(lastCoords[lastCoords.length - 1].x, padT + plotH);
                ctx.lineTo(lastCoords[0].x, padT + plotH);
                ctx.closePath();
                ctx.fillStyle = grad;
                ctx.fill();

                ctx.beginPath();
                for (let i = 0; i < lastCoords.length; i++) {
                    if (i === 0) ctx.moveTo(lastCoords[i].x, lastCoords[i].y);
                    else ctx.lineTo(lastCoords[i].x, lastCoords[i].y);
                }
                ctx.strokeStyle = periodColor;
                ctx.lineWidth = 2.2;
                ctx.lineJoin = "round";
                ctx.lineCap = "round";
                ctx.stroke();
            }

            // 5. Hareketli Ortalamalar (MA50 mavi + MA200 kehribar kesik)
            if (useMa && showMa50) drawMaLine(ctx, lastCoords, "ma50Y", "#2563eb", false);
            if (useMa && showMa200) drawMaLine(ctx, lastCoords, "ma200Y", "#d97706", true);

            // 6. Sağ eksen güncel fiyat etiketi
            const lastC = lastCoords[lastCoords.length - 1];
            const pillTxt = fmtAxisPrice(lastC.p.v, unit, dec);
            const pillW = padR - 6;
            const pillH = 20;
            const pillY = Math.max(padT + 2, Math.min(padT + plotH - pillH, lastC.y - pillH / 2));
            ctx.fillStyle = periodColor;
            ctx.beginPath();
            if (ctx.roundRect) ctx.roundRect(padL + plotW + 4, pillY, pillW, pillH, 5);
            else ctx.rect(padL + plotW + 4, pillY, pillW, pillH);
            ctx.fill();
            ctx.fillStyle = "#ffffff";
            ctx.font = "700 10.5px Inter, -apple-system, sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(pillTxt, padL + plotW + 4 + pillW / 2, pillY + pillH / 2);

            // 7. Aktif Crosshair & Tooltip
            if (hoverIdx >= 0 && hoverIdx < lastCoords.length) {
                const hc = lastCoords[hoverIdx];
                updateOhlcBar(hc.p, dec, useMa);
                ctx.save();
                ctx.strokeStyle = "#94a3b8";
                ctx.lineWidth = 1;
                ctx.setLineDash([4, 4]);
                ctx.beginPath();
                ctx.moveTo(hc.x, padT);
                ctx.lineTo(hc.x, padT + plotH);
                ctx.moveTo(padL, hc.y);
                ctx.lineTo(padL + plotW, hc.y);
                ctx.stroke();
                ctx.restore();

                if (useMa && showMa50 && hc.ma50Y !== null) {
                    ctx.beginPath();
                    ctx.arc(hc.x, hc.ma50Y, 3.5, 0, Math.PI * 2);
                    ctx.fillStyle = "#2563eb";
                    ctx.fill();
                }
                if (useMa && showMa200 && hc.ma200Y !== null) {
                    ctx.beginPath();
                    ctx.arc(hc.x, hc.ma200Y, 3.5, 0, Math.PI * 2);
                    ctx.fillStyle = "#d97706";
                    ctx.fill();
                }

                ctx.beginPath();
                ctx.arc(hc.x, hc.y, 5, 0, Math.PI * 2);
                ctx.fillStyle = periodColor;
                ctx.fill();
                ctx.strokeStyle = "#ffffff";
                ctx.lineWidth = 2;
                ctx.stroke();

                if (tip) {
                    const p0 = pts[0].v;
                    const diffPct = p0 > 0 ? (((hc.p.v - p0) / p0) * 100) : 0;
                    const ma50Html = (useMa && showMa50 && hc.p.ma50 != null)
                        ? '<div style="color:#93c5fd;">MA50: <strong>' + fmtFullPrice(hc.p.ma50, unit, dec) + "</strong></div>" : "";
                    const ma200Html = (useMa && showMa200 && hc.p.ma != null)
                        ? '<div style="color:#fbbf24;">MA200: <strong>' + fmtFullPrice(hc.p.ma, unit, dec) + "</strong></div>" : "";
                    tip.innerHTML =
                        '<div style="color:#94a3b8;font-size:10.5px;font-weight:600;">' + (hc.p.l || hc.p.d) + "</div>" +
                        '<div style="font-size:13px;font-weight:800;">' + fmtFullPrice(hc.p.v, unit, dec) + "</div>" +
                        '<div style="color:#cbd5e1;font-size:10.5px;">A: ' + fmtAxisPrice(hc.p.o, unit, dec) + ' · Y: ' + fmtAxisPrice(hc.p.h, unit, dec) + ' · D: ' + fmtAxisPrice(hc.p.lo, unit, dec) + "</div>" +
                        ma50Html + ma200Html +
                        '<div style="font-size:10.5px;color:' + (diffPct >= 0 ? "#34d399" : "#f87171") + ';">Dönem Farkı: ' + (diffPct >= 0 ? "+" : "") + diffPct.toFixed(2) + "%</div>";
                    tip.classList.remove("hidden");
                    const tipW = tip.offsetWidth || 180;
                    const tipH = tip.offsetHeight || 78;
                    let left = hc.x + 14;
                    if (left + tipW > W - padR) left = Math.max(8, hc.x - tipW - 14);
                    const top = Math.max(6, Math.min(H - tipH - 28, hc.y - tipH / 2));
                    tip.style.left = left + "px";
                    tip.style.top = top + "px";
                }
            } else {
                if (tip) tip.classList.add("hidden");
                updateOhlcBar(pts[pts.length - 1], dec, useMa);
                if (chartMode === "area") {
                    ctx.beginPath();
                    ctx.arc(lastC.x, lastC.y, 4.5, 0, Math.PI * 2);
                    ctx.fillStyle = periodColor;
                    ctx.fill();
                    ctx.strokeStyle = "#ffffff";
                    ctx.lineWidth = 2;
                    ctx.stroke();
                }
            }
        }

        function handlePointer(clientX) {
            if (!lastCoords.length) return;
            const rect = canvas.getBoundingClientRect();
            const relX = clientX - rect.left;
            let best = 0;
            let bestDist = Infinity;
            for (let i = 0; i < lastCoords.length; i++) {
                const d = Math.abs(lastCoords[i].x - relX);
                if (d < bestDist) { bestDist = d; best = i; }
            }
            if (hoverIdx !== best) {
                hoverIdx = best;
                draw();
            }
        }

        canvas.addEventListener("mousemove", function (e) { handlePointer(e.clientX); });
        canvas.addEventListener("mouseleave", function () { hoverIdx = -1; draw(); });
        canvas.addEventListener("touchstart", function (e) {
            if (e.touches && e.touches[0]) handlePointer(e.touches[0].clientX);
        }, { passive: true });
        canvas.addEventListener("touchmove", function (e) {
            if (e.touches && e.touches[0]) handlePointer(e.touches[0].clientX);
        }, { passive: true });
        canvas.addEventListener("touchend", function () { hoverIdx = -1; draw(); }, { passive: true });

        window.setGaChartRange = function (rk) {
            activeRange = rk;
            RANGES.forEach(k => {
                const b = document.getElementById("btn-chart-" + k);
                if (b) b.classList.toggle("active", k === rk);
            });
            hoverIdx = -1;
            if (cache[rk]) {
                currentHist = cache[rk];
                updateSummaryUi(currentHist);
                draw();
                return;
            }
            const pLbl = document.getElementById("chart-period-lbl");
            if (pLbl) pLbl.innerText = "Yükleniyor...";
            fetch("/api/asset-history?code=" + encodeURIComponent(code) + "&range=" + encodeURIComponent(rk))
                .then(r => r.json())
                .then(res => {
                    if (res && res.ok && res.history && res.history.points && res.history.points.length >= 2) {
                        cache[rk] = res.history;
                        if (activeRange === rk) {
                            currentHist = res.history;
                            updateSummaryUi(currentHist);
                            draw();
                        }
                    } else {
                        updateSummaryUi(currentHist);
                    }
                })
                .catch(() => { updateSummaryUi(currentHist); });
        };

        window.setGaChartMode = function (mode) {
            chartMode = (mode === "candle") ? "candle" : "area";
            const bA = document.getElementById("btn-mode-area");
            const bC = document.getElementById("btn-mode-candle");
            if (bA) bA.classList.toggle("active", chartMode === "area");
            if (bC) bC.classList.toggle("active", chartMode === "candle");
            draw();
        };

        window.toggleGaMa50 = function () {
            showMa50 = !showMa50;
            const btn = document.getElementById("btn-ma50-toggle");
            if (btn) btn.classList.toggle("active", showMa50);
            draw();
        };

        window.toggleGaMa200 = function () {
            showMa200 = !showMa200;
            const btn = document.getElementById("btn-ma200-toggle");
            if (btn) btn.classList.toggle("active", showMa200);
            draw();
        };

        if (typeof ResizeObserver !== "undefined") {
            new ResizeObserver(() => draw()).observe(box);
        } else {
            window.addEventListener("resize", draw);
        }

        updateSummaryUi(currentHist);
        draw();
    };
})();
