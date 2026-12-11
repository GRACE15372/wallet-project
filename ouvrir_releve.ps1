param(
    [int]$Compte = 2,
    [int]$Port = 8001,
    [switch]$SansNavigateur
)

$ErrorActionPreference = "Stop"
$base = "http://127.0.0.1:$Port"

try {
    $login = Invoke-RestMethod -Method Post -Uri "$base/custom/login" `
        -ContentType "application/x-www-form-urlencoded" `
        -Body @{ username = "ariane@example.com"; password = "secret123" } `
        -TimeoutSec 5
} catch {
    Write-Host "Serveur injoignable sur $base." -ForegroundColor Red
    Write-Host "Lance d'abord :  .\lancer_demo.ps1" -ForegroundColor Yellow
    exit 1
}

$url = "$base/accounts/$Compte/statement?token=$($login.access_token)"

Write-Host ""
Write-Host "Releve du compte $Compte :" -ForegroundColor Cyan
Write-Host $url
Write-Host ""

if (-not $SansNavigateur) {
    Start-Process $url
    Write-Host "Page ouverte dans le navigateur." -ForegroundColor Green
}
