# -*- coding: utf-8 -*-
"""
Gündem Analizi - Konu Merkez Sayfaları (topic_hubs.py)

Türkiye'de en çok aranan sürekli gündem konuları için kalıcı, doğrulanabilir bilgi + araç + kronoloji sayfaları:
- /dosya                  -> Tüm özel dosyalar merkezi
- /dosya/asgari-ucret     -> Asgari Ücret (mevcut resmi tutar + komisyon takvimi + net-brüt hesaplayıcı + kronoloji)
- /dosya/emekli-ve-memur-zammi -> Emekli ve Memur Maaş Zammı (yasal formül + hesaplayıcı + kronoloji)
- /dosya/kidem-tazminati  -> Kıdem Tazminatı (tavan, şartlar + hesaplayıcı + kronoloji)
- /dosya/sinav-takvimi    -> ÖSYM ve MEB Sınav Dosyası (KPSS, YKS, LGS resmi süreç + kronoloji)

Tüm rakamlar calc_params.py ve yürürlükteki mevzuattan alınır; uydurma tahmin tablosu yer almaz.
"""
import re
from typing import Dict, List

import calc_params


def _fmt_tl(val: float) -> str:
    s = f"{val:,.2f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def get_hubs() -> Dict[str, Dict]:
    p = calc_params.CALC_PARAMS
    yr = p["year"]
    brut = _fmt_tl(p["asgari_brut"])
    net = _fmt_tl(p["asgari_net"])
    sgk_tavan = _fmt_tl(p["sgk_tavan"])
    kidem_h2 = _fmt_tl(p["kidem_tavanlari"][-1][2])
    kidem_h1 = _fmt_tl(p["kidem_tavanlari"][0][2])

    return {
        "asgari-ucret": {
            "slug": "asgari-ucret",
            "icon": "💼",
            "badge": "Çalışma Hayatı Dosyası",
            "seo_title": f"Asgari Ücret Rehberi {yr}–{yr + 1}",
            "title": f"Asgari Ücret Rehberi: Mevcut Tutar, Kesintiler ve {yr + 1} Belirleme Süreci",
            "meta_desc": f"{yr} yılı net {net} TL / brüt {brut} TL asgari ücret bordro kalemleri, işveren maliyeti, Asgari Ücret Tespit Komisyonu takvimi ve güncel haberler.",
            "lead": f"Yürürlükteki asgari ücret brüt {brut} TL, net {net} TL olarak uygulanmaktadır. Yeni dönem ücreti her yıl Aralık ayında toplanan Asgari Ücret Tespit Komisyonu kararıyla belirlenir ve Resmî Gazete'de yayımlanarak yürürlüğe girer.",
            "calc_href": "/hesaplama/maas",
            "calc_label": "Brüt–Net Maaş Hesaplama Aracını Aç",
            "official_name": "Çalışma ve Sosyal Güvenlik Bakanlığı",
            "official_url": "https://www.csgb.gov.tr/",
            "keywords": [r"asgari ücret", r"tespit komisyonu", r"brüt.*net", r"işveren maliyeti"],
            "facts": [
                ("Yürürlükteki Brüt Asgari Ücret", f"{brut} TL"),
                ("Yürürlükteki Net Asgari Ücret", f"{net} TL"),
                ("SGK İşçi Payı (%14) + İşsizlik (%1)", f"{_fmt_tl(p['asgari_brut'] * 0.15)} TL"),
                ("Gelir ve Damga Vergisi", "0,00 TL (istisna kapsamında)"),
                ("SGK Prime Esas Kazanç Tavanı (9 kat)", f"{sgk_tavan} TL"),
                ("Komisyon Toplantı Dönemi", "Her yıl Aralık ayı"),
            ],
            "sections": [
                {
                    "h": "Asgari Ücret Nasıl Belirlenir?",
                    "p": [
                        "4857 sayılı İş Kanunu'nun 39. maddesi uyarınca asgari ücret; işçi, işveren ve hükümeti temsilen beşer üyeden oluşan 15 kişilik Asgari Ücret Tespit Komisyonu tarafından belirlenir. Komisyon, Çalışma ve Sosyal Güvenlik Bakanlığı'nın çağrısıyla Aralık ayında toplanır ve oy çokluğuyla karar alır.",
                        "Görüşmelerde TÜİK tarafından hesaplanan geçim göstergeleri, gerçekleşen ve hedeflenen enflasyon verileri, istihdam dengeleri ile işveren maliyetleri birlikte değerlendirilir. Nihai karar Resmî Gazete'de yayımlandığı tarihte kesinleşir; bu aşamadan önce basında yer alan oranlar yalnızca senaryo niteliğindedir.",
                    ],
                },
                {
                    "h": "Bordro Kesintileri ve Vergi İstisnası",
                    "p": [
                        f"Brüt {brut} TL üzerinden çalışan payı olarak %14 SGK primi ve %1 işsizlik sigortası primi kesilir. 193 sayılı Gelir Vergisi Kanunu'nda yapılan düzenleme gereği asgari ücret tutarına isabet eden kazançtan gelir vergisi ve damga vergisi alınmaz.",
                        "Asgari ücretin üzerinde maaş alan çalışanlarda da asgari ücrete karşılık gelen gelir ve damga vergisi tutarı her ay bordroda istisna olarak mahsup edilir. Yıl içinde kümülatif vergi matrahı üst dilimlere geçtikçe net maaşın nasıl değiştiğini aşağıdaki hesaplama aracımızdan görebilirsiniz.",
                    ],
                },
            ],
            "faqs": [
                ("Yeni asgari ücret ne zaman belli olur?", "Asgari Ücret Tespit Komisyonu Aralık ayı başında çalışmalarına başlar; karar genellikle Aralık ayının son haftasında açıklanır ve 1 Ocak itibarıyla yürürlüğe girer."),
                ("Ocak zammı hangi maaşa yansır?", "1 Ocak'tan itibaren çalışılan Ocak ayı ücreti zamlı hesaplanır; özel sektörde maaşını çalışılan ayın sonunda alanlar zamlı ilk ödemeyi Ocak sonunda veya Şubat başında alır."),
                ("Asgari ücret artışı başka hangi kalemleri etkiler?", "İşsizlik ödeneği alt ve üst sınırı, genel sağlık sigortası (GSS) primi, doğum ve askerlik borçlanması tutarları, isteğe bağlı sigorta primi ve SGK tavan ücreti doğrudan brüt asgari ücrete endekslidir."),
            ],
        },
        "emekli-ve-memur-zammi": {
            "slug": "emekli-ve-memur-zammi",
            "icon": "📊",
            "badge": "Sosyal Güvenlik Dosyası",
            "seo_title": "Emekli ve Memur Maaş Zammı Rehberi",
            "title": "Emekli ve Memur Maaş Zammı Rehberi: 6 Aylık Enflasyon Hesabı ve Ödeme Takvimi",
            "meta_desc": "SSK (4A), Bağ-Kur (4B) ve memur / memur emeklisi (4C) maaş artışlarının yasal hesaplama formülü, TÜİK enflasyon takvimi, maaş hesaplama aracı ve son gelişmeler.",
            "lead": "Türkiye'de emekli aylıkları ve kamu görevlilerinin maaşları yılda iki kez, Ocak ve Temmuz aylarında güncellenir. Kesin zam oranı, TÜİK'in 6 aylık dönemin son ayına ilişkin TÜFE verisini açıkladığı gün (Ocak ve Temmuz başı) netleşir.",
            "calc_href": "/hesaplama/emekli-zammi",
            "calc_label": "Emekli ve Memur Zammı Hesaplama Aracını Aç",
            "official_name": "SGK & TÜİK",
            "official_url": "https://www.sgk.gov.tr/",
            "keywords": [r"emekli", r"memur zamm", r"memur maaş", r"enflasyon farkı", r"en düşük emekli", r"\b4a\b|\b4b\b|\b4c\b", r"taban aylık"],
            "facts": [
                ("Zam Dönemleri", "Yılda 2 kez: Ocak ve Temmuz"),
                ("SSK (4A) ve Bağ-Kur (4B) Kuralı", "Son 6 aylık TÜFE değişim oranı kadar artış"),
                ("Memur ve Memur Emeklisi (4C) Kuralı", "Toplu sözleşme zammı + 6 aylık enflasyon farkı"),
                ("Verinin Kesinleşme Günü", "TÜİK Aralık / Haziran TÜFE bülteni (3–4 Ocak / Temmuz)"),
                ("En Düşük Emekli Aylığı Düzenlemesi", "TBMM kanun değişikliği ve Resmî Gazete yayımı ile"),
            ],
            "sections": [
                {
                    "h": "SSK, Bağ-Kur ve Memur Zamları Neden Farklı Çıkar?",
                    "p": [
                        "5510 sayılı Kanun uyarınca SSK (4A) ve Bağ-Kur (4B) emekli aylıkları, bir önceki 6 aylık dönemde (Temmuz–Aralık veya Ocak–Haziran) gerçekleşen kümülatif TÜFE artış oranı kadar doğrudan artırılır.",
                        "Memurlar ve memur emeklileri (4C) ise Kamu Görevlileri Hakem Kurulu / toplu sözleşme hükümlerine tabidir. Önce önceki dönemde alınan toplu sözleşme zammını aşan enflasyon farkı hesaplanır, ardından yeni dönemin toplu sözleşme zammı bu tutara eklenir. Bu nedenle iki grubun yüzdesel artış oranı birbirinden farklı oluşabilir.",
                    ],
                },
                {
                    "h": "Kök Maaş ve En Düşük Emekli Aylığı Uygulaması",
                    "p": [
                        "Yüzdesel enflasyon artışı emeklinin e-Devlet hizmet dökümünde görünen kök aylığına (ve %4/%5 ek ödemesine) uygulanır. Artış sonrası tutar Hazine destekli en düşük emekli aylığının altında kalırsa ödeme taban aylığa tamamlanır.",
                        "En düşük emekli aylığı tutarının değiştirilmesi idari bir karar değil, TBMM'de kabul edilen kanun düzenlemesi gerektirir. Resmi oran açıklandığında kendi maaşınızı kuruşu kuruşuna hesaplamak için hesaplama aracımızı kullanabilirsiniz.",
                    ],
                },
            ],
            "faqs": [
                ("6 aylık enflasyon oranı nasıl toplanır?", "Aylık TÜFE oranları aritmetik olarak toplanmaz; bileşik çarpım yapılır: (1 + r1) × (1 + r2) × ... × (1 + r6) − 1."),
                ("Zamlı emekli maaşları hangi gün yatar?", "SSK emeklileri tahsis numarasının son rakamına göre her ayın 17–26'sı arasında, Bağ-Kur emeklileri ise 25–28'i arasında aylıklarını alır."),
                ("Maaş farkı ne zaman ödenir?", "Memur emeklileri aylıklarını ay başında peşin aldığı için Ocak/Temmuz zam farkları Bakanlık tarafından ilan edilen ek takvimle aynı ay içinde ayrıca yatırılır."),
            ],
        },
        "kidem-tazminati": {
            "slug": "kidem-tazminati",
            "icon": "📑",
            "badge": "İş Hukuku Dosyası",
            "seo_title": f"Kıdem Tazminatı Rehberi ve Tavanı {yr}",
            "title": f"Kıdem Tazminatı Rehberi: {yr} Tavan Tutarı, Hak Kazanma Şartları ve Hesaplama",
            "meta_desc": f"Kıdem tazminatı tavanı ({kidem_h2} TL), giydirilmiş brüt ücret hesabı, damga vergisi kesintisi, istifa ve emeklilikte kıdem hakkı ile güncel yargı kararları.",
            "lead": f"Aynı işverene bağlı olarak en az 1 tam yıl çalışan işçiler, kanunda sayılan sona erme hallerinde her tam yıl için 30 günlük giydirilmiş brüt ücret tutarında kıdem tazminatı alır. Yürürlükteki kıdem tazminatı tavanı {kidem_h2} TL'dir.",
            "calc_href": "/hesaplama/kidem-tazminati",
            "calc_label": "Kıdem Tazminatı Hesaplama Aracını Aç",
            "official_name": "Hazine ve Maliye Bakanlığı",
            "official_url": "https://www.hmb.gov.tr/",
            "keywords": [r"kıdem tazminat", r"ihbar tazminat", r"iş kanunu", r"yargıtay.*işçi", r"emeklilik.*tazminat"],
            "facts": [
                (f"{yr} Ocak–Haziran Kıdem Tavanı", f"{kidem_h1} TL"),
                (f"{yr} Temmuz–Aralık Kıdem Tavanı", f"{kidem_h2} TL"),
                ("En Az Çalışma Süresi", "Aynı işverende 1 tam yıl"),
                ("Yasal Kesinti", "Yalnızca binde 7,59 damga vergisi (gelir vergisi yok)"),
                ("Tavan Güncelleme Dönemi", "Her yıl Ocak ve Temmuz (memur maaş katsayısına göre)"),
            ],
            "sections": [
                {
                    "h": "Kimler Kıdem Tazminatı Alabilir?",
                    "p": [
                        "1475 sayılı Kanun'un yürürlükteki 14. maddesine göre; işverenin haklı bir neden olmaksızın iş sözleşmesini feshetmesi, işçinin sağlık, iyi niyet ve ahlak kurallarına aykırılık gibi haklı nedenlerle feshi, zorunlu askerlik hizmeti, emeklilik (veya yaş dışındaki prim/sigortalılık şartını tamamlayarak SGK'dan yazı alınması) ve kadın işçinin evlilik tarihinden itibaren 1 yıl içinde ayrılması hallerinde kıdem tazminatı ödenir.",
                        "Hesaplamada çıplak brüt maaşa ek olarak süreklilik arz eden yemek, yol, ikramiye ve yakacak gibi yan haklar da brüt tutarlarıyla 'giydirilmiş ücret'e dahil edilir; ancak yıllık ödeme tutarı Hazine ve Maliye Bakanlığı genelgesiyle ilan edilen kıdem tazminatı tavanını aşamaz.",
                    ],
                },
            ],
            "faqs": [
                ("Kıdem tazminatı tavanı ne zaman yenilenir?", "Memur maaş katsayısının güncellendiği Ocak ve Temmuz aylarında Hazine ve Maliye Bakanlığı Mali ve Sosyal Haklar Genelgesi ile yeniden ilan edilir."),
                ("Kıdem tazminatı taksitle ödenebilir mi?", "Kural olarak iş sözleşmesinin sona erdiği tarihte tek seferde ve peşin ödenmesi gerekir; taksitlendirme yalnızca işçinin açık yazılı onayıyla mümkündür."),
            ],
        },
        "sinav-takvimi": {
            "slug": "sinav-takvimi",
            "icon": "🎓",
            "badge": "Eğitim & Sınav Dosyası",
            "seo_title": "ÖSYM ve MEB Sınav Takvimi Rehberi",
            "title": "ÖSYM ve MEB Sınav Dosyası: YKS, KPSS, LGS Başvuru ve Sonuç Süreçleri",
            "meta_desc": "ÖSYM (YKS, KPSS, ALES, DGS) ve Millî Eğitim Bakanlığı (LGS, ortak yazılılar, ara tatil) resmi sınav duyuruları, başvuru kılavuzları ve güncel eğitim haberleri.",
            "lead": "YKS, KPSS, ALES, DGS ve LGS başta olmak üzere ulusal sınavların başvuru, geç başvuru, sınav giriş belgesi ve sonuç açıklama tarihleri yalnızca ÖSYM ve Millî Eğitim Bakanlığı'nın resmi takvimleriyle kesinleşir.",
            "calc_href": "/hesaplama/sinav-puani",
            "calc_label": "YKS / LGS / KPSS Net ve Puan Hesaplama Aracını Aç",
            "official_name": "ÖSYM AİS & MEB",
            "official_url": "https://ais.osym.gov.tr/",
            "keywords": [r"\bkpss\b", r"\byks\b", r"\blgs\b", r"\bösym\b", r"\bales\b", r"\bdgs\b", r"ortak sınav", r"ara tatil", r"meb.*takvim"],
            "facts": [
                ("YKS & KPSS Başvuru Kanalı", "ÖSYM Aday İşlemleri Sistemi (ais.osym.gov.tr)"),
                ("Sonuç Sorgulama Adresi", "sonuc.osym.gov.tr ve meb.gov.tr"),
                ("LGS & Okul Takvimi", "Millî Eğitim Bakanlığı (meb.gov.tr)"),
                ("Geç Başvuru Kuralı", "Kılavuzda belirtilen tek günde, artırımlı sınav ücretiyle"),
            ],
            "sections": [
                {
                    "h": "Adayların Resmi Duyurularda Dikkat Etmesi Gerekenler",
                    "p": [
                        "ÖSYM her yıl sınav takvimini toplu olarak ilan eder; ancak bireysel sınavların kesin kuralları, oturum süreleri ve sınav ücreti ilgili sınavın başvuru kılavuzu yayımlandığında yürürlüğe girer. Sosyal medyada dolaşan taslak tarihler yerine yalnızca osym.gov.tr ve meb.gov.tr duyuruları esas alınmalıdır.",
                        "Bu sayfada ÖSYM ve MEB kaynaklı son açıklamalar, kitapçık/cevap anahtarı erişim duyuruları ve tercih süreçlerine ilişkin sitemizde yayımlanan tüm haberler tarih sırasıyla bir arada tutulur.",
                    ],
                },
            ],
            "faqs": [
                ("Sınav giriş belgesi ne zaman yayımlanır?", "ÖSYM sınavlarında sınava gireceğiniz bina ve salon bilgilerini içeren giriş belgesi genellikle sınav haftasından yaklaşık 10 gün önce ais.osym.gov.tr üzerinden erişime açılır."),
                ("Sonuçlara ve sorulara itiraz nasıl yapılır?", "İtiraz süresi ve yöntemi her sınavın başvuru kılavuzunda yazılıdır; başvurular ÖSYM Genel Amaçlı Dilekçe örneği veya ÖSYM elektronik itiraz kanalı üzerinden süresi içinde yapılır."),
            ],
        },
        "vergi-ve-harclar-2027": {
            "slug": "vergi-ve-harclar-2027",
            "icon": "🏛️",
            "badge": "Vergi & Harç Dosyası",
            "seo_title": "2027 Vergi, Harç ve YDO (%27,83) Rehberi",
            "title": "2027 Vergi, Harç ve Yeniden Değerleme (%27,83) Dosyası: Dilimler, MTV ve Takvim",
            "meta_desc": "599 No.lu VUK Tebliği kapsamında 2027 yüzde 27,83 yeniden değerleme oranı, pasaport, ehliyet, IMEI kayıt ücreti, MTV ve gelir vergisi tarife takvimi.",
            "lead": "Vergi Usul Kanunu'nun mükerrer 298. maddesi uyarınca Ekim ayı 12 aylık ortalama Yİ-ÜFE artışıyla belirlenen yüzde 27,83 yeniden değerleme oranı, 1 Ocak 2027 itibarıyla pasaport, ehliyet, IMEI harcı, MTV, trafik cezaları ve vergi dilimlerinde yeni tarifeyi şekillendiriyor.",
            "calc_href": "/hesaplama/maas",
            "calc_label": "Brüt–Net Maaş ve Vergi Dilimi Hesaplama Aracını Aç",
            "official_name": "Gelir İdaresi Başkanlığı (GİB)",
            "official_url": "https://www.gib.gov.tr/",
            "keywords": [r"yeniden değerleme", r"\bydo\b", r"pasaport harc", r"ehliyet harc", r"\bmtv\b", r"motorlu taşıtlar vergisi", r"\bimei\b", r"gelir vergisi dilim", r"yurt dışı çıkış harc"],
            "facts": [
                ("2027 Yeniden Değerleme Oranı (Resmî)", "%27,83 (VUK Genel Tebliği)"),
                ("10 Yıllık Pasaport Harcı (2026 → 2027)", "13.410,40 TL → 17.142,51 TL"),
                ("B Sınıfı Ehliyet Harcı (2026 → 2027)", "6.754,60 TL → 8.634,41 TL"),
                ("Yurt Dışı IMEI Kayıt Harcı (2026 → 2027)", "54.258,00 TL → 69.358,00 TL"),
                ("Yurt Dışı Çıkış Harcı (2026 → 2027)", "1.250,00 TL → ~1.598,00 TL"),
                ("2026 Tarife Son İşlem Günü", "31 Aralık 2026 (mesai bitimi)"),
            ],
            "sections": [
                {
                    "h": "Yeniden Değerleme Oranı Neleri Otomatik Değiştirir?",
                    "p": [
                        "213 sayılı Vergi Usul Kanunu'nun mükerrer 298/B maddesi gereğince her yıl Ekim ayında TÜİK tarafından açıklanan son 12 aylık Yurt İçi Üretici Fiyat Endeksi (Yİ-ÜFE) ortalaması, bir sonraki yılın yeniden değerleme oranı (YDO) olarak Resmî Gazete'de ilan edilir. 2027 yılı için bu oran yüzde 27,83 olarak kesinleşmiştir.",
                        "Pasaport, sürücü belgesi, noter, yargı, tapu ve yurt dışı telefon IMEI harçları ile Motorlu Taşıtlar Vergisi (MTV), trafik idari para cezaları, gelir vergisi dilimleri, yemek/ulaşım istisnaları ve damga vergisi maktu tutarları kanunen YDO çerçevesinde güncellenir. Ancak kanun, Cumhurbaşkanı'na MTV ve harç kalemlerinde bu oranı yüzde 50'ye kadar indirme veya artırma yetkisi tanır; nihai rakamlar Aralık sonunda yayımlanan tebliğlerle kesinlik kazanır.",
                    ],
                },
                {
                    "h": "Gelir Vergisi Dilimleri ve 31 Aralık Ödeme Eşiği",
                    "p": [
                        "Yeniden değerleme oranının çalışanlar lehine işlediği tek alan gelir vergisi dilimleri ile yemek ve yol istisnalarıdır. Ücret gelirlerinde yüzde 15'lik ilk vergi dilimi sınırının 2027 başında yaklaşık yüzde 27,83 yükselmesi, çalışanların üst vergi dilimlerine daha geç girmesini sağlayarak yıl ortasındaki net maaş erimesini yavaşlatır.",
                        "Pasaport süresini uzatmayı, yeni ehliyet harcı yatırmayı veya yurt dışından getirilen cep telefonunun IMEI kaydını yaptırmayı planlayan vatandaşlar için 31 Aralık 2026 tarihinden önce Dijital Vergi Dairesi üzerinden ödemenin tamamlanması ve e-Devlet/nüfus başvurusunun onaylanması halinde 2026 tarifesi geçerli kabul edilir.",
                    ],
                },
            ],
            "faqs": [
                ("Yeniden değerleme oranı tüm vergilere aynı oranda mı yansır?", "Maktu harçlar, cezalar ve gelir vergisi dilimleri doğrudan YDO ile güncellenir; ancak Cumhurbaşkanı MTV ve belirli harç gruplarında kanuni yetkisiyle daha düşük artış belirleyebilir."),
                ("Yıl bitmeden pasaport veya IMEI harcı yatırılırsa eski tarife geçerli olur mu?", "Harç bedeli 31 Aralık mesai bitimine kadar Dijital Vergi Dairesi veya anlaşmalı bankalara yatırılıp ilgili tescil/başvuru kaydı aynı yıl içinde tamamlanırsa 2026 tarifesi uygulanır."),
                ("Trafik cezalarında erken ödeme indirimi ne kadardır?", "İdari para cezasının tebliğinden itibaren yasal 15 günlük sürede peşin ödeme yapıldığında toplam ceza tutarı üzerinden yüzde 25 indirim uygulanır."),
                ("MTV ödemeleri hangi aylarda yapılır?", "Motorlu Taşıtlar Vergisi her yıl Ocak ve Temmuz aylarında iki eşit taksitte tahsil edilir."),
            ],
        },
        "kira-ve-konut-kredisi": {
            "slug": "kira-ve-konut-kredisi",
            "icon": "🏠",
            "badge": "Konut & Finans Dosyası",
            "seo_title": "Kira Artışı, Konut Kredisi ve Mevduat Rehberi",
            "title": "Kira Artışı, Konut Kredisi ve Mevduat Dosyası: TBK m.344, KKDF/BSMV ve Net Getiri",
            "meta_desc": "Türk Borçlar Kanunu 344. maddeye göre yasal kira zammı sınırı, 5 yıllık tespit davası kuralı, konut ve ihtiyaç kredisinde vergi farkları ile vadeli mevduat net getiri rehberi.",
            "lead": "Konut ve çatılı işyeri kiralarında yenileme zam tavanı TBK m.344 kapsamında yalnızca 12 aylık ortalama TÜFE oranıyla sınırlanırken; kredi ve mevduat tarafında KKDF/BSMV muafiyeti ile stopaj kesintisi gerçek bütçe maliyetini belirler.",
            "calc_href": "/hesaplama/kira-artisi",
            "calc_label": "Kira Artış Oranı (TÜFE) Hesaplama Aracını Aç",
            "official_name": "BDDK & TÜİK",
            "official_url": "https://www.bddk.org.tr/",
            "keywords": [r"kira artış", r"kira zamm", r"konut kredisi", r"ihtiyaç kredisi", r"vadeli mevduat", r"mevduat faiz", r"tcmb.*faiz", r"politika faiz", r"kira tespit"],
            "facts": [
                ("Yasal Kira Artış Tavanı", "TÜİK 12 Aylık Ortalama TÜFE (TBK m.344)"),
                ("Kira Tespit Davası Süresi", "5 tam yılını dolduran sözleşmelerde"),
                ("Konut Kredisi Vergi Yükü", "%0 (KKDF ve BSMV'den kanunen muaf)"),
                ("İhtiyaç & Taşıt Kredisi Vergisi", "Faiz üzerinden %15 KKDF + %15 BSMV"),
                ("Bireysel Kredi Tahsis Ücreti", "Kullanılan anaparanın en fazla binde 5'i (%0,5)"),
                ("TL Vadeli Mevduat Hesap Esası", "365 gün üzerinden günlük basit faiz − stopaj"),
            ],
            "sections": [
                {
                    "h": "Konut ve İşyeri Kiralarında TBK m.344 Sınırı Nasıl İşler?",
                    "p": [
                        "6098 sayılı Türk Borçlar Kanunu'nun 344. maddesi uyarınca tarafların yenilenen kira dönemlerinde kararlaştırabileceği artış oranı, bir önceki kira yılında gerçekleşen tüketici fiyat endeksindeki on iki aylık ortalamalara göre değişim oranını geçemez. Yıllık enflasyon (son 12 ay sonu değişimi) ile 12 aylık ortalama TÜFE iki farklı sütundur ve hukuken esas alınan veri TÜİK bültenindeki on iki aylık ortalamadır.",
                        "Sözleşmenin ilk beş yılında kiracı düzenli ödeme yaptığı sürece tek taraflı rayiç artışı talep edilemez. Beş yıl tamamlandığında ise mülk sahibi veya kiracı, çevre emsalleri ve kiralananın fiziksel durumu gözetilerek yeni kira bedelinin belirlenmesi amacıyla Sulh Hukuk Mahkemesi'nde kira tespit davası açabilir.",
                    ],
                },
                {
                    "h": "Konut Kredisi Vergi Muafiyeti ve Vadeli Mevduat Dengesi",
                    "p": [
                        "Banka kredisi seçerken ilan edilen aylık akdi faiz oranının yanı sıra vergi yüküne dikkat edilmelidir. Tüketicinin barınma ihtiyacına yönelik konut kredilerinde faiz tutarı üzerinden KKDF ve BSMV alınmaz; buna karşılık bireysel ihtiyaç ve taşıt kredilerinde faiz üzerine yüzde 15 KKDF ve yüzde 15 BSMV bindiği için efektif aylık maliyet banka tabela oranının yüzde 30 üzerine çıkar.",
                        "Vadeli TL mevduat hesabında ise kazanç 365 gün esas alınarak (Anapara × Faiz × Gün) / 36.500 formülüyle hesaplanır ve vade sonunda banka tarafından vade dilimine göre stopaj düşülerek net tutar hesaba yatırılır. Bütçe kıyaslaması için kredi taksit ve mevduat hesaplama araçlarımızı doğrudan kullanabilirsiniz.",
                    ],
                },
            ],
            "faqs": [
                ("Kira artışı için hangi ayın TÜİK verisi kullanılır?", "Kira sözleşmesinin yenilendiği aydan bir önceki aya ait TÜİK bülteni esas alınır; örneğin Aralık ayında yenilenen kontratlarda 3 Aralık'ta açıklanan Kasım TÜFE 12 aylık ortalaması uygulanır."),
                ("Konut kredisini erken kapatırsam ceza öder miyim?", "Sabit faizli konut kredilerinde kalan vade 36 ayı aşmıyorsa kalan anaparanın en fazla yüzde 1'i, 36 ayı aşıyorsa en fazla yüzde 2'si oranında erken ödeme tazminatı alınabilir; değişken faizli kredilerde ise erken kapama ücreti alınmaz."),
                ("Kira sözleşmesinde daha düşük zam oranı yazılıysa hangisi geçerlidir?", "Kontratta 12 aylık TÜFE ortalamasının altında sabit bir oran kararlaştırılmışsa sözleşmedeki düşük oran uygulanır; daha yüksek bir oran yazılıysa yasal tavan olan 12 aylık TÜFE ortalaması geçerlidir."),
                ("Vadeli mevduat vadeden önce bozulursa ne olur?", "Vade tamamlanmadan para çekildiğinde çoğu bankada işleyen faiz sıfırlanır veya vadesiz statüye döner; bu nedenle acil nakit ihtiyacı olan tutarın kısa vadeli bölünmesi önerilir."),
            ],
        },
    }


def match_articles_for_hub(hub: Dict, articles: List[Dict], limit: int = 18) -> List[Dict]:
    rx = re.compile("|".join(hub.get("keywords") or []), re.I)
    out = []
    for a in articles or []:
        hay = f"{a.get('title') or ''} {a.get('summary') or ''}".replace("İ", "i").replace("I", "ı")
        if rx.search(hay):
            out.append(a)
            if len(out) >= limit:
                break
    return out
