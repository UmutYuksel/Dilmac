# Dilmaç

[English](README.md) · **Türkçe**

Türkçe altyazısı olmayan PS5 oyunları için: oynarken oyunun İngilizce altyazılarını Türkçeye çevirir ve TV'de, oyunun
üstünde, İngilizce altyazının tam yerinde gösterir. *Dilmaç* eski Türkçede "tercüman" demek.

![Dilmaç çalışırken: ekranda son çevrilen altyazılar](docs/images/main.png)

```
PS5 ──HDMI──> TV  (sen burada oynarsın, Türkçe altyazı oyunun üstünde çıkar)
 │             ▲
 └──Wi-Fi──> Windows PC: altyazıyı okur, Türkçeye çevirir, TV'ye gönderir
```

## Neler gerekir

- **Windows 10 ya da 11** bir bilgisayar. Oynarken açık kalır.
- **PS5**, ve aynı ev ağında bir **TV**:
  - Android TV / Google TV (Philips, Sony, TCL…): denendi, önerilen.
  - LG (webOS, 2018 ve sonrası) ya da Samsung (Tizen, 2017 ve sonrası): destekleniyor, gerçek TV'de henüz
    denenmedi. Denersen [deneme listesi](docs/tv-deneme.md) işini kolaylaştırır.
- Bir **PSN hesabı**. İkinci, ücretsiz bir hesap önerilir: oyunu kendi hesabınla oynamaya devam edersin.

İngilizce altyazısı olan her oyunda çalışır. Bir oyun ne kadar oynanırsa çevirisi o kadar iyileşir: daha önce görülmüş
satırlar oyunun **paketine** girer ve bir dahakine hazır, özenli çeviriyle gelir.

## Kurulum

### 1. Uygulamayı indir

[Son sürümden](https://github.com/UmutYuksel/Dilmac/releases/latest) **Dilmac-Setup-….exe**'yi indir ve çalıştır.
Yönetici izni istemez. Windows "Bilgisayarınız korundu" derse **Ek bilgi → Yine de çalıştır**'a bas (exe imzalı
değil). Windows Güvenlik Duvarı sorarsa **Özel ağlar**'a izin ver.

İlk açılışta kurulum sihirbazı açılır ve seni 6 adımda götürür:

### 2. Bilgisayar

![Bilgisayar adımı](docs/images/setup-pc.png)

Kırmızı ya da sarı olanların yanındaki düğmeye bas:

- **İngilizce yazı tanıma:** Windows'un kendi paketi, bir kez kurulur.
- **Çeviri motoru:** başlangıç için **Bilgisayarda (ücretsiz)** yeterli. Model bir kez iner (475 MB), anahtar ya
  da ekran kartı gerekmez. Argoyu daha iyi çevirsin istersen:

  | Motor | Nedir |
  |---|---|
  | Bilgisayarda (ücretsiz) | OPUS-MT, işlemcide çalışır, satır başına ~0,1 sn |
  | Yapay zekâ (Ollama) | Bilgisayardaki dil modeli, ekran kartıyla ~0,4 sn, argoda çok daha iyi |
  | Gemini | Google'ın modeli, [ücretsiz anahtar](https://aistudio.google.com/apikey) ister |
  | Google Çeviri | Anahtarsız, ama düz çeviri |

### 3. PS5

![PS5 adımı](docs/images/setup-ps5.png)

1. **PS5'i aç.** Uygulama onu ağda bulur.
2. **PSN ile giriş yap**'a bas ve PSN hesabınla giriş yap. Şifren yalnız Sony'nin sayfasına gider.
3. PS5'te **Ayarlar → Sistem → Uzaktan Oynatma → Cihazı Bağla**'yı aç ve ekrandaki **8 haneli kodu** yaz.

Hepsi bu. Uygulama görüntüyü PS5'ten kendisi alır. PS Remote Play uygulaması gerekmez; açıksa kapat, çünkü PS5
aynı anda tek bağlantı kabul eder.

### 4. TV

![TV adımı](docs/images/setup-tv.png)

Uygulama ağdaki TV'leri bulur. Kendi TV'ni seç, yapılacaklar markasına göre aşağıda çıkar. Android TV / Google TV
için:

1. TV'de **Ayarlar → Sistem → Hakkında**'da **Android TV OS derlemesi** satırına **7 kez** bas.
2. **Geliştirici seçenekleri → USB hata ayıklama**'yı aç (varsa **Kablosuz hata ayıklama**'yı da).
3. **Uygulamayı kur**'a bas. TV "Hata ayıklamaya izin verilsin mi?" diye sorunca **Her zaman**'ı işaretleyip
   **İzin ver**'i seç.

LG ve Samsung'da adımlar farklı. Uygulama hepsini aynı yerde, canlı ✓ işaretleriyle gösterir.

### 5. Oyun

![Oyun adımı](docs/images/setup-game.png)

Oynayacağın oyunu seç. Her kartın altında o oyun için nelerin hazır olduğu yazar: çeviri paketinde kaç satır var,
kaç karakter sesinden tanınıyor. Oyun listede yoksa **Listede yok mu?** kutusuna adını yaz; paketi oynadıkça oluşur.

Altyazının ekrandaki yerini seçmen gerekmez: uygulama oynarken kendisi bulur, uzun bir altyazı çıkınca alanı
genişletir.

### 6. Deneme

**TV'ye deneme yazısı gönder**'e bas. TV'de, PS5'in görüntüsü açıkken, altyazının yerinde koyu bir kutuda yazı
çıkmalı. Yazı büyük ya da küçükse buradan ayarla.

## Her oynayışta

1. PS5'i ve TV'yi aç, TV'de PS5'in HDMI girişine geç.
2. Bilgisayarda Dilmaç'ı aç ve **Çeviriyi başlat**'a bas.
3. Oyna. Türkçe altyazı İngilizcenin üstünde çıkar.

Bir şey eksikse ana ekranın üstünde ne olduğu ve düzeltme düğmesi çıkar. Sağ üstteki dört nokta PS5, TV, ağ ve
çeviri motorunun durumudur.

Beğenmediğin bir çeviri mi var? Ana ekranda satırın üstüne gel ve **✎ Düzelt**'e bas. Seninki bundan sonra
bilgisayarında kullanılır; paylaşım açıksa herkesin paketi için öneri olarak da gönderilir.

## Bilmekte fayda var

- **Güncelleme kendiliğinden gelir.** Yeni sürüm çıkınca üstte **Güncelle** düğmesi çıkar. Tek tıkla kurulur,
  ayarların kalır.
- **Konuşan rengi:** paketi olan oyunlarda ana karakterler kendi renginde, diğer karakterler sarı, yaya ve polis gri
  görünür. Konuşanı bilinmeyen satır beyaz kalır. Oyunda "konuşan adı" açıksa ad da Türkçe satırın başında görünür.
- **Oyun paketi:** herkesin oynarken gördüğü yeni satırlar ortak havuza gider, çevrilir ve oyunun paketine girer.
  Böylece bir oyunu ne kadar çok kişi oynarsa çevirisi o kadar hızlı ve iyi olur.
- **Mac ve iPhone:** aynı altyazılar bilgisayarsız da alınabilir: [ios/README.md](ios/README.md).

## Sorun mu var?

| Sorun | Ne yap |
|---|---|
| TV'de yazı çıkmıyor | Ayarlar → TV → **TV'yi değiştir**, sonra **Uygulamayı kur**'a yeniden bas. |
| PS5 bulunamıyor | PS5 açık ve aynı ağda mı? Güvenlik Duvarı'nda Dilmaç'a **Özel ağ** izni ver. |
| Altyazı kesik ya da yanlış okunuyor | Biraz oyna, alan kendini ayarlar. Olmazsa Ayarlar → Altyazılar → **Elle çiz**. |
| Yazı çok büyük / küçük | Ayarlar → TV → **Yazı boyutu**, yanındaki düğmeyle TV'de hemen dene. |
| İngilizce kutunun altından görünüyor | Ayarlar → TV → **Kutu opaklığı**'nı yükselt. |
| LG / Samsung TV uygulamayı arkaya atıyor | TV ayarlarında SIMPLINK'i (LG) ya da Anynet+'yı (Samsung) kapat. |

Günlük, ayarlardaki **Günlük** sekmesinde. Oradaki **Sorun raporu hazırla** günlükleri ve ayarları (anahtar ve
şifreler olmadan) masaüstüne tek bir zip olarak kaydeder; [sorun kaydına](https://github.com/UmutYuksel/Dilmac/issues/new)
ekleyip gönder. Kendiliğinden hiçbir yere gitmez.

## Gizlilik

- Bilgisayardaki motorlarda çeviri bilgisayardan çıkmaz. Gemini ya da Google Çeviri seçiliyse yalnız altyazı metni
  gider.
- Paket sunucusuna yalnız **pakette olmayan İngilizce satırlar** ve konuşanı bilinen satırların **sesinden çıkan
  192 sayılık bir özet** gider. Ses kaydı gitmez, özetten ses geri elde edilemez. Bir çeviriyi düzeltince
  (satırın yanındaki **✎ Düzelt**) satırın İngilizcesi, gösterilen çeviri ve seninki öneri olarak gider; pakete ancak
  biri okuduktan sonra girer. Ayarlar → Altyazılar → **Ortak havuza katkı** hepsini kapatır (düzeltmelerin o zaman
  yalnız senin bilgisayarında kalır).
- Görüntü, ses kaydı, PSN bilgisi ve kullanım istatistiği hiçbir yere gönderilmez. Sunucu IP, hesap ya da ad
  saklamaz.
- Uygulama yeni sürümü GitHub'dan denetler (Ayarlar → Gelişmiş → **Güncellemeleri denetle** ile kapatılır);
  güncelleme yalnız sen tıklayınca kurulur. Bilgisayardaki çeviri modeli bir kez Hugging Face'ten indirilir.
- Kurulum bunları bir şey kurmadan önce gösterir.

## Oyun metinleri ve hak sahipleri

- Dilmaç hiçbir oyunun metnini içermez. Oyuncunun kendi ekranındaki altyazıları, sahip olduğu ve oynadığı oyundan
  okur ve çevirir.
- Çeviri paketleri oynarken okunan satırlardan oluşur; oyun dosyalarından ya da sızdırılmış metinlerden hiçbir şey
  alınmaz. Uygulamaya giden paketlerde İngilizce yoktur: her satır, Türkçe çevirisinin yanında bir karma değeridir;
  paket, oyun ekranda olmadan bir işe yaramaz.
- Diyaloglar, adlar ve markalar sahiplerinindir. Dilmaç ücretsiz ve ticari olmayan bir projedir; Sony ya da herhangi
  bir oyun yayıncısıyla bağlantısı yoktur.
- **Kaldırma:** Bir oyunun hak sahibiyseniz ve çevirilerinin kaldırılmasını istiyorsanız
  [bir issue açın](https://github.com/UmutYuksel/Dilmac/issues/new). O oyunun paketleri paket sunucusundan ve bir
  sonraki sürümden çıkarılır, onun için toplanan satırlar silinir. Uygulama indirdiği paketleri bir sonraki
  açılışında siler; uygulamayla gelen kopya bir sonraki güncellemeyle gider.

## Kod imzalama (Code signing policy)

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org).

- Kod yazan ve gözden geçiren: [Umut Yüksel](https://github.com/UmutYuksel)
- İmzayı onaylayan: [Umut Yüksel](https://github.com/UmutYuksel)

Yalnız bu deponun [sürüm iş akışının](.github/workflows/release.yml) GitHub'ın kendi makinelerinde buradaki kaynak
koddan derlediği dosyalar imzalanır; her imza isteği elle onaylanır. Başkalarından gelen değişiklikler (pull request)
birleştirilmeden önce gözden geçirilir. Uygulamanın internete ne gönderdiği ve nasıl kapatılacağı:
[Gizlilik](#gizlilik). İmzalama kuruluyor: ondan önceki sürümler imzasız. Ayrıntı:
[.signpath/README.md](.signpath/README.md).

## Daha fazlası

- Nasıl çalışır, kaynak koddan çalıştırma, geliştirme (İngilizce): [docs/technical.md](docs/technical.md)
- Paket sunucusu, gizlilik ve güvenlik ayrıntıları (İngilizce): [server/README.md](server/README.md)

## Lisans

[GNU AGPL-3.0](LICENSE). PS5 bağlantısı [chiaki-ng](https://github.com/streetpea/chiaki-ng)'nin kütüphanesiyle
yapılır. Bilgisayardaki çeviri: [OPUS-MT](https://github.com/Helsinki-NLP/Opus-MT) ve
[CTranslate2](https://github.com/OpenNMT/CTranslate2). Ses tanıma: [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)
ve NVIDIA TitaNet.

Sony Interactive Entertainment ya da herhangi bir oyun yayıncısıyla bağlantısı yoktur. "PlayStation" ve "PS5",
Sony Interactive Entertainment Inc.'in ticari markalarıdır.
