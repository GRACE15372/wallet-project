# Lance la demo du projet Wallet de facon fiable.
# Usage :
#   .\lancer_demo.ps1            -> garde la base existante
#   .\lancer_demo.ps1 -Reset     -> repart d'une base vide (recommande avant une soutenance)

param(
    [switch]$Reset,
    [int]$Port = 8001
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "ERREUR : .venv introuvable. Lance d'abord : python -m venv .venv" -ForegroundColor Red
    exit 1
}

# Un clone neuf n'a pas de .env (fichier local, non versionne) : on part du modele.
if (-not (Test-Path ".\.env") -and (Test-Path ".\.env.example")) {
    Copy-Item ".\.env.example" ".\.env"
    Write-Host ".env cree a partir de .env.example (mode demonstration)." -ForegroundColor Yellow
}

# 1) Arreter un ancien serveur qui occupe le port
$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    foreach ($procId in ($listener.OwningProcess | Sort-Object -Unique)) {
        try {
            Stop-Process -Id $procId -Force -ErrorAction Stop
            Write-Host "Ancien serveur arrete (PID $procId)." -ForegroundColor Yellow
        } catch {
            Write-Host "Impossible d'arreter le PID $procId (socket fantome). Change de port avec -Port." -ForegroundColor Red
        }
    }
    Start-Sleep -Seconds 2
}

# 2) Remise a zero optionnelle
if ($Reset) {
    Remove-Item .\wallet.db -Force -ErrorAction SilentlyContinue
    Remove-Item .\logs\wallet.log -Force -ErrorAction SilentlyContinue
    Write-Host "Base et journal remis a zero." -ForegroundColor Yellow
}

# 3) Demarrer le serveur dans une fenetre separee qui RESTE ouverte.
#    cmd /k : si uvicorn plante, la fenetre reste affichee avec l'erreur.
Start-Process -FilePath "cmd.exe" `
    -ArgumentList "/k", "`"$python`" -m uvicorn main:app --port $Port" `
    -WorkingDirectory $PSScriptRoot
Write-Host "Serveur lance dans une fenetre separee." -ForegroundColor Yellow
Write-Host "IMPORTANT : ne ferme pas cette fenetre, c'est elle qui fait tourner l'API." -ForegroundColor Yellow

# 4) Attendre que le serveur reponde
$base = "http://127.0.0.1:$Port"
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    try {
        Invoke-RestMethod -Uri "$base/" -TimeoutSec 2 | Out-Null
        $ok = $true
        break
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
if (-not $ok) {
    Write-Host "ERREUR : le serveur ne repond pas sur $base" -ForegroundColor Red
    exit 1
}
Write-Host "Serveur OK : $base" -ForegroundColor Green

# 5) Creer Ariane si besoin
$email = "ariane@example.com"
$password = "secret123"

try {
    Invoke-RestMethod -Method Post -Uri "$base/custom/register" `
        -ContentType "application/json" `
        -Body (@{ username = "Ariane"; email = $email; password = $password } | ConvertTo-Json) | Out-Null
    Write-Host "Ariane creee."
} catch {
    Write-Host "Ariane existe deja (inscription ignoree)."
}

# 6) Connexion
$login = Invoke-RestMethod -Method Post -Uri "$base/custom/login" `
    -ContentType "application/x-www-form-urlencoded" `
    -Body @{ username = $email; password = $password }
$token = $login.access_token
$headers = @{ Authorization = "Bearer $token" }
$userId = (Invoke-RestMethod -Method Get -Uri "$base/custom/me" -Headers $headers).data.user_id

# 7) Creer les 3 comptes si Ariane n'en a aucun
$accounts = @((Invoke-RestMethod -Method Get -Uri "$base/accounts/all" -Headers $headers).data)
if ($accounts.Count -eq 0) {
    function New-Compte($type, $solde, $devise) {
        $body = @{ user_id = $userId; account_type = $type; balance = $solde; devise = $devise } | ConvertTo-Json
        $r = Invoke-RestMethod -Method Post -Uri "$base/accounts/create" -Headers $headers -ContentType "application/json" -Body $body
        return $r.data.account_id
    }
    New-Compte "checking" 300000 "XOF" | Out-Null
    New-Compte "savings"       0 "EUR" | Out-Null
    New-Compte "savings"    10000 "XOF" | Out-Null
    $accounts = @((Invoke-RestMethod -Method Get -Uri "$base/accounts/all" -Headers $headers).data)
}

# 8) Afficher tout ce qu'il faut pour la demo
Write-Host ""
Write-Host "=== COMPTES D'ARIANE ===" -ForegroundColor Cyan
foreach ($a in $accounts) {
    Write-Host ("  id={0}  {1,-8}  {2} {3}" -f $a.account_id, $a.account_type, $a.balance, $a.devise)
}

$eur = @($accounts | Where-Object { $_.devise -eq "EUR" })[0]
Write-Host ""
Write-Host "Swagger  : $base/docs" -ForegroundColor Cyan
Write-Host "Token    : $token"
if ($eur) {
    Write-Host "Releve   : $base/accounts/$($eur.account_id)/statement?token=$token" -ForegroundColor Cyan
}
Write-Host ""
Write-Host "Tests    : .\.venv\Scripts\python.exe -m pytest -q" -ForegroundColor Cyan
Write-Host "Journal  : Get-Content .\logs\wallet.log -Wait -Tail 6" -ForegroundColor Cyan
