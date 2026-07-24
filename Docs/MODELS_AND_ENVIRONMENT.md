MODEL AĞIRLIKLARI, ORTAM VE GİT YÖNETİMİ

Amaç
- Bu doküman, büyük model ağırlıklı dosyaların (ör. .safetensors), sanal ortamların ve Unity dokümanlarının repoda nasıl yönetileceği konusunda rehberlik verir.

Özet (neden önemli)
- Depoda çok büyük ikili dosyalar bulunuyor (ör. Tools/ComfyUI/models/*.safetensors). Bu dosyalar repoyu şişirir ve git pack dosyalarına neden olur.
- Büyük modeller repo dışında saklanmalı; repoya yalnızca yükleme/install talimatları ve küçük manifest dosyaları konmalıdır.

Kılavuz
1) Model dosyalarını repoya koymayın
   - model.safetensors gibi dosyaları repo-kökü/Tools/ComfyUI/models/ altına fiziksel olarak kopyalayabilirsiniz, ancak bu klasörü .gitignore'a ekleyip git tarafından izlenmemesini sağlayın.
   - Büyük modelleri paylaşılan bir depoya (S3, GCS, artifactory, dosya sunucusu) yükleyin ve README içinde indirme talimatı verin.

2) ai_config.json
   - ai_config.json yerel makineye özgü ayarlar içerir (mutlak yollar, endpointler, API anahtarları). Bu dosya repoda izlenmemelidir.
   - ai_config.example.json şablonunu kullanarak kullanıcılara ayarlarını nasıl oluşturacaklarını gösterin.

3) Unity dokümantasyonu ve tmp dosyaları
   - Documents/Unity/UnityDocumentation/ yaklaşık 1+ GB veri içeriyor; bu klasörü de .gitignore'a ekleyin.
   - tmp/*.unitypackage gibi geçici çıktılar da izlenmemeli.

4) Git geçmişinde zaten commitlenmiş büyük dosyalar
   - Eğer büyük dosyalar daha önce commitlendiyse, .git/objects/pack içinde pack dosyaları oluşur.
   - Geçmiş temizliği (BFG veya git-filter-repo) ile bu nesneler geçmişten silinebilir — ancak bu işlem geçmişi yeniden yazar ve uzak repoya force-push gerektirir. Aşağıda bir plan dosyası ve script örneği hazırlandı; lütfen ekip koordinasyonuyla uygulayın.

Ek: Hızlı talimat
- Lokal: ai_config.example.json dosyasını temel alarak ai_config.json oluşturun ve benimsenmiş S3 yolundan modelleri indirin.
- CI: Test workflow (.github/workflows/python-tests.yml) eklendi; CI ortamı modelleri indirmeden testleri çalıştıracak (model gerektiren entegrasyonlar atlanmalı veya mocklanmalı).

İletişim
- Herhangi bir değişiklik yapmadan önce ekip lideri ile koordine edin. Git geçmişini temizleme adımlarını uygulamadan önce tüm geliştiricilerin bilgilendirilmesi zorunludur.
