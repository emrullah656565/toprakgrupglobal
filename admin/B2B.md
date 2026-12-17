# B2B yayın kontrolü

Bu değişiklik mevcut PostgreSQL tablolarını korur. İlk açılışta müşteri başına bir doğrulama kaydı, gönderim kuyruğu ve istek sınırı tabloları oluşturulur. Mevcut müşteriler ilk girişte doğrulama bağlantısı isteyebilir. Kullanıcı, e-postadaki bağlantıyı açtıktan sonra kayıt şifresini de girmelidir. Şifre sıfırlama veya doğrulama bağlantıları yalnızca bir kez ve 30 dakika içinde kullanılabilir.

## Gmail kurulumu

Genel iletişim, müşterinin yanıt adresi, yönetici bildirimleri ve gönderici hesabı toprake363@gmail.com olarak ayarlandı. İnsan kaynakları ve kişisel veri başvuru adresleri değişmedi. Gmail, bu uygulamaya ayrı gönderim izni vermeden otomatik posta çalışmaz. ChatGPT içindeki Gmail bağlantısı Render’a aktarılmaz.

1. Google Cloud Console üzerinde projede Gmail API’yi etkinleştirin. Google Auth Platform’da OAuth istemci türü olarak Masaüstü uygulamasını seçin. Yalnızca gmail.send kapsamı kullanılır. İstemci JSON dosyasını kendi bilgisayarınıza indirin.
2. Kendi bilgisayarınızda Python ile `python -m pip install google-auth-oauthlib` ardından `python scripts/gmail_setup.py` çalıştırın. JSON yolunu girin ve açılan Google sayfasında toprake363@gmail.com hesabını seçerek gönderim izni verin. Harici uygulama test modundaysa Google’ın yenileme anahtarı genellikle yedi gün sonra sona erer. Sürekli kullanım için Google’ın yayın ve doğrulama koşullarını kontrol edin.
3. Bilgisayarınızın kullanıcı klasöründe oluşan gizli `.toprak-gmail.env` dosyasındaki GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET ve GMAIL_REFRESH_TOKEN değerlerini yalnızca Render üzerindeki toprak-grup-admin hizmetinin Environment bölümüne girin. Yayın onayına kadar Save only seçin. Anahtarları sohbete veya depoya göndermeyin. Yerel dosyaları koruyun ve aktarım doğrulandıktan sonra gereksiz gizli kopyaları kaldırın.
4. Üretimde gönderim ayarları yokken yeni kayıt ve şifre sıfırlama çalışmaz. Ayarlar olmadan yerel testler gerçek posta göndermez. Yayından önce test adresinde teslimatı ve yanıt adresini doğrulayın.

Yöneticiye teklif ve sipariş bildirimleri, doğrulanmış müşteriye kendi durum güncellemeleri gönderilir. Doğrulama ve şifre yenileme bağlantıları sadece hesap sahibine gider. Misafir taleplerinde yalnızca yöneticiye bildirim gönderilir. Kuyruk uygulama içinde çalışır. Ücretsiz Render hizmeti uyurken gönderim gecikebilir. Başarısız gönderimler en fazla altı kez denenir. Sağlayıcı kabulü gelen kutusuna teslim garantisi değildir.

- Kullanıcı girişlerinde hesap koruması için istek sınırı uygulanır. Şifre yenileme ve çıkış müşterinin eski oturumlarını geçersiz kılar. Yönetici şifresi değişirse eski oturumlar da kapatılır.

## Yayından önce

- Yeni üretim sürümünü ancak gönderici ayarlarını ve gerçek bir test posta kutusunu doğruladıktan sonra yayınlayın. Bir test adresinde kayıt, doğrulama, şifre sıfırlama, yeni teklif ve sipariş bildirimini kontrol edin.
- Yönetim klasöründe python -m unittest -v test_b2b test_portal ile geçici SQLite üzerinde test edin. B2B_TEMP_POSTGRES=1 python -m unittest -v test_portal komutu pgserver paketi ile yeni ve geçici PostgreSQL kullanır. Posta iletimi test sırasında taklit edilir.
- Node veya Python bağımlılıklarına üretim sırları vermeyin. Yerel tarayıcı deneyi için scripts/b2b_local.py ve scripts/b2b_browser.py yalnızca geçici yerel ortamda kullanılmalıdır.
- Uygulama geri alınacaksa önceki sürümlerde yeni doğrulama denetimleri bulunmadığını dikkate alın. Posta ve kimlik tablolarını silmeyin. Kalıcı veritabanı bağlantısını koruyun.
