/* Gündem Analizi — 10 Yıllık Çoklu Yatırım Kıyaslayıcı HiDPI Canvas Motoru */
(function () {
    "use strict";

    function fmtNum(val, dec) {
        return new Intl.NumberFormat("tr-TR", {
            minimumFractionDigits: dec,
            maximumFractionDigits: dec,
        }).format(val);
    }

    function fmtTL(val) {
        if (val == null || isNaN(val)) return "-";
        const dec = Math.abs(val) < 100 ? 2 : 0;
        return fmtNum(val, dec) + " TL";
    }

    function fmtShortTL(val) {
        if (val == null || isNaN(val)) return "-";
        const abs = Math.abs(val);
        if (abs >= 1e9) return (val / 1e9).toFixed(1).replace(".", ",") + " Mr";
        if (abs >= 1e6) return (val / 1e6).toFixed(2).replace(".", ",") + " Mn";
        if (abs >= 1e3) return Math.round(val / 1e3).toLocaleString("tr-TR") + " B";
        return Math.round(val).toString();
    }

    window.initGaCompareTerminal = function initGaCompareTerminal(initialBundle) {
        const canvas = document.getElementById("ga-cmp-chart");
        const box = document.getElementById("ga-cmp-box");
        const tip = document.getElementById("ga-cmp-tip");
        if (!canvas || !box || !initialBundle) return;

        let bundle = initialBundle;
        let selectedCodes = (initialBundle.selected_codes || []).slice(0, 6);
        let activeRange = initialBundle.range || "5y";
        let amount = 100000;
        let scaleMode = "linear"; // "linear" | "log"
        let hoverIdx = -1;
        let isLoading = false;

        function getAmount() {
            const el = document.getElementById("cmp-amount");
            const v = parseFloat(el ? el.value : 100000);
            return isFinite(v) && v > 0 ? v : 100000;
        }

        function renderChips() {
            const wrap = document.getElementById("cmp-chips");
            if (!wrap) return;
            const cat = bundle.catalog || [];
            wrap.innerHTML = cat.map(c => {
                const on = selectedCodes.includes(c.code);
                return '<button type="button" data-code="' + c.code + '" class="ga-chip ' + (on ? 'active' : '') + '">' +
                    '<span class="ga-chip-dot" style="background:' + c.color + '"></span>' +
                    '<span>' + c.short + '</span>' +
                    '</button>';
            }).join("");
            wrap.querySelectorAll("button[data-code]").forEach(btn => {
                btn.addEventListener("click", () => {
                    const code = btn.getAttribute("data-code");
                    const idx = selectedCodes.indexOf(code);
                    if (idx >= 0) {
                        if (selectedCodes.length <= 2) return; // En az 2 varlık kıyaslanır
                        selectedCodes.splice(idx, 1);
                    } else {
                        if (selectedCodes.length >= 6) selectedCodes.shift();
                        selectedCodes.push(code);
                    }
                    fetchAndRender();
                });
            });
        }

        function renderLegend() {
            const leg = document.getElementById("cmp-legend");
            if (!leg) return;
            const items = bundle.items || [];
            leg.innerHTML = items.map(it => {
                const finVal = amount * (it.norm_vals[it.norm_vals.length - 1] / 100);
                const ret = Number(it.return_pct || 0);
                return '<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-50 border border-slate-200 text-xs font-bold text-slate-800">' +
                    '<span class="ga-chip-dot" style="background:' + it.color + '"></span>' +
                    '<span>' + it.short + '</span>' +
                    '<span class="ga-num ' + (ret >= 0 ? 'text-emerald-700' : 'text-red-700') + '">' + (ret >= 0 ? '+%' : '-%') + Math.abs(ret).toFixed(1) + '</span>' +
                    '<span class="text-slate-400 font-normal hidden sm:inline">(' + fmtTL(finVal) + ')</span>' +
                    '</span>';
            }).join("");
        }

        function renderKpisAndTable() {
            const items = bundle.items || [];
            const rngLabelMap = {
                "1a": "1 Ay", "3a": "3 Ay", "6a": "6 Ay", "ybb": "Yılbaşı",
                "1y": "1 Yıl", "3y": "3 Yıl", "5y": "5 Yıl", "10y": "10 Yıl",
            };
            const rLbl = rngLabelMap[activeRange] || activeRange.toUpperCase();
            if (items.length) {
                const top = items[0];
                const bot = items[items.length - 1];
                const topVal = amount * (top.norm_vals[top.norm_vals.length - 1] / 100);
                const botVal = amount * (bot.norm_vals[bot.norm_vals.length - 1] / 100);
                const setTxt = (id, t) => { const e = document.getElementById(id); if (e) e.innerText = t; };
                setTxt("cmp-top-name", top.name + " (#1)");
                setTxt("cmp-top-val", fmtTL(topVal));
                setTxt("cmp-top-sub", rLbl + " önce yatırılan " + fmtTL(amount) + " bugün " + top.multiplier + " katına ulaştı (%" + top.return_pct + ")");
                setTxt("cmp-span-lbl", (bundle.start_label || "-") + " → " + (bundle.end_label || "Bugün"));
                setTxt("cmp-gap-val", "+" + fmtTL(Math.max(0, topVal - botVal)));
                setTxt("cmp-bot-name", bot.short + " ile fark");
                setTxt("cmp-bot-val", fmtTL(botVal) + " (%" + bot.return_pct + ")");
            }

            const tbody = document.getElementById("cmp-tbody");
            if (tbody) {
                tbody.innerHTML = items.map((it, idx) => {
                    const endVal = amount * (it.norm_vals[it.norm_vals.length - 1] / 100);
                    const profit = endVal - amount;
                    const ret = Number(it.return_pct || 0);
                    const up = ret >= 0;
                    const cagr = it.cagr_pct != null ? ("%" + it.cagr_pct) : "-";
                    return '<tr>' +
                        '<td><span class="ga-rank-num ' + (idx === 0 ? 'top1' : '') + '">' + (idx + 1) + '</span></td>' +
                        '<td><a href="' + it.url + '" class="inline-flex items-center gap-2 font-bold text-slate-900 hover:text-red-600 transition">' +
                        '<span class="ga-chip-dot" style="background:' + it.color + '"></span>' +
                        '<span>' + it.name + '</span></a></td>' +
                        '<td class="text-right text-slate-500 ga-col-md">' + it.start_price_str + '</td>' +
                        '<td class="text-right text-slate-700 ga-col-md">' + it.end_price_str + '</td>' +
                        '<td class="text-right font-extrabold text-slate-900">' + fmtTL(endVal) + '</td>' +
                        '<td class="text-right font-semibold ga-col-lg ' + (profit >= 0 ? 'text-emerald-700' : 'text-red-700') + '">' + (profit >= 0 ? '+' : '') + fmtTL(profit) + '</td>' +
                        '<td class="text-right"><span class="ga-delta ' + (up ? 'ga-delta-up' : 'ga-delta-down') + '">' + (up ? '▲ %' : '▼ %') + Math.abs(ret).toFixed(1) + '</span></td>' +
                        '<td class="text-right font-bold text-slate-700 ga-col-lg">' + cagr + '</td>' +
                        '</tr>';
                }).join("");
            }
        }

        function draw() {
            const items = bundle.items || [];
            const dates = bundle.aligned_dates || [];
            const labels = bundle.aligned_labels || dates;
            if (!items.length || dates.length < 2) return;

            const dpr = Math.min(window.devicePixelRatio || 1, 2);
            const W = box.clientWidth;
            const H = Math.max(300, Math.min(430, Math.round(W * 0.46)));
            canvas.width = Math.round(W * dpr);
            canvas.height = Math.round(H * dpr);
            canvas.style.width = W + "px";
            canvas.style.height = H + "px";

            const ctx = canvas.getContext("2d");
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            ctx.clearRect(0, 0, W, H);

            const isMob = W < 540;
            const padL = 12;
            const padR = isMob ? 64 : 78;
            const padT = 18;
            const padB = 28;
            const plotW = Math.max(60, W - padL - padR);
            const plotH = Math.max(80, H - padT - padB);
            const n = dates.length;

            // Tüm serilerde TL tutarı değerlerini hesapla
            const seriesVals = items.map(it => it.norm_vals.map(nv => amount * (nv / 100)));
            let lo = Infinity, hi = -Infinity;
            seriesVals.forEach(arr => arr.forEach(v => {
                if (v < lo) lo = v;
                if (v > hi) hi = v;
            }));
            if (lo <= 0) lo = 1;
            if (hi <= lo) hi = lo * 1.1;

            let yFn;
            if (scaleMode === "log" && lo > 0 && hi > lo) {
                const lMin = Math.log10(lo * 0.94);
                const lMax = Math.log10(hi * 1.06);
                yFn = v => padT + (1 - (Math.log10(Math.max(1, v)) - lMin) / Math.max(0.001, lMax - lMin)) * plotH;
            } else {
                const padSpan = (hi - lo) * 0.08;
                const yMin = Math.max(0, lo - padSpan);
                const yMax = hi + padSpan;
                yFn = v => padT + (1 - (v - yMin) / Math.max(1e-6, yMax - yMin)) * plotH;
            }
            const xFn = i => padL + (i / Math.max(1, n - 1)) * plotW;

            // Arka plan ızgara
            ctx.strokeStyle = "#e2e8f0";
            ctx.lineWidth = 1;
            ctx.font = "600 10.5px Inter, -apple-system, sans-serif";
            ctx.fillStyle = "#64748b";
            ctx.textAlign = "left";
            const gridSteps = 5;
            for (let g = 0; g <= gridSteps; g++) {
                const ratio = g / gridSteps;
                const y = padT + ratio * plotH;
                ctx.beginPath();
                ctx.moveTo(padL, y);
                ctx.lineTo(W - padR, y);
                ctx.stroke();

                let gv;
                if (scaleMode === "log") {
                    const lMin = Math.log10(lo * 0.94);
                    const lMax = Math.log10(hi * 1.06);
                    gv = Math.pow(10, lMax - ratio * (lMax - lMin));
                } else {
                    const padSpan = (hi - lo) * 0.08;
                    const yMin = Math.max(0, lo - padSpan);
                    const yMax = hi + padSpan;
                    gv = yMax - ratio * (yMax - yMin);
                }
                ctx.fillText(fmtShortTL(gv) + " TL", W - padR + 6, y + 3.5);
            }

            // Başlangıç anapara referans çizgisi
            const yBase = yFn(amount);
            if (yBase >= padT && yBase <= padT + plotH) {
                ctx.save();
                ctx.strokeStyle = "#94a3b8";
                ctx.setLineDash([4, 4]);
                ctx.beginPath();
                ctx.moveTo(padL, yBase);
                ctx.lineTo(W - padR, yBase);
                ctx.stroke();
                ctx.restore();
            }

            // Çizgiler (alttan üste doğru çiz ki #1 kazanan en üstte net kalsın)
            for (let si = items.length - 1; si >= 0; si--) {
                const it = items[si];
                const vals = seriesVals[si];
                ctx.save();
                ctx.strokeStyle = it.color;
                ctx.lineWidth = si === 0 ? 2.8 : 2.0;
                ctx.lineJoin = "round";
                ctx.lineCap = "round";
                ctx.beginPath();
                for (let i = 0; i < n; i++) {
                    const x = xFn(i);
                    const y = yFn(vals[i]);
                    if (i === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }
                ctx.stroke();

                // Son nokta dairesi
                const lx = xFn(n - 1);
                const ly = yFn(vals[n - 1]);
                ctx.fillStyle = it.color;
                ctx.beginPath();
                ctx.arc(lx, ly, si === 0 ? 4.2 : 3.2, 0, Math.PI * 2);
                ctx.fill();
                ctx.restore();
            }

            // Alt X tarih etiketleri
            const xTicks = isMob ? 4 : 6;
            ctx.fillStyle = "#64748b";
            ctx.textAlign = "center";
            ctx.font = "600 10px Inter, sans-serif";
            for (let t = 0; t < xTicks; t++) {
                const idx = Math.round((t / Math.max(1, xTicks - 1)) * (n - 1));
                let x = xFn(idx);
                if (t === 0) x = Math.max(x, padL + 26);
                if (t === xTicks - 1) x = Math.min(x, W - padR - 26);
                ctx.fillText(labels[idx] || dates[idx], x, H - 8);
            }

            // Crosshair
            if (hoverIdx >= 0 && hoverIdx < n) {
                const hx = xFn(hoverIdx);
                ctx.save();
                ctx.strokeStyle = "#475569";
                ctx.lineWidth = 1;
                ctx.setLineDash([3, 3]);
                ctx.beginPath();
                ctx.moveTo(hx, padT);
                ctx.lineTo(hx, padT + plotH);
                ctx.stroke();
                ctx.restore();

                const ranked = items.map((it, si) => {
                    const val = seriesVals[si][hoverIdx];
                    const ret = ((val - amount) / amount) * 100;
                    return { it, val, ret, y: yFn(val) };
                }).sort((a, b) => b.val - a.val);

                ranked.forEach(r => {
                    ctx.fillStyle = r.it.color;
                    ctx.beginPath();
                    ctx.arc(hx, r.y, 4.2, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.strokeStyle = "#ffffff";
                    ctx.lineWidth = 1.5;
                    ctx.stroke();
                });

                if (tip) {
                    const rowsHtml = ranked.map(r =>
                        '<div class="flex items-center justify-between gap-3 text-[11px]">' +
                        '<span class="flex items-center gap-1.5"><span style="width:7px;height:7px;border-radius:50%;display:inline-block;background:' + r.it.color + '"></span>' + r.it.short + '</span>' +
                        '<span class="font-bold ga-num">' + fmtTL(r.val) + ' <span class="' + (r.ret >= 0 ? 'text-emerald-400' : 'text-red-400') + '">(' + (r.ret >= 0 ? '+' : '') + r.ret.toFixed(1) + '%)</span></span>' +
                        '</div>'
                    ).join("");
                    tip.innerHTML = '<div class="font-bold text-slate-300 text-[10px] mb-1 border-b border-slate-700 pb-1">' + (labels[hoverIdx] || dates[hoverIdx]) + '</div>' + rowsHtml;
                    tip.classList.remove("hidden");
                    const tw = tip.offsetWidth || 200;
                    const leftPos = hx + tw + 16 > W - padR ? Math.max(8, hx - tw - 12) : hx + 12;
                    tip.style.left = leftPos + "px";
                    tip.style.top = "14px";
                }
            } else if (tip) {
                tip.classList.add("hidden");
            }
        }

        function refreshAll() {
            amount = getAmount();
            renderChips();
            renderLegend();
            renderKpisAndTable();
            draw();
        }

        async function fetchAndRender() {
            if (isLoading) return;
            isLoading = true;
            const st = document.getElementById("cmp-loading");
            if (st) st.classList.remove("hidden");
            try {
                const qs = new URLSearchParams({
                    range: activeRange,
                    codes: selectedCodes.join(","),
                });
                const res = await fetch("/api/piyasalar/kiyasla?" + qs.toString());
                const j = await res.json();
                if (j && j.ok && j.bundle && j.bundle.items && j.bundle.items.length) {
                    bundle = j.bundle;
                    selectedCodes = bundle.selected_codes || selectedCodes;
                    hoverIdx = -1;
                }
            } catch (e) {
            } finally {
                isLoading = false;
                if (st) st.classList.add("hidden");
                refreshAll();
            }
        }

        // Olay dinleyicileri
        document.querySelectorAll("[data-cmp-range]").forEach(btn => {
            btn.addEventListener("click", () => {
                activeRange = btn.getAttribute("data-cmp-range");
                document.querySelectorAll("[data-cmp-range]").forEach(b => b.classList.toggle("active", b === btn));
                fetchAndRender();
            });
        });
        document.querySelectorAll("[data-cmp-scale]").forEach(btn => {
            btn.addEventListener("click", () => {
                scaleMode = btn.getAttribute("data-cmp-scale");
                document.querySelectorAll("[data-cmp-scale]").forEach(b => b.classList.toggle("active", b === btn));
                draw();
            });
        });
        document.querySelectorAll("[data-cmp-amt]").forEach(btn => {
            btn.addEventListener("click", () => {
                const inp = document.getElementById("cmp-amount");
                if (inp) inp.value = btn.getAttribute("data-cmp-amt");
                refreshAll();
            });
        });
        const amtInp = document.getElementById("cmp-amount");
        if (amtInp) amtInp.addEventListener("input", refreshAll);

        function onMove(clientX) {
            const rect = canvas.getBoundingClientRect();
            const isMob = rect.width < 540;
            const padL = 12, padR = isMob ? 64 : 78;
            const plotW = Math.max(60, rect.width - padL - padR);
            const rel = (clientX - rect.left - padL) / plotW;
            const n = (bundle.aligned_dates || []).length;
            if (!n) return;
            hoverIdx = Math.max(0, Math.min(n - 1, Math.round(rel * (n - 1))));
            draw();
        }
        canvas.addEventListener("mousemove", e => onMove(e.clientX));
        canvas.addEventListener("touchmove", e => {
            if (e.touches && e.touches[0]) onMove(e.touches[0].clientX);
        }, { passive: true });
        canvas.addEventListener("mouseleave", () => { hoverIdx = -1; draw(); });
        window.addEventListener("resize", draw);

        refreshAll();
    };
})();
