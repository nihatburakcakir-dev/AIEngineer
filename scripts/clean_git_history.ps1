<#
PowerShell script: temiz git geçmişi planı (Çalıştırma RİSKİ VAR — önce okuyun)
Bu dosya sadece bir plan ve örnek komut içerir. Aşağıdaki adımları uygulamadan önce tüm geliştiricilerin yedeğini alın ve coordinate edin.
#>

# 1) Yerel yedek oluşturun
# git clone --mirror <repo> repo-mirror.git
# cd repo-mirror.git

# 2) BFG veya git-filter-repo kullanarak büyük dosyaları temizleyin
# Örnek (git-filter-repo):
# git filter-repo --invert-paths --paths Tools/ComfyUI/models --paths Tools/ComfyUI/.venv --force

# Örnek (BFG):
# bfg --delete-folders Tools/ComfyUI/models --delete-folders ".venv" --no-blob-protection

# 3) Temizlenmiş repo'yu uzak sunucuya zorla itme (force push) — Dikkat!
# git push --force

# 4) Tüm geliştiriciler uzak repoyu yeniden klonlasın
# 5) Yerel kopyalarda veya CI sistemlerinde gerekli asset/ model indirme talimatlarını güncelleyin

Write-Output "Bu script yalnızca bilgi amaçlıdır. Gerçek temizlik için planı okuyun ve ekip ile koordine edin."