Yerel testlerin çalıştırılması

Önkoşullar
- Python 3.10 veya 3.11 yüklü olmalıdır ve python komutu PATH'te olmalı.
- (Tercihen) Sanal bir ortam oluşturun: python -m venv .venv && .\.venv\Scripts\Activate
- requirements.txt varsa: pip install -r requirements.txt

Testleri çalıştırma
- pytest kurun: pip install pytest
- Testleri çalıştırın: pytest -q

Notlar
- Büyük modeller veya ComfyUI gibi bağımlılıklar yerel testleri gerektirmez; CI workflow'unda modeller indirilmeden testler çalıştırılacak şekilde yapılandırıldı.
- Eğer python sisteminizde yoksa, scripts\run_tests.ps1 betiği mevcut ortamda python olup olmadığını kontrol eder ve testleri çalıştırırsa size bilgi verir.
