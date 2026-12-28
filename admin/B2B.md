# B2B yayın kontrolü

Bu değişiklik mevcut PostgreSQL tablolarını korur. İlk açılışta müşteri başına bir doğrulama kaydı, gönderim kuyruğu ve istek sınırı tabloları oluşturulur. Mevcut müşteriler ilk girişte doğrulama bağlantısı isteyebilir. Kullanıcı, e-postadaki bağlantıyı açtıktan sonra kayıt şifresini de girmelidir. Şifre sıfırlama veya doğrulama bağlantıları yalnızca bir kez ve 30 dakika içinde kullanılabilir.

## E-posta sağlayıcısı

Brevo için Render hizmetinin gizli ortam ayarlarında `BREVO_API_KEY` ve doğrulanmış bir `BREVO_SENDER_EMAIL` gerekir. İkisi tanımlıysa Brevo önceliklidir; aksi halde üç Gmail OAuth anahtarı tanımlıysa Gmail kullanılır. Anahtarları depoya veya sohbete yazmayın. Yönetim panelindeki /admin/logistics/mail ekranından sağlayıcıyı ve gönderim kuyruğunu kontrol edin. Sağlayıcı kabulü gelen kutusu teslimatı anlamına gelmez.

## Alternatif Gmail kurulumu

Genel iletişim, müşterinin yanıt adresi, yönetici bildirimleri ve gönderici hesabı toprake363@gmail.com olarak ayarlandı. İnsan kaynakları ve kişisel veri başvuru adresleri değişmedi. Gmail, bu uygulamaya ayrı gönderim izni vermeden otomatik posta çalışmaz. ChatGPT içindeki Gmail bağlantısı Render’a aktarılmaz.

1. Google Cloud Console üzerinde projede Gmail API’yi etkinleştirin. Google Auth Platform’da OAuth istemci türü olarak Masaüstü uygulamasını seçin. Yalnızca gmail.send kapsamı kullanılır. İstemci JSON dosyasını kendi bilgisayarınıza indirin.
2. Kendi bilgisayarınızda Python ile `python -m pip install google-auth-oauthlib` ardından `python scripts/gmail_setup.py` çalıştırın. JSON yolunu girin ve açılan Google sayfasında toprake363@gmail.com hesabını seçerek gönderim izni verin. Harici uygulama test modundaysa Google’ın yenileme anahtarı genellikle yedi gün sonra sona erer. Sürekli kullanım için Google’ın yayın ve doğrulama koşullarını kontrol edin.
3. Bilgisayarınızın kullanıcı klasöründe oluşan gizli `.toprak-gmail.env` dosyasındaki GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET ve GMAIL_REFRESH_TOKEN değerlerini yalnızca Render üzerindeki toprak-grup-admin hizmetinin Environment bölümüne girin. Yayın onayına kadar Save only seçin. Anahtarları sohbete veya depoya göndermeyin. Yerel dosyaları koruyun ve aktarım doğrulandıktan sonra gereksiz gizli kopyaları kaldırın.
4. Üretimde gönderim ayarları yokken yeni kayıt ve şifre sıfırlama çalışmaz. Ayarlar olmadan yerel testler gerçek posta göndermez. Yayından önce test adresinde teslimatı ve yanıt adresini doğrulayın.

Yöneticiye teklif ve sipariş bildirimleri, doğrulanmış müşteriye kendi durum güncellemeleri gönderilir. Doğrulama ve şifre yenileme bağlantıları sadece hesap sahibine gider. Misafir taleplerinde yönetici bildirimi ve misafire gizli takip kodunu içermeyen alındı bildirimi gönderilir. Kuyruk uygulama içinde çalışır. Ücretsiz Render hizmeti uyurken gönderim gecikebilir. Başarısız gönderimler en fazla altı kez denenir. Sağlayıcı kabulü gelen kutusuna teslim garantisi değildir.

- Kullanıcı girişlerinde hesap koruması için istek sınırı uygulanır. Şifre yenileme ve çıkış müşterinin eski oturumlarını geçersiz kılar. Yönetici şifresi değişirse eski oturumlar da kapatılır.

## Yayından önce

- Yeni üretim sürümünü ancak gönderici ayarlarını ve gerçek bir test posta kutusunu doğruladıktan sonra yayınlayın. Bir test adresinde kayıt, doğrulama, şifre sıfırlama, yeni teklif ve sipariş bildirimini kontrol edin.
- Yönetim klasöründe python -m unittest -v test_b2b test_portal ile geçici SQLite üzerinde test edin. B2B_TEMP_POSTGRES=1 python -m unittest -v test_portal komutu pgserver paketi ile yeni ve geçici PostgreSQL kullanır. Posta iletimi test sırasında taklit edilir.
- Node veya Python bağımlılıklarına üretim sırları vermeyin. Yerel tarayıcı deneyi için scripts/b2b_local.py ve scripts/b2b_browser.py yalnızca geçici yerel ortamda kullanılmalıdır.
- Uygulama geri alınacaksa önceki sürümlerde yeni doğrulama denetimleri bulunmadığını dikkate alın. Posta ve kimlik tablolarını silmeyin. Kalıcı veritabanı bağlantısını koruyun.

## Aşama 8 — yayın adayı
- Yönetim panelinde teklif taleplerinden toplam tutar (USD/EUR/TRY), geçerlilik tarihi ve ticari koşullar tanımlanır. Misafir müşteri özel takip koduyla teklif bilgilerini görür; giriş yapmış müşteri kendi teklifinin son sürümünü kabul veya reddeder. Yapılandırılmış teklif kabul edilmeden sipariş oluşturulamaz. Önceden kaydedilmiş ve tutar içermeyen eski taleplerin mevcut akışı korunur.
- Teklifler özel hesap/izleme koduna bağlı; eski revizyon, başka müşteri veya tekrar kabul denemesi reddedilir. Üretimde posta ayarı yok diye doğrulama zorunluluğu kalkmaz. Özel yönetim alanları no-store/noindex ve CSP ile korunur. Yönetim API şeması kapalı, kamuya açık ayarlar izin listeli.
- Veritabanı değişikliği yalnızca yeni b2b_offers tablosu ekler. Canlı veritabanını kullanmadan önce mevcut yedeği kontrol edin. Mevcut talepleri silmez veya yeniden yazmaz.
- Yerel test: admin klasöründe `python -m unittest -v test_b2b test_portal test_offers`. PostgreSQL ve gerçek Chromium entegrasyonu GitHub Actions üzerinde çalışır; e-posta taşıması taklit edilir. Üretimde yapılandırılmış sağlayıcıyla gerçek posta teslimatı ayrıca doğrulanmalıdır.
- Render: toprak-grup-global (rubber-pro deposu) ve toprak-grup-admin (toprakgrupglobal deposu) main dalına bağlıdır. Onay öncesi main'e birleştirmeyin, deploy başlatmayın. İki geliştirme dalının b2b.html dosyaları aynı olmalıdır.
- Yayın için gerekli Brevo veya Gmail anahtarlarını sadece Render gizli Environment bölümünde saklayın. Canlıya geçmeden kayıt/doğrulama/şifre sıfırlama ve teklif-sipariş bildirimi gerçek bir test posta kutusunda doğrulanmalıdır.
