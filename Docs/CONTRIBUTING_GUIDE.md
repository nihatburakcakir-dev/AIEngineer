KATKIDA BULUNMA ve DEPOLAMA KILAVUZU

1) Genel İlkeler
- Repoya büyük ikili dosya koymayın. Ağırlık yapan modeller, sanal ortamlar veya Unity dokümanları repoda bulunmamalıdır.
- Yerel yapılandırma dosyaları (ai_config.json vb.) kişisel olmalıdır ve örnek şablon (ai_config.example.json) repoda kalmalıdır.

2) Nasıl katkıda bulunulur
- Kod değişiklikleri için öncelikle bir branch oluşturun.
- Küçük değişiklikler için pull request açın; büyük değişiklikler için önceden tartışma başlatın.

3) Model ve Venv politikası
- Tools/ComfyUI/models/ ve Tools/ComfyUI/.venv/ klasörleri .gitignore'a eklendi.
- Model indirme ve kurulum adımları Docs/MODELS_AND_ENVIRONMENT.md içinde belirtilmiştir.

4) Testler ve CI
- GitHub Actions içinde python-tests workflow eklendi; testlerin yerel çalıştırılması için Python ortamı kurun (requirements.txt yoksa README'deki talimatları izleyin).

5) Git geçmişi temizliği (uyarı)
- Geçmişte büyük dosyalar commitlendiyse, git-filter-repo veya BFG kullanılabilir. Bu işlem uzak geçmişi yeniden yazacağı için ekip koordinasyonu şarttır.
