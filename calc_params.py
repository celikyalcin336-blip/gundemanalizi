"""
Hesaplama araçlarının (maaş, kıdem tazminatı, emekli zammı) yasal parametreleri.

⚠️ Bu değerler her yıl (ve kıdem tavanı her 6 ayda bir) değişir.
Güncellerken yalnızca bu dosyayı düzenlemek yeterlidir; sayfalar otomatik güncellenir.

Kaynaklar (2026):
- Asgari ücret 2026: brüt 33.030,00 TL / net 28.075,50 TL
- SGK prime esas kazanç üst sınırı: asgari ücretin 9 katı = 297.270,00 TL
- 2026 ücret gelirleri gelir vergisi tarifesi (GİB): 190.000 / 400.000 / 1.500.000 / 5.300.000 TL
- Kıdem tazminatı tavanı: 01.01-30.06.2026 = 64.948,77 TL; 01.07-31.12.2026 = 73.729,87 TL
"""

CALC_PARAMS = {
    "year": 2026,
    "son_guncelleme": "03.11.2026",
    "asgari_brut": 33030.00,
    "asgari_net": 28075.50,
    "sgk_isci": 0.14,
    "issizlik_isci": 0.01,
    "sgk_tavan": 297270.00,
    "damga": 0.00759,
    # [dilim üst sınırı (yıllık kümülatif matrah), oran] — son dilim için üst sınır None
    "gv_dilimleri": [
        [190000, 0.15],
        [400000, 0.20],
        [1500000, 0.27],
        [5300000, 0.35],
        [None, 0.40],
    ],
    # [başlangıç, bitiş, tavan tutarı] — çıkış tarihine göre seçilir
    "kidem_tavanlari": [
        ["2026-01-01", "2026-06-30", 64948.77],
        ["2026-07-01", "2026-12-31", 73729.87],
    ],
    # Yakıt & ÖTV hesaplayıcı varsayılan parametreleri
    "yakit_varsayilan": {
        "tuketim_100km": 6.5,
        "benzin_lt": 46.50,
        "motorin_lt": 47.00,
        "lpg_lt": 27.00,
        "elektrik_kwh": 9.50,
    },
    "kdv_orani": 20,
    "otv_dilimleri": [
        {"label": "Elektrikli ≤160 kW (Alt Dilim) — %10", "rate": 10},
        {"label": "Elektrikli ≤160 kW (Üst Dilim) — %40", "rate": 40},
        {"label": "Elektrikli >160 kW (Alt Dilim) — %50", "rate": 50},
        {"label": "Elektrikli >160 kW (Üst Dilim) — %60", "rate": 60},
        {"label": "İçten Yanmalı ≤1600 cc — %45", "rate": 45},
        {"label": "İçten Yanmalı ≤1600 cc — %50", "rate": 50},
        {"label": "İçten Yanmalı ≤1600 cc — %60", "rate": 60},
        {"label": "İçten Yanmalı ≤1600 cc — %70", "rate": 70},
        {"label": "İçten Yanmalı ≤1600 cc — %80 (Yaygın)", "rate": 80},
        {"label": "1600–2000 cc — %150", "rate": 150},
        {"label": "2000 cc Üzeri — %220", "rate": 220},
    ],
    # 2027 Resmî Tatiller (2429 sayılı Kanun + Diyanet 2027 Takvimi)
    "resmi_tatiller_2027": [
        {"date": "2027-01-01", "end": "2027-01-01", "name": "Yılbaşı", "days": 1.0, "weekday": "Cuma", "tip": "Hafta sonuyla birleşik 3 gün kesintisiz tatil"},
        {"date": "2027-03-08", "end": "2027-03-11", "name": "Ramazan Bayramı (Arife + 3 Gün)", "days": 3.5, "weekday": "Pzt (Yarım) – Per", "tip": "8 Mart sabahı (0,5 gün) + 12 Mart Cuma (1 gün) izinle 9 gün tatil"},
        {"date": "2027-04-23", "end": "2027-04-23", "name": "Ulusal Egemenlik ve Çocuk Bayramı", "days": 1.0, "weekday": "Cuma", "tip": "Hafta sonuyla birleşik 3 gün tatil"},
        {"date": "2027-05-01", "end": "2027-05-01", "name": "Emek ve Dayanışma Günü", "days": 1.0, "weekday": "Cumartesi", "tip": "Hafta sonuna denk geliyor"},
        {"date": "2027-05-15", "end": "2027-05-19", "name": "Kurban Bayramı (Arife + 4 Gün)", "days": 3.5, "weekday": "Cmt (Yarım) – Çar", "tip": "20–21 Mayıs (2 gün) izinle 9 gün tatil (19 Mayıs ile çakışır)"},
        {"date": "2027-05-19", "end": "2027-05-19", "name": "Atatürk'ü Anma, Gençlik ve Spor Bayramı", "days": 1.0, "weekday": "Çarşamba", "tip": "Kurban Bayramı'nın 4. günüyle aynı tarihte"},
        {"date": "2027-07-15", "end": "2027-07-15", "name": "Demokrasi ve Millî Birlik Günü", "days": 1.0, "weekday": "Perşembe", "tip": "16 Temmuz Cuma 1 gün izinle 4 gün tatil"},
        {"date": "2027-08-30", "end": "2027-08-30", "name": "Zafer Bayramı", "days": 1.0, "weekday": "Pazartesi", "tip": "Hafta sonuyla birleşik 3 gün tatil"},
        {"date": "2027-10-28", "end": "2027-10-29", "name": "Cumhuriyet Bayramı (Arife + 29 Ekim)", "days": 1.5, "weekday": "Per (Yarım) – Cuma", "tip": "28 Ekim sabahı (0,5 gün) izinle 4 gün tatil"},
    ],
    "resmi_tatil_gunleri_2027": [
        "2027-01-01", "2027-03-09", "2027-03-10", "2027-03-11",
        "2027-04-23", "2027-05-01", "2027-05-16", "2027-05-17",
        "2027-05-18", "2027-05-19", "2027-07-15", "2027-08-30", "2027-10-29",
    ],
    "resmi_tatil_yarim_2027": ["2027-03-08", "2027-05-15", "2027-10-28"],
}
