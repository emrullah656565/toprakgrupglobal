# B2B yayın kontrolü

Bu değişiklik mevcut PostgreSQL tablolarını korur. İlk açılışta müşteri başına bir doğrulama kaydı, gönderim kuyruğu ve istek sınırı tabloları oluşturulur. Mevcut müşteriler ilk girişte doğrulama bağlantısı isteyebilir. Kullanıcı, e-postadaki bağlantıyı açtıktan sonra kayıt şifresini de girmelidir. Şifre sıfırlama veya doğrulama bağlantıları yalnızca bir kez ve 30 dakika içinde kullanılabilir.

## E-posta

- Gönderim için Resend üzerinde doğrulanmış gönderici adresi ve gönderim yetkisiyle sınırlanmış anahtar gerekir. Anahtarı GitHub’a veya sohbet mesajına eklemeyin.
- Render üzerinde toprak-grup-admin hizmetinin Environment bölümünde RESEND_API_KEY ve B2B_MAIL_FROM değerlerini gizli olarak tanımlayın. Gönderici örneği olarak bildirim@toprakgrupglobal.com.tr yalnızca alan adı ve gönderici doğrulandıysa kullanılabilir. İzleme amaçlı bağlantı yeniden yazmayı kapatın. Uygulama HTTPS üzerinden gönderir.
- Üretimde e-posta ayarları yokken yeni kayıt ve şifre sıfırlama hizmetleri kullanılamaz. Ayarlar yokken geliştirme bilgisayarında yerel testler dışarıya posta göndermeden çalışabilir.
- Doğrulanmış müşteriye yeni teklif, teklif durumu, sipariş ve sevkiyat güncellemeleri gönderilir. Misafir tekliflerine e-posta gönderilmez. Kuyruk uygulamanın içinde çalışır. Ücretsiz Render hizmeti uyurken gönderimler gecikebilir. Hatalı gönderimler en fazla altı kez denenir. Gönderim sağlayıcısının kabulü gelen kutusuna teslim garantisi vermez.
- Kullanıcı girişlerinde hesap koruması için istek sınırı uygulanır. Şifre yenileme ve çıkış müşterinin eski oturumlarını geçersiz kılar. Yönetici şifresi değişirse eski oturumlar da kapatılır.

## Yayından önce

- Yeni üretim sürümünü ancak gönderici ayarlarını ve gerçek bir test posta kutusunu doğruladıktan sonra yayınlayın. Bir test adresinde kayıt, doğrulama, şifre sıfırlama, yeni teklif ve sipariş bildirimini kontrol edin.
- Yönetim klasöründe python -m unittest -v test_b2b test_portal ile geçici SQLite üzerinde test edin. B2B_TEMP_POSTGRES=1 python -m unittest -v test_portal komutu pgserver paketi ile yeni ve geçici PostgreSQL kullanır. Posta iletimi test sırasında taklit edilir.
- Node veya Python bağımlılıklarına üretim sırları vermeyin. Yerel tarayıcı deneyi için scripts/b2b_local.py ve scripts/b2b_browser.py yalnızca geçici yerel ortamda kullanılmalıdır.
- Uygulama geri alınacaksa önceki sürümlerde yeni doğrulama denetimleri bulunmadığını dikkate alın. Posta ve kimlik tablolarını silmeyin. Kalıcı veritabanı bağlantısını koruyun.
