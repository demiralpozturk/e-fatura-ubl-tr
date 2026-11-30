# GİB dosyaları ve lisans durumu / GİB files and licensing

*Son kontrol / last checked: 30 Kasım 2026 (e-İrsaliye eklendi / e-İrsaliye added; e-Fatura: 27 Kasım 2026).* Bu not hukuki görüş değildir. / This note is not legal advice.

## Türkçe

Doğrulama için kullanılan dosyalar Gelir İdaresi Başkanlığı'nın (GİB) kamuya açık sitesinden indirilir:

| Paket | Adres | İçerik |
|---|---|---|
| UBL-TR 1.2.1 Paketi | `https://ebelge.gib.gov.tr/dosyalar/kilavuzlar/UBL-TR1.2.1_Paketi.zip` | XSD şemaları (`xsdrt/`), örnek XML'ler, XSLT'ler |
| e-Fatura Paketi | `https://ebelge.gib.gov.tr/efaturamevzuat.html` sayfasındaki güncel `e-FaturaPaketi*.zip` bağlantısı | Schematron kuralları (`schematron/`), WSDL, zarf şemaları, örnekler |

**Lisans bulguları**

- ebelge.gib.gov.tr sayfalarının alt bilgisinde **"© Gelir İdaresi Başkanlığı Her Hakkı Saklıdır"** yazar.
- İndirilen paketlerde lisans, telif veya yeniden dağıtım izni içeren bir dosya (LICENSE, README vb.) **yoktur**.
- `xsdrt/common/*.xsd` dosyaları OASIS UBL 2.1'den türetilmiştir ve OASIS telif bildirimi ("Copyright (c) OASIS Open 2013. All Rights Reserved.") taşır; `CCTS_CCT_SchemaModule` UN/CEFACT, `xmldsig` şeması W3C bildirimi içerir. Ancak bu dosyalar GİB tarafından değiştirilmiştir (ör. `UBLExtensions` ve `cac:Signature` zorunlu hâle getirilmiştir) ve değişikliklerin hangi şartlarla paylaşıldığı belirtilmemiştir.
- Schematron dosyaları, örnek faturalar ve `general.xslt` herhangi bir lisans bildirimi içermez.

### e-İrsaliye

- GİB'in e-İrsaliye sayfası (`https://ebelge.gib.gov.tr/eirsaliyemevzuat.html`) **ayrı bir e-İrsaliye paketi yayımlamaz**. Aynı UBL-TR 1.2.1 Paketi'ne ve e-Fatura Paketi'ne bağlantı verir. Bu sayfadaki e-Fatura Paketi bağlantısı (`/dosyalar/kilavuzlar/e-FaturaPaketi.zip`, Last-Modified 27 Temmuz 2026) daha eski bir kopyadır. Kütüphane `efaturamevzuat.html` sayfasında bulunan güncel paketi kullanır (kontrol tarihinde `e-FaturaPaketi (29).zip`, 24 Ağustos 2026).
- e-İrsaliye XSD'leri UBL-TR paketindedir: `xsdrt/maindoc/UBL-DespatchAdvice-2.1.xsd` ve `UBL-ReceiptAdvice-2.1.xsd`. Schematron kuralları e-Fatura paketinin schematron dosyalarındaki `despatchadvice` / `receiptadvice` desenleridir. Bu yüzden ek indirme veya ayrı önbellek gerekmez.
- Aynı alt bilgi bu sayfada da vardır: **"© Gelir İdaresi Başkanlığı Her Hakkı Saklıdır"**.
- `UBL-DespatchAdvice-2.1.xsd` **hiçbir** telif veya lisans başlığı taşımaz (OASIS başlığı GİB sürümünde yoktur). `UBL-ReceiptAdvice-2.1.xsd` OASIS telif bildirimini korur. İkisi de GİB'in değiştirdiği ortak (`common`) şemalara dayanır.
- `irsaliye.xslt`, `irsaliyeyaniti.xslt`, `Irsaliye-*.xml` / `IrsaliyeYaniti-*.xml` örnekleri ve `UBLTR_1.2.1_Kilavuzlar.zip` içindeki İrsaliye ve İrsaliye Yanıtı kılavuzları (PDF) lisans bildirimi içermez. Kılavuzlar yalnızca alan anlamlarını öğrenmek için okunmuştur, metinleri kopyalanmamıştır.

**Sonuç:** Yeniden dağıtıma açıkça izin verilmediği için GİB dosyaları bu depoya eklenmez, Python paketine gömülmez ve CI önbelleği dışında saklanmaz. Bu e-İrsaliye için de aynen geçerlidir. `efatura schemas fetch` dosyaları kullanıcının makinesine doğrudan GİB'den indirir; önbellekteki `manifest.json` kaynağı ve sha256 özetini kaydeder. Önbelleğe yalnızca XSD'ler ve örnek XML'ler çıkarılır; XSLT'ler çıkarılmaz. Fatura ve e-İrsaliye HTML önizlemeleri GİB'in XSLT'leri (`general.xslt`, `irsaliye.xslt`, `irsaliyeyaniti.xslt`) kullanılmadan sıfırdan yazılmıştır; GİB logosu kullanılmaz. Depodaki örnek JSON'lar kurgusaldır, GİB örneklerinden kopyalanmamıştır.

Kod listelerindeki kod değerleri (vergi, tevkifat, istisna kodları, irsaliye tipleri, plaka şemaları vb.) birlikte çalışabilirlik için gerekli olgulardır. Türkçe açıklamalar GİB'in *UBL-TR Kod Listeleri* kılavuzundan özetlenmiştir.

GİB ileride açık bir lisans yayımlarsa bu karar yeniden değerlendirilebilir.

## English

Validation files are downloaded at runtime from GİB's public website (see table above).

**Findings**

- The ebelge.gib.gov.tr footer reads **"© Gelir İdaresi Başkanlığı Her Hakkı Saklıdır"** (all rights reserved).
- The ZIP packages contain **no** license, copyright or redistribution notice of their own.
- The common XSDs derive from OASIS UBL 2.1 and keep the OASIS copyright notice (plus UN/CEFACT and W3C notices for two modules), but GİB modified them (for example `UBLExtensions` and `cac:Signature` are mandatory) without stating terms for the modified versions.
- The schematron rules, sample invoices and `general.xslt` carry no license notice at all.

**e-İrsaliye**

- GİB's e-İrsaliye page (`eirsaliyemevzuat.html`) publishes **no separate e-İrsaliye package**. It links the same UBL-TR 1.2.1 package and an (older) copy of the e-Fatura package; the library keeps using the current e-Fatura package found on `efaturamevzuat.html`.
- The DespatchAdvice / ReceiptAdvice XSDs are in the UBL-TR package (`xsdrt/maindoc/`). The e-İrsaliye business rules are the `despatchadvice` / `receiptadvice` patterns of the e-Fatura schematron. No extra download or cache is needed.
- The page has the same "all rights reserved" footer. GİB's `UBL-DespatchAdvice-2.1.xsd` has **no** copyright or license header at all; `UBL-ReceiptAdvice-2.1.xsd` keeps the OASIS notice. Both build on GİB's modified common schemas.
- `irsaliye.xslt`, `irsaliyeyaniti.xslt`, the irsaliye samples and the İrsaliye / İrsaliye Yanıtı guides (PDF, `UBLTR_1.2.1_Kilavuzlar.zip`) carry no license notice. The guides were only read to understand field semantics; no text was copied.

**Decision:** because redistribution is not clearly permitted, GİB's files (e-Fatura and e-İrsaliye alike) are not committed to this repository, not bundled in the Python package, and only cached on the user's machine (or in the CI cache) after downloading them directly from GİB. XSLTs are not even extracted into the cache. The invoice and e-İrsaliye HTML previews are original templates and use neither GİB's XSLTs nor its logos. The example JSON files are fictional and not copied from GİB's samples.
