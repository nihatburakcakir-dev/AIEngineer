Yerel testlerin çalıştırılması

Önkoşullar
- Python 3.10 veya 3.11 yüklü olmalıdır ve python komutu PATH'te olmalı.
- (Tercihen) Sanal bir ortam oluşturun: python -m venv .venv && .\.venv\Scripts\Activate
- requirements.txt varsa: pip install -r requirements.txt

Testleri çalıştırma
- pytest kurun: pip install pytest
- Testleri çalıştırın: pytest -q

PowerShell script (çalıştırma politikası)
- scripts\run_tests.ps1 PowerShell execution policy nedeniyle bazı makinelerde çalıştırılamayabilir. Eğer betik çalışmazsa iki seçenek vardır:
  1) Geçici olarak execution policy'i atlayarak betiği çalıştırmak (tavsiye edilir, yalnızca bu oturum için):
     powershell -ExecutionPolicy Bypass -File .\\scripts\\run_tests.ps1
  2) Ya da PowerShell penceresinde şu komutu kullanarak oturum bazında policy'i ayarlayın:
     Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
     sonra .\\scripts\\run_tests.ps1 çalıştırın.

Alternatif: py launcher
- Windows'ta python komutu yoksa "py" launcher olabilir. Aşağıdaki komutla testleri çalıştırabilirsiniz:
  py -3 -m pytest -q

Notlar
- Büyük modeller veya ComfyUI gibi bağımlılıklar yerel testleri gerektirmez; CI workflow'unda modeller indirilmeden testler çalıştırılacak şekilde yapılandırıldı.
- Eğer python sisteminizde yoksa, scripts\run_tests.ps1 betiği mevcut ortamda python olup olmadığını kontrol eder ve testleri çalıştırırsa size bilgi verir.
