# Pentellia GitHub Sync Script
# Run this in PowerShell to push everything to your target repository

Write-Host "[*] Syncing Pentellia to GitHub..." -ForegroundColor Cyan

# 1. Add the remote if not exists
if (!(git remote | Select-String "target")) {
    git remote add target https://github.com/tanush122/caiencoderspro
}

# 2. Stage all files (Engine + Client + Docs)
git add .

# 3. Create a final production commit
$msg = "feat: complete Pentellia Shell Agent integration (Phases 1-7)"
git commit -m $msg

# 4. Push to the main branch of your repo
Write-Host "[*] Pushing to https://github.com/tanush122/caiencoderspro ..." -ForegroundColor Yellow
git push target ralph-loop-se8o:main -f

Write-Host "[+] Push complete! Visit your repository to see the results." -ForegroundColor Green
