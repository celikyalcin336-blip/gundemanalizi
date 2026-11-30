(function () {
    "use strict";

    function initLucideSafe() {
        if (typeof lucide !== "undefined" && lucide.createIcons) {
            try { lucide.createIcons(); } catch (e) {}
        }
    }
    window.initLucideSafe = initLucideSafe;
    initLucideSafe();
    window.addEventListener("DOMContentLoaded", initLucideSafe);
    window.addEventListener("load", initLucideSafe);

    function acceptCookies(mode) {
        var val = mode || "accepted";
        try { localStorage.setItem("ga_cookie_consent", val); } catch (e) {}
        var cb = document.getElementById("cookie-banner");
        if (cb) cb.classList.add("hidden");
        if (typeof gtag === "function") {
            var granted = (val === "accepted") ? "granted" : "denied";
            gtag("consent", "update", {
                "ad_storage": granted,
                "ad_user_data": granted,
                "ad_personalization": granted,
                "analytics_storage": granted
            });
        }
    }
    window.acceptCookies = acceptCookies;

    function copyArticleLink(btn) {
        var cfg = window.__GA_ARTICLE__ || {};
        var link = cfg.canonicalUrl || window.location.href;
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(link).catch(function () {});
        }
        if (btn) {
            var orig = btn.innerText;
            btn.innerText = "Kopyalandı ✓";
            setTimeout(function () { btn.innerText = orig; }, 2000);
        }
    }
    window.copyArticleLink = copyArticleLink;

    function openIhbarModal() {
        var el = document.getElementById("ihbar-modal");
        if (el) el.classList.remove("hidden");
    }
    function closeIhbarModal() {
        var el = document.getElementById("ihbar-modal");
        if (el) el.classList.add("hidden");
    }
    window.openIhbarModal = openIhbarModal;
    window.closeIhbarModal = closeIhbarModal;

    async function submitIhbarForm(e) {
        e.preventDefault();
        var btn = document.getElementById("ih-submit");
        var st = document.getElementById("ih-status");
        if (!btn || !st) return;
        btn.disabled = true;
        btn.innerText = "⏳ Gönderiliyor...";
        st.className = "hidden";

        var fd = new FormData();
        fd.append("message", (document.getElementById("ih-msg") || {}).value || "");
        fd.append("contact", (document.getElementById("ih-contact") || {}).value || "");
        var fInput = document.getElementById("ih-file");
        if (fInput && fInput.files && fInput.files.length > 0) {
            fd.append("media_file", fInput.files[0]);
        }

        try {
            var res = await fetch("/api/ihbar", { method: "POST", body: fd });
            var data = await res.json();
            st.classList.remove("hidden");
            if (res.ok && data.ok) {
                st.className = "p-3 rounded-xl text-xs font-bold text-center bg-emerald-950 text-emerald-300 border border-emerald-500/40";
                st.innerText = "✅ " + data.message;
                var form = document.getElementById("ihbar-form");
                if (form) form.reset();
                setTimeout(function () { closeIhbarModal(); }, 2500);
            } else {
                st.className = "p-3 rounded-xl text-xs font-bold text-center bg-red-950 text-red-300 border border-red-500/40";
                st.innerText = "❌ Hata: " + (data.detail || "Gönderilemedi");
            }
        } catch (err) {
            st.className = "p-3 rounded-xl text-xs font-bold text-center bg-red-950 text-red-300 border border-red-500/40";
            st.innerText = "❌ Bağlantı hatası: " + err;
        } finally {
            btn.disabled = false;
            btn.innerText = "🚀 İhbarı Haber Merkezine Gönder";
        }
    }
    window.submitIhbarForm = submitIhbarForm;

    function shareArticleWhatsApp() {
        var cfg = window.__GA_ARTICLE__ || {};
        var title = cfg.title || document.title;
        var pageUrl = cfg.canonicalUrl || window.location.href;
        var prefix = cfg.hasVideo ? "Haberi oku ve videoyu izle:\n" : "Haberi oku:\n";
        var text = "🔴 " + title + "\n\n" + prefix + pageUrl;
        var waUrl = "https://api.whatsapp.com/send?text=" + encodeURIComponent(text);

        if (navigator.share && /mobile|android|iphone/i.test(navigator.userAgent)) {
            navigator.share({ title: title, text: text, url: pageUrl }).catch(function () {
                window.location.href = waUrl;
            });
        } else {
            window.location.href = waUrl;
        }
    }
    window.shareArticleWhatsApp = shareArticleWhatsApp;

    function adjustFontSize(delta) {
        var body = document.querySelector(".article-body");
        if (!body) return;
        var cur = parseFloat(window.getComputedStyle(body).fontSize);
        var next = Math.min(26, Math.max(14, cur + delta * 2));
        body.style.fontSize = next + "px";
        body.style.lineHeight = (next * 1.65) + "px";
    }
    window.adjustFontSize = adjustFontSize;

    async function refreshMarketRates() {
        try {
            var res = await fetch("/api/market-rates");
            if (!res.ok) return;
            var data = await res.json();
            if (!data.ok || !data.rates) return;
            var container = document.getElementById("market-rates-bar");
            if (!container) return;
            container.innerHTML = data.rates.map(function (r) {
                var dirCls = r.direction === "up" ? "text-emerald-600" : "text-red-600";
                var dirSym = r.direction === "up" ? "▲" : "▼";
                var href = r.key === "altin" ? "/altin-fiyatlari/gram-altin" : (r.key === "dolar" ? "/doviz-kurlari/dolar" : (r.key === "euro" ? "/doviz-kurlari/euro" : "/piyasalar/bitcoin"));
                var tip = r.buy ? (r.name + " • Alış: " + r.buy + " / Satış: " + r.price + " " + (r.unit || "")) : "Canlı Döviz ve Altın Hesaplama Aracı";
                return (
                    '<a href="' + href + '" title="' + tip + '" class="flex items-center justify-between px-2.5 sm:px-3 py-1.5 rounded-xl bg-white border border-slate-200 hover:border-red-400 transition shadow-sm">' +
                    '<div class="flex items-center gap-2 truncate">' +
                    '<span class="text-base sm:text-lg select-none">' + r.icon + "</span>" +
                    "<div>" +
                    '<div class="font-bold text-slate-900 text-[11px] sm:text-xs leading-tight">' + r.name + "</div>" +
                    '<div class="text-[9px] text-slate-500 font-mono hidden sm:block leading-none">' + r.symbol + "</div>" +
                    "</div></div>" +
                    '<div class="text-right pl-2">' +
                    '<div class="font-black text-slate-900 text-xs sm:text-sm tracking-tight font-mono leading-tight">' + r.price + ' <span class="text-[10px] font-semibold text-slate-500">' + r.unit + "</span></div>" +
                    '<div class="text-[10px] font-bold font-mono flex items-center justify-end gap-0.5 leading-none ' + dirCls + '"><span>' + dirSym + "</span><span>%" + Math.abs(r.change) + "</span></div>" +
                    "</div></a>"
                );
            }).join("");
        } catch (e) {}
    }
    setInterval(refreshMarketRates, 30000);

    // Tek passive scroll dinleyicisi: okuma çubuğu + yukarı çık + masaüstü sonraki haber barı
    var _scrollTicking = false;
    window.addEventListener("scroll", function () {
        if (_scrollTicking) return;
        _scrollTicking = true;
        requestAnimationFrame(function () {
            _scrollTicking = false;
            var winScroll = window.scrollY || document.documentElement.scrollTop || 0;
            var height = document.documentElement.scrollHeight - document.documentElement.clientHeight;
            var scrolled = height > 0 ? (winScroll / height) * 100 : 0;
            var bar = document.getElementById("reading-progress");
            if (bar) bar.style.width = scrolled + "%";

            var bttBtn = document.getElementById("back-to-top");
            if (bttBtn) {
                if (winScroll > 350) {
                    bttBtn.classList.remove("opacity-0", "pointer-events-none", "translate-y-4");
                    bttBtn.classList.add("opacity-100", "translate-y-0");
                } else {
                    bttBtn.classList.remove("opacity-100", "translate-y-0");
                    bttBtn.classList.add("opacity-0", "pointer-events-none", "translate-y-4");
                }
            }

            var nextBar = document.getElementById("floating-next-bar");
            if (nextBar) {
                if (winScroll > 450) {
                    nextBar.classList.remove("opacity-0", "pointer-events-none", "translate-y-full");
                    nextBar.classList.add("opacity-100", "translate-y-0");
                } else {
                    nextBar.classList.remove("opacity-100", "translate-y-0");
                    nextBar.classList.add("opacity-0", "pointer-events-none", "translate-y-full");
                }
            }
        });
    }, { passive: true });

    // WCAG 2.1 AA Erişilebilirlik Motoru
    function applyA11ySettings() {
        var root = document.documentElement;
        var body = document.body;
        if (!root || !body) return;

        var fs = "normal";
        try { fs = localStorage.getItem("a11y_fs") || "normal"; } catch (e) {}
        root.classList.remove("a11y-large", "a11y-xlarge");
        body.classList.remove("a11y-large", "a11y-xlarge");
        if (fs === "large") { root.classList.add("a11y-large"); body.classList.add("a11y-large"); }
        else if (fs === "xlarge") { root.classList.add("a11y-xlarge"); body.classList.add("a11y-xlarge"); }

        document.querySelectorAll(".a11y-fs-btn").forEach(function (btn) {
            var btnFs = btn.getAttribute("data-fs") || "normal";
            btn.className = (btnFs === fs)
                ? "a11y-fs-btn py-2.5 rounded-xl bg-blue-600 text-white border-2 border-blue-700 font-black text-center transition shadow-sm cursor-pointer"
                : "a11y-fs-btn py-2.5 rounded-xl bg-slate-100 text-slate-800 border border-slate-300 hover:border-blue-500 font-bold text-center transition cursor-pointer";
        });

        var toggles = [
            { key: "a11y_contrast_v2", cls: "a11y-contrast", id: "a11y-contrast-toggle", defVal: false },
            { key: "a11y_dyslexia", cls: "a11y-dyslexia", id: "a11y-dyslexia-toggle", defVal: false },
            { key: "a11y_underline", cls: "a11y-underline", id: "a11y-underline-toggle", defVal: false },
            { key: "a11y_focus", cls: "a11y-focus-visible", id: "a11y-focus-toggle", defVal: true }
        ];
        toggles.forEach(function (t) {
            var raw = null;
            try { raw = localStorage.getItem(t.key); } catch (e) {}
            var active = (raw === null) ? t.defVal : (raw === "true");
            root.classList.toggle(t.cls, active);
            body.classList.toggle(t.cls, active);
            var btn = document.getElementById(t.id);
            if (btn) {
                btn.innerText = active ? "✓ Açık" : "Kapalı";
                btn.className = active
                    ? "px-4 py-1.5 rounded-lg text-xs font-black bg-blue-600 text-white border border-blue-700 shadow-xs transition cursor-pointer"
                    : "px-4 py-1.5 rounded-lg text-xs font-bold bg-slate-200 border border-slate-300 text-slate-700 hover:bg-slate-300 transition cursor-pointer";
            }
        });
    }
    window.applyA11ySettings = applyA11ySettings;

    window.openA11yModal = function () {
        applyA11ySettings();
        var el = document.getElementById("a11y-modal-backdrop");
        if (el) {
            el.classList.remove("hidden");
            el.style.setProperty("display", "flex", "important");
        }
    };
    window.closeA11yModal = function () {
        var el = document.getElementById("a11y-modal-backdrop");
        if (el) {
            el.classList.add("hidden");
            el.style.setProperty("display", "none", "important");
        }
    };
    document.addEventListener("keydown", function (e) {
        if (e.key === "Escape") window.closeA11yModal();
    });
    window.setA11yFontSize = function (val) {
        try { localStorage.setItem("a11y_fs", val || "normal"); } catch (e) {}
        applyA11ySettings();
    };
    window.toggleA11yContrast = function () {
        var cur = false;
        try { cur = localStorage.getItem("a11y_contrast_v2") === "true"; localStorage.setItem("a11y_contrast_v2", (!cur).toString()); } catch (e) {}
        applyA11ySettings();
    };
    window.toggleA11yDyslexia = function () {
        var cur = false;
        try { cur = localStorage.getItem("a11y_dyslexia") === "true"; localStorage.setItem("a11y_dyslexia", (!cur).toString()); } catch (e) {}
        applyA11ySettings();
    };
    window.toggleA11yUnderline = function () {
        var cur = false;
        try { cur = localStorage.getItem("a11y_underline") === "true"; localStorage.setItem("a11y_underline", (!cur).toString()); } catch (e) {}
        applyA11ySettings();
    };
    window.toggleA11yFocus = function () {
        var cur = true;
        try { cur = localStorage.getItem("a11y_focus") !== "false"; localStorage.setItem("a11y_focus", (!cur).toString()); } catch (e) {}
        applyA11ySettings();
    };
    window.resetA11ySettings = function () {
        try {
            ["a11y_fs", "a11y_contrast_v2", "a11y_dyslexia", "a11y_underline", "a11y_focus"].forEach(function (k) {
                localStorage.removeItem(k);
            });
        } catch (e) {}
        applyA11ySettings();
    };

    function onDomReady() {
        try {
            if (!localStorage.getItem("ga_cookie_consent")) {
                var cb = document.getElementById("cookie-banner");
                if (cb) cb.classList.remove("hidden");
            }
        } catch (e) {}

        document.querySelectorAll("video").forEach(function (v) {
            v.setAttribute("controlsList", "nodownload noplaybackrate");
            v.setAttribute("disablePictureInPicture", "true");
            v.oncontextmenu = function (e) { e.preventDefault(); };
        });

        var items = document.querySelectorAll(".breaking-item");
        if (items.length > 1) {
            var idx = 0;
            var nextBreaking = function () {
                var prev = items[idx];
                prev.style.opacity = "0";
                prev.style.transform = "translateY(-24px)";
                prev.style.pointerEvents = "none";

                idx = (idx + 1) % items.length;
                var next = items[idx];
                next.style.transform = "translateY(24px)";
                next.style.opacity = "0";
                requestAnimationFrame(function () {
                    next.style.opacity = "1";
                    next.style.transform = "translateY(0)";
                    next.style.pointerEvents = "auto";
                });
            };
            var timer = setInterval(nextBreaking, 5000);
            var container = document.getElementById("breaking-ticker-container");
            if (container) {
                container.addEventListener("mouseenter", function () { clearInterval(timer); });
                container.addEventListener("mouseleave", function () { timer = setInterval(nextBreaking, 5000); });
            }
        }

        applyA11ySettings();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", onDomReady);
    } else {
        onDomReady();
    }
})();
