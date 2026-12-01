# -*- coding: utf-8 -*-
"""
Gündem Analizi — Yalçın Çelik İmzalı Özel Dosya Yayınlayıcısı (special_dossiers.py)

Doğrudan TÜİK, Resmî Gazete, TCMB, ÖSYM ve ilgili bakanlıkların resmi birincil verilerinden
hazırlanan, 'Yalçın Çelik' imzalı (Person schema) özel dosyaları veritabanına tek seferlik kaydeder.
"""
import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

_TR_TZ = timezone(timedelta(hours=3))
_SEED_LOCK = threading.Lock()
_PUBLISHED_KEYS_CACHE = set()


SPECIAL_DOSSIERS: List[Dict] = [
    {
        "key": "special_dossier_2026_11_19_emekli_4ay",
        "title": "TÜİK 4 aylık enflasyon verisiyle Ocak 2027 emekli ve memur maaş tablosu: Kök aylıklarda kesinleşen hesap",
        "summary": "TÜİK'in 4 aylık TÜFE verileriyle SSK ve Bağ-Kur emeklilerinde %8,29 artış oluştu; memur ve memur emeklilerinde enflasyon farkı netleşti.",
        "category": "Ekonomi",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261119_tl2.jpg",
        "image_candidates": [
            "https://imgrosetta.mynet.com.tr/file/27130997/27130997-1200x675.jpg",
            "https://imgrosetta.mynet.com.tr/file/2317400/2317400-1200x675.jpg",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Türkiye İstatistik Kurumu'nun (TÜİK) açıkladığı Temmuz, Ağustos, Eylül ve Ekim 2026 Tüketici Fiyat Endeksi (TÜFE) bültenleriyle birlikte, milyonlarca emekli ve kamu görevlisinin Ocak 2027 maaş artışını belirleyecek altı aylık hesabın ilk dört basamağı resmen tamamlandı. Dört aylık kümülatif TÜFE artışı yüzde 8,29'a ulaşırken, nihai oran 3 Aralık'ta açıklanacak Kasım ve Ocak başında ilan edilecek Aralık verileriyle kesinleşecek.</p>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">Dört Aylık Resmi TÜFE Serisi ve Bileşik Hesap</h3>
<p class="text-slate-800 leading-relaxed mb-4">5510 sayılı Sosyal Sigortalar ve Genel Sağlık Sigortası Kanunu uyarınca SSK (4A) ve Bağ-Kur (4B) emekli aylıkları, bir önceki altı aylık dönemde gerçekleşen TÜFE değişim oranı kadar doğrudan artırılıyor. Aylık enflasyon oranları aritmetik olarak toplanmıyor; her ayın endeks artışı bir önceki ayın üzerine bileşik çarpımla ekleniyor.</p>
<p class="text-slate-800 leading-relaxed mb-4">TÜİK bültenlerine göre 2026'nın ikinci yarısında aylık TÜFE artışı Temmuz'da yüzde 1,78, Ağustos'ta yüzde 1,84, Eylül'de yüzde 1,84 ve Ekim'de yüzde 2,58 olarak kaydedildi. Bu dört verinin bileşik çarpımı sonucunda SSK ve Bağ-Kur emeklileri için Kasım ve Aralık verileri henüz eklenmeden yüzde 8,29'luk artış tabanı oluşmuş durumda.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Dönem (2026)</th>
<th class="p-2.5 border border-slate-200">Aylık Resmi TÜFE</th>
<th class="p-2.5 border border-slate-200">Bileşik Kümülatif Artış</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Temmuz 2026</td><td class="p-2.5 border border-slate-200">%1,78</td><td class="p-2.5 border border-slate-200">%1,78</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Ağustos 2026</td><td class="p-2.5 border border-slate-200">%1,84</td><td class="p-2.5 border border-slate-200">%3,65</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Eylül 2026</td><td class="p-2.5 border border-slate-200">%1,84</td><td class="p-2.5 border border-slate-200">%5,56</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Ekim 2026 (4 Aylık Toplam)</td><td class="p-2.5 border border-slate-200 font-bold">%2,58</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">%8,29</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 text-slate-600">Kasım 2026</td><td class="p-2.5 border border-slate-200 text-slate-500" colspan="2">3 Aralık 2026'da TÜİK tarafından açıklanacak</td></tr>
<tr><td class="p-2.5 border border-slate-200 text-slate-600">Aralık 2026 (6 Aylık Kesinleşme)</td><td class="p-2.5 border border-slate-200 text-slate-500" colspan="2">Ocak 2027 başında TÜİK bülteniyle kesinleşecek</td></tr>
</tbody></table></div>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">Memur ve Memur Emeklilerinde Enflasyon Farkı Eşiği Aşıldı</h3>
<p class="text-slate-800 leading-relaxed mb-4">Kamu görevlileri ve memur emeklileri (4C) maaş artışlarını 8. Dönem Toplu Sözleşme hükümlerine göre alıyor. 2026 yılının ikinci altı ayı için memurlara Temmuz ayında yüzde 7 toplu sözleşme zammı uygulanmıştı; dört aylık TÜFE'nin yüzde 8,29'a çıkmasıyla yüzde 7'lik eşik aşıldı ve şimdiden yaklaşık yüzde 1,21 oranında enflasyon farkı doğdu.</p>
<p class="text-slate-800 leading-relaxed mb-4">Ocak 2027 döneminde memur maaşlarına, altı aylık kesinleşen enflasyon farkının üzerine yüzde 5 oranındaki yeni dönem toplu sözleşme zammı bileşik olarak eklenecek. Sadece mevcut dört aylık veri baz alındığında dahi memur ve memur emeklileri için oluşan kümülatif artış oranı yüzde 6,27 seviyesine ulaşmış bulunuyor; Kasım ve Aralık enflasyonu bu oranı doğrudan yukarı taşıyacak.</p>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">Kök Maaşlara Göre 4 Aylık Kesinleşen Tutar Tablosu ve Taban Aylık Detayı</h3>
<p class="text-slate-800 leading-relaxed mb-4">Emeklilerin en sık karıştırdığı nokta, yüzdesel enflasyon zammının bankaya yatan tamamlanmış tutara değil, e-Devlet hizmet dökümünde yer alan <strong>kök aylığa</strong> (ve yüzde 4–5 ek ödemeye) uygulanmasıdır. 31 Temmuz 2026 tarihli Resmî Gazete'de yayımlanan kanunla en düşük emekli aylığı 23.552 TL olarak uygulanıyor. Kök maaşı düşük olan bir emeklinin zam sonrası aylığı 23.552 TL'nin altında kalırsa Hazine desteğiyle yine taban aylığa tamamlanıyor; taban aylığın artırılması ise Ocak ayında TBMM'den geçecek yeni bir yasal düzenleme gerektiriyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Mevcut Kök Aylık (Ek Ödeme Dahil)</th>
<th class="p-2.5 border border-slate-200">4 Aylık Kesinleşen Artış (%8,29)</th>
<th class="p-2.5 border border-slate-200">4 Aylık Hesaba Göre Yeni Tutar</th>
<th class="p-2.5 border border-slate-200">Uygulama Notu</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">20.000 TL</td><td class="p-2.5 border border-slate-200">+1.658 TL</td><td class="p-2.5 border border-slate-200">21.658 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">Taban aylık (23.552 TL) koruması devrede</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">23.552 TL</td><td class="p-2.5 border border-slate-200">+1.952 TL</td><td class="p-2.5 border border-slate-200 font-bold">25.504 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">Kök maaşı tabana eşit olanlar</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">28.000 TL</td><td class="p-2.5 border border-slate-200">+2.321 TL</td><td class="p-2.5 border border-slate-200 font-bold">30.321 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">Kasım ve Aralık verisi eklenecek</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">35.000 TL</td><td class="p-2.5 border border-slate-200">+2.902 TL</td><td class="p-2.5 border border-slate-200 font-bold">37.902 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">Kasım ve Aralık verisi eklenecek</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">45.000 TL</td><td class="p-2.5 border border-slate-200">+3.731 TL</td><td class="p-2.5 border border-slate-200 font-bold">48.731 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">Kasım ve Aralık verisi eklenecek</td></tr>
</tbody></table></div>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">Aynı Dönemde Netleşen İkinci Kritik Veri: Yüzde 27,83 Yeniden Değerleme Oranı</h3>
<p class="text-slate-800 leading-relaxed mb-4">TÜİK'in Ekim 2026 bülteni yalnızca emekli ve memur hesabını değil, 2027 yılı vergi ve harç takvimini de belirledi. Vergi Usul Kanunu uyarınca Ekim ayı itibarıyla 12 aylık ortalama Yurt İçi Üretici Fiyat Endeksi (Yİ-ÜFE) artışı olan <strong>yüzde 27,83</strong>, 2027 yılı yeniden değerleme oranı olarak kayda geçti. Cumhurbaşkanı'nın indirim veya artırım yetkisini kullanmadığı kalemlerde 1 Ocak 2027'den itibaren pasaport, ehliyet, kimlik harçları, Motorlu Taşıtlar Vergisi (MTV), trafik cezaları ve gelir vergisi dilimleri bu oranda güncellenecek.</p>
<p class="text-slate-800 leading-relaxed mb-4">Önümüzdeki takvimde ilk kritik eşik <strong>3 Aralık 2026</strong>'da açıklanacak Kasım ayı enflasyonu ve Aralık ayı başında toplanacak Asgari Ücret Tespit Komisyonu olacak; altı aylık kesin maaş zam tablosu ise Ocak ayının ilk haftasında TÜİK'in Aralık bülteniyle tamamlanacak.</p>""",
        "tg_bullets": [
            "TÜİK'in Temmuz–Ekim 4 aylık TÜFE verisiyle SSK ve Bağ-Kur emeklilerinde %8,29 artış tabanı oluştu.",
            "Memur ve memur emeklilerinde %7 eşiği aşılarak enflasyon farkı devreye girdi.",
            "Kök maaşlara göre kuruşu kuruşuna 4 aylık hesap tablosu ve 2027 yeniden değerleme (%27,83) takvimi.",
        ],
    },
    {
        "key": "special_dossier_2026_11_23_asgari_sgk",
        "title": "Aralık 2026 Asgari Ücret Tespit Komisyonu öncesi resmi bordro tablosu: İşveren maliyeti, SGK borçlanması ve kıdem hesabı",
        "summary": "33.030 TL brüt asgari ücretin sektörel işveren maliyeti, 31 Aralık son tarihli SGK borçlanma tarifesi ve yıl sonu kıdem tazminatı hesabı netleşti.",
        "category": "Ekonomi",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261123_asgari.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1476000/para-odeme-1476750.jpg",
        ],
        "tg_bullets": [
            "33.030 TL brüt / 28.075,50 TL net asgari ücrette imalat (5 puan) ve hizmet sektörü (2 puan) işveren maliyeti farkı.",
            "31 Aralık 2026 mesai bitimine kadar doğum (%32) ve askerlik (%45) borçlanması yapanların mevcut tabandan yararlanma hakkı.",
            "GSS primi (1.981,80 TL), işsizlik ödeneği sınırları ve yıl sonu kıdem tazminatı tavan geçişinde dikkat edilecek kurallar.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Çalışma ve Sosyal Güvenlik Bakanlığı'nın çağrısıyla Aralık 2026'da çalışmalarına başlayacak 15 üyeli Asgari Ücret Tespit Komisyonu yalnızca doğrudan asgari ücretle çalışan milyonlarca işçinin 2027 maaşını değil; işveren SGK maliyetlerinden doğum ve askerlik borçlanmasına, Genel Sağlık Sigortası (GSS) priminden işsizlik ödeneği tavanına kadar tüm sosyal güvenlik parametrelerini yeniden belirleyecek. 1 Ocak 2027 güncellemesi yürürlüğe girmeden önce mevcut yasal tablodaki kuruşu kuruşuna tutarlar ve 31 Aralık son başvuru eşikleri hem çalışanlar hem de işverenler için kritik önem taşıyor.</p>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">Yürürlükteki Resmi Bordro Dağılımı ve Sektörel İşveren Maliyeti</h3>
<p class="text-slate-800 leading-relaxed mb-4">4857 sayılı İş Kanunu'nun 39. maddesi kapsamında 2026 yılı boyunca uygulanan aylık brüt asgari ücret <strong>33.030,00 TL</strong> (günlük brüt 1.101,00 TL) düzeyinde bulunuyor. Çalışan bordrosunda bu tutar üzerinden yüzde 14 SGK işçi primi (4.624,20 TL) ve yüzde 1 işsizlik sigortası işçi payı (330,30 TL) olmak üzere toplam 4.954,50 TL yasal kesinti yapılıyor. 193 sayılı Gelir Vergisi Kanunu'nun 23/18. maddesindeki istisna uyarınca gelir ve damga vergisi kesilmediğinden çalışanın eline geçen net asgari ücret <strong>28.075,50 TL</strong> oluyor.</p>
<p class="text-slate-800 leading-relaxed mb-4">İşveren cephesinde ise 7566 sayılı Kanun düzenlemeleri sonrasında SGK prim teşviki sektöre göre ayrışmış durumda. Düzenli prim ödeyen ve borcu bulunmayan imalat sektörü işyerlerinde 5 puanlık Hazine indirimi korunurken, hizmet ve ticaret başta olmak üzere imalat dışı sektörlerde prim indirimi 2 puan olarak uygulanıyor. Ayrıca şartları sağlayan özel sektör işverenlerine sigortalı başına aylık <strong>1.270,00 TL</strong> asgari ücret desteği SGK prim borcundan mahsup ediliyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">İşyeri Statüsü (2026 Yürürlükteki Tablo)</th>
<th class="p-2.5 border border-slate-200">Brüt Ücret</th>
<th class="p-2.5 border border-slate-200">SGK İşveren Payı</th>
<th class="p-2.5 border border-slate-200">İşsizlik İşveren (%2)</th>
<th class="p-2.5 border border-slate-200">Toplam İşveren Maliyeti</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">İmalat Sektörü (5 Puan İndirimli • %16,75)</td><td class="p-2.5 border border-slate-200">33.030,00 TL</td><td class="p-2.5 border border-slate-200">5.532,53 TL</td><td class="p-2.5 border border-slate-200">660,60 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">39.223,13 TL</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Hizmet ve Diğer Sektörler (2 Puan İndirimli • %19,75)</td><td class="p-2.5 border border-slate-200">33.030,00 TL</td><td class="p-2.5 border border-slate-200">6.523,43 TL</td><td class="p-2.5 border border-slate-200">660,60 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">40.214,03 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">Teşviksiz / İndirimsiz İşyeri (%21,75)</td><td class="p-2.5 border border-slate-200">33.030,00 TL</td><td class="p-2.5 border border-slate-200">7.184,03 TL</td><td class="p-2.5 border border-slate-200">660,60 TL</td><td class="p-2.5 border border-slate-200 font-bold">40.874,63 TL</td></tr>
</tbody></table></div>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">31 Aralık 2026 Son Tarihli Başvurular: Doğum ve Askerlik Borçlanmasında Oran Farkı</h3>
<p class="text-slate-800 leading-relaxed mb-4">Emeklilik için prim günü eksiği bulunan sigortalılar açısından yılın son beş haftası doğrudan maliyet avantajı barındırıyor. 5510 sayılı Kanun'un 41. maddesi uyarınca hizmet borçlanması tutarları, başvuru tarihindeki günlük brüt asgari ücrete (1.101,00 TL) endeksli olarak hesaplanıyor; 1 Ocak 2027 sabahı yeni asgari ücret yürürlüğe girdiğinde borçlanma tarifesi de aynı oranda artacak.</p>
<p class="text-slate-800 leading-relaxed mb-4">Burada en önemli yasal ayrım 7566 sayılı Kanun ile getirilen prim oranlarında görülüyor: <strong>Doğum borçlanmasında</strong> yüzde 32 oranı korunurken, <strong>askerlik ve diğer hizmet borçlanmalarında</strong> hesaplama oranı yüzde 45 olarak uygulanıyor. 31 Aralık 2026 mesai bitimine kadar e-Devlet kapısı veya SGK il müdürlükleri üzerinden başvuru kaydı oluşturan sigortalılar, tebliğ edilen tutarı yasal süresi içinde ödemek şartıyla 2026 taban fiyatını sabitleyebiliyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Sosyal Güvenlik Parametresi</th>
<th class="p-2.5 border border-slate-200">Yasal Formül / Oran</th>
<th class="p-2.5 border border-slate-200">31 Aralık 2026'ya Kadar Geçerli Tutar</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Doğum Borçlanması (En Düşük)</td><td class="p-2.5 border border-slate-200">Günlük brütün %32'si (352,32 TL/gün)</td><td class="p-2.5 border border-slate-200 font-bold">1 çocuk (720 gün): 253.670,40 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Askerlik Borçlanması (En Düşük)</td><td class="p-2.5 border border-slate-200">Günlük brütün %45'i (495,45 TL/gün)</td><td class="p-2.5 border border-slate-200 font-bold">6 ay: 89.181,00 TL • 18 ay: 267.543,00 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Genel Sağlık Sigortası (60/g GSS Primi)</td><td class="p-2.5 border border-slate-200">Aylık brütün %6'sı</td><td class="p-2.5 border border-slate-200">Aylık 1.981,80 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">İşsizlik Ödeneği Alt ve Üst Sınırı (Net)</td><td class="p-2.5 border border-slate-200">Brütün %40–%80'i (damga vergisi hariç)</td><td class="p-2.5 border border-slate-200">En düşük 13.111,72 TL • En yüksek 26.223,44 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">SGK Prime Esas Kazanç Tavanı</td><td class="p-2.5 border border-slate-200">Aylık brüt asgari ücretin 9 katı</td><td class="p-2.5 border border-slate-200 font-bold">297.270,00 TL</td></tr>
</tbody></table></div>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">Yıl Sonu İşten Çıkış ve Emeklilikte Kıdem Tazminatı Hesabı</h3>
<p class="text-slate-800 leading-relaxed mb-4">Aralık ve Ocak ayları, emeklilik dilekçesi verecek veya kıdem tazminatına hak kazanarak işten ayrılacak çalışanlar için iki ayrı hesap doğuruyor. Asgari ücretle çalışan bir işçide her tam çalışma yılı için ödenen kıdem tazminatı doğrudan brüt asgari ücret üzerinden hesaplanıyor: 2026 sonuna kadar gerçekleşen çıkışlarda yıllık brüt 33.030,00 TL'den yalnızca binde 7,59 damga vergisi (250,70 TL) düşülerek her yıl için <strong>32.779,30 TL net</strong> ödeme yapılıyor; 1 Ocak 2027 ve sonrasında iş sözleşmesi sona erenlerde ise yeni brüt asgari ücret esas alınacak.</p>
<p class="text-slate-800 leading-relaxed mb-4">Giydirilmiş brüt ücreti yüksek olan çalışanlarda ise belirleyici sınır Hazine ve Maliye Bakanlığı'nın memur maaş katsayısına göre ilan ettiği <strong>kıdem tazminatı tavanı</strong> oluyor. 31 Aralık 2026 tarihine kadar geçerli yıllık kıdem tazminatı tavanı <strong>73.729,87 TL</strong> düzeyinde uygulanırken, Ocak 2027 başında kesinleşecek memur maaş artışıyla birlikte bu tavan da yukarı yönlü yenilenecek.</p>

<h3 class="text-xl font-bold text-slate-900 mt-6 mb-3">Komisyon Takvimi Nasıl İşleyecek?</h3>
<p class="text-slate-800 leading-relaxed mb-4">İşçi, işveren ve hükümeti temsilen beşer üyeden oluşan Asgari Ücret Tespit Komisyonu, Aralık ayının ilk yarısında Çalışma ve Sosyal Güvenlik Bakanlığı ev sahipliğinde ilk toplantısını gerçekleştirecek. Komisyon masasında 3 Aralık'ta açıklanacak Kasım ayı TÜİK enflasyon verisi, Orta Vadeli Program (OVP) enflasyon hedefleri, geçim endeksleri ve kayıtlı istihdam maliyetleri birlikte değerlendirilecek; oy çokluğuyla alınacak nihai karar Aralık ayının son haftasında Resmî Gazete'de yayımlanarak 1 Ocak 2027 itibarıyla yürürlüğe girecek.</p>""",
    },
    {
        "key": "special_dossier_2026_11_25_ydo_2027_vergi_harc",
        "title": "2027 vergi, harç ve ceza tablosu: Yüzde 27,83 yeniden değerleme oranıyla pasaport, ehliyet ve IMEI tutarları",
        "summary": "Resmî Gazete'deki %27,83 yeniden değerleme oranıyla 1 Ocak 2027'de güncellenecek pasaport, ehliyet, IMEI harcı, MTV ve trafik cezası tablosu.",
        "category": "Ekonomi",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261125_ydo.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1726000/turk-lirasi-kolaj-trt-haber-1726520.jpg",
        ],
        "tg_bullets": [
            "599 Sıra No.lu VUK Genel Tebliği ile 2027 yeniden değerleme oranı %27,83 olarak Resmî Gazete'de yayımlandı.",
            "10 yıllık pasaport harcı 13.410,40 TL'den 17.142,51 TL'ye, B sınıfı ehliyet harcı 8.634,41 TL'ye, IMEI kaydı 69.358 TL'ye çıkıyor.",
            "31 Aralık 2026 mesai bitimine kadar mevcut tarifeden yararlanılabilecek kalemler ve Cumhurbaşkanı yetkisi detayları.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Hazine ve Maliye Bakanlığı Gelir İdaresi Başkanlığı tarafından hazırlanan 599 Sıra No.lu Vergi Usul Kanunu Genel Tebliği Resmî Gazete'de yayımlanarak yürürlüğe girdi. Türkiye İstatistik Kurumu'nun (TÜİK) Ekim 2026 itibarıyla açıkladığı 12 aylık ortalama Yurt İçi Üretici Fiyat Endeksi (Yİ-ÜFE) verisine dayanan <strong>yüzde 27,83</strong> oranındaki yeniden değerleme oranı (YDO), 1 Ocak 2027 itibarıyla pasaport ve ehliyet harçlarından IMEI kayıt ücretine, yurt dışı çıkış harcından Motorlu Taşıtlar Vergisi'ne (MTV) ve trafik cezalarına kadar onlarca kamu tarifesinde yasal artış tabanını belirledi.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">2027 Pasaport Harçları: Süreye Göre Karşılaştırmalı Tablo</h2>
<p class="text-slate-800 leading-relaxed mb-4">492 sayılı Harçlar Kanunu uyarınca pasaport harçları her yıl yeniden değerleme oranında otomatik olarak güncelleniyor. Cumhurbaşkanı'nın kanunla tanınan indirim veya artırım yetkisini kullanmaması halinde 1 Ocak 2027'den itibaren 6 aylık pasaport harcı 3.587,55 TL'ye, 10 yıllık pasaport harcı ise 17.142,51 TL'ye yükselecek. Bu tutarlara her başvuru için ayrıca Hazine ve Maliye Bakanlığı tarafından ilan edilen pasaport defter (değerli kâğıt) bedeli ekleniyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Pasaport Süresi</th>
<th class="p-2.5 border border-slate-200">2026 Yürürlükteki Harç</th>
<th class="p-2.5 border border-slate-200">2027 YDO (%27,83) Sonrası</th>
<th class="p-2.5 border border-slate-200">Artış Farkı</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">6 Aylık Pasaport</td><td class="p-2.5 border border-slate-200">2.806,50 TL</td><td class="p-2.5 border border-slate-200 font-bold">3.587,55 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">+781,05 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">1 Yıllık Pasaport</td><td class="p-2.5 border border-slate-200">4.103,00 TL</td><td class="p-2.5 border border-slate-200 font-bold">5.244,86 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">+1.141,86 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2 Yıllık Pasaport</td><td class="p-2.5 border border-slate-200">6.698,50 TL</td><td class="p-2.5 border border-slate-200 font-bold">8.562,69 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">+1.864,19 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">3 Yıllık Pasaport</td><td class="p-2.5 border border-slate-200">9.516,00 TL</td><td class="p-2.5 border border-slate-200 font-bold">12.164,30 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">+2.648,30 TL</td></tr>
<tr class="bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">3 Yıldan Fazla (10 Yıllık)</td><td class="p-2.5 border border-slate-200 font-bold">13.410,40 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">17.142,51 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-700">+3.732,11 TL</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">Ehliyet Harçları, IMEI Kayıt Ücreti ve Yurt Dışı Çıkış Harcı</h2>
<p class="text-slate-800 leading-relaxed mb-4">Yüzde 27,83'lük yeniden değerleme oranı en belirgin tutar farkını yolcu beraberinde yurt dışından getirilen cep telefonlarının IMEI kayıt harcında yaratıyor. 2026 yılında 54.258 TL olarak uygulanan IMEI kayıt ücreti, yeni yılda 15.100 TL artışla <strong>69.358 TL</strong> seviyesine çıkıyor. Sürücü belgesi alacak adaylar için B sınıfı ehliyet harcı 6.754,60 TL'den 8.634,41 TL'ye, yurt dışı çıkış harcı ise 1.250 TL'den 1.597,88 TL'ye (tam lira uygulamasıyla yaklaşık 1.598 TL) yükseliyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Harç / Kamu Tarifesi</th>
<th class="p-2.5 border border-slate-200">2026 Yürürlükteki Tutar</th>
<th class="p-2.5 border border-slate-200">2027 YDO (%27,83) Sonrası</th>
<th class="p-2.5 border border-slate-200">Artış Farkı</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">IMEI Kayıt Ücreti (Yurt Dışı Telefon)</td><td class="p-2.5 border border-slate-200 font-bold">54.258,00 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">69.358,00 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-700">+15.100,00 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">B Sınıfı Ehliyet Harcı</td><td class="p-2.5 border border-slate-200">6.754,60 TL</td><td class="p-2.5 border border-slate-200 font-bold">8.634,41 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">+1.879,81 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">A Sınıfı Ehliyet Harcı</td><td class="p-2.5 border border-slate-200">2.240,00 TL</td><td class="p-2.5 border border-slate-200 font-bold">2.863,39 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">+623,39 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">Yurt Dışı Çıkış Harcı</td><td class="p-2.5 border border-slate-200">1.250,00 TL</td><td class="p-2.5 border border-slate-200 font-bold">1.597,88 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">+347,88 TL</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">MTV, Trafik Cezaları ve Gelir Vergisi Dilimlerinde Yasal Çerçeve</h2>
<p class="text-slate-800 leading-relaxed mb-4">197 sayılı Motorlu Taşıtlar Vergisi Kanunu ve 2918 sayılı Karayolları Trafik Kanunu gereği MTV tutarları ile idari trafik para cezaları da her yılın 1 Ocak tarihinde yeniden değerleme oranı kadar artıyor. Gelir vergisi tarife dilimleri ile yemek ve ulaşım istisnalarının da yüzde 27,83 oranında yükseltilmesi, 2027 yılında ücretli çalışanların üst vergi dilimine daha geç girmesini sağlayacak. Çalışanların güncel brüt–net maaş kesintileri ile yeni yıl bordro takvimini <a href="/dosya/asgari-ucret" class="text-red-600 font-semibold hover:underline">Asgari Ücret Rehberi</a> ve <a href="/hesaplama/maas" class="text-red-600 font-semibold hover:underline">Brüt–Net Maaş Hesaplama</a> sayfalarından inceleyebilirsiniz.</p>
<p class="text-slate-800 leading-relaxed mb-4">Hukuki takvim açısından kritik nokta, <strong>Cumhurbaşkanı'nın oran belirleme yetkisidir</strong>: Vergi Usul Kanunu ve ilgili harç/MTV kanunları uyarınca Cumhurbaşkanı, MTV ve bazı harç kalemlerinde yeniden değerleme oranını yüzde 50'ye kadar indirme veya artırma yetkisine sahiptir. Bu yetkinin kullanılıp kullanılmayacağı Aralık ayının son haftasında Resmî Gazete'de yayımlanacak nihai tebliğlerle kesinleşecek.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">31 Aralık 2026 Mesai Bitimine Kadar Dikkat Edilecek İşlemler</h2>
<p class="text-slate-800 leading-relaxed mb-4">Pasaport yenileyecek, yeni ehliyet harcı yatıracak veya yurt dışından getirdiği telefonun IMEI kaydını tamamlayacak vatandaşlar için <strong>31 Aralık 2026</strong> tarihi belirleyici sınır niteliği taşıyor. Harç ödemesinin 2026 yılı içinde Gelir İdaresi Başkanlığı (Dijital Vergi Dairesi) veya anlaşmalı bankalar üzerinden yatırılması ve ilgili başvurunun yıl kapanmadan sisteme işlenmesi halinde 2026 tarifesi geçerli oluyor. 1 Ocak 2027 saat 00.00 itibarıyla tamamlanmamış başvurularda yeni tarife farkı tahsil ediliyor. Aynı döneme denk gelen emekli ve memur maaş zammı takvimini de <a href="/dosya/emekli-ve-memur-zammi" class="text-red-600 font-semibold hover:underline">Emekli ve Memur Zammı Dosyası</a> üzerinden takip edebilirsiniz.</p>""",
    },
    {
        "key": "special_dossier_2026_11_26_osym_meb_2027_takvim",
        "title": "ÖSYM 2027 sınav takvimi ve MEB tatil rehberi: YKS, KPSS, LGS, MSÜ ve 15 tatil resmi tarih tablosu",
        "summary": "ÖSYM ve MEB 2027 resmi takvimiyle YKS, LGS, MSÜ, DGS ve KPSS sınav tarihleri ile 15 tatil ve yaz tatili başlangıç günleri kesinleşti.",
        "category": "Eğitim",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261126_sinav2027.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1572000/lgsve-yks-1572887.jpg",
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1690000/osym-aa-1690834.jpg",
        ],
        "tg_bullets": [
            "2027-YKS 19–20 Haziran'da (başvurular 4 Şubat–2 Mart), 2027 LGS ise 13 Haziran Pazar günü yapılacak.",
            "MSÜ (20 Mart), MEB-AGS/ÖABT (8–9 Mayıs), DGS (18 Temmuz) ve KPSS A Grubu (12–19 Eylül) tüm başvuru ve sonuç tarihleri tek tabloda.",
            "MEB 2026–2027 takvimi: 15 tatil 25 Ocak–5 Şubat 2027, 2. ara tatil 8–12 Mart 2027, yaz tatili 25 Haziran 2027.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Ölçme, Seçme ve Yerleştirme Merkezi (ÖSYM) ile Millî Eğitim Bakanlığı'nın (MEB) yayımladığı 2027 yılı resmi sınav uygulama ve çalışma takvimleriyle milyonlarca öğrenci, öğretmen adayı ve kamu personeli adayının yıl boyu izleyeceği takvim netleşti. Başvuru pencerelerinin kaçırılmaması, geç başvuru ek ücretine kalınmaması ve dönem tatillerine göre çalışma planının kurulması için tüm birincil resmi tarihler tek rehberde toplandı.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">ÖSYM 2027 Merkezi Sınav Takvimi: Başvuru, Sınav ve Sonuç Günleri</h2>
<p class="text-slate-800 leading-relaxed mb-4">ÖSYM'nin <strong>osym.gov.tr</strong> üzerinden ilan ettiği 2027 takvimine göre yılın ilk büyük merkezi oturumu 20 Mart'ta yapılacak <strong>2027-MSÜ</strong> olacak; başvurular 13 Ocak'ta açılacak. Üniversite adaylarının beklediği <strong>2027-YKS</strong> başvuruları 4 Şubat–2 Mart 2027 arasında alınacak, Temel Yeterlilik Testi (TYT) 19 Haziran Cumartesi, Alan Yeterlilik Testleri (AYT) ile Yabancı Dil Testi (YDT) 20 Haziran Pazar günü gerçekleştirilecek.</p>
<p class="text-slate-800 leading-relaxed mb-4">Öğretmen adaylarının katılacağı <strong>2027-MEB-AGS</strong> 8 Mayıs'ta, Öğretmenlik Alan Bilgisi Testi (ÖABT) ise 9 Mayıs'ta uygulanacak. Lisans mezunlarına yönelik <strong>2027-KPSS A Grubu</strong> Genel Yetenek–Genel Kültür oturumu 12 Eylül'de, Alan Bilgisi oturumları ise 18–19 Eylül 2027 tarihlerinde düzenlenecek.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Sınav Adı (2027)</th>
<th class="p-2.5 border border-slate-200">Başvuru Tarihleri</th>
<th class="p-2.5 border border-slate-200">Sınav Tarihi</th>
<th class="p-2.5 border border-slate-200">Sonuç Açıklama</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2027-MSÜ (Millî Savunma Üni.)</td><td class="p-2.5 border border-slate-200">13 Ocak – 10 Şubat 2027</td><td class="p-2.5 border border-slate-200 font-bold">20 Mart 2027</td><td class="p-2.5 border border-slate-200">15 Nisan 2027</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2027-MEB-AGS ve ÖABT</td><td class="p-2.5 border border-slate-200">19 – 29 Mart 2027</td><td class="p-2.5 border border-slate-200 font-bold">8 – 9 Mayıs 2027</td><td class="p-2.5 border border-slate-200">11 Haziran 2027</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">2027 LGS (MEB Merkezi Sınav)</td><td class="p-2.5 border border-slate-200">MEB kılavuzuyla ilan edilecek</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">13 Haziran 2027 Pazar</td><td class="p-2.5 border border-slate-200">MEB takvimine göre</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">2027-YKS (TYT • AYT • YDT)</td><td class="p-2.5 border border-slate-200">4 Şubat – 2 Mart 2027<br><span class="text-[11px] text-slate-500">Geç başvuru: 16–18 Mart</span></td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">19 – 20 Haziran 2027</td><td class="p-2.5 border border-slate-200 font-bold">21 Temmuz 2027</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2027-DGS (Dikey Geçiş)</td><td class="p-2.5 border border-slate-200">ÖSYM AİS üzerinden</td><td class="p-2.5 border border-slate-200 font-bold">18 Temmuz 2027</td><td class="p-2.5 border border-slate-200">12 Ağustos 2027</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">2027-KPSS A Grubu (GY-GK / Alan)</td><td class="p-2.5 border border-slate-200">8 – 19 Temmuz 2027<br><span class="text-[11px] text-slate-500">Geç başvuru: 28–29 Temmuz</span></td><td class="p-2.5 border border-slate-200 font-bold">12 Eylül / 18–19 Eylül 2027</td><td class="p-2.5 border border-slate-200">13 Ekim 2027</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">MEB 2026–2027 Eğitim Yılı Çalışma ve Tatil Takvimi</h2>
<p class="text-slate-800 leading-relaxed mb-4">Millî Eğitim Bakanlığı'nın 81 ile gönderdiği 2026–2027 çalışma takvimine göre ilk ara tatil 16–20 Kasım 2026 tarihlerinde tamamlandı. İlk dönemin son ders zili <strong>22 Ocak 2027 Cuma</strong> günü çalacak; öğrenciler hafta sonlarıyla birlikte 16 gün sürecek yarıyıl tatiline (15 tatil) çıkacak. İkinci dönem <strong>8 Şubat 2027 Pazartesi</strong> başlayacak, ikinci ara tatil ise Ramazan Bayramı haftasıyla aynı döneme denk gelen <strong>8–12 Mart 2027</strong> tarihleri arasında uygulanacak.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">MEB 2026–2027 Dönem Aşaması</th>
<th class="p-2.5 border border-slate-200">Resmi Tarih Aralığı</th>
<th class="p-2.5 border border-slate-200">Not</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">1. Dönem Karne Günü</td><td class="p-2.5 border border-slate-200 font-bold">22 Ocak 2027 Cuma</td><td class="p-2.5 border border-slate-200 text-slate-600">İlk dönemin son ders günü</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Yarıyıl Tatili (15 Tatil / Sömestr)</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">25 Ocak – 5 Şubat 2027</td><td class="p-2.5 border border-slate-200 text-slate-600">Hafta sonları dahil 16 gün</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2. Dönem Başlangıcı</td><td class="p-2.5 border border-slate-200 font-bold">8 Şubat 2027 Pazartesi</td><td class="p-2.5 border border-slate-200 text-slate-600">Ders zili yeniden çalıyor</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2. Dönem Ara Tatili</td><td class="p-2.5 border border-slate-200 font-bold">8 – 12 Mart 2027</td><td class="p-2.5 border border-slate-200 text-slate-600">Ramazan Bayramı haftasıyla eş zamanlı</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">Yaz Tatili (Karnelerin Dağıtımı)</td><td class="p-2.5 border border-slate-200 font-bold">25 Haziran 2027 Cuma</td><td class="p-2.5 border border-slate-200 text-slate-600">2026–2027 eğitim yılı kapanışı</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">Adayların Başvuru Öncesi Kontrol Etmesi Gereken 3 Kural</h2>
<p class="text-slate-800 leading-relaxed mb-4">ÖSYM Aday İşlemleri Sistemi (AİS) üzerinden yapılan tüm 2027 başvurularında fotoğraf geçerlilik süresi (son 50 ay) ile e-Devlet/kimlik kartı doğrulaması zorunlu tutuluyor. Geç başvuru günlerinde sınav ücreti yüzde 50 artırımlı tahsil edildiği için adayların normal başvuru süresi içinde (YKS için en geç 2 Mart 2027, MSÜ için en geç 10 Şubat 2027) işlemlerini tamamlaması önem taşıyor. Sınav kılavuzları, oturum süreleri ve yıl içindeki son dakika değişikliklerini <a href="/dosya/sinav-takvimi" class="text-red-600 font-semibold hover:underline">ÖSYM ve MEB Sınav Dosyası</a> sayfamızdan canlı kronolojiyle takip edebilirsiniz.</p>""",
    },
    {
        "key": "special_dossier_2026_11_30_resmi_tatiller_2027",
        "title": "2027 resmî tatiller ve izin birleştirme rehberi: 3,5 gün yıllık izinle 18 gün kesintisiz tatil tablosu",
        "summary": "2429 sayılı Kanun ve Diyanet 2027 takvimine göre Ramazan ve Kurban Bayramı tarihleri, 19 Mayıs çakışması ve yıllık izin planlama rehberi.",
        "category": "Gündem",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261130_tatil2027.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1474000/takvim-1475619.jpg",
        ],
        "tg_bullets": [
            "2027 Ramazan Bayramı 8–11 Mart'ta (Pazartesi arife), Kurban Bayramı 15–19 Mayıs'ta (19 Mayıs Çarşamba ile çakışıyor).",
            "Yılbaşı (1 Ocak Cuma), 23 Nisan Cuma, 30 Ağustos Pazartesi otomatik 3 günlük hafta sonu tatili getiriyor.",
            "Ramazan ve Kurban Bayramı'nda toplam 3,5 gün yıllık izin kullanarak 2 ayrı 9 günlük tatil planlanabiliyor.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">2429 sayılı Ulusal Bayram ve Genel Tatiller Hakkında Kanun ile Diyanet İşleri Başkanlığı tarafından yayımlanan 2027 yılı Dini Günler Takvimi esas alındığında, 2027 yılının hafta içi tatil ve izin birleştirme tablosu şimdiden netleşti. Hicri takvim farkı nedeniyle her yıl yaklaşık 10–11 gün öne gelen dinî bayramlar 2027'de ilkbahar aylarına denk gelirken, Kurban Bayramı'nın dördüncü günüyle 19 Mayıs Atatürk'ü Anma, Gençlik ve Spor Bayramı'nın aynı tarihte buluşması yıllık toplam tatil hesabını doğrudan etkiliyor.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">2027 Yılı Tam Resmî Tatil Takvimi ve Gün Dağılımı</h2>
<p class="text-slate-800 leading-relaxed mb-4">Yasal takvime göre Türkiye'de yılbaşı, 23 Nisan, 1 Mayıs, 19 Mayıs, 15 Temmuz, 30 Ağustos ve 29 Ekim Cumhuriyet Bayramı (28 Ekim saat 13.00'ten itibaren yarım gün olmak üzere) ulusal bayram ve genel tatil günü sayılıyor. 2027 yılında resmî tatillerin önemli bir bölümünün Pazartesi veya Cuma günlerine denk gelmesi, herhangi bir ek yıllık izin kullanmadan üç günlük hafta sonu molaları oluşturuyor.</p>
<p class="text-slate-800 leading-relaxed mb-4">Buna karşılık 1 Mayıs Emek ve Dayanışma Günü 2027 yılında Cumartesi gününe rastladığı için 5 gün çalışma düzenindeki işyerlerinde ekstra hafta içi boşluğu yaratmıyor. Dinî bayramlardan Ramazan Bayramı Arifesi 8 Mart Pazartesi saat 13.00'te başlıyor ve bayram 11 Mart Perşembe günü sona eriyor; Kurban Bayramı Arifesi ise 15 Mayıs Cumartesi öğleden sonra başlayıp 19 Mayıs Çarşamba akşamı tamamlanıyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Resmî Tatil / Bayram (2027)</th>
<th class="p-2.5 border border-slate-200">Tarih Aralığı</th>
<th class="p-2.5 border border-slate-200">Haftanın Günü</th>
<th class="p-2.5 border border-slate-200">Yasal Süre</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Yılbaşı</td><td class="p-2.5 border border-slate-200">1 Ocak 2027</td><td class="p-2.5 border border-slate-200">Cuma</td><td class="p-2.5 border border-slate-200 font-bold">1 Gün</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Ramazan Bayramı (Arife + 3 Gün)</td><td class="p-2.5 border border-slate-200 font-bold">8 – 11 Mart 2027</td><td class="p-2.5 border border-slate-200">Pazartesi (Yarım) – Perşembe</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">3,5 Gün</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Ulusal Egemenlik ve Çocuk Bayramı</td><td class="p-2.5 border border-slate-200">23 Nisan 2027</td><td class="p-2.5 border border-slate-200">Cuma</td><td class="p-2.5 border border-slate-200 font-bold">1 Gün</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Emek ve Dayanışma Günü</td><td class="p-2.5 border border-slate-200">1 Mayıs 2027</td><td class="p-2.5 border border-slate-200">Cumartesi</td><td class="p-2.5 border border-slate-200 font-bold">1 Gün</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Kurban Bayramı (Arife + 4 Gün)</td><td class="p-2.5 border border-slate-200 font-bold">15 – 19 Mayıs 2027</td><td class="p-2.5 border border-slate-200">Cumartesi (Yarım) – Çarşamba</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">3,5 Gün</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Atatürk'ü Anma, Gençlik ve Spor Bayramı</td><td class="p-2.5 border border-slate-200">19 Mayıs 2027</td><td class="p-2.5 border border-slate-200">Çarşamba (Kurban 4. günüyle çakışır)</td><td class="p-2.5 border border-slate-200 font-bold">Çakışan Gün</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Demokrasi ve Millî Birlik Günü</td><td class="p-2.5 border border-slate-200">15 Temmuz 2027</td><td class="p-2.5 border border-slate-200">Perşembe</td><td class="p-2.5 border border-slate-200 font-bold">1 Gün</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Zafer Bayramı</td><td class="p-2.5 border border-slate-200">30 Ağustos 2027</td><td class="p-2.5 border border-slate-200">Pazartesi</td><td class="p-2.5 border border-slate-200 font-bold">1 Gün</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">Cumhuriyet Bayramı (Arife + 29 Ekim)</td><td class="p-2.5 border border-slate-200 font-bold">28 – 29 Ekim 2027</td><td class="p-2.5 border border-slate-200">Perşembe (Yarım) – Cuma</td><td class="p-2.5 border border-slate-200 font-bold">1,5 Gün</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">19 Mayıs ve Kurban Bayramı Çakışması İş Gününü Nasıl Etkiliyor?</h2>
<p class="text-slate-800 leading-relaxed mb-4">Normal bir takvim yılında 2429 sayılı Kanun'da yer alan ulusal, genel ve dinî bayramların toplamı arife yarım günleriyle birlikte 15,5 gün ediyor. Ancak 2027 yılında Kurban Bayramı'nın dördüncü günü olan 19 Mayıs Çarşamba tarihinin Gençlik ve Spor Bayramı ile örtüşmesi nedeniyle fiilî tatil günü 14,5 güne düşüyor. İş hukuku bakımından iki resmî tatilin aynı takvim gününde çakışması durumunda çalışanlara ek bir telafi tatili günü doğmuyor; yalnızca o gün fiilen çalışan işçiler için sözleşmede aksine hüküm yoksa tek günlük genel tatil çalışma zammı uygulanıyor.</p>
<p class="text-slate-800 leading-relaxed mb-4">Öğrenciler açısından bakıldığında ise 2027 Ramazan Bayramı takvimi Millî Eğitim Bakanlığı'nın ikinci dönem ara tatil dönemiyle (8–12 Mart 2027) aynı haftaya yerleşiyor. Böylece okullarda ara tatil ve Ramazan Bayramı eş zamanlı geçerken, çalışan veliler de sadece 1,5 günlük izinle aynı hafta aileleriyle 9 günlük kesintisiz program oluşturabiliyor. Resmî sınav tarihlerini ve okul ara tatil takvimini <a href="/dosya/sinav-takvimi" class="text-red-600 font-semibold hover:underline">ÖSYM ve MEB Sınav Dosyası</a> sayfamızdan ayrıca inceleyebilirsiniz.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">Az Yıllık İzinle Uzun Tatil Köprüsü Tablosu (2027 İzin Planı)</h2>
<p class="text-slate-800 leading-relaxed mb-4">Yıllık ücretli izin bakiyesini tasarruflu kullanmak isteyen özel sektör çalışanları ve kamu personeli için 2027 yılı dört belirgin köprü fırsatı sunuyor. Özellikle Mart ayındaki Ramazan Bayramı ile Mayıs ayındaki Kurban Bayramı'nda yalnızca 3,5 iş günü yıllık izin kullanarak iki ayrı 9 günlük tatil elde etmek mümkün hale geliyor. Yıl içindeki istediğiniz başlangıç ve bitiş tarihleri arasında tam olarak kaç gün izin düşeceğini <a href="/hesaplama/resmi-tatiller" class="text-red-600 font-semibold hover:underline">2027 Resmî Tatiller &amp; İzin Planlayıcı</a> aracımızdan canlı hesaplayabilirsiniz.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Dönem</th>
<th class="p-2.5 border border-slate-200">İzin Alınacak İş Günleri</th>
<th class="p-2.5 border border-slate-200">Kullanılan İzin</th>
<th class="p-2.5 border border-slate-200">Kesintisiz Tatil Aralığı</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Ramazan Bayramı Köprüsü</td><td class="p-2.5 border border-slate-200">8 Mart Pzt sabah (0,5) + 12 Mart Cuma (1)</td><td class="p-2.5 border border-slate-200 font-bold">1,5 İş Günü</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">6 – 14 Mart 2027 (9 Gün)</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Kurban Bayramı Köprüsü</td><td class="p-2.5 border border-slate-200">20 Mayıs Perşembe + 21 Mayıs Cuma</td><td class="p-2.5 border border-slate-200 font-bold">2 İş Günü</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">15 – 23 Mayıs 2027 (9 Gün)</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">15 Temmuz Hafta Sonu Köprüsü</td><td class="p-2.5 border border-slate-200">16 Temmuz Cuma</td><td class="p-2.5 border border-slate-200 font-bold">1 İş Günü</td><td class="p-2.5 border border-slate-200 font-bold">15 – 18 Temmuz 2027 (4 Gün)</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">29 Ekim Cumhuriyet Bayramı Köprüsü</td><td class="p-2.5 border border-slate-200">28 Ekim Perşembe sabah (0,5)</td><td class="p-2.5 border border-slate-200 font-bold">0,5 İş Günü</td><td class="p-2.5 border border-slate-200 font-bold">28 – 31 Ekim 2027 (4 Gün)</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">4857 Sayılı İş Kanunu'na Göre Yıllık İzin ve Tatil Mesaisi Kuralları</h2>
<p class="text-slate-800 leading-relaxed mb-4">İşçi ve işverenler arasında sıkça tartışma konusu olan izin hesabında belirleyici hüküm 4857 sayılı İş Kanunu'nun 56. maddesidir. Kanuna göre yıllık ücretli izin günlerinin hesabında izin süresine rastlayan ulusal bayram, hafta tatili ve genel tatil günleri izin süresinden sayılmaz. Buna göre hafta sonu dahil 9 günlük bayram köprüsü için dilekçe veren bir çalışanın yıllık izin hakkından yalnızca fiilî iş günü olan 1,5 veya 2 gün düşülebilir; hafta tatilleri ve resmî bayram günleri işverence izin bakiyesinden kesilemez.</p>
<p class="text-slate-800 leading-relaxed mb-4">Öte yandan 4857 sayılı Kanun'un 47. maddesi uyarınca ulusal bayram ve genel tatil günlerinde çalışmayan işçiye o günün ücreti tam ödenirken, tatil yapmayarak işyerinde mesai yapan işçiye çalıştığı her gün için ayrıca bir günlük ilave ücret (toplam iki günlük yevmiye) ödenir. Yarım gün olan arife saatlerinde saat 13.00'ten sonra sürdürülen çalışmalar için de yarım günlük ek tatil ücreti bordroya yansıtılır. Güncel maaş bordrosu ve kesinti hesaplamalarınızı <a href="/hesaplama/maas" class="text-red-600 font-semibold hover:underline">Brüt–Net Maaş Hesaplama</a> sayfamızdan kontrol edebilirsiniz.</p>""",
    },
    {
        "key": "special_dossier_2026_11_30_gelir_vergisi_2027",
        "title": "2026–2027 gelir vergisi dilimleri ve maaş kesinti rehberi: Yüzde 27,83 yeniden değerleme oranıyla yeni tablo",
        "summary": "GİB 332 No.lu Tebliğ 2026 vergi dilimleri, brüt maaşların yıl içi net kesinti tablosu ve 2027 yeniden değerleme (%27,83) dilim hesabı.",
        "category": "Ekonomi",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261130_vergi2027.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1720000/vergi-cari-acik-aa-1720571.jpg",
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1984000/ekonomi-1984115.jpg",
        ],
        "tg_bullets": [
            "GİB 332 No.lu Tebliğ ile 2026 ücret tarifesi 190.000 TL (%15), 400.000 TL (%20) ve 1.500.000 TL (%27) sınırlarıyla uygulanıyor.",
            "75.000 TL brüt maaşta Ocak neti 58.080 TL iken Aralık neti 51.834 TL'ye geriliyor; yıl içi vergi dilimi farkı 6.246 TL'yi buluyor.",
            "193 sayılı GVK Mükerrer m.123 ve %27,83 YDO formülüne göre 2027 ilk dilimi 240.000 TL bandına taşınacak.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Yılın son ayına girilirken milyonlarca ücretli çalışan ve serbest meslek erbabı için en belirleyici mali parametre, yıl başından itibaren kümülatif gelir arttıkça maaştan kesilen oranı yükselten gelir vergisi tarifesidir. Hazine ve Maliye Bakanlığı Gelir İdaresi Başkanlığı (GİB) tarafından yayımlanan 332 Seri No.lu Gelir Vergisi Genel Tebliği kapsamında 2026 boyunca uygulanan dilim sınırları yılın ikinci yarısında üst dilime geçen çalışanların net gelirinde belirgin düşüş yaratırken, Resmî Gazete'de ilan edilen 599 Sıra No.lu Vergi Usul Kanunu Genel Tebliği'ndeki <strong>yüzde 27,83 yeniden değerleme oranı (YDO)</strong> 2027 yılı tarife hesabının yasal çerçevesini de ortaya koydu.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">2026 Yılı Resmî Gelir Vergisi Dilimleri: Ücret ve Ücret Dışı Ayrımı</h2>
<p class="text-slate-800 leading-relaxed mb-4">193 sayılı Gelir Vergisi Kanunu'nun 103. maddesi uyarınca vergi tarifesi tek tip değildir; ücretli çalışanlar (4A ve 4C bordrolu personel) ile ücret dışı kazanç elde edenler (ticari kazanç, serbest meslek ve kira geliri sahipleri) üçüncü basamakta farklı sınırlara tabidir. Her iki grupta da ilk dilim yüzde 15 oranıyla 190.000 TL'ye, ikinci dilim yüzde 20 oranıyla 400.000 TL'ye kadar uzanmaktadır.</p>
<p class="text-slate-800 leading-relaxed mb-4">Asıl koruyucu fark üçüncü dilim olan yüzde 27 basamağında ortaya çıkar: Ücret gelirlerinde yüzde 27 oranı <strong>1.500.000 TL</strong> kümülatif vergi matrahına kadar korunurken, ücret dışı gelirlerde bu sınır <strong>1.000.000 TL</strong> seviyesinde kesilir. Dördüncü dilim olan yüzde 35 oranı ise her iki gelir türünde 5.300.000 TL üst sınırına kadar uygulanır.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Vergi Dilimi Oranı</th>
<th class="p-2.5 border border-slate-200">2026 Ücret Gelirleri Sınırı</th>
<th class="p-2.5 border border-slate-200">2026 Ücret Dışı Gelirler Sınırı</th>
<th class="p-2.5 border border-slate-200">Önceki Dilim Sabit Vergisi (Ücret)</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-extrabold text-emerald-700">%15</td><td class="p-2.5 border border-slate-200 font-semibold">190.000 TL'ye kadar</td><td class="p-2.5 border border-slate-200">190.000 TL'ye kadar</td><td class="p-2.5 border border-slate-200 text-slate-600">—</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-extrabold text-slate-900">%20</td><td class="p-2.5 border border-slate-200 font-semibold">400.000 TL'nin 190.000 TL'si için</td><td class="p-2.5 border border-slate-200">400.000 TL'nin 190.000 TL'si için</td><td class="p-2.5 border border-slate-200">28.500 TL</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">%27</td><td class="p-2.5 border border-slate-200 font-bold">1.500.000 TL'nin 400.000 TL'si için</td><td class="p-2.5 border border-slate-200 font-semibold">1.000.000 TL'nin 400.000 TL'si için</td><td class="p-2.5 border border-slate-200 font-bold">70.500 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-extrabold text-slate-900">%35</td><td class="p-2.5 border border-slate-200 font-semibold">5.300.000 TL'nin 1.500.000 TL'si için</td><td class="p-2.5 border border-slate-200">5.300.000 TL'nin 1.000.000 TL'si için</td><td class="p-2.5 border border-slate-200">367.500 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-extrabold text-slate-900">%40</td><td class="p-2.5 border border-slate-200 font-semibold">5.300.000 TL'den fazlası</td><td class="p-2.5 border border-slate-200">5.300.000 TL'den fazlası</td><td class="p-2.5 border border-slate-200">1.697.500 TL</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">Brüt Maaşa Göre 12 Aylık Vergi Dilimi ve Net Maaş Erimesi</h2>
<p class="text-slate-800 leading-relaxed mb-4">Bordro hesabında gelir vergisi matrahı doğrudan brüt maaş üzerinden değil; brüt maaştan yüzde 14 SGK işçi primi ve yüzde 1 işsizlik sigortası işçi payı (toplam yüzde 15) düşüldükten sonra kalan tutar üzerinden hesaplanır. Ayrıca 193 sayılı Kanun'un 23/18. maddesi gereğince her çalışanın bordrosundan, o ayki brüt asgari ücrete (33.030,00 TL) karşılık gelen gelir vergisi ve damga vergisi tutarı istisna olarak düşülür. Asgari ücretli çalışan yılın hiçbir ayında vergi dilimi kaynaklı net kayıp yaşamazken, asgari ücretin üzerindeki maaşlarda kümülatif matrah dilim eşiklerini aştıkça eldeki net tutar düşer.</p>
<p class="text-slate-800 leading-relaxed mb-4">Kendi brüt veya net maaşınızın ay ay nasıl değiştiğini doğrudan test etmek için <a href="/hesaplama/maas" class="text-red-600 font-bold hover:underline">Brüt–Net Maaş Hesaplama</a> aracını kullanabilir; yıl sonu asgari ücret ve SGK tavan parametrelerini ise <a href="/dosya/asgari-ucret" class="text-red-600 font-bold hover:underline">Asgari Ücret Rehberi</a> sayfamızdan inceleyebilirsiniz.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Aylık Sabit Brüt Maaş</th>
<th class="p-2.5 border border-slate-200">Ocak Net Maaş</th>
<th class="p-2.5 border border-slate-200">Aralık Net Maaş</th>
<th class="p-2.5 border border-slate-200">Ocak–Aralık Net Farkı</th>
<th class="p-2.5 border border-slate-200">%20 Dilime Giriş</th>
<th class="p-2.5 border border-slate-200">%27 Dilime Giriş</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">50.000 TL</td><td class="p-2.5 border border-slate-200">40.207,52 TL</td><td class="p-2.5 border border-slate-200">36.511,30 TL</td><td class="p-2.5 border border-slate-200 font-bold text-red-600">-3.696,23 TL</td><td class="p-2.5 border border-slate-200">Mayıs</td><td class="p-2.5 border border-slate-200">Ekim</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">75.000 TL</td><td class="p-2.5 border border-slate-200">58.080,27 TL</td><td class="p-2.5 border border-slate-200 font-bold">51.834,05 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">-6.246,23 TL</td><td class="p-2.5 border border-slate-200 font-semibold">Mart</td><td class="p-2.5 border border-slate-200 font-semibold">Temmuz</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">100.000 TL</td><td class="p-2.5 border border-slate-200">75.953,02 TL</td><td class="p-2.5 border border-slate-200">67.156,80 TL</td><td class="p-2.5 border border-slate-200 font-bold text-red-600">-8.796,23 TL</td><td class="p-2.5 border border-slate-200">Mart</td><td class="p-2.5 border border-slate-200">Mayıs</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-bold">150.000 TL</td><td class="p-2.5 border border-slate-200">111.698,52 TL</td><td class="p-2.5 border border-slate-200">95.402,30 TL</td><td class="p-2.5 border border-slate-200 font-bold text-red-600">-16.296,23 TL</td><td class="p-2.5 border border-slate-200">Şubat</td><td class="p-2.5 border border-slate-200">Nisan</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">Yüzde 27,83 YDO ile 2027 Vergi Dilimleri Yasal Hesabı Nasıl Çıkıyor?</h2>
<p class="text-slate-800 leading-relaxed mb-4">Gelir Vergisi Kanunu'nun Mükerrer 123. maddesi, tarife basamaklarının her yıl yeniden değerleme oranında artırılmasını ve hesabın ardından yüzde 5'i aşmayan kesirlerin dikkate alınmamasını (uygulamada genellikle 10.000 TL'nin katlarına yuvarlama yapılmasını) düzenler. Kanun ayrıca Cumhurbaşkanı'na bu suretle tespit edilen maktu hadleri yarısına kadar artırma veya yarısına kadar indirme yetkisi tanır. Bu yetki kullanılmadan doğrudan yüzde 27,83 YDO formülü uygulandığında 2027 yılı ücret dilimleri aşağıdaki bandı işaret ediyor:</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Tarife Basamağı</th>
<th class="p-2.5 border border-slate-200">2026 Resmî Sınır</th>
<th class="p-2.5 border border-slate-200">%27,83 YDO Ham Çarpım</th>
<th class="p-2.5 border border-slate-200">GVK Mük. m.123 Yuvarlama Öngörüsü</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">1. Dilim (%15 Üst Sınırı)</td><td class="p-2.5 border border-slate-200">190.000 TL</td><td class="p-2.5 border border-slate-200">242.877 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">~240.000 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2. Dilim (%20 Üst Sınırı)</td><td class="p-2.5 border border-slate-200">400.000 TL</td><td class="p-2.5 border border-slate-200">511.320 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">~510.000 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">3. Dilim (%27 Üst Sınırı · Ücret Dışı)</td><td class="p-2.5 border border-slate-200">1.000.000 TL</td><td class="p-2.5 border border-slate-200">1.278.300 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">~1.280.000 TL</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">3. Dilim (%27 Üst Sınırı · Ücret)</td><td class="p-2.5 border border-slate-200 font-bold">1.500.000 TL</td><td class="p-2.5 border border-slate-200 font-bold">1.917.450 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">~1.920.000 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">4. Dilim (%35 Üst Sınırı)</td><td class="p-2.5 border border-slate-200">5.300.000 TL</td><td class="p-2.5 border border-slate-200">6.774.990 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">~6.770.000 TL</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">Aynı Dönemde Yıl Sonu İş Değişikliği ve SGK Tavanı Nasıl İşliyor?</h2>
<p class="text-slate-800 leading-relaxed mb-4">Çalışanların yıl içinde sık gözden kaçırdığı iki önemli nokta vardır. İlki <strong>işveren değişikliğidir</strong>: 160 Sıra No.lu Gelir Vergisi Genel Tebliği'ne göre aynı takvim yılı içinde başka bir özel sektör işverenine geçildiğinde, çalışan yeni işverenden kümülatif matrahının birleştirilmesini talep etmedikçe yeni işyerindeki bordro ilk dilimden (%15) başlar; ancak yıl sonunda birden fazla işverenden elde edilen ücret toplamı ikinci veya dördüncü dilimdeki beyan sınırını aşarsa yıllık gelir vergisi beyannamesi verilmesi zorunlu hale gelir.</p>
<p class="text-slate-800 leading-relaxed mb-4">İkinci nokta ise yüksek maaşlı çalışanlarda devreden <strong>SGK prime esas kazanç tavanıdır</strong>. 2026 yılı boyunca aylık brüt asgari ücretin 9 katı olan 297.270,00 TL'nin üzerindeki maaş kısımlarından yüzde 14 SGK ve yüzde 1 işsizlik primi kesilmez; bunun yerine o aşan kısım doğrudan gelir vergisi matrahına ve damga vergisine dahil edilir. Kıdem tazminatı ise gelir vergisinden tamamen muaf olup yalnızca binde 7,59 damga vergisine tabidir; kendi çıkış hesabınızı <a href="/hesaplama/kidem-tazminati" class="text-red-600 font-bold hover:underline">Kıdem Tazminatı Hesaplama</a> sayfamızdan, memur/emekli maaş beklentilerinizi ise <a href="/dosya/emekli-ve-memur-zammi" class="text-red-600 font-bold hover:underline">Emekli ve Memur Zammı Dosyası</a> üzerinden kontrol edebilirsiniz. 2027 yılının kesinleşmiş vergi dilimleri ise Aralık ayının son günlerinde Resmî Gazete'de yayımlanacak yeni Gelir Vergisi Genel Tebliği ile yürürlüğe girecektir.</p>
<p class="text-slate-800 leading-relaxed mb-4">Üst vergi dilimine geçişi kısmen yavaşlatmak isteyen çalışanlar için 193 sayılı Gelir Vergisi Kanunu'nun 63/3. maddesi kapsamında yasal indirim imkânı da bulunmaktadır. Çalışanın kendisi, eşi veya küçük çocukları için ödediği şahıs sigorta (hayat ve özel sağlık sigortası) primleri, ödendiği ayda elde edilen brüt ücretin yüzde 15'ini ve yıllık bazda asgari ücretin yıllık toplam tutarını aşmamak şartıyla gelir vergisi matrahından doğrudan düşülebilir. Aynı şekilde engellilik indirimi hakkına sahip çalışanlarda da her yıl yeniden değerleme oranında güncellenen tutar kadar aylık matrah indirimi uygulandığı için üst dilimlere geçiş birkaç ay ötelenebilir. Tüm güncel tarife değişiklikleri Resmî Gazete ile eşzamanlı olarak GİB Mevzuat Bilgi Sistemi üzerinden de yayımlanmaktadır.</p>""",
    },
    {
        "key": "special_dossier_2026_12_01_kidem_ihbar_2026_2027",
        "title": "2026–2027 kıdem ve ihbar tazminatı rehberi: 73.729,87 TL tavanla yıl bazlı net ödeme tablosu",
        "summary": "73.729,87 TL kıdem tazminatı tavanıyla 1 ila 20 yıllık net ödeme tablosu, 4857 sayılı Kanun m.17 ihbar süreleri ve işsizlik ödeneği.",
        "category": "Ekonomi",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261201_kidem2026.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/2422000/asgari-ucret-2422212.jpg",
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1474000/ekonomifinans-1475428.jpg",
        ],
        "tg_bullets": [
            "2026 II. yarı kıdem tavanı 73.729,87 TL; her yıl için yalnızca binde 7,59 damga vergisi kesiliyor.",
            "10 yıllık hizmette net kıdem: Asgari ücretle 327.793 TL, 50 bin TL brütle 496.205 TL, tavandan 731.703 TL.",
            "2026 işsizlik maaşı alt sınırı net 13.111,72 TL, tavanı net 26.223,44 TL olarak uygulanıyor.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">İş sözleşmesinin sona erme biçimine bağlı olarak çalışanların en sık başvurduğu üç temel yasal hak olan kıdem tazminatı, ihbar tazminatı ve işsizlik ödeneği, 2026 yılı ikinci yarısında geçerli güncel parametrelerle netleşti. Hazine ve Maliye Bakanlığı'nın Mali ve Sosyal Haklar Genelgesi ile <strong>1 Temmuz–31 Aralık 2026 dönemi için 73.729,87 TL</strong> olarak belirlenen kıdem tazminatı tavanı ve 33.030,00 TL'lik 2026 brüt asgari ücreti, yıl sonunda işten ayrılacak veya emeklilik dilekçesi verecek milyonlarca 4A ve 4C kapsamındaki çalışanın alacağı net tutarları doğrudan belirliyor.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">2026 Kıdem Tazminatı Tavanı ve Giydirilmiş Brüt Ücret Hesabı</h2>
<p class="text-slate-800 leading-relaxed mb-4">1475 sayılı İş Kanunu'nun yürürlükteki 14. maddesine göre aynı işverene bağlı olarak en az bir tam yıl çalışan işçi, haklı bir nedenle işten ayrıldığında veya işveren tarafından geçerli neden olmadan işten çıkarıldığında çalıştığı her tam yıl için son 30 günlük giydirilmiş brüt ücreti tutarında kıdem tazminatına hak kazanır. İlk altı aylık dönemde (1 Ocak–30 Haziran 2026) 64.948,77 TL olan yıllık tavan, Temmuz katsayı artışıyla 73.729,87 TL seviyesine yükseldi.</p>
<p class="text-slate-800 leading-relaxed mb-4">Hesaplamada sıkça gözden kaçan en önemli detay <strong>giydirilmiş brüt ücret</strong> kavramıdır. Kıdem tazminatı yalnızca çıplak brüt maaş üzerinden değil; çalışana düzenli ve süreklilik arz edecek şekilde ödenen ikramiye, yemek yardımı, yol desteği, yakacak/bayram harçlığı gibi para veya para ile ölçülebilen menfaatlerin aylık ortalaması eklenerek hesaplanır. Ancak bu toplam tutar yürürlükteki 73.729,87 TL'lik yıllık tavanı aşarsa her hizmet yılı için ödenecek brüt karşılık tavan rakamla sınırlandırılır (Basın İş Kanunu'na tabi gazeteciler hariç). Kıdem tazminatından gelir vergisi ve SGK primi kesilmez; yalnızca binde 7,59 (%0,759) oranında damga vergisi düşülür.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Hizmet Süresi</th>
<th class="p-2.5 border border-slate-200">Asgari Ücret (33.030 TL) Net</th>
<th class="p-2.5 border border-slate-200">50.000 TL Brüt Net</th>
<th class="p-2.5 border border-slate-200">2026 II. Yarı Tavan (73.729,87 TL) Net</th>
<th class="p-2.5 border border-slate-200">Tavandan Kesilen Damga (%0,759)</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">1 Yıl</td><td class="p-2.5 border border-slate-200">32.779,30 TL</td><td class="p-2.5 border border-slate-200">49.620,50 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">73.170,26 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">559,61 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">3 Yıl</td><td class="p-2.5 border border-slate-200">98.337,91 TL</td><td class="p-2.5 border border-slate-200">148.861,50 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">219.510,78 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">1.678,83 TL</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-red-600">5 Yıl</td><td class="p-2.5 border border-slate-200 font-semibold">163.896,51 TL</td><td class="p-2.5 border border-slate-200 font-semibold">248.102,50 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">365.851,30 TL</td><td class="p-2.5 border border-slate-200">2.798,05 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">10 Yıl</td><td class="p-2.5 border border-slate-200">327.793,02 TL</td><td class="p-2.5 border border-slate-200">496.205,00 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">731.702,60 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">5.596,10 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">15 Yıl</td><td class="p-2.5 border border-slate-200">491.689,53 TL</td><td class="p-2.5 border border-slate-200">744.307,50 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">1.097.553,90 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">8.394,15 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-bold">20 Yıl</td><td class="p-2.5 border border-slate-200">655.586,05 TL</td><td class="p-2.5 border border-slate-200">992.410,00 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">1.463.405,21 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">11.192,19 TL</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">İhbar Süreleri ve İhbar Tazminatında Vergi Kesintisi</h2>
<p class="text-slate-800 leading-relaxed mb-4">4857 sayılı İş Kanunu'nun 17. maddesi, belirsiz süreli iş sözleşmelerinin feshinde karşı tarafa önceden yazılı bildirimde bulunulmasını zorunlu kılar. İhbar bildirim süresi kıdem süresine göre 2 hafta (14 gün) ile 8 hafta (56 gün) arasında değişir. Bu sürelere uymadan sözleşmeyi derhâl fesheden taraf, bildirim süresine ait brüt ücret tutarında ihbar tazminatı ödemekle yükümlüdür.</p>
<p class="text-slate-800 leading-relaxed mb-4">Kıdem tazminatının aksine ihbar tazminatında <strong>yıllık tavan sınırı bulunmaz</strong>; yani çalışanın gerçek giydirilmiş brüt maaşı ne kadar yüksekse ihbar bedeli o tutar üzerinden hesaplanır. Vergi mevzuatı açısından ihbar tazminatı ücret niteliğinde ödeme sayıldığı için SGK primi kesilmez ancak hem çalışanın o ayki kümülatif vergi dilimine göre gelir vergisi (%15 ile %40 arası) hem de binde 7,59 damga vergisi kesilir. Kendi çıkış tarihiniz, giydirilmiş ek ödemeleriniz ve yıl-ay-gün kıst hesabınız için <a href="/hesaplama/kidem-tazminati" class="text-red-600 font-bold hover:underline">Kıdem ve İhbar Tazminatı Hesaplama</a> aracını kullanabilir, vergi dilimi etkisini ise <a href="/hesaplama/maas" class="text-red-600 font-bold hover:underline">Brüt–Net Maaş Hesaplama</a> sayfamızdan kontrol edebilirsiniz.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">İşyerindeki Kıdem Süresi</th>
<th class="p-2.5 border border-slate-200">Yasal İhbar Süresi</th>
<th class="p-2.5 border border-slate-200">Asgari Ücret (33.030 TL) Brüt İhbar</th>
<th class="p-2.5 border border-slate-200">50.000 TL Maaşla Brüt İhbar</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">6 aydan az çalışma</td><td class="p-2.5 border border-slate-200">2 Hafta (14 gün)</td><td class="p-2.5 border border-slate-200">15.414,00 TL</td><td class="p-2.5 border border-slate-200">23.333,33 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">6 ay – 1,5 yıl arası</td><td class="p-2.5 border border-slate-200">4 Hafta (28 gün)</td><td class="p-2.5 border border-slate-200">30.828,00 TL</td><td class="p-2.5 border border-slate-200">46.666,67 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">1,5 yıl – 3 yıl arası</td><td class="p-2.5 border border-slate-200">6 Hafta (42 gün)</td><td class="p-2.5 border border-slate-200">46.242,00 TL</td><td class="p-2.5 border border-slate-200">70.000,00 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">3 yıldan fazla çalışma</td><td class="p-2.5 border border-slate-200 font-bold text-red-600">8 Hafta (56 gün)</td><td class="p-2.5 border border-slate-200 font-bold">61.656,00 TL</td><td class="p-2.5 border border-slate-200 font-bold">93.333,33 TL</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">2026 İŞKUR İşsizlik Ödeneği Sınırları ve Ocak 2027 Beklentisi</h2>
<p class="text-slate-800 leading-relaxed mb-4">Kendi istek ve kusuru dışında işsiz kalan ve son 120 gün hizmet akdine tabi olup son 3 yıl içinde en az 600 gün işsizlik sigortası primi ödemiş çalışanlar İŞKUR üzerinden işsizlik ödeneği alabilir. 4447 sayılı İşsizlik Sigortası Kanunu'nun 50. maddesi uyarınca günlük ödenek, sigortalının son dört aylık prime esas kazanç ortalamasının yüzde 40'ı olarak hesaplanır; ancak çıkan aylık tutar o yıl yürürlükte olan brüt asgari ücretin <strong>yüzde 80'ini</strong> kesinlikle aşamaz. 2026 yılında yalnızca binde 7,59 damga vergisi düşülerek ödenen işsizlik maaşı alt sınırı <strong>net 13.111,72 TL</strong>, üst sınırı ise <strong>net 26.223,44 TL</strong> olarak uygulanıyor. Ödeme süresi 600 gün primi olanlara 180 gün (6 ay), 900 gün primi olanlara 240 gün (8 ay), 1.080 gün primi olanlara ise 300 gün (10 ay) olarak belirleniyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">2026 İŞKUR Ödenek Dilimi</th>
<th class="p-2.5 border border-slate-200">Aylık Brüt Tutar</th>
<th class="p-2.5 border border-slate-200">Damga Vergisi (%0,759)</th>
<th class="p-2.5 border border-slate-200">Ele Geçen Aylık Net</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Alt Sınır (Asgari Ücretin %40'ı)</td><td class="p-2.5 border border-slate-200">13.212,00 TL</td><td class="p-2.5 border border-slate-200">100,28 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">13.111,72 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">Üst Sınır (Asgari Ücretin %80'i)</td><td class="p-2.5 border border-slate-200">26.424,00 TL</td><td class="p-2.5 border border-slate-200">200,56 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-emerald-700">26.223,44 TL</td></tr>
</tbody></table></div>

<p class="text-slate-800 leading-relaxed mb-4">Yılın son ayına girilirken emeklilik veya istifa planı yapan çalışanlar için kritik takvim uyarısı ise Ocak 2027 artışıdır: 1 Ocak 2027 itibarıyla hem memur maaş katsayısına bağlı yeni kıdem tazminatı tavanı hem de 2027 brüt asgari ücreti yürürlüğe girecektir. Kıdem tavanının üzerinde maaş alan çalışanlar açısından iş sözleşmesinin Aralık 2026 yerine Ocak 2027'de sona ermesi her hizmet yılı için ödenecek tavan farkını artırırken, emeklilik dilekçesi takvimi açısından güncel katsayı ve tablo verilerini <a href="/dosya/kidem-tazminati" class="text-red-600 font-bold hover:underline">Kıdem Tazminatı Dosyası</a> ve <a href="/dosya/asgari-ucret" class="text-red-600 font-bold hover:underline">Asgari Ücret Rehberi</a> sayfalarımızdan yakından takip edebilirsiniz.</p>""",
    },
    {
        "key": "special_dossier_2026_12_01_kira_kredi_mevduat_2026",
        "title": "Kira artışı, konut kredisi ve vadeli mevduat rehberi: 2026 yasal formüller ve vergi maliyet tablosu",
        "summary": "TBK m.344 12 aylık TÜFE kira zammı kuralı, konut ve ihtiyaç kredisi KKDF+BSMV vergi farkları ile vadeli mevduat net getiri rehberi.",
        "category": "Ekonomi",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261201_kirakredi.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/2502000/emlakci-2502243.jpg",
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1752000/emlak-hesaplama-vergi-stok-1753232.jpg",
        ],
        "tg_bullets": [
            "Konut ve çatılı işyeri kira zamlarında tek yasal tavan TBK m.344 uyarınca 12 aylık TÜFE ortalamasıdır.",
            "İhtiyaç kredisinde faiz üzerine %15 KKDF + %15 BSMV eklenirken konut kredisi vergiden tamamen muaftır.",
            "%48 basit faiz ve %15 stopajla 500.000 TL'nin 32 günlük net mevduat getirisi 17.884,93 TL olarak hesaplanıyor.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Yıl sonu bütçe planlaması yapan haneler ve işletmeler için finansal kararların merkezinde üç temel soru yer alıyor: Yenilenecek kira sözleşmelerinde yasal zam sınırı nasıl belirlenir, kredi kullanırken banka tabelasında yazan oranın üzerine hangi vergiler eklenir ve eldeki nakdin vadeli TL mevduatta bırakacağı net kazanç nasıl hesaplanır? Resmî mevzuat, BDDK sınırlamaları ve 365 günlük bankacılık formülleri üç alanı da net matematiksel kurallara bağlıyor.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">TBK m.344 Kira Artış Sınırı ve 5 Yıllık Tespit Davası Kuralı</h2>
<p class="text-slate-800 leading-relaxed mb-4">6098 sayılı Türk Borçlar Kanunu'nun 344. maddesi uyarınca konut ve çatılı işyeri kira sözleşmelerinde yenilenen kira döneminde uygulanacak zam oranı, bir önceki kira yılında tüketici fiyat endeksindeki (TÜFE) <strong>on iki aylık ortalamalara göre değişim oranını</strong> aşamaz. Uygulamada en sık yapılan hata, manşetlerde yer alan son 12 ay sonu yıllık enflasyon oranı ile 12 aylık ortalama TÜFE verisinin birbirine karıştırılmasıdır; TÜİK'in her ayın 3'ü civarında yayımladığı bültendeki on iki aylık ortalama sütunu hukuken geçerli tavan orandır.</p>
<p class="text-slate-800 leading-relaxed mb-4">Kiracı ile mülk sahibi karşılıklı mutabakatla bu yasal tavanın altında bir artış oranı belirleyebilir; ancak kira sözleşmesinin ilk beş yılı içinde kiracının yazılı rızası olmadan 12 aylık TÜFE ortalamasının üzerinde tek taraflı zam uygulanamaz. Beş yılı dolduran kira sözleşmelerinde ise TBK m.344/3 hükmü devreye girer ve taraflar emsal çevre kiraları, kiralananın durumu ve hakkaniyet kriterleri dikkate alınarak yeni kira bedelinin belirlenmesi amacıyla Sulh Hukuk Mahkemesi'nde kira tespit davası açabilir. Güncel TÜFE oranını girerek kendi yeni kiranızı görmek için <a href="/hesaplama/kira-artisi" class="text-red-600 font-bold hover:underline">Kira Artış Oranı Hesaplama</a> aracını kullanabilirsiniz.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">İhtiyaç ve Konut Kredilerinde KKDF + BSMV Maliyet Farkı</h2>
<p class="text-slate-800 leading-relaxed mb-4">Banka kredilerini kıyaslarken yalnızca ilan edilen aylık akdi faiz oranına bakmak yanıltıcı sonuç verir. Bireysel ihtiyaç ve taşıt kredilerinde taksit içindeki faiz payı üzerinden ayrıca <strong>yüzde 15 Kaynak Kullanımını Destekleme Fonu (KKDF)</strong> ve <strong>yüzde 15 Banka ve Sigorta Muameleleri Vergisi (BSMV)</strong> tahsil edilir. Bu iki vergi nedeniyle tabela faizi aylık yüzde 3,89 olan bir ihtiyaç kredisinde efektif vergili aylık faiz oranı 3,89 × 1,30 = <strong>yüzde 5,057</strong> seviyesine yükselir. Konut finansmanı kapsamındaki konut kredileri ise kanunen her iki vergiden de muaftır.</p>
<p class="text-slate-800 leading-relaxed mb-4">BDDK düzenlemelerine göre bireysel kredilerde tahsis ücreti (dosya masrafı) kredi anaparasının binde 5'ini (%0,5) geçemez. Sabit faizli konut kredilerinde vadeden önce erken kapama veya toplu ara ödeme yapılması halinde ise kalan anapara üzerinden yasal üst sınır dahilinde (kalan vade 36 ayı aşmıyorsa en fazla yüzde 1, 36 ayı aşıyorsa en fazla yüzde 2) erken ödeme tazminatı uygulanabilir; gelecek dönemlere ait doğmamış faiz yükü ise tamamen silinir. Aşağıdaki tabloda anüite (eşit taksitli) ödeme yöntemiyle hesaplanan örnek geri ödeme maliyetleri yer almaktadır:</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Kredi Türü ve Tutar</th>
<th class="p-2.5 border border-slate-200">Vade &amp; Akdi Oran</th>
<th class="p-2.5 border border-slate-200">Vergili Efektif Aylık Oran</th>
<th class="p-2.5 border border-slate-200">Aylık Taksit</th>
<th class="p-2.5 border border-slate-200">Toplam Geri Ödeme (Faiz + Vergi)</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">İhtiyaç · 300.000 TL</td><td class="p-2.5 border border-slate-200">12 Ay · %3,89</td><td class="p-2.5 border border-slate-200 font-semibold text-red-600">%5,057 (%30 Vergi)</td><td class="p-2.5 border border-slate-200 font-bold">33.956,52 TL</td><td class="p-2.5 border border-slate-200">407.478,26 TL (107.478,26 TL)</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold">İhtiyaç · 300.000 TL</td><td class="p-2.5 border border-slate-200">24 Ay · %3,89</td><td class="p-2.5 border border-slate-200 font-semibold text-red-600">%5,057 (%30 Vergi)</td><td class="p-2.5 border border-slate-200 font-bold">21.861,98 TL</td><td class="p-2.5 border border-slate-200 font-bold">524.687,46 TL (224.687,46 TL)</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">Konut · 1.000.000 TL</td><td class="p-2.5 border border-slate-200">60 Ay · %2,89</td><td class="p-2.5 border border-slate-200 text-emerald-700 font-semibold">%2,890 (Vergisiz)</td><td class="p-2.5 border border-slate-200 font-bold">35.285,70 TL</td><td class="p-2.5 border border-slate-200">2.117.142,21 TL (1.117.142,21 TL)</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">Konut · 1.000.000 TL</td><td class="p-2.5 border border-slate-200">120 Ay · %2,89</td><td class="p-2.5 border border-slate-200 text-emerald-700 font-semibold">%2,890 (Vergisiz)</td><td class="p-2.5 border border-slate-200 font-bold">29.878,54 TL</td><td class="p-2.5 border border-slate-200">3.585.425,00 TL (2.585.425,00 TL)</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-bold">Konut · 2.000.000 TL</td><td class="p-2.5 border border-slate-200">120 Ay · %2,89</td><td class="p-2.5 border border-slate-200 text-emerald-700 font-semibold">%2,890 (Vergisiz)</td><td class="p-2.5 border border-slate-200 font-bold">59.757,08 TL</td><td class="p-2.5 border border-slate-200">7.170.850,00 TL (5.170.850,00 TL)</td></tr>
</tbody></table></div>

<p class="text-slate-800 leading-relaxed mb-4">Tablodan da görülebileceği üzere konut kredisinde vadeyi 60 aydan 120 aya uzatmak aylık taksiti yalnızca 5.407,16 TL düşürürken toplam faiz yükünü 1.117.142 TL'den 2.585.425 TL'ye çıkarıyor. Farklı tutar ve vade senaryolarını kendi bütçenize göre denemek için <a href="/hesaplama/kredi-hesaplama" class="text-red-600 font-bold hover:underline">Kredi Taksit ve Vergi Hesaplama</a> aracını kullanabilirsiniz.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">Vadeli TL Mevduatta 365 Gün Formülü ve Net Kazanç Tablosu</h2>
<p class="text-slate-800 leading-relaxed mb-4">Türkiye bankacılık standardında vadeli TL mevduatın brüt faiz kazancı <strong>(Anapara × Yıllık Basit Faiz Oranı × Vade Günü) / 36.500</strong> formülüyle bulunur. Vade sonunda hesaba tahakkuk eden brüt getiriden yürürlükteki kısa vadeli TL stopaj oranı olan yüzde 15 gelir vergisi kesintisi banka tarafından doğrudan vergi dairesine yatırılır; mevduat sahibinin ayrıca beyanname vermesi gerekmez. Vade bozulursa çoğu sözleşmede işleyen faiz sıfırlandığı için nakit ihtiyacına göre 32 günlük veya bölünmüş vadeler tercih edilir.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Anapara ve Vade</th>
<th class="p-2.5 border border-slate-200">%45 Faiz Brüt / Stopaj</th>
<th class="p-2.5 border border-slate-200">%45 Net Kazanç</th>
<th class="p-2.5 border border-slate-200">%48 Faiz Brüt / Stopaj</th>
<th class="p-2.5 border border-slate-200">%48 Net Kazanç</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">100.000 TL · 32 Gün</td><td class="p-2.5 border border-slate-200">3.945,21 / 591,78 TL</td><td class="p-2.5 border border-slate-200 font-bold">3.353,42 TL</td><td class="p-2.5 border border-slate-200">4.208,22 / 631,23 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">3.576,99 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">100.000 TL · 92 Gün</td><td class="p-2.5 border border-slate-200">11.342,47 / 1.701,37 TL</td><td class="p-2.5 border border-slate-200 font-bold">9.641,10 TL</td><td class="p-2.5 border border-slate-200">12.098,63 / 1.814,79 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">10.283,84 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">250.000 TL · 32 Gün</td><td class="p-2.5 border border-slate-200">9.863,01 / 1.479,45 TL</td><td class="p-2.5 border border-slate-200 font-bold">8.383,56 TL</td><td class="p-2.5 border border-slate-200">10.520,55 / 1.578,08 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">8.942,47 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">250.000 TL · 92 Gün</td><td class="p-2.5 border border-slate-200">28.356,16 / 4.253,42 TL</td><td class="p-2.5 border border-slate-200 font-bold">24.102,74 TL</td><td class="p-2.5 border border-slate-200">30.246,58 / 4.536,99 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">25.709,59 TL</td></tr>
<tr class="border-b border-slate-200 bg-emerald-50/50"><td class="p-2.5 border border-slate-200 font-bold">500.000 TL · 32 Gün</td><td class="p-2.5 border border-slate-200">19.726,03 / 2.958,90 TL</td><td class="p-2.5 border border-slate-200 font-bold">16.767,12 TL</td><td class="p-2.5 border border-slate-200">21.041,10 / 3.156,16 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-emerald-700">17.884,93 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">500.000 TL · 92 Gün</td><td class="p-2.5 border border-slate-200">56.712,33 / 8.506,85 TL</td><td class="p-2.5 border border-slate-200 font-bold">48.205,48 TL</td><td class="p-2.5 border border-slate-200">60.493,15 / 9.073,97 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">51.419,18 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">1.000.000 TL · 32 Gün</td><td class="p-2.5 border border-slate-200">39.452,05 / 5.917,81 TL</td><td class="p-2.5 border border-slate-200 font-bold">33.534,25 TL</td><td class="p-2.5 border border-slate-200">42.082,19 / 6.312,33 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">35.769,86 TL</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-bold">1.000.000 TL · 92 Gün</td><td class="p-2.5 border border-slate-200">113.424,66 / 17.013,70 TL</td><td class="p-2.5 border border-slate-200 font-bold">96.410,96 TL</td><td class="p-2.5 border border-slate-200">120.986,30 / 18.147,95 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-emerald-700">102.838,36 TL</td></tr>
</tbody></table></div>

<p class="text-slate-800 leading-relaxed mb-4">Kendi vade gün sayınız ve bileşik yenileme tercihinizle net getiriyi görmek için <a href="/hesaplama/mevduat-faizi" class="text-red-600 font-bold hover:underline">Mevduat Faizi Hesaplama</a> aracını kullanabilir; TL mevduat performansını altın, döviz ve BIST 100 getirileriyle karşılaştırmak için <a href="/piyasalar/kiyasla" class="text-red-600 font-bold hover:underline">Yatırım Kıyaslayıcı</a> sayfamızı inceleyebilirsiniz.</p>""",
    },
    {
        "key": "special_dossier_2026_12_01_otomobil_otv_elektrikli_yakit",
        "title": "Sıfır otomobil ÖTV piramidi ve elektrikli vs benzinli yakıt maliyeti: 2026–2027 gerçek sahip olma tablosu",
        "summary": "4760 sayılı ÖTV Kanunu kapsamında elektrikli ve benzinli araçların vergi piramidi ile 15.000 km yıllık yakıt ve enerji maliyeti kıyaslaması.",
        "category": "Otomobil",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261201_otv_yakit.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1560000/ikinci-el-oto-pazari-aa-1560158.jpg",
        ],
        "tg_bullets": [
            "Yüzde 80 ÖTV dilimindeki içten yanmalı araçta KDV'nin ÖTV üzerine eklenmesiyle efektif vergi yükü yüzde 116'ya çıkıyor.",
            "160 kW altı elektrikli modellerde yüzde 10–40 ÖTV bandı sayesinde anahtar teslim satış bedelinde vergi payı yüzde 24,2–40,5 aralığında kalıyor.",
            "Yıllık 15.000 km kullanımda evden şarj edilen elektrikli otomobil ile benzinli araç arasındaki yıllık enerji gideri farkı 37.237 TL'ye ulaşıyor.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Otomobil satın almayı planlayan sürücüler için gerçek bütçe hesabı yalnızca showroom etiket fiyatından ibaret değil; vergisiz matrah üzerine binen Özel Tüketim Vergisi (ÖTV) ile Katma Değer Vergisi'nin (KDV) katmanlı yapısı, yıllık Motorlu Taşıtlar Vergisi (MTV) dilimleri ve aracın kilometrede tükettiği enerji maliyeti toplam sahip olma giderini doğrudan belirliyor. Yürürlükteki vergi kanunları çerçevesinde hem alım aşamasındaki vergi yükünü hem de yıllık 15.000 kilometrelik kullanım maliyetini tek tabloda karşılaştırdık.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">ÖTV Dilimlerine Göre Vergi Piramidi (1.000.000 TL Matrah Örneği)</h2>
<p class="text-slate-800 leading-relaxed mb-4">4760 sayılı Özel Tüketim Vergisi Kanunu ile 3065 sayılı Katma Değer Vergisi Kanunu birlikte işlediğinde binek otomobillerde <strong>verginin vergisi</strong> mekanizması devreye girer. Önce gümrük/fabrika çıkış değeri olan vergisiz matrah üzerine motor hacmi, motor gücü ve matrah eşiğine göre belirlenen oranda ÖTV eklenir; ardından yüzde 20 oranındaki KDV, çıplak matrahın üzerine değil <em>matrah + ÖTV toplamının</em> tamamı üzerinden hesaplanır. Dolayısıyla anahtar teslim satış fiyatı matematiksel olarak <strong>(Matrah × (1 + ÖTV Oranı)) × 1,20</strong> formülüyle oluşur.</p>
<p class="text-slate-800 leading-relaxed mb-4">Elektrikli otomobillerde 160 kW motor gücünü aşmayan ve ilgili matrah eşiğinde kalan modeller yüzde 10 veya yüzde 40 ÖTV dilimine girdiği için aynı 1.000.000 TL vergisiz matrahla bayide 1.320.000 TL ila 1.680.000 TL arasında fiyatlanırken; 1600 cc altındaki yaygın içten yanmalı modellerde yüzde 80 ÖTV dilimi nedeniyle satış fiyatı 2.160.000 TL'ye yükseliyor ve tüketicinin ödediği toplam bedelin yüzde 53,7'si doğrudan vergiden oluşuyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Araç &amp; ÖTV Dilimi</th>
<th class="p-2.5 border border-slate-200">ÖTV (1 Mn Matrah)</th>
<th class="p-2.5 border border-slate-200">KDV (%20 Matrah+ÖTV)</th>
<th class="p-2.5 border border-slate-200">Efektif Toplam Vergi</th>
<th class="p-2.5 border border-slate-200">Anahtar Teslim Fiyat (Vergi Payı)</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200 bg-emerald-50/50"><td class="p-2.5 border border-slate-200 font-bold">Elektrikli ≤160 kW Alt (%10)</td><td class="p-2.5 border border-slate-200">100.000 TL</td><td class="p-2.5 border border-slate-200">220.000 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">%32</td><td class="p-2.5 border border-slate-200 font-extrabold">1.320.000 TL (%24,2)</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Elektrikli ≤160 kW Üst (%40)</td><td class="p-2.5 border border-slate-200">400.000 TL</td><td class="p-2.5 border border-slate-200">280.000 TL</td><td class="p-2.5 border border-slate-200 font-bold">%68</td><td class="p-2.5 border border-slate-200 font-bold">1.680.000 TL (%40,5)</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Elektrikli &gt;160 kW Alt (%50)</td><td class="p-2.5 border border-slate-200">500.000 TL</td><td class="p-2.5 border border-slate-200">300.000 TL</td><td class="p-2.5 border border-slate-200 font-bold">%80</td><td class="p-2.5 border border-slate-200 font-bold">1.800.000 TL (%44,4)</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Elektrikli &gt;160 kW Üst (%60)</td><td class="p-2.5 border border-slate-200">600.000 TL</td><td class="p-2.5 border border-slate-200">320.000 TL</td><td class="p-2.5 border border-slate-200 font-bold">%92</td><td class="p-2.5 border border-slate-200 font-bold">1.920.000 TL (%47,9)</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">İçten Yanmalı ≤1600 cc (%80)</td><td class="p-2.5 border border-slate-200">800.000 TL</td><td class="p-2.5 border border-slate-200">360.000 TL</td><td class="p-2.5 border border-slate-200 font-bold text-red-600">%116</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">2.160.000 TL (%53,7)</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">1600–2000 cc (%150)</td><td class="p-2.5 border border-slate-200">1.500.000 TL</td><td class="p-2.5 border border-slate-200">500.000 TL</td><td class="p-2.5 border border-slate-200 font-bold">%200</td><td class="p-2.5 border border-slate-200 font-bold">3.000.000 TL (%66,7)</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">2000 cc Üzeri (%220)</td><td class="p-2.5 border border-slate-200">2.200.000 TL</td><td class="p-2.5 border border-slate-200">640.000 TL</td><td class="p-2.5 border border-slate-200 font-bold text-red-700">%284</td><td class="p-2.5 border border-slate-200 font-extrabold">3.840.000 TL (%74,0)</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">100 km ve Yıllık 15.000 km Yakıt &amp; Şarj Maliyeti Tablosu</h2>
<p class="text-slate-800 leading-relaxed mb-4">Alım vergisinin ardından araç sahiplerinin aylık bütçesini belirleyen ikinci kalem enerji gideridir. Türkiye'de binek araç sahiplerinin yıllık ortalama 15.000 kilometre yol yaptığı senaryoda, örnek pompa ve şarj tarifeleri esas alınarak (Benzin 46,50 TL/lt, Motorin 47,00 TL/lt, LPG 27,00 TL/lt, hızlı DC şarj 9,50 TL/kWh ve evden konut tarifesiyle şarj 3,00 TL/kWh) yakıt türleri arasındaki net maliyet farkı belirginleşiyor. Kendi aracınızın tüketim değerini ve güncel pompa fiyatınızı girerek yol masrafını ölçmek için <a href="/hesaplama/yakit-otv" class="text-red-600 font-bold hover:underline">Araç Yakıt ve ÖTV Hesaplama</a> aracını kullanabilirsiniz.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Enerji Tipi (Örnek Tüketim · Birim Fiyat)</th>
<th class="p-2.5 border border-slate-200">100 km Maliyeti</th>
<th class="p-2.5 border border-slate-200">1.000 km Yol</th>
<th class="p-2.5 border border-slate-200">Yıllık 15.000 km Gideri</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold">Benzinli (6,5 lt/100 km · 46,50 TL)</td><td class="p-2.5 border border-slate-200 font-semibold">302,25 TL</td><td class="p-2.5 border border-slate-200">3.022,50 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">45.337,50 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Dizel (5,5 lt/100 km · 47,00 TL)</td><td class="p-2.5 border border-slate-200 font-semibold">258,50 TL</td><td class="p-2.5 border border-slate-200">2.585,00 TL</td><td class="p-2.5 border border-slate-200 font-bold">38.775,00 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">LPG (8,5 lt/100 km · 27,00 TL)</td><td class="p-2.5 border border-slate-200 font-semibold">229,50 TL</td><td class="p-2.5 border border-slate-200">2.295,00 TL</td><td class="p-2.5 border border-slate-200 font-bold">34.425,00 TL</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Elektrikli · Hızlı DC (18 kWh · 9,50 TL)</td><td class="p-2.5 border border-slate-200 font-semibold">171,00 TL</td><td class="p-2.5 border border-slate-200">1.710,00 TL</td><td class="p-2.5 border border-slate-200 font-bold text-emerald-700">25.650,00 TL</td></tr>
<tr class="bg-emerald-50/50"><td class="p-2.5 border border-slate-200 font-bold">Elektrikli · Ev Şarjı (18 kWh · 3,00 TL)</td><td class="p-2.5 border border-slate-200 font-bold">54,00 TL</td><td class="p-2.5 border border-slate-200">540,00 TL</td><td class="p-2.5 border border-slate-200 font-extrabold text-emerald-700">8.100,00 TL</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">197 Sayılı MTV Kanunu, 2027 Yüzde 27,83 YDO ve Alım-Satım Kuralları</h2>
<p class="text-slate-800 leading-relaxed mb-4">Araç sahipliğinin yıllık sabit vergi ayağını oluşturan Motorlu Taşıtlar Vergisi (MTV), 197 sayılı Kanun gereğince her yıl <strong>Ocak</strong> ve <strong>Temmuz</strong> aylarında iki eşit taksitte ödenir. 1 Ocak 2018 sonrasında ilk defa tescil edilen otomobillerde yalnızca motor silindir hacmi ve araç yaşı değil, aracın vergisiz taşıt değeri (matrah dilimi) de MTV tutarını belirler. 2027 yılı için açıklanan yüzde 27,83 yeniden değerleme oranı (YDO), Cumhurbaşkanı tarafından kanuni yetki kapsamında indirim yapılmadığı takdirde 1 Ocak 2027 itibarıyla hem MTV cetveline hem trafik cezalarına uygulanacaktır; tüm yeni yıl vergi takvimini <a href="/dosya/vergi-ve-harclar-2027" class="text-red-600 font-bold hover:underline">2027 Vergi ve Harç Dosyası</a> üzerinden izleyebilirsiniz.</p>
<p class="text-slate-800 leading-relaxed mb-4">İkinci el alım-satım işlemlerinde ise noter devri öncesinde zorunlu trafik sigortası poliçesinin kesilmesi, yürürlükteki TÜVTÜRK periyodik muayene süresinin geçmemiş olması ve vergi/ceza borcunun kapatılmış bulunması zorunludur. Ticaret Bakanlığı yönetmeliği kapsamında 8 yaş veya 160.000 kilometreyi aşmamış araçların ticari işletmelerce satışında ekspertiz raporu ibrazı yasal şart olarak uygulanmaya devam etmektedir.</p>""",
    },
    {
        "key": "special_dossier_2026_12_01_btk_imei_e_devlet_siber_rehber",
        "title": "Yurt dışı telefon IMEI kaydı, 120+120 gün kuralı ve e-Devlet dijital güvenlik rehberi: BTK 2026–2027 kuralları",
        "summary": "BTK yönetmeliğine göre 120+120 gün IMEI kullanım kuralı, 31 Aralık 2026 harç sınırı ve e-Devlet üzerinden alınacak 5 kritik güvenlik önlemi.",
        "category": "Teknoloji",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261201_imei_btk.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1482000/bilgisayar-kullanicisi-internet-1482001.jpg",
        ],
        "tg_bullets": [
            "Çift hatlı (SIM + eSIM) yurt dışı telefonlarda her IMEI yuvası için yılda 120+120 toplam 240 gün kullanım hakkı her 1 Ocak'ta yenilenir.",
            "Pasaportla IMEI kaydında cihaz 3 takvim yılı boyunca yalnızca harcı ödeyen kişinin T.C. kimlik numarasına kayıtlı hatlarla çalışır.",
            "2026'da 54.258 TL olan IMEI harcını 2027 tarifesine (69.358 TL) kalmadan ödemek için son gün 31 Aralık 2026 mesai bitimidir.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Yurt dışından akıllı telefon getiren vatandaşlar ile ikinci el cihaz satın alan kullanıcıların en sık karşılaştığı sorunların başında BTK'nın IMEI kayıt kuralları, şebeke kapanma süreleri ve klonlanmış seri numarası riski geliyor. Aynı zamanda dijital dolandırıcılık girişimlerine karşı e-Devlet üzerinden yapılabilecek ücretsiz hat, cihaz ve şirket kısıtlama kontrolleri büyük önem taşıyor. Bilgi Teknolojileri ve İletişim Kurumu'nun (BTK) yürürlükteki yönetmelikleri ışığında 2026–2027 geçiş döneminin tüm kurallarını ve 5 temel dijital güvenlik adımını derledik.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">BTK Yurt Dışı Cihaz Kullanım ve IMEI Kayıt Şartları</h2>
<p class="text-slate-800 leading-relaxed mb-4">Elektronik Kimlik Bilgisini Haiz Cihazların Kayıt Altına Alınmasına Dair Yönetmelik uyarınca yurt dışından yolcu beraberinde getirilen kayıtsız bir telefonun her bir IMEI yuvası, Türkiye'de ilk kez mobil şebekeden sinyal aldığı tarihten itibaren <strong>120 gün</strong> boyunca açık kalır. Fiziksel SIM yuvasının yanı sıra ikinci bir eSIM veya ikinci fiziksel SIM yuvası bulunan modellerde her iki IMEI numarası birbirinden bağımsız işlediğinden kullanıcı toplamda <strong>240 gün (4+4 ay)</strong> şebeke erişimi elde edebilir. Takvim yılı bittiğinde <strong>1 Ocak</strong> sabahı 120+120 günlük kullanım hakları sistem tarafından yeniden tanımlanır.</p>
<p class="text-slate-800 leading-relaxed mb-4">Cihazı kalıcı olarak tescil ettirmek isteyen kullanıcılar için ise üç katı yasal şart geçerlidir: Kayıt hakkı <strong>yurda giriş tarihinden itibaren 365 gün</strong> içinde kullanılmalı, bir kişi <strong>3 takvim yılı içinde en fazla 1 adet</strong> cihaz kaydedebilmeli ve tescil edilen telefon, kayıt yılının sonuna kadar geçen süre artı <strong>3 takvim yılı boyunca yalnızca pasaport sahibinin T.C. kimlik numarasına kayıtlı mobil hatlarla</strong> çalıştırılmalıdır. 2026 yılında 54.258 TL olan IMEI kayıt harcı yüzde 27,83 YDO artışı sonrası 2027'de 69.358 TL seviyesine yükseleceğinden, güncel tarife detayları <a href="/dosya/vergi-ve-harclar-2027" class="text-red-600 font-bold hover:underline">2027 Vergi ve Harç Dosyası</a> sayfamızda yer almaktadır.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">BTK Yurt Dışı Cihaz Kuralı</th>
<th class="p-2.5 border border-slate-200">Yasal Süre / Sınır</th>
<th class="p-2.5 border border-slate-200">Uygulama Detayı</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Kayıtsız Kullanım Hakkı (Tek IMEI)</td><td class="p-2.5 border border-slate-200 font-bold">120 Gün (4 Ay)</td><td class="p-2.5 border border-slate-200 text-slate-600">Çift IMEI (SIM + eSIM) cihazlarda toplam 240 gün</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Yıllık Sayaç Sıfırlama Tarihi</td><td class="p-2.5 border border-slate-200 font-bold">Her Yıl 1 Ocak</td><td class="p-2.5 border border-slate-200 text-slate-600">Yeni takvim yılında 120+120 gün hakkı yeniden açılır</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Yurt Dışı Giriş Belgesi Süresi</td><td class="p-2.5 border border-slate-200 font-bold">365 Gün</td><td class="p-2.5 border border-slate-200 text-slate-600">Son yurda giriş tarihinden itibaren 1 yıl içinde kayıt yapılabilir</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">IMEI Kayıt Harcı Geçişi (31 Aralık)</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">54.258 TL → 69.358 TL</td><td class="p-2.5 border border-slate-200">2026 tarifesi için ödeme + e-Devlet tescili 31 Aralık'ta bitmelidir</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Kişi Başı Cihaz Sınırı &amp; Hat Kısıtı</td><td class="p-2.5 border border-slate-200 font-bold">3 Takvim Yılı</td><td class="p-2.5 border border-slate-200 text-slate-600">Aynı T.C. üzerine 3 yılda 1 telefon; 3 yıl başka hatla çalışmaz</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">Sinyalsiz Cihaz Kapatma Süresi</td><td class="p-2.5 border border-slate-200 font-bold">1 Kesintisiz Yıl</td><td class="p-2.5 border border-slate-200 text-slate-600">1 yıl hiç sinyal almayan IMEI pasife alınır (e-Devlet'ten açılır)</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">e-Devlet Üzerinden Yapılacak 5 Kritik Dijital Güvenlik Kontrolü</h2>
<p class="text-slate-800 leading-relaxed mb-4">Kayıtsız veya izinsiz cihaz işlemlerinin ötesinde, kimlik bilgilerinin ele geçirilmesini ve bilginiz dışında işlem açılmasını önlemek için e-Devlet kapısında herkesin birkaç dakikada ücretsiz olarak aktif edebileceği beş koruma kalkanı bulunuyor. Önce Gelir İdaresi Başkanlığı Dijital Vergi Dairesi üzerinden IMEI numarası ve T.C. kimlik numarası eşleştirilerek harç ödemesi yapılıyorsa, mutlaka ardından e-Devlet'teki <strong>BTK IMEI Kaydet</strong> ekranından onay adımı tamamlanmalıdır; tek başına banka dekontu cihazı açmaz.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">e-Devlet Hizmeti</th>
<th class="p-2.5 border border-slate-200">Kurum</th>
<th class="p-2.5 border border-slate-200">Sağladığı Koruma</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">Mobil Hat Sorgulama</td><td class="p-2.5 border border-slate-200">BTK</td><td class="p-2.5 border border-slate-200">Adınıza bilgisi dışında açılmış GSM hatlarını anında tespit edersiniz</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">IMEI Sorgulama</td><td class="p-2.5 border border-slate-200">BTK</td><td class="p-2.5 border border-slate-200">İkinci el telefonun ithalat/pasaport durumunu ve klon uyarısını doğrular</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">Ticari Elektronik İleti Yönetimi (İYS)</td><td class="p-2.5 border border-slate-200">Ticaret Bakanlığı</td><td class="p-2.5 border border-slate-200">İstenmeyen SMS ve arama izinlerini tek ekrandan kapatır</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">Ortak / Yetkili Olunmasına Kısıt (MERSİS)</td><td class="p-2.5 border border-slate-200">Ticaret Bakanlığı</td><td class="p-2.5 border border-slate-200">Kimlik kopyalanarak adınıza şirket kurulmasını veya müdür atanmasını engeller</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-bold">İki Aşamalı Giriş ve Oturum Geçmişi</td><td class="p-2.5 border border-slate-200">Dijital Dönüşüm</td><td class="p-2.5 border border-slate-200">Şifreniz çalınsa bile SMS/mobil onay olmadan hesaba erişimi bloke eder</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">İkinci El Cihaz Alırken Klon ve Askı Riskine Karşı 3 Adım</h2>
<p class="text-slate-800 leading-relaxed mb-4">İkinci el telefon satın alırken mutlaka arama ekranına <strong>*#06#</strong> tuşlayıp ekranda çıkan 15 haneli IMEI numarasını kutu/fatura ve <strong>e-Devlet BTK IMEI Sorgulama</strong> sonucuyla birebir karşılaştırın. Ekrandaki marka-model adı elinizdeki cihazla uyuşmuyorsa cihaz klonlanmış veya anakartı değiştirilmiş demektir. Ayrıca yürürlükteki BTK kuralı gereğince <strong>kesintisiz 1 yıl boyunca hiçbir SIM kart sinyali almayan</strong> kayıtlı telefonlar güvenlik gerekçesiyle şebekeye kapatılır; kullanılmayan yedek cihazlar e-Devlet'te son kullanan kişinin başvurusuyla yeniden aktif edilebilir. Gündemdeki teknoloji ve dijital ekonomi gelişmelerinin derinlemesine değerlendirmeleri için <a href="/analiz" class="text-red-600 font-bold hover:underline">Gündem Analizi Özel Dosyaları</a> bölümünü takip edebilirsiniz.</p>""",
    },
    {
        "key": "special_dossier_2026_12_01_saglik_gss_mhrs_ketem",
        "title": "2026–2027 GSS primi, muayene katılım payı, MHRS ve KETEM rehberi",
        "summary": "2026'da %6 GSS primi (1.981,80 TL), 1 Temmuz SUT muayene katılım payları, MHRS 15 gün onay kuralı ve ücretsiz KETEM kanser tarama yaş tablosu.",
        "category": "Sağlık",
        "source": "Gündem Analizi Özel",
        "image_filename": "post_ozel_20261201_saglik_gss_ketem.jpg",
        "image_candidates": [
            "https://trthaberstatic.cdn.wp.trt.com.tr/resimler/1550000/laboratuvar-1551216.jpg",
        ],
        "tg_bullets": [
            "1 Temmuz 2026 (33297 sayılı Resmî Gazete) SUT düzenlemesiyle devlet hastanesi katılım payı 50 TL, eğitim/araştırma 90 TL, özel hastane 100 TL oldu.",
            "2026'da %6 GSS primi 1.981,80 TL; hane içi kişi başı geliri 11.010 TL'nin altında olanların primini devlet ödüyor.",
            "MHRS'de onaylanmayan randevu saat 20.00'de düşer; KETEM'lerde 40–69 yaş meme, 30–65 yaş rahim ağzı ve 50–70 yaş kalın bağırsak taraması ücretsizdir.",
        ],
        "content": """<p class="lead font-medium text-lg text-slate-900 mb-6">Sosyal Güvenlik Kurumu'nun (SGK) 1 Temmuz 2026 tarihli ve 33297 sayılı Resmî Gazete'de yayımlanan Sağlık Uygulama Tebliği (SUT) değişikliği, Genel Sağlık Sigortası (GSS) primi hesabında yüzde 6 oranının uygulanması ve Sağlık Bakanlığı'nın Merkezi Hekim Randevu Sistemi (MHRS) onay kuralları 2026–2027 döneminde hastanelere başvuran milyonlarca vatandaşın doğrudan bütçesini ve sağlık erişimini belirliyor. Muayene katılım paylarından gelir testi sınırına, 15 günlük randevu kısıtlamasından KETEM ücretsiz kanser taramalarına kadar yürürlükteki tüm resmi sağlık kurallarını tek dosyada derledik.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">1 Temmuz 2026 Resmî Gazete SUT Düzenlemesine Göre Muayene Katılım Payları</h2>
<p class="text-slate-800 leading-relaxed mb-4">SGK sağlık yardımlarından yararlanan çalışan, emekli ve bakmakla yükümlü olunan aile bireyleri için hastane basamağına göre tahsil edilen ayakta tedavi hekim ve diş hekimi muayene katılım payları 33297 sayılı Resmî Gazete düzenlemesiyle güncellendi. Birinci basamak sağlık kuruluşları olan Aile Sağlığı Merkezleri ve Toplum Sağlığı Merkezlerinde yapılan muayeneler <strong>tamamen ücretsiz (0 TL)</strong> kalmaya devam ederken, ikinci ve üçüncü basamak hastaneler ile özel hastanelerde uygulanan tutarlar netleştirildi.</p>
<p class="text-slate-800 leading-relaxed mb-4">Sevk zincirini teşvik eden hüküm uyarınca, önce aile hekimine muayene olup <strong>aile hekimi sevkiyle</strong> ikinci veya üçüncü basamak resmi hastanelere yönlendirilen hastaların muayene katılım payında <strong>yüzde 50 indirim</strong> uygulanıyor. Buna karşılık acil durumlar hariç olmak üzere aynı uzmanlık dalında <strong>10 gün içinde farklı bir sağlık kuruluşuna</strong> yeniden başvurulması halinde katılım payına ilave <strong>30 TL</strong> ekleniyor. Ödemeler çalışanlarda çoğunlukla eczanede reçete işlemi sırasında veya hastane veznesinden, emeklilerde ise doğrudan aylık maaştan tahsil ediliyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Sağlık Kuruluşu Basamağı</th>
<th class="p-2.5 border border-slate-200">Yürürlükteki Katılım Payı</th>
<th class="p-2.5 border border-slate-200">Aile Hekimi Sevkli</th>
<th class="p-2.5 border border-slate-200">Önemli Uygulama Notu</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">1. Basamak (Aile Hekimliği / TSM)</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">0 TL (Ücretsiz)</td><td class="p-2.5 border border-slate-200 text-slate-600">—</td><td class="p-2.5 border border-slate-200 text-slate-600">Katılım payı alınmaz; nöbet dışı ilaçlar için <a href="/nobetci-eczaneler" class="text-red-600 font-semibold hover:underline">Nöbetçi Eczaneler</a></td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">2. Basamak Devlet Hastaneleri</td><td class="p-2.5 border border-slate-200 font-bold">50 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">25 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">Aile hekimi sevkiyle %50 indirim uygulanır</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">Eğitim ve Araştırma / Devlet Üni. Hastaneleri</td><td class="p-2.5 border border-slate-200 font-bold">90 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">45 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">3. basamak kamu hastanelerini kapsar</td></tr>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">Vakıf Üni. ve Özel Hastaneler</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">100 TL</td><td class="p-2.5 border border-slate-200 text-slate-600">Kurum sözleşmesine göre</td><td class="p-2.5 border border-slate-200 text-slate-600">SGK katılım payı dışındaki hastane ilave ücreti ayrıca ödenir</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">10 Gün İçinde Aynı Branş Farklı Kurum</td><td class="p-2.5 border border-slate-200 font-bold">+30 TL İlave</td><td class="p-2.5 border border-slate-200 text-slate-600">—</td><td class="p-2.5 border border-slate-200 text-slate-600">Acil servis (sarı/kırmızı alan) başvuruları muaftır</td></tr>
</tbody></table></div>

<p class="text-slate-800 leading-relaxed mb-4">Mevzuat uyarınca <strong>acil servis sarı ve kırmızı alan</strong> başvuruları, yoğun bakım hizmetleri, kanser tedavileri (kemoterapi ve radyoterapi), yanık tedavileri, organ, doku ve kök hücre nakilleri, doğumsal anomalilere yönelik cerrahi işlemler ile yenidoğan sağlık hizmetlerinden hastaneler tarafından ilave fark ücreti ve muayene katılım payı tahsil edilemez.</p>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">2026 Genel Sağlık Sigortası (GSS) Primi ve Gelir Testi Sınırı</h2>
<p class="text-slate-800 leading-relaxed mb-4">Herhangi bir işyerinde sigortalı çalışmayan, emekli olmayan veya anne-baba/eş üzerinden bakmakla yükümlü statüsünde bulunmayan vatandaşlar 5510 sayılı Kanun'un 60/1-g bendi kapsamında Genel Sağlık Sigortası (GSS) tesciline alınıyor. Resmî Gazete'de yayımlanan Cumhurbaşkanı Kararı ile 60/1-g GSS prim oranı brüt asgari ücretin yüzde 3'ünden <strong>yüzde 6'sına</strong> çıkarıldığı için, 2026 yılında geçerli olan <strong>33.030,00 TL</strong> brüt asgari ücret üzerinden aylık GSS primi <strong>1.981,80 TL</strong> olarak tahakkuk ediyor. Brüt ücret ve sosyal güvenlik kesintilerinin tamamını <a href="/dosya/asgari-ucret" class="text-red-600 font-semibold hover:underline">Asgari Ücret Rehberi</a> dosyamızdan inceleyebilirsiniz.</p>
<p class="text-slate-800 leading-relaxed mb-4">Ödeme gücü bulunmayan vatandaşlar için yasal çıkış yolu ikametgâhın bulunduğu ilçedeki Sosyal Yardımlaşma ve Dayanışma Vakfı'na (SYDV) başvurarak <strong>gelir testi</strong> yaptırmaktır. Test sonucunda hane içindeki kişi başına düşen aylık gelir, brüt asgari ücretin üçte biri olan <strong>11.010,00 TL'nin altında</strong> çıkarsa kişi 60/c-1 kapsamına alınır ve GSS priminin tamamı <strong>Devlet tarafından karşılanır (0 TL)</strong>. Gelir testi yaptırmayanların borç bakiyesi ve tescil geçmişi ise e-Devlet kapısındaki SGK GSS Tescil ve Prim Borcu Sorgulama ekranından anlık görüntülenebiliyor.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">2026 GSS Statüsü</th>
<th class="p-2.5 border border-slate-200">Yasal Formül / Ölçüt</th>
<th class="p-2.5 border border-slate-200">Aylık Prim Tutarı</th>
<th class="p-2.5 border border-slate-200">Başvuru / İşlem Kanalı</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200 bg-red-50/60"><td class="p-2.5 border border-slate-200 font-bold text-slate-900">60/1-g Kendisi Ödeyen (Gelir &ge; 1/3 Brüt)</td><td class="p-2.5 border border-slate-200">33.030,00 TL &times; %6</td><td class="p-2.5 border border-slate-200 font-extrabold text-red-600">1.981,80 TL / ay</td><td class="p-2.5 border border-slate-200 text-slate-600">e-Devlet / SGK anlaşmalı bankalar</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-semibold">60/c-1 Gelir Testi Sınır Altı</td><td class="p-2.5 border border-slate-200">Hane kişi başı &lt; 11.010,00 TL</td><td class="p-2.5 border border-slate-200 font-bold text-slate-900">0 TL (Devlet Öder)</td><td class="p-2.5 border border-slate-200 text-slate-600">İkametgâh Sosyal Yardımlaşma Vakfı (SYDV)</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-semibold">Yeni Mezun Gençler (Lise / Üni.)</td><td class="p-2.5 border border-slate-200">5510 s.K. m.67 geçici koruma</td><td class="p-2.5 border border-slate-200 font-bold">Yaş ve mezuniyet şartına bağlı muafiyet</td><td class="p-2.5 border border-slate-200 text-slate-600">Mezuniyet sonrası 2 yıl süreyle (20/25 yaş sınırı dahilinde)</td></tr>
</tbody></table></div>

<h2 class="text-xl font-bold text-slate-900 mt-6 mb-3">MHRS Onaylı Randevu Kuralı ve KETEM Ücretsiz Kanser Taramaları</h2>
<p class="text-slate-800 leading-relaxed mb-4">Sağlık Bakanlığı'nın Merkezi Hekim Randevu Sistemi (MHRS) uygulamasında randevu sadakatini korumak amacıyla yürütülen <strong>onaylı randevu</strong> kuralına göre, hastaların randevu gününden bir önceki gün <strong>saat 20.00'ye kadar</strong> mhrs.gov.tr, mobil uygulama veya ALO 182 üzerinden "randevuma geleceğim" onayı vermesi ya da iptal etmesi gerekiyor. Saat 20.00'ye kadar onaylanmayan randevular sistem tarafından otomatik olarak boşa çıkarılıyor. Randevusunu onayladığı halde gitmeyen ve iptal etmeyen kişilere <strong>15 gün boyunca aynı branştan</strong> yeniden randevu alma kısıtlaması uygulanıyor; para cezası bulunmuyor ve <strong>65 yaş üstü vatandaşlar ile kanser hastaları</strong> bu kısıtlamadan muaf tutuluyor.</p>
<p class="text-slate-800 leading-relaxed mb-4">Koruyucu sağlık hizmetleri tarafında ise Sağlık Bakanlığı Halk Sağlığı Genel Müdürlüğü'ne bağlı Kanser Erken Teşhis, Tarama ve Eğitim Merkezleri (KETEM), Sağlıklı Hayat Merkezleri (SHM) ve Aile Sağlığı Merkezleri'nde yürütülen üç ulusal kanser tarama programı sosyal güvencesi olsun ya da olmasın tüm hedef yaş grupları için <strong>tamamen ücretsiz</strong> sunuluyor. Güncel halk sağlığı duyurularını ve tıp gelişmelerini <a href="/saglik" class="text-red-600 font-semibold hover:underline">Sağlık Haberleri</a> sayfamızdan takip edebilirsiniz.</p>

<div class="overflow-x-auto my-5"><table class="w-full text-left border-collapse border border-slate-200 text-xs sm:text-sm">
<thead><tr class="bg-slate-100 text-slate-900 font-bold">
<th class="p-2.5 border border-slate-200">Ulusal Tarama Programı</th>
<th class="p-2.5 border border-slate-200">Hedef Yaş Grubu</th>
<th class="p-2.5 border border-slate-200">Tarama Yöntemi ve Sıklığı</th>
<th class="p-2.5 border border-slate-200">Ücret / Başvuru</th>
</tr></thead>
<tbody>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">Meme Kanseri Taraması</td><td class="p-2.5 border border-slate-200 font-semibold">40 – 69 Yaş Kadınlar</td><td class="p-2.5 border border-slate-200">2 yılda bir mamografi çekimi ve klinik muayene</td><td class="p-2.5 border border-slate-200 text-slate-600">Ücretsiz • KETEM / SHM / MHRS</td></tr>
<tr class="border-b border-slate-200"><td class="p-2.5 border border-slate-200 font-bold">Serviks (Rahim Ağzı) Taraması</td><td class="p-2.5 border border-slate-200 font-semibold">30 – 65 Yaş Kadınlar</td><td class="p-2.5 border border-slate-200">5 yılda bir HPV-DNA ve Smear testi</td><td class="p-2.5 border border-slate-200 text-slate-600">Ücretsiz • KETEM / ASM / SHM</td></tr>
<tr><td class="p-2.5 border border-slate-200 font-bold">Kolorektal (Kalın Bağırsak) Taraması</td><td class="p-2.5 border border-slate-200 font-semibold">50 – 70 Yaş Kadın ve Erkek</td><td class="p-2.5 border border-slate-200">2 yılda bir Gaitada Gizli Kan Testi (GGK)</td><td class="p-2.5 border border-slate-200 text-slate-600">Ücretsiz • ASM / KETEM / SHM</td></tr>
</tbody></table></div>""",
    },
]


def is_dossier_due(item: Dict, now_tr: Optional[datetime] = None) -> bool:
    """
    Özel Dosya için 'publish_at' (Türkiye saati UTC+3) kontrolü yapar.
    - 'publish_at' boşsa her zaman True döner (geriye dönük uyumlu).
    - 'YYYY-MM-DD HH:MM' veya 'YYYY-MM-DD' (varsayılan 11:00) kabul eder.
    - Geçersiz tarih formatında yanlışlıkla erken yayını önlemek için False döner.
    """
    raw = str(item.get("publish_at") or "").strip()
    if not raw:
        return True
    cur = now_tr or datetime.now(_TR_TZ)
    if cur.tzinfo is None:
        cur = cur.replace(tzinfo=_TR_TZ)
    try:
        if len(raw) == 10:
            scheduled = datetime.strptime(raw, "%Y-%m-%d").replace(hour=11, minute=0, tzinfo=_TR_TZ)
        else:
            scheduled = datetime.strptime(raw[:16], "%Y-%m-%d %H:%M").replace(tzinfo=_TR_TZ)
        return cur >= scheduled
    except Exception as exc:
        print(f"⚠️ [Özel Dosya] Geçersiz publish_at formatı ({item.get('key')}): {raw} ({exc})")
        return False


def seed_special_dossiers(max_publish: int = 0) -> int:
    """
    Tanımlı özel dosyaları zamanı geldiğinde ('publish_at' <= TR saati) ve henüz
    yayınlanmamışsa gerçek görseliyle veritabanına ve Telegram'a tek tek kaydeder.
    """
    if not _SEED_LOCK.acquire(blocking=False):
        return 0
    try:
        import config
        import database
        import image_generator
        import telegram_notifier

        assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
        output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        os.makedirs(output_dir, exist_ok=True)

        now_tr = datetime.now(_TR_TZ)
        published_count = 0

        for item in SPECIAL_DOSSIERS:
            key = item["key"]
            if key in _PUBLISHED_KEYS_CACHE:
                continue
            if not is_dossier_due(item, now_tr=now_tr):
                continue
            if database.get_setting(key, "") == "1":
                _PUBLISHED_KEYS_CACHE.add(key)
                continue

            fname = item["image_filename"]
            asset_copy = os.path.join(assets_dir, fname)
            out_copy = os.path.join(output_dir, fname)
            visual_path = ""
            if os.path.exists(asset_copy) and os.path.getsize(asset_copy) >= 8000:
                import shutil
                shutil.copyfile(asset_copy, out_copy)
                visual_path = out_copy
            else:
                visual_path = image_generator.create_news_visual(
                    candidate_urls=item.get("image_candidates") or [],
                    output_filename=fname,
                    title=item["title"],
                    category=item["category"],
                ) or ""
            if not visual_path or not os.path.exists(visual_path):
                print(f"⚠️ [Özel Dosya] Görsel hazırlanamadı: {key}")
                continue

            slug, created = database.save_article(
                title=item["title"],
                summary=item["summary"],
                content=item["content"],
                image_path=visual_path,
                source=item["source"],
                category=item["category"],
                return_status=True,
            )
            if slug:
                database.set_setting(key, "1")
                _PUBLISHED_KEYS_CACHE.add(key)
                if created:
                    published_count += 1
                    site_url = f"{config.SITE_URL}/haber/{slug}"
                    print(f"✅ [Özel Dosya Yayında - Yalçın Çelik] {site_url}")
                    try:
                        import google_indexer
                        google_indexer.notify_google_indexing(site_url)
                    except Exception:
                        pass
                    try:
                        bullets = item.get("tg_bullets") or []
                        bullet_lines = "\n".join(f"— {b}" for b in bullets) if bullets else item["summary"]
                        tg_caption = f"✍️ ÖZEL DOSYA | {item['title']}\n\n{bullet_lines}"
                        telegram_notifier.send_telegram_news(visual_path, tg_caption, site_url)
                    except Exception as _te:
                        print(f"Özel dosya Telegram uyarısı: {_te}")
                    if max_publish > 0 and published_count >= max_publish:
                        break
        try:
            sync_existing_dossiers_v1()
        except Exception as _syne:
            print(f"Özel dosya senkron uyarısı: {_syne}")
        return published_count
    finally:
        _SEED_LOCK.release()


DOSSIER_GOV_SOURCES: Dict[str, List[tuple]] = {
    "special_dossier_2026_11_19_emekli_4ay": [
        ("TÜİK Tüketici Fiyat Endeksi Bültenleri", "https://www.tuik.gov.tr/"),
        ("Sosyal Güvenlik Kurumu (SGK) Emeklilik İşlemleri", "https://www.sgk.gov.tr/"),
        ("Resmî Gazete Kanun ve Tebliğ Arşivi", "https://www.resmigazete.gov.tr/"),
    ],
    "special_dossier_2026_11_23_asgari_sgk": [
        ("Çalışma ve Sosyal Güvenlik Bakanlığı Asgari Ücret Verileri", "https://www.csgb.gov.tr/"),
        ("SGK Hizmet Borçlanması ve Teşvik Mevzuatı", "https://www.sgk.gov.tr/"),
        ("Resmî Gazete Resmî Tarifeler", "https://www.resmigazete.gov.tr/"),
    ],
    "special_dossier_2026_11_25_ydo_2027_vergi_harc": [
        ("Gelir İdaresi Başkanlığı (GİB) Harç ve Vergi Tarifeleri", "https://www.gib.gov.tr/"),
        ("Resmî Gazete 599 No.lu VUK Genel Tebliği", "https://www.resmigazete.gov.tr/"),
        ("TÜİK Yurt İçi Üretici Fiyat Endeksi (Yİ-ÜFE)", "https://www.tuik.gov.tr/"),
    ],
    "special_dossier_2026_11_26_osym_meb_2027_takvim": [
        ("ÖSYM Resmi Sınav ve Başvuru Takvimi", "https://www.osym.gov.tr/"),
        ("T.C. Millî Eğitim Bakanlığı Çalışma Takvimi", "https://www.meb.gov.tr/"),
    ],
    "special_dossier_2026_11_30_resmi_tatiller_2027": [
        ("Cumhurbaşkanlığı Mevzuat Bilgi Sistemi (2429 Sayılı Kanun)", "https://www.mevzuat.gov.tr/"),
        ("T.C. Diyanet İşleri Başkanlığı Dinî Günler Takvimi", "https://vakithesaplama.diyanet.gov.tr/"),
    ],
    "special_dossier_2026_11_30_gelir_vergisi_2027": [
        ("Gelir İdaresi Başkanlığı (GİB) Gelir Vergisi Tarifeleri", "https://www.gib.gov.tr/"),
        ("Resmî Gazete 332 Seri No.lu Genel Tebliğ", "https://www.resmigazete.gov.tr/"),
    ],
    "special_dossier_2026_12_01_kidem_ihbar_2026_2027": [
        ("Hazine ve Maliye Bakanlığı Mali ve Sosyal Haklar Genelgesi", "https://www.hmb.gov.tr/"),
        ("Çalışma ve Sosyal Güvenlik Bakanlığı İş Mevzuatı", "https://www.csgb.gov.tr/"),
        ("Mevzuat Bilgi Sistemi (1475 ve 4857 Sayılı Kanunlar)", "https://www.mevzuat.gov.tr/"),
    ],
    "special_dossier_2026_12_01_kira_kredi_mevduat_2026": [
        ("Türkiye Cumhuriyet Merkez Bankası (TCMB) Faiz ve Stopaj Verileri", "https://www.tcmb.gov.tr/"),
        ("TÜİK Tüketici Fiyat Endeksi (12 Aylık Ortalama TÜFE)", "https://www.tuik.gov.tr/"),
        ("Mevzuat Bilgi Sistemi (6098 Sayılı TBK m.344)", "https://www.mevzuat.gov.tr/"),
    ],
    "special_dossier_2026_12_01_otomobil_otv_elektrikli_yakit": [
        ("Gelir İdaresi Başkanlığı (GİB) ÖTV ve MTV Tarifeleri", "https://www.gib.gov.tr/"),
        ("Mevzuat Bilgi Sistemi (4760 Sayılı ÖTV Kanunu)", "https://www.mevzuat.gov.tr/"),
        ("EPDK Akaryakıt ve Enerji Piyasası Duyuruları", "https://www.epdk.gov.tr/"),
    ],
    "special_dossier_2026_12_01_btk_imei_e_devlet_siber_rehber": [
        ("Bilgi Teknolojileri ve İletişim Kurumu (BTK) Mobil Cihaz Kayıt Sistemi", "https://www.btk.gov.tr/"),
        ("e-Devlet Kapısı IMEI Sorgulama ve Kayıt Hizmeti", "https://www.turkiye.gov.tr/"),
        ("Gelir İdaresi Başkanlığı (GİB) Harç Ödeme Rehberi", "https://www.gib.gov.tr/"),
    ],
    "special_dossier_2026_12_01_saglik_gss_mhrs_ketem": [
        ("T.C. Sağlık Bakanlığı Halk Sağlığı ve KETEM Tarama Programları", "https://www.saglik.gov.tr/"),
        ("Merkezi Hekim Randevu Sistemi (MHRS)", "https://www.mhrs.gov.tr/"),
        ("Sosyal Güvenlik Kurumu (SGK) SUT ve GSS Mevzuatı", "https://www.sgk.gov.tr/"),
        ("e-Nabız Kişisel Sağlık Sistemi", "https://enabiz.gov.tr/"),
        ("Resmî Gazete 33297 Sayılı SUT Tebliği Arşivi", "https://www.resmigazete.gov.tr/"),
    ],
}


def _inject_gov_sources_into_dossiers() -> None:
    """Her Özel Dosyanın HTML gövdesine en az 2 tıklanabilir resmî (.gov.tr) kaynak bağlantısı ekler."""
    for item in SPECIAL_DOSSIERS:
        k = item.get("key") or ""
        links = DOSSIER_GOV_SOURCES.get(k) or []
        if not links:
            continue
        html_body = item.get("content") or ""
        if 'class="ga-gov-sources"' in html_body:
            continue
        li_html = "".join(
            f'<li><a href="{u}" target="_blank" rel="noopener noreferrer" class="text-red-600 font-semibold hover:underline">{lbl} →</a></li>'
            for lbl, u in links
        )
        block = (
            '\n<div class="ga-gov-sources mt-6 p-4 rounded-xl bg-slate-50 border border-slate-200">'
            '<p class="font-bold text-slate-900 text-sm mb-2">Resmî Başvuru ve Doğrulama Kaynakları</p>'
            f'<ul class="list-disc pl-5 space-y-1 text-xs sm:text-sm text-slate-700">{li_html}</ul>'
            '</div>'
        )
        item["content"] = html_body + block


_inject_gov_sources_into_dossiers()


def sync_existing_dossiers_v1() -> int:
    """Mevcut yayındaki Özel Dosyaların DB'deki özet ve içeriklerini (slug/id değiştirmeden) tek seferlik günceller."""
    import database
    if database.get_setting("dossiers_gov_links_v1", "") == "1":
        return 0
    updated = 0
    try:
        with database.get_connection() as conn:
            rows = conn.execute(
                "SELECT id, title FROM articles WHERE source = 'Gündem Analizi Özel'"
            ).fetchall()
            for r in rows:
                t_norm = " ".join(str(r["title"] or "").strip().lower().split())
                for item in SPECIAL_DOSSIERS:
                    it_norm = " ".join(str(item.get("title") or "").strip().lower().split())
                    if t_norm == it_norm or (len(t_norm) >= 40 and t_norm[:45] == it_norm[:45]):
                        conn.execute(
                            "UPDATE articles SET summary = ?, content = ? WHERE id = ?",
                            (item["summary"], item["content"], r["id"]),
                        )
                        updated += 1
                        break
        database.set_setting("dossiers_gov_links_v1", "1")
    except Exception as _se:
        print(f"sync_existing_dossiers_v1 uyarısı: {_se}")
    return updated


# ---------------------------------------------------------------------------
# Google "Kullanıcılar şunu da sordu" (PAA) & FAQPage JSON-LD Haritası (10 Özel Dosya)
# ---------------------------------------------------------------------------
DOSSIER_FAQS: Dict[str, List[tuple]] = {
    "special_dossier_2026_11_19_emekli_4ay": [
        ("TÜİK 4 aylık enflasyon oranı yüzde kaç oldu?", "TÜİK verilerine göre Temmuz (%1,78), Ağustos (%1,84), Eylül (%1,84) ve Ekim 2026 (%2,58) bültenlerinin bileşik çarpımıyla 4 aylık kümülatif TÜFE artışı yüzde 8,29 olarak gerçekleşti."),
        ("Emekli maaş zammı taban aylığa mı kök maaşa mı uygulanır?", "Yüzdesel enflasyon zammı Hazine destekli tamamlanan tutara değil, e-Devlet'te görünen kök aylığa uygulanır; zam sonrası aylık 23.552 TL'nin altında kalırsa ödeme taban aylığa tamamlanır."),
        ("Kasım ve Aralık 2026 enflasyonu ne zaman açıklanacak?", "TÜİK Kasım ayı TÜFE verisini 3 Aralık 2026'da, Aralık verisini ve 6 aylık kesin emekli-memur zammını ise Ocak 2027'nin ilk haftasında ilan edecektir."),
    ],
    "special_dossier_2026_11_23_asgari_sgk": [
        ("2026 net ve brüt asgari ücret ne kadardır?", "2026 yılında aylık brüt asgari ücret 33.030,00 TL, gelir ve damga vergisi istisnası sonrası çalışanın eline geçen net asgari ücret ise 28.075,50 TL olarak uygulanmaktadır."),
        ("2026 asgari ücretin işverene toplam maliyeti ne kadardır?", "5 puan teşvikli imalat sektöründe toplam işveren maliyeti 39.223,13 TL, 2 puan teşvikli hizmet/ticaret sektöründe 40.214,03 TL ve teşviksiz işyerlerinde 40.874,63 TL'dir."),
        ("Doğum ve askerlik borçlanmasında 2026 tarifesi için son gün ne zaman?", "2026 brüt tabanı üzerinden doğum (%32) ve askerlik (%45) borçlanması yapmak isteyenlerin en geç 31 Aralık 2026 mesai bitimine kadar başvurması gerekir."),
    ],
    "special_dossier_2026_11_25_ydo_2027_vergi_harc": [
        ("2027 yılı yeniden değerleme oranı yüzde kaç olarak belirlendi?", "Vergi Usul Kanunu uyarınca 12 aylık ortalama Yİ-ÜFE artışına göre belirlenen 2027 yılı yeniden değerleme oranı yüzde 27,83 oldu."),
        ("2027'de 10 yıllık pasaport ve IMEI kayıt ücreti ne kadar olacak?", "Yüzde 27,83 YDO artışı sonrası 10 yıllık pasaport harcı 13.410,40 TL'den 17.142,51 TL'ye, yurt dışı IMEI kayıt harcı ise 54.258 TL'den 69.358 TL'ye yükseliyor."),
        ("2026 tarifesinden yararlanmak için harçlar ne zamana kadar ödenmeli?", "Pasaport, ehliyet ve IMEI harçlarında 2026 tarifesinin geçerli olması için ödemenin 31 Aralık 2026 gün sonuna kadar tamamlanıp başvurunun işlenmesi gerekir."),
    ],
    "special_dossier_2026_11_26_osym_meb_2027_takvim": [
        ("2027 YKS başvuruları ve sınav tarihleri ne zaman?", "ÖSYM 2027 takvimine göre YKS başvuruları 4 Şubat–2 Mart 2027 tarihleri arasında alınacak; TYT 19 Haziran, AYT ve YDT ise 20 Haziran 2027'de yapılacaktır."),
        ("2027 LGS hangi gün yapılacak?", "Millî Eğitim Bakanlığı'nın 8. sınıf öğrencilerine yönelik 2027 LGS merkezi sınavı 13 Haziran 2027 Pazar günü uygulanacaktır."),
        ("2026–2027 eğitim yılında 15 tatil ve yaz tatili ne zaman?", "İlk dönem karneleri 22 Ocak 2027'de dağıtılacak, yarıyıl tatili 25 Ocak–5 Şubat 2027 arasında yapılacak ve yaz tatili 25 Haziran 2027 Cuma günü başlayacaktır."),
    ],
    "special_dossier_2026_11_30_resmi_tatiller_2027": [
        ("2027 Ramazan ve Kurban Bayramı hangi tarihlere denk geliyor?", "2027 yılında Ramazan Bayramı 8 Mart Arife ile 9–11 Mart tarihlerinde, Kurban Bayramı ise 15 Mayıs Arife ile 16–19 Mayıs 2027 tarihlerinde kutlanacaktır."),
        ("2027'de 19 Mayıs ile Kurban Bayramı çakışıyor mu?", "Evet, Kurban Bayramı'nın 4. günü olan 19 Mayıs Çarşamba, Atatürk'ü Anma, Gençlik ve Spor Bayramı ile aynı güne denk geldiği için iki tatil birleşmektedir."),
        ("Resmî tatile denk gelen günler yıllık izinden düşer mi?", "4857 sayılı İş Kanunu'nun 56. maddesi gereğince yıllık izin süresine rastlayan hafta tatili ve resmî tatil günleri işçinin yıllık izin hakkından düşülmez."),
    ],
    "special_dossier_2026_11_30_gelir_vergisi_2027": [
        ("2026 yılında gelir vergisi dilimleri nelerdir?", "Ücret gelirlerinde 2026 tarifesi 190.000 TL'ye kadar yüzde 15, 400.000 TL'ye kadar yüzde 20, 1.500.000 TL'ye kadar yüzde 27, 5.300.000 TL'ye kadar yüzde 35 ve üzeri için yüzde 40'tır."),
        ("Brüt maaşta yıl sonuna doğru net maaş neden düşer?", "Her ay biriken kümülatif gelir vergisi matrahı üst dilim eşiklerini aştıkça aylık kesilen gelir vergisi oranı yüzde 15'ten yüzde 20 veya 27'ye çıktığı için ele geçen net tutar azalır."),
        ("2027 gelir vergisi dilimleri ne kadar yükselecek?", "Yüzde 27,83 yeniden değerleme oranıyla 1 Ocak 2027 itibarıyla yüzde 15'lik ilk vergi dilimi sınırının 190.000 TL'den yaklaşık 242.000 TL bandına yükselmesi öngörülmektedir."),
    ],
    "special_dossier_2026_12_01_kidem_ihbar_2026_2027": [
        ("2026 ikinci yarısı kıdem tazminatı tavanı ne kadardır?", "1 Temmuz–31 Aralık 2026 döneminde her tam hizmet yılı için uygulanacak kıdem tazminatı tavanı 73.729,87 TL'dir (10 yıllık hizmette net tavan 731.702,60 TL)."),
        ("Kıdem tazminatından gelir vergisi kesilir mi?", "Hayır, kıdem tazminatından gelir vergisi veya SGK primi kesilmez; yalnızca binde 7,59 oranında damga vergisi kesintisi yapılır."),
        ("2026 İŞKUR işsizlik maaşı alt ve üst sınırı ne kadar?", "Damga vergisi sonrası net işsizlik ödeneği alt sınırı 13.111,72 TL, üst sınırı ise brüt asgari ücretin yüzde 80 tavanıyla 26.223,44 TL olarak ödenmektedir."),
    ],
    "special_dossier_2026_12_01_kira_kredi_mevduat_2026": [
        ("Kira artışında hangi TÜFE oranı yasal tavandır?", "6098 sayılı Türk Borçlar Kanunu'nun 344. maddesi uyarınca yenilenen kira dönemlerinde yasal zam tavanı TÜİK'in 12 aylık ortalama TÜFE değişim oranıdır."),
        ("Konut kredisinde KKDF ve BSMV kesilir mi?", "Konut finansmanı kapsamındaki krediler KKDF ve BSMV'den muaftır; ihtiyaç ve taşıt kredilerinde ise faiz üzerinden yüzde 15 KKDF ve yüzde 15 BSMV alınır."),
        ("Vadeli TL mevduat net faizi nasıl hesaplanır?", "Brüt faiz (Anapara × Faiz Oranı × Gün) / 36.500 formülüyle hesaplanır; ardından vade sonunda stopaj vergisi banka tarafından otomatik düşülerek net kazanç yatırılır."),
    ],
    "special_dossier_2026_12_01_otomobil_otv_elektrikli_yakit": [
        ("Sıfır otomobilde ÖTV ve KDV nasıl hesaplanır?", "3065 sayılı KDV Kanunu gereği KDV yalnızca çıplak matrah üzerinden değil ÖTV eklenmiş toplam üzerinden alınır: Anahtar Teslim Fiyat = (Matrah × (1 + ÖTV)) × 1,20."),
        ("Yüzde 80 ÖTV dilimindeki aracın toplam vergi oranı kaçtır?", "Matrahın yüzde 80 ÖTV ve üzerine yüzde 20 KDV binmesiyle efektif vergi yükü yüzde 116'ya ulaşır; yani 1 Mn TL matrahlı araç 2.160.000 TL'ye satılır (%53,7 vergi payı)."),
        ("Elektrikli araçlarda ÖTV oranları nelerdir?", "Motor gücü 160 kW ve altında olup matrah sınırında kalan elektrikli otomobillerde yüzde 10–40, 160 kW üzerindeki modellerde ise yüzde 50–60 ÖTV uygulanır."),
    ],
    "special_dossier_2026_12_01_btk_imei_e_devlet_siber_rehber": [
        ("Yurt dışı telefonlar Türkiye'de kayıtsız kaç gün kullanılır?", "BTK yönetmeliğine göre yurt dışından getirilen cihazın her bir IMEI yuvası 120 gün açık kalır; çift hatlı (SIM + eSIM) telefonlarda toplam 240 gün kullanım her 1 Ocak'ta yenilenir."),
        ("Pasaportla IMEI kaydında hat kısıtı kaç yıl sürer?", "IMEI kaydı yapılan telefon, kayıt yılının sonuna kadar geçen süre artı 3 takvim yılı boyunca yalnızca harcı ödeyen pasaport sahibinin T.C. kimlik numarasına kayıtlı hatlarla çalışır."),
        ("İkinci el telefonun klonlu olup olmadığı nasıl anlaşılır?", "Cihazdan *#06# tuşlanarak alınan 15 haneli IMEI numarası e-Devlet BTK IMEI Sorgulama ekranında kontrol edilerek marka-model ve ithalat/kayıt durumu doğrulanır."),
    ],
    "special_dossier_2026_12_01_saglik_gss_mhrs_ketem": [
        ("2026'da devlet hastanesi ve özel hastane muayene katılım payı ne kadar?", "1 Temmuz 2026 tarihli 33297 sayılı Resmî Gazete SUT düzenlemesine göre 1. basamak aile hekimliği 0 TL, 2. basamak devlet hastanesi 50 TL, eğitim ve araştırma/devlet üniversitesi 90 TL, vakıf üniversitesi ve özel hastaneler 100 TL'dir; aile hekimi sevkiyle kamu hastanelerinde yüzde 50 indirim uygulanır."),
        ("2026 Genel Sağlık Sigortası (GSS) primi kaç TL ve kimler muaf?", "2026 yılı brüt asgari ücretinin (33.030 TL) yüzde 6'sı esas alınarak aylık GSS primi 1.981,80 TL'dir. İkametgâhtaki SYDV'de yapılan gelir testinde hane içi kişi başı gelir 11.010,00 TL'nin altında çıkarsa prim devlet tarafından ödenir (0 TL)."),
        ("MHRS randevusu onaylanmazsa ne olur ve 15 gün kısıtlaması kimleri kapsar?", "Randevudan bir önceki gün saat 20.00'ye kadar onaylanmayan MHRS randevuları otomatik iptal edilir; onaylayıp gitmeyenlere para cezası uygulanmaz ancak aynı branşta 15 gün yeni randevu kısıtı konur (65 yaş üstü ve kanser hastaları muaftır)."),
        ("KETEM ücretsiz kanser taramaları hangi yaş gruplarına yapılır?", "Sağlık Bakanlığı KETEM, SHM ve ASM birimlerinde 40–69 yaş kadınlara 2 yılda bir mamografi, 30–65 yaş kadınlara 5 yılda bir HPV-DNA/Smear testi ve 50–70 yaş kadın-erkek herkese 2 yılda bir kolorektal GGK taraması ücretsiz yapılır."),
    ],
}


def get_faqs_for_article(article: Optional[Dict]) -> List[tuple]:
    """Özel Dosya (`Gündem Analizi Özel`) makalesi için eşleşen PAA / FAQPage soru-cevaplarını döner."""
    if not isinstance(article, dict):
        return []
    if (article.get("source") or "").strip() != "Gündem Analizi Özel":
        return []
    title_norm = " ".join(str(article.get("title") or "").strip().lower().split())
    if not title_norm:
        return []
    for item in SPECIAL_DOSSIERS:
        it_title = " ".join(str(item.get("title") or "").strip().lower().split())
        if title_norm == it_title or title_norm[:45] == it_title[:45]:
            return list(DOSSIER_FAQS.get(item["key"]) or [])
    return []
