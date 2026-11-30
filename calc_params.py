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

# Her hesaplama aracı için >= 360 kelimelik özgün mevzuat/formül rehberi ve SSS
CALC_GUIDES = {
    "mevduat": {
        "h2": "2026 Vadeli Mevduat Faizi, Stopaj Oranları ve Net Getiri Rehberi",
        "paragraphs": [
            "Vadeli Türk Lirası mevduat hesaplarında elde edilecek net kazanç, yatırılan anapara tutarı, bankanın sunduğu yıllık basit faiz oranı, gün cinsinden vade süresi ve vade dilimine göre uygulanan gelir vergisi stopajı olmak üzere dört temel değişkene bağlıdır. Türkiye bankacılık uygulamasında günlük faiz hesaplanırken yıl 365 gün kabul edilir ve brüt faiz geliri (Anapara × Yıllık Faiz Oranı × Vade Günü) / 36.500 formülüyle bulunur.",
            "Örnek bir hesaplama üzerinden inceleyelim: 500.000 TL anaparanızı yıllık yüzde 48 basit faizle 32 günlük vadeye bağladığınızda brüt kazanç 500.000 × 48 × 32 / 36.500 = 21.041,10 TL olarak hesaplanır. Bu brüt tutar üzerinden yürürlükteki kısa vadeli TL mevduat stopajı olan yüzde 15 kesildiğinde 3.156,16 TL vergi düşülür ve vade sonunda net ele geçen faiz getirisi 17.884,93 TL olur. Aynı parayı vade sonunda anapara + net faiz olarak yeniden bağladığınızda (bileşik etki), yıllık efektif getiri basit faiz oranının oldukça üzerine çıkar.",
            "Mevduat tercihinde dikkat edilmesi gereken bir diğer nokta vade gün sayısının stopaj oranına ve likidite ihtiyacına etkisidir. Resmî Gazete'de yayımlanan Cumhurbaşkanı kararlarıyla vadeli TL mevduatlarda stopaj oranları genellikle 6 aya kadar, 1 yıla kadar ve 1 yıldan uzun vadelerde kademeli olarak uygulanır. Vadeden önce para çekilmesi (vadenin bozulması) halinde çoğu mevduat sözleşmesinde işleyen faiz sıfırlanır ve vadesiz hesap statüsünde ödeme yapılır; bu nedenle nakit ihtiyacının bölünerek ayrı vadelerde tutulması yaygın bir stratejidir.",
            "Vadeli mevduat getirisini yalnızca TL cinsinden değerlendirmek yerine, aynı dönemdeki gerçekleşen enflasyon ve alternatif yatırım araçlarının performansıyla kıyaslamak daha sağlıklı finansal kararlar almanızı sağlar. Altın, döviz, BIST 100 ve kripto varlıkların aynı vadelerdeki gerçek performansını görmek için 10 Yıllık Yatırım Kıyaslayıcı sayfamızı da inceleyebilirsiniz.",
        ],
        "faqs": [
            ("Vadeli mevduatta stopaj ne zaman kesilir?", "Gelir vergisi stopajı vade sonunda faizin hesaba tahakkuk ettiği anda banka tarafından otomatik olarak brüt kazançtan kesilip vergi dairesine yatırılır; ayrıca beyanname verilmez."),
            ("32 günlük ve 92 günlük mevduat arasındaki temel fark nedir?", "32 günlük mevduatta her ay bileşik faizle anaparayı büyütme esnekliği vardır; ancak 32 gün sonunda faiz oranları düşerse yeni oran uygulanır. 92 günlük vadede ise faiz oranı üç ay boyunca sabitlenmiş olur."),
            ("E-mevduat veya hoş geldin faizi neden şubeden yüksektir?", "Bankalar dijital kanallardan yeni müşteri kazanmak amacıyla genellikle ilk açılışta belirli bir güne (örneğin 30–45 gün) özel yüksek 'tanışma/hoş geldin faizi' sunar; vade yenilenirken standart tabela oranı uygulanabilir."),
            ("Mevduat faizi 365 yerine 360 güne bölünür mü?", "Türkiye'deki bankalarda standart TL mevduat hesaplaması 365 gün esasına göre yapılır. Sayfadaki aracımız Türkiye bankacılık standardı olan 365 gün formülünü kullanır."),
        ],
    },
    "kredi": {
        "h2": "Kredi Taksiti, KKDF ve BSMV Vergi Maliyeti Hesaplama Rehberi",
        "paragraphs": [
            "Bankalardan kullanılan ihtiyaç, taşıt ve konut kredilerinin aylık taksit tutarları 'eşit taksitli anüite' yöntemiyle hesaplanır. Bu yöntemde her ay ödenen toplam taksit sabit kalırken, ilk aylarda taksitin büyük bölümünü faiz ve vergi oluşturur; vade ilerledikçe faiz yükü azalır ve ödenen anapara payı yükselir. Kredi karşılaştırması yaparken yalnızca bankanın ilan ettiği aylık akdi faiz oranına değil, vergi ve dosya masraflarını da içeren yıllık maliyet oranına bakmak gerekir.",
            "Türkiye vergi mevzuatına göre bireysel ihtiyaç ve taşıt kredilerinde faiz tutarı üzerinden ayrıca yüzde 15 Kaynak Kullanımını Destekleme Fonu (KKDF) ve yüzde 15 Banka ve Sigorta Muameleleri Vergisi (BSMV) alınır. Yani aylık akdi faiz oranı yüzde 3,50 olarak açıklanan bir ihtiyaç kredisinde efektif vergili aylık faiz oranı 3,50 × 1,30 = yüzde 4,55 seviyesine çıkar. Konut finansmanı kapsamındaki konut kredileri ise kanunen hem KKDF'den hem BSMV'den muaftır; bu nedenle konut kredisinde aylık efektif oran doğrudan banka faizine eşittir.",
            "Örneğin 300.000 TL tutarında bir ihtiyaç kredisini yüzde 3,89 aylık faizle 24 ay vadede kullandığınızda, yüzde 30 oranındaki vergi çarpanı nedeniyle efektif faiz yüzde 5,057 olarak işler ve aylık taksitiniz buna göre belirlenir. Kredi süresini uzatmak aylık taksit yükünü düşürse de anapara yavaş eridiği için bankaya ödenecek toplam faiz ve vergi maliyetini katlayarak artırır. Kısa vadelerde ödenebilecek en yüksek makul taksiti seçmek toplam geri ödemeyi ciddi biçimde azaltır.",
            "Kredinin vadesi dolmadan toplu para ile erken kapama veya ara ödeme yapılması halinde, kalan anapara üzerinden henüz doğmamış gelecek dönem faizleri ve vergileri silinir; konut kredilerinde yasal sınır dahilinde (kalan vade 36 ayı aşmıyorsa en fazla yüzde 1, aşıyorsa en fazla yüzde 2) erken kapama ücreti uygulanabilir.",
        ],
        "faqs": [
            ("Konut kredisinde neden KKDF ve BSMV kesilmez?", "Tüketicinin barınma ihtiyacına yönelik konut finansmanı işlemleri Gelir İdaresi mevzuatı gereği KKDF ve BSMV'den istisna tutulmuştur."),
            ("İlk aylarda ödenen taksitlerin anapara kısmı neden düşüktür?", "Eşit taksitli ödeme planında faiz her ay kalan toplam anapara üzerinden hesaplanır. Başlangıçta borç bakiyesi en yüksek seviyede olduğu için taksitin büyük kısmı faiz ve vergiye gider."),
            ("Kredi dosya masrafı (tahsis ücreti) yasal olarak ne kadardır?", "BDDK düzenlemelerine göre bireysel kredilerde tahsis ücreti kullanılan kredi anaparasının binde 5'ini (yüzde 0,5) geçemez."),
            ("Ara ödeme yaparak kredi toplam faizi düşürülebilir mi?", "Evet. Taksit ödemeleri sürerken ek anapara ödemesi (kısmi erken kapama) yaptığınızda kalan anapara azalır ve sonraki ayların faiz maliyeti düşer."),
        ],
    },
    "kira": {
        "h2": "Konut ve İşyeri Kira Artış Oranı (TÜFE 12 Aylık Ortalama) Rehberi",
        "paragraphs": [
            "6098 sayılı Türk Borçlar Kanunu'nun 344. maddesi uyarınca tarafların yenilenen kira dönemlerinde uygulanacak kira bedeline ilişkin anlaşmaları, bir önceki kira yılında tüketici fiyat endeksindeki (TÜFE) on iki aylık ortalamalara göre değişim oranını geçmemek koşuluyla geçerlidir. Kiracı ve ev sahibi sözleşmede daha düşük bir artış oranında anlaşabilir; ancak yasal tavan olan 12 aylık ortalama TÜFE'nin üzerinde tek taraflı zam yapılamaz.",
            "Örneğin aylık kira bedeli 22.000 TL olan bir konut veya işyerinde sözleşme yenileme ayındaki resmi 12 aylık TÜFE ortalaması yüzde 45,00 olarak ilan edilmişse, yeni dönem aylık kira bedeli 22.000 × 1,45 = 31.900 TL olarak hesaplanır. Aylık artış tutarı 9.900 TL, bir yıllık toplam kira artışı ise 118.800 TL'ye ulaşır. Bu hesaplama hem konut hem de çatılı işyeri kiralarında aynı temel kural üzerinden işler.",
            "Uygulamada sıkça yapılan hatalardan biri, yıllık enflasyon (son 12 ay sonu değişimi) ile on iki aylık ortalamalara göre TÜFE değişiminin karıştırılmasıdır. Türkiye İstatistik Kurumu (TÜİK) her ayın başında (genellikle ayın 3'ünde) yayımladığı TÜFE bülteninde 'On İki Aylık Ortalamalara Göre Değişim (%)' sütununu ayrıca ilan eder; Borçlar Kanunu kapsamındaki yasal kira artış sınırı tam olarak bu sütundaki orandır.",
            "Beş yılı dolduran kira sözleşmelerinde ise durum farklılaşır: Kira süresi beş yılı tamamladığında ev sahibi veya kiracı, emsal rayiç değerler dikkate alınarak yeni kira bedelinin belirlenmesi amacıyla Sulh Hukuk Mahkemesi'nde 'kira tespit davası' açma hakkına sahip olur. İlk beş yıl boyunca ise düzenli ödeme yapan kiracıya karşı yalnızca TÜFE 12 aylık ortalaması oranında artış uygulanabilir.",
        ],
        "faqs": [
            ("Kira zammında aylık mı, yıllık mı yoksa 12 aylık ortalama TÜFE mi uygulanır?", "Türk Borçlar Kanunu'nun 344. maddesi gereğince yasal tavan olarak TÜİK'in açıkladığı 'TÜFE 12 aylık ortalamalara göre değişim' oranı uygulanır."),
            ("Kira artış oranı ayın kaçında belli olur?", "Sözleşmeniz hangi ayda yenileniyorsa, o ayın başında (genellikle ayın 3. günü saat 10:00'da) TÜİK tarafından açıklanan bir önceki aya ait bülten esas alınır."),
            ("Ev sahibi yasal TÜFE sınırının üzerinde kira artışı talep edebilir mi?", "Beş yıllık kira süresi dolmadığı sürece kiracının açık rızası olmadan 12 aylık TÜFE ortalamasının üzerinde zam hukuken talep edilemez."),
            ("İşyeri kiralarında da aynı kural mı geçerlidir?", "Evet. Çatılı işyeri kiralarında da yasal üst sınır 12 aylık TÜFE ortalamasıdır; ancak işyeri kiralarında stopaj ve KDV yükümlülüğü sözleşme tipine göre ayrıca değerlendirilir."),
        ],
    },
    "yakit_otv": {
        "h2": "Araç Yakıt Maliyeti ve Sıfır Otomobil ÖTV + KDV Hesaplama Rehberi",
        "paragraphs": [
            "Şehirlerarası veya günlük otomobil kullanımında gerçek yakıt maliyetini önceden görmek, aracın 100 kilometredeki ortalama tüketimi, gidilecek toplam mesafe ve pompa birim fiyatının birlikte hesaplanmasını gerektirir. Benzinli, dizel (motorin) ve LPG'li araçlarda tüketim litre/100 km olarak ölçülürken, tam elektrikli otomobillerde tüketim kWh/100 km cinsinden hesaplanır. Toplam maliyet (Mesafe / 100) × Ortalama Tüketim × Pompa Fiyatı formülüyle bulunur.",
            "Örnek bir karşılaştırmada İstanbul–Ankara arası 450 kilometrelik bir yolculukta 100 km'de 6,5 litre yakan benzinli bir araç toplam 29,25 litre yakıt tüketir; litre fiyatı 46,50 TL alındığında yolculuk masrafı yaklaşık 1.360 TL olur. Aynı rotada 100 km'de 18 kWh tüketen elektrikli bir araç evde 3 TL veya halka açık hızlı DC istasyonda 9,50 TL birim fiyatla şarj edildiğinde maliyet farkı açıkça ortaya çıkar. Aracı paylaşan kişi sayısına bölündüğünde ise otobüs/uçak biletleriyle net kıyaslama yapılabilir.",
            "Sıfır kilometre binek otomobil satın alırken ise fiyatı belirleyen en kritik unsur vergi piramididir; çünkü Türkiye'de Katma Değer Vergisi (KDV) yalnızca aracın vergisiz fabrika/gümrük bedeli (matrah) üzerinden değil, Özel Tüketim Vergisi (ÖTV) eklenmiş tutar üzerinden hesaplanır. Yani ÖTV tutarı ayrıca yüzde 20 KDV matrahına dahil edilir. Formül: Anahtar Teslim Satış = (Matrah × (1 + ÖTV Oranı)) × 1,20 şeklindedir.",
            "Bu nedenle yüzde 80 ÖTV dilimindeki içten yanmalı bir otomobilde efektif toplam vergi oranı 1,80 × 1,20 − 1 = yüzde 116'ya ulaşır; yani 1.000.000 TL vergisiz matrahlı bir araç bayide 2.160.000 TL'ye satılır. Motor gücü 160 kW'ı geçmeyen ve matrah sınırında kalan tam elektrikli modellerde ise yüzde 10 veya yüzde 40 ÖTV dilimi uygulandığı için toplam vergi yükü yüzde 32 ile yüzde 68 bandında kalır.",
        ],
        "faqs": [
            ("Sıfır araçta KDV neden ÖTV'nin de üzerine hesaplanır?", "3065 sayılı KDV Kanunu uyarınca özel tüketim vergisi ödenen mallarda KDV matrahına ÖTV tutarı da dahil edilir; buna 'verginin vergisi' etkisi denir."),
            ("Yüzde 80 ÖTV dilimindeki bir aracın fiyatı içindeki vergi payı kaçtır?", "Matrahı 100 birim olan aracın ÖTV+KDV dahil fiyatı 216 birim olur; bunun 116 birimi vergidir ve nihai satış fiyatının yaklaşık yüzde 53,7'sine karşılık gelir."),
            ("Elektrikli araçlarda ÖTV dilimi neye göre belirlenir?", "Elektrikli otomobillerde ÖTV oranı aracın motor gücüne (160 kW altı veya üstü) ve vergisiz matrah tutarına göre yüzde 10, yüzde 40, yüzde 50 veya yüzde 60 olarak uygulanır."),
            ("Yakıt tüketiminde şehir içi ve uzun yol neden farklıdır?", "Dur-kalk trafik, soğuk motor ve kısa mesafeler şehir içi tüketimi fabrika karma verisinin yüzde 20–35 üzerine çıkarabilir; uzun yolda sabit 90–110 km/sa hızda en düşük tüketim yakalanır."),
        ],
    },
    "sinav": {
        "h2": "YKS, LGS ve KPSS Net Hesaplama Kuralları ve Puan Sistemi Rehberi",
        "paragraphs": [
            "ÖSYM ve Millî Eğitim Bakanlığı tarafından uygulanan merkezi yerleştirme sınavlarında adayların ham başarı sıralamasını belirleyen temel ölçüt net sayısıdır. Yanlış cevapların şans faktörünü dengelemek amacıyla uygulanan ceza kesintisi sınava göre değişir: YKS (TYT, AYT, YDT) ve KPSS oturumlarında her 4 yanlış cevap 1 doğruyu götürürken, 8. sınıf öğrencilerinin girdiği LGS merkezi sınavında her 3 yanlış cevap 1 doğru cevabı siler.",
            "YKS sisteminde adayların yerleştirme puanı iki bileşenden oluşur: Sınav puanı (TYT tüm puan türlerinde yüzde 40, AYT veya YDT ise yüzde 60 ağırlığa sahiptir) ve Ortaöğretim Başarı Puanı (OBP). Lise diploma notu 5 ile çarpılarak 250–500 aralığında bir OBP üretilir ve bu değerin 0,12 katsayısıyla çarpımı (diploma notu × 0,6 = 30 ila 60 puan) ham puana eklenerek yerleştirme puanını oluşturur. Bir önceki yıl bir lisans/önlisans programına yerleşen adaylarda OBP kırılması uygulanır ve katkı yarıya (0,06) düşer.",
            "LGS'de ise toplam 90 sorunun puan katkısı derslere göre farklı katsayılarla ağırlıklandırılır. Türkçe (20 soru), Matematik (20 soru) ve Fen Bilimleri (20 soru) testlerindeki her netin standart katsayısı 4 iken; T.C. İnkılap Tarihi (10), Din Kültürü (10) ve Yabancı Dil (10) testlerinin katsayısı 1'dir. KPSS P3 puanında da 60 Genel Yetenek ve 60 Genel Kültür sorusu üzerinden oluşan netler, o yılın Türkiye ortalaması ve standart sapması dikkate alınarak 100 üzerinden ölçeklenir.",
            "Unutulmamalıdır ki ÖSYM ve MEB gerçek sınav sonuçlarını her yıl sınava giren tüm adayların ders bazlı ortalama ve standart sapmalarına göre T-puanı yöntemiyle kesinleştirir. Bu nedenle deneme netlerinizi ölçerken geçmiş yılların standart sapma ağırlıklarıyla elde edilen tahmini puanı takip etmek gelişiminizi görmek için idealdir; resmi başvuru ve sınav tarihlerini ÖSYM ve MEB Sınav Dosyası sayfamızdan izleyebilirsiniz.",
        ],
        "faqs": [
            ("YKS ve LGS'de kaç yanlış 1 doğruyu götürür?", "YKS (TYT-AYT-YDT) ve KPSS'de 4 yanlış 1 doğruyu götürür (Net = Doğru − Yanlış/4). LGS'de ise 3 yanlış 1 doğruyu götürür (Net = Doğru − Yanlış/3)."),
            ("Lise diploma notu (OBP) YKS puanına en fazla kaç puan ekler?", "Diploma notu 100 olan bir adayın OBP'si 500 olur ve 0,12 katsayısıyla çarpıldığında yerleştirme puanına en fazla 60 puan ek katkı sağlar."),
            ("TYT 150 veya 180 barajı hâlâ geçerli mi?", "ÖSYM tarafından baraj puanı uygulaması kaldırılmıştır; ancak ilgili puan türünün hesaplanabilmesi için TYT'de en az 0,5 ham puan (Türkçe veya Temel Matematik testlerinden en az birinden 0,5 net) şartı aranır."),
            ("Kişisel sınav geri sayım tarihi nasıl kaydedilir?", "Sağ kutudaki tarih seçiciden hedef sınav tarihinizi seçtiğinizde tarayıcınız yalnızca kendi cihazınızda saklayarak her açılışta kalan günü gösterir."),
        ],
    },
    "tatil": {
        "h2": "2027 Resmî Tatiller, Bayramlar ve 4857 Sayılı İş Kanunu İzin Rehberi",
        "paragraphs": [
            "Türkiye'de ulusal bayramlar ve genel tatil günleri 2429 sayılı Ulusal Bayram ve Genel Tatiller Hakkında Kanun ile belirlenmiştir; dinî bayram tarihleri ise Diyanet İşleri Başkanlığı'nın yayımladığı resmî Hicri takvim hesabına göre her yıl yaklaşık 10–11 gün öne gelir. 2027 yılında Ramazan Bayramı 8 Mart Pazartesi öğleden sonra (Arife) başlayıp 11 Mart Perşembe sona ererken, Kurban Bayramı 15 Mayıs Cumartesi Arife ile başlayıp 19 Mayıs Çarşamba günü tamamlanmaktadır.",
            "2027 takviminin en dikkat çekici özelliği Kurban Bayramı'nın 4. günü olan 19 Mayıs Çarşamba tarihinin, Atatürk'ü Anma, Gençlik ve Spor Bayramı ile aynı güne denk gelmesidir. İki resmî tatil aynı günde çakıştığı için toplam tatil günü uzamaz; 2027 yılının hafta sonlarıyla birleşen uzun tatil fırsatları Ramazan (8 Mart sabahı yarım gün + 12 Mart Cuma 1 gün = toplam 1,5 gün izinle 9 gün tatil) ve Kurban Bayramı (20–21 Mayıs Perşembe-Cuma 2 gün izinle 9 gün tatil) dönemlerinde yoğunlaşır.",
            "Çalışanların izin planı yaparken bilmesi gereken en önemli yasal hak 4857 sayılı İş Kanunu'nun 56. maddesidir: Yıllık ücretli izin süreleri iş günü esasına göre kullandırılır; izin süresine rastlayan ulusal bayram, hafta tatili ve genel tatil günleri yıllık izin süresinden sayılmaz. Başka bir ifadeyle, 15 Temmuz veya Ramazan Bayramı'nı kapsayan bir hafta izin aldığınızda yıllık izin hakkınızdan yalnızca mesai yapılan iş günleri düşülür.",
            "Aynı Kanun'un 47. maddesi uyarınca ulusal bayram ve genel tatil günlerinde çalışmayan işçiye o günün ücreti bir iş karşılığı olmaksızın tam ödenir; tatil yapmayarak çalışan işçiye ise ayrıca çalışılan her gün için bir günlük ilave ücret (toplam 2 yevmiye) ödenmesi zorunludur. İki tarih arasında tam olarak kaç gün yıllık izin kullanmanız gerektiğini üstteki iş günü hesaplayıcısıyla saniyeler içinde görebilirsiniz.",
        ],
        "faqs": [
            ("2027 Ramazan ve Kurban Bayramı ne zaman başlıyor?", "Diyanet 2027 takvimine göre Ramazan Bayramı Arifesi 8 Mart Pazartesi (1–3. günler 9–11 Mart), Kurban Bayramı Arifesi ise 15 Mayıs Cumartesi (1–4. günler 16–19 Mayıs) tarihindedir."),
            ("Arife günleri kaç saat resmî tatildir?", "2429 sayılı Kanun'a göre Ramazan Bayramı, Kurban Bayramı ve 29 Ekim Cumhuriyet Bayramı'nın arife günleri saat 13.00'ten itibaren yarım gün (0,5 gün) resmî tatildir."),
            ("Resmî tatile denk gelen yıllık izin günü iznimden düşer mi?", "Hayır. 4857 sayılı İş Kanunu'nun 56. maddesine göre yıllık izin süresine rastlayan hafta tatili ve resmî tatil günleri izin hakkınızdan düşülmez."),
            ("Resmî tatilde çalışan işçi ne kadar ek ücret alır?", "Genel tatil gününde çalışan işçiye, normal aylık maaşına ek olarak çalıştığı her gün için 1 günlük daha ilave ücret ödenir."),
        ],
    },
    "maas": {
        "h2": "2026 Brüt–Net Maaş Hesaplama, SGK Kesintileri ve Vergi Dilimi Rehberi",
        "paragraphs": [
            "Türkiye'de ücretli çalışanların bordrosunda brüt maaştan net ele geçen tutara ulaşılırken dört yasal kesinti uygulanır: Yüzde 14 SGK işçi payı, yüzde 1 işsizlik sigortası işçi payı, kümülatif gelir vergisi matrahına göre yüzde 15'ten yüzde 40'a yükselen gelir vergisi ve binde 7,59 damga vergisi. Bu kesintilerin toplamı çalışanın yıl içindeki maaş seviyesine göre değişir ve yıl sonuna doğru net maaşı aşağı çekebilir.",
            "193 sayılı Gelir Vergisi Kanunu'ndaki düzenleme uyarınca tüm çalışanların brüt asgari ücrete (2026 için aylık 33.030,00 TL) karşılık gelen gelir ve damga vergisi tutarları her ay bordroda istisna olarak düşülür. Bu nedenle asgari ücretle çalışan bir kişinin eline yılın tüm aylarında kesintisiz 28.075,50 TL net maaş geçer. Asgari ücretin üzerinde maaş alan çalışanlarda ise yalnızca asgari ücreti aşan kısım üzerinden gelir ve damga vergisi tahsil edilir.",
            "Net maaşın yıl içinde aydan aya değişmesinin temel nedeni artan oranlı kümülatif gelir vergisi tarifesidir. Her ay brüt maaştan yüzde 15 SGK ve işsizlik kesintisi düşüldükten sonra kalan 'gelir vergisi matrahı' Ocak ayından itibaren üst üste toplanır. 2026 ücret gelirleri tarifesine göre kümülatif matrah 190.000 TL'yi aştığında yüzde 20, 400.000 TL'yi aştığında yüzde 27, 1.500.000 TL'yi aştığında yüzde 35 vergi dilimine geçilir.",
            "Ayrıca SGK prime esas kazanç üst sınırı (tavan) brüt asgari ücretin 9 katı olan 297.270,00 TL olarak uygulanmaktadır. Aylık brüt ücreti bu tavanın üzerinde olan yöneticiler ve uzmanlarda SGK ve işsizlik primi yalnızca 297.270 TL üzerinden kesilir; tavanı aşan kısma SGK kesintisi yapılmaz. İş sözleşmeniz 'net maaş' üzerinden imzalandıysa işveren artan vergi dilimini kendi karşılar ve elinize geçen tutar 12 ay sabit kalır; 'brüt maaş' sözleşmelerinde ise vergi dilimi artışı net maaşınıza yansır.",
        ],
        "faqs": [
            ("Brüt maaştan net maaşa geçerken neden yıl sonuna doğru kesinti artar?", "Kümülatif gelir vergisi matrahınız yıl içinde biriktikçe yüzde 15'lik ilk dilimden yüzde 20, 27 veya 35'lik üst vergi dilimlerine geçtiğiniz için ödediğiniz aylık gelir vergisi yükselir."),
            ("Netten brüte anlaşma ile brütten nete anlaşma arasındaki fark nedir?", "Net maaş anlaşmasında vergi dilimi arttığında işveren farkı üstlenir ve aylık net geliriniz değişmez; brüt maaş anlaşmasında ise vergi yükü çalışanın net maaşından düşülür."),
            ("Asgari ücret vergi istisnası kimlere uygulanır?", "Sadece asgari ücretlilere değil, Türkiye'de ücret geliri elde eden tüm özel ve kamu çalışanlarına her ay brüt asgari ücrete isabet eden vergi tutarı kadar istisna uygulanır."),
            ("SGK tavan ücreti ne işe yarar?", "Prime esas kazanç üst sınırı (asgari ücretin 9 katı) brüt maaşı bu sınırı aşan çalışanlarda emeklilik prim kesintisini tavan tutarla sınırlar."),
        ],
    },
    "kidem": {
        "h2": "2026 Kıdem ve İhbar Tazminatı Tavanı, Şartları ve Hesaplama Rehberi",
        "paragraphs": [
            "1475 sayılı İş Kanunu'nun halen yürürlükte olan 14. maddesine göre aynı işverene bağlı olarak en az bir tam yıl çalışan işçiler, kanunda belirtilen haklı fesih veya sona erme hallerinde kıdem tazminatına hak kazanır. Her tam çalışma yılı için işçiye 30 günlük giydirilmiş brüt ücreti tutarında kıdem tazminatı ödenir; bir yıldan artan aylar ve günler de orantılı olarak hesaba dahil edilir.",
            "Hesaplamada sıkça unutulan kritik kavram 'giydirilmiş brüt ücret'tir. Kıdem tazminatı yalnızca çıplak aylık brüt maaş üzerinden değil; süreklilik arz eden aylık yemek bedeli, yol yardımı, düzenli ikramiye (yıllık tutarın 1/12'si), yakacak veya giyecek yardımı gibi para veya parayla ölçülebilir yan hakların brüt karşılıkları eklenerek hesaplanır. Kıdem tazminatından gelir vergisi veya SGK primi kesilmez; yalnızca binde 7,59 oranında damga vergisi kesilir.",
            "Öte yandan yüksek maaşlı çalışanlar için yasal bir üst sınır bulunur: Bir çalışma yılı için ödenecek kıdem tazminatı tutarı, Hazine ve Maliye Bakanlığı tarafından memur maaş katsayısına göre her 6 ayda bir belirlenen kıdem tazminatı tavanını aşamaz. 2026 yılının ikinci yarısı (1 Temmuz – 31 Aralık 2026) için yürürlükteki kıdem tazminatı tavanı 73.729,87 TL'dir. Giydirilmiş brüt ücreti bu tutarın üzerinde olan çalışanlarda her yıl için tavan tutar esas alınır.",
            "İhbar tazminatı ise kıdem tazminatından ayrı bir haktır ve iş sözleşmesini bildirim süresine uymadan fesheden tarafça ödenir. İhbar süresi 6 aydan az çalışmada 2 hafta, 6 ay–1,5 yıl arası 4 hafta, 1,5–3 yıl arası 6 hafta ve 3 yıldan fazla çalışmalarda 8 haftadır. Kendi isteğiyle haklı neden olmaksızın istifa eden işçi kural olarak kıdem veya ihbar tazminatı alamaz; ancak emeklilik, askerlik ve kadın işçinin evlilik tarihinden itibaren 1 yıl içinde ayrılması gibi haller istisna kapsamındadır.",
        ],
        "faqs": [
            ("Kendi isteğiyle istifa eden işçi kıdem tazminatı alabilir mi?", "Kural olarak hayır; ancak emeklilik şartlarını sağlamak (veya yaş dışı prim/sigortalılık gününü doldurup SGK yazısı almak), muvazzaf askerlik, kadın işçinin evlilikten itibaren 1 yıl içinde ayrılması veya 4857/24. madde kapsamındaki haklı fesih nedenlerinde kıdem tazminatı ödenir."),
            ("Kıdem tazminatından hangi vergiler kesilir?", "Kıdem tazminatında gelir vergisi ve SGK primi kesintisi yoktur; yalnızca tavan dahilindeki brüt tutar üzerinden binde 7,59 damga vergisi kesilir."),
            ("Giydirilmiş brüt ücrete fazla mesai dahil edilir mi?", "Hayır. Arızi nitelikteki fazla mesai ücretleri ve tek seferlik primler giydirilmiş ücrete katılmaz; yalnızca düzenli ödenen yemek, yol, ikramiye gibi yan haklar dahil edilir."),
            ("İhbar tazminatında kıdem tavanı uygulanır mı?", "Hayır. İhbar tazminatında kıdem tazminatı tavanı sınırlaması yoktur; giydirilmiş brüt ücret üzerinden hesaplanıp gelir ve damga vergisi kesilerek net ödenir."),
        ],
    },
    "emekli": {
        "h2": "SSK, Bağ-Kur ve Memur Emekli Maaş Zammı Hesaplama Rehberi",
        "paragraphs": [
            "Türkiye'de milyonlarca emeklinin aylığı 5510 sayılı Sosyal Sigortalar ve Genel Sağlık Sigortası Kanunu gereğince her yıl Ocak ve Temmuz dönemlerinde olmak üzere yılda iki kez güncellenir. SSK (4A) ve Bağ-Kur (4B) emeklilerinin artış oranı doğrudan bir önceki altı aylık dönemde TÜİK tarafından açıklanan kümülatif TÜFE değişim oranına eşittir. Altı aylık zam hesaplanırken aylık enflasyonlar toplanmaz, bileşik olarak çarpılır.",
            "Memurlar ve memur emeklileri (4C) ise Kamu Görevlileri Toplu Sözleşme hükümlerine göre maaş zammı alır. Bu grupta önce önceki altı ayda alınan toplu sözleşme zammını aşan enflasyon farkı hesaplanır, ardından yeni altı aylık dönemin toplu sözleşme zammı bu farkın üzerine bileşik çarpımla eklenir. Bu farklı mekanizma nedeniyle bazı dönemlerde SSK/Bağ-Kur ile memur emeklilerinin zam oranları arasında birkaç puanlık fark oluşabilir.",
            "Emekli maaşı hesaplamasında en çok dikkat edilmesi gereken ayrıntı 'kök aylık' ve 'en düşük emekli aylığı (taban aylık)' ayrımıdır. Enflasyon artışı bankaya yatan Hazine destekli tamamlanmış maaşa değil, e-Devlet hizmet dökümünde yer alan kök maaşa ve bunun yüzde 4 veya 5'i tutarındaki ek ödemeye uygulanır. Artış sonrası oluşan tutar yürürlükteki en düşük emekli aylığının altında kalırsa, Hazine desteğiyle ödeme taban aylığa tamamlanır.",
            "Örnek vermek gerekirse, kök aylığı 19.000 TL olan ve taban aylık korumasıyla 23.552 TL alan bir emekliye yüzde 15 zam geldiğinde kök aylığı 21.850 TL'ye yükselir; bu tutar taban aylığın altında kaldığı için TBMM'de taban aylık artırılmadığı sürece ele geçen tutar değişmez. Kesin enflasyon oranlarını, son verileri ve kronolojiyi Emekli ve Memur Maaş Zammı Dosyası sayfamızdan takip edebilirsiniz.",
        ],
        "faqs": [
            ("Kök maaşımı e-Devlet üzerinden nereden öğrenebilirim?", "e-Devlet kapısında '4A/4B/4C Emekli Aylık Bilgisi' ekranına girdiğinizde Hazine desteği eklenmeden önceki asıl aylık ve ek ödeme tutarınızı görebilirsiniz."),
            ("SSK ve Bağ-Kur zam oranı ile memur zam oranı neden aynı değildir?", "SSK ve Bağ-Kur doğrudan son 6 aylık TÜFE kadar zam alırken, memurlar toplu sözleşme zammı ve önceki dönemi aşan enflasyon farkı formülüne tabidir."),
            ("En düşük emekli aylığı otomatik olarak enflasyonla artar mı?", "Hayır. En düşük emekli aylığı tutarı kanunla belirlenir; değiştirilebilmesi için TBMM tarafından kabul edilip Resmî Gazete'de yayımlanması gerekir."),
            ("Zamlı emekli maaşları ayın kaçında ödenir?", "SSK (4A) emeklileri tahsis numarasının son hanesine göre her ayın 17–26'sı arasında, Bağ-Kur (4B) emeklileri 25–28'i arasında, memur emeklileri (4C) ise ayın 1–5'i arasında maaşlarını alır."),
        ],
    },
}

