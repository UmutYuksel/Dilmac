# LG ve Samsung TV'de deneme listesi

LG (webOS) ve Samsung (Tizen) desteği yazıldı ama henüz gerçek bir TV'de denenmedi. Bu liste, ilk denemeyi bir
akşamda bitirmek ve sonucu uzaktan okuyabilmek için. Her maddenin yanına ✓ ya da ✗ koy; ✗ olanlarda TV ekranının
fotoğrafını ya da kısa bir videosunu çek.

## Hazırlık

- [ ] PS5, TV ve bilgisayar aynı ev ağında. Bilgisayarın ağ profili **Özel**.
- [ ] Dilmaç'ın son sürümü kurulu (Ayarlar → Gelişmiş → Sürüm).
- [ ] TV'nin modeli ve webOS / Tizen sürümü not edildi (TV Ayarları → Genel → Bu TV hakkında).
- [ ] LG'de **SIMPLINK**, Samsung'da **Anynet+ (HDMI-CEC)** kapalı: yoksa PS5 açılınca TV uygulamadan çıkıp HDMI'ya
      geçebilir.
- [ ] PS5'in TV'de hangi HDMI girişine takılı olduğu not edildi.

## Kurulum

LG:
- [ ] webostv.developer.lge.com'da ücretsiz hesap açıldı.
- [ ] TV'de **Developer Mode** uygulaması kuruldu, hesapla giriş yapıldı, **Dev Mode Status** açıldı (TV yeniden başlar).
- [ ] Developer Mode uygulamasında **Key Server** açık, uygulama ekranda.
- [ ] Dilmaç'ta TV adımında TV bulundu (bulunmadıysa IP elle yazıldı).
- [ ] Passphrase yazılıp **Kur**'a basıldı; TV'de Dilmaç uygulaması açıldı.
- [ ] Windows güvenlik duvarı izin sorduysa **izin verildi**.

Samsung:
- [ ] Uygulamalar ekranında **1 2 3 4 5** ile geliştirici modu açıldı, **Host PC IP**'ye bilgisayarın adresi yazıldı.
- [ ] TV güç tuşu ~5 sn basılı tutularak tam yeniden başlatıldı.
- [ ] **Kur**'a basıldı, Samsung girişi yapıldı, TV'de Dilmaç uygulaması açıldı.

## TV'deki uygulama

- [ ] Uygulama açılınca PS5'in görüntüsü geliyor (siyah ekran değil).
- [ ] Görüntü takılmadan akıyor (oyunda 1-2 dakika gez).
- [ ] **PS5'in sesi geliyor** (LG'de uygulama içi HDMI yolunda ses sorunu raporları var: özellikle dikkat et).
- [ ] Kumandada **OK**: sol üstte bağlantı bilgisi çıkıyor, "Bilgisayara bağlı" yazıyor.
- [ ] Kumandada **◀ ▶**: HDMI girişleri arasında geçiyor, PS5'in girişine dönülebiliyor.
- [ ] **Geri**: uygulamadan çıkıyor.

## Altyazı

- [ ] Dilmaç'ta **Çeviriyi başlat**'tan sonra ilk Türkçe altyazı TV'de çıkıyor.
- [ ] Türkçe kutu İngilizce satırın üstünde, İngilizceyi tamamen örtüyor.
- [ ] Bir önceki satır küçük ve soluk olarak üstte kalıyor, sonra kayboluyor.
- [ ] Yazı boyu okunuyor (değilse Ayarlar → TV → Yazı boyutu).
- [ ] Altyazı görüntüye göre ne kadar geç geliyor? (yaklaşık saniye: ___)

## Dayanıklılık

- [ ] Dilmaç'ı kapatıp açınca TV uygulaması kendiliğinden yeniden bağlanıyor.
- [ ] TV'yi kapatıp açınca, çeviri başlarken Dilmaç uygulamayı TV'de kendisi açıyor.
- [ ] LG: ertesi gün Developer Mode uygulamasında oturum süresi (1000 saatten geri sayan) yenilenmiş görünüyor.

## Sonunda

- [ ] Dilmaç'ta **Ayarlar → Günlük → Sorun raporu hazırla**: kısa bir not yaz, masaüstündeki zip'i bu listeyle,
      fotoğraflarla ve videolarla birlikte gönder.
