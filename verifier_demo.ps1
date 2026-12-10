# Verifie que tout est pret pour la demonstration, SANS modifier la base.
# Usage : .\verifier_demo.ps1          (port 8001 par defaut)
#         .\verifier_demo.ps1 -Port 8002

param(
    [int]$Port = 8001
)

Set-Location -Path $PSScriptRoot

$checks = @()
function Add-Check([string]$nom, [bool]$ok, [string]$detail) {
    $script:checks += [pscustomobject]@{
        Controle = $nom
        Resultat = $(if ($ok) { "OK" } else { "ECHEC" })
        Detail   = $detail
    }
}

# 1) Environnement virtuel
$python = ".\.venv\Scripts\python.exe"
$hasVenv = Test-Path $python
Add-Check "Environnement .venv" $hasVenv $(if ($hasVenv) { "present" } else { "absent : cree-le avec python -m venv .venv" })

# 2) Tests automatiques
if ($hasVenv) {
    $sortie = (& $python -m pytest -q 2>&1 | Out-String)
    $ok = $sortie -match "8 passed"
    $ligne = ($sortie -split "`n" | Where-Object { $_ -match "passed|failed|error" } | Select-Object -Last 1)
    Add-Check "Tests pytest" $ok $ligne.Trim()
}

# 3) Serveur
$base = "http://127.0.0.1:$Port"
$serverOk = $false
try {
    Invoke-RestMethod -Uri "$base/" -TimeoutSec 3 | Out-Null
    $serverOk = $true
    Add-Check "Serveur port $Port" $true $base
} catch {
    Add-Check "Serveur port $Port" $false "ne repond pas : lance .\lancer_demo.ps1 -Port $Port"
}

# 4) Connexion Ariane
$token = $null
if ($serverOk) {
    try {
        $login = Invoke-RestMethod -Method Post -Uri "$base/custom/login" `
            -ContentType "application/x-www-form-urlencoded" `
            -Body @{ username = "ariane@example.com"; password = "secret123" } -TimeoutSec 5
        $token = $login.access_token
        Add-Check "Connexion Ariane" $true "token recu (valable 60 min)"
    } catch {
        Add-Check "Connexion Ariane" $false "echec : lance .\lancer_demo.ps1 -Reset"
    }
}

# 5) Comptes et etat pour la demo
if ($token) {
    $headers = @{ Authorization = "Bearer $token" }
    $accounts = @((Invoke-RestMethod -Method Get -Uri "$base/accounts/all" -Headers $headers).data)
    Add-Check "Comptes d'Ariane" ($accounts.Count -ge 3) "$($accounts.Count) compte(s)"

    Write-Host ""
    Write-Host "Comptes :" -ForegroundColor Cyan
    foreach ($a in $accounts) {
        Write-Host ("   id={0}  {1,-8}  {2} {3}" -f $a.account_id, $a.account_type, $a.balance, $a.devise)
    }
    Write-Host ""

    $courant = @($accounts | Where-Object { $_.account_type -eq "checking" -and $_.devise -eq "XOF" })[0]
    $epargne = @($accounts | Where-Object { $_.account_type -eq "savings" -and $_.devise -eq "XOF" })[0]
    $euro    = @($accounts | Where-Object { $_.account_type -eq "savings" -and $_.devise -eq "EUR" })[0]

    $okPlafond = ($courant -ne $null) -and ([double]$courant.balance -ge 190000)
    Add-Check "Test du plafond possible" $okPlafond $(if ($courant) { "solde courant = $($courant.balance) (il faut >= 190000, quota du jour = 0)" } else { "aucun compte courant XOF" })

    $okMinimum = ($epargne -ne $null) -and ([double]$epargne.balance -ge 6000)
    Add-Check "Test du solde minimum possible" $okMinimum $(if ($epargne) { "solde epargne XOF = $($epargne.balance) (il faut >= 6000)" } else { "aucune epargne XOF" })

    $okVirement = ($courant -ne $null) -and ($euro -ne $null) -and ([double]$courant.balance -ge 10000)
    Add-Check "Test du virement possible" $okVirement $(if ($courant -and $euro) { "courant XOF + epargne EUR presents" } else { "il faut un compte courant XOF et une epargne EUR" })
}

# 6) Journal
$log = ".\logs\wallet.log"
Add-Check "Fichier de journal" (Test-Path $log) $(if (Test-Path $log) { $log } else { "absent (cree au premier demarrage)" })

# Resultat
Write-Host ""
$checks | Format-Table -AutoSize

$echecs = @($checks | Where-Object { $_.Resultat -eq "ECHEC" })
Write-Host ""
if ($echecs.Count -eq 0) {
    Write-Host "TOUT EST PRET. Tu peux demarrer la demonstration." -ForegroundColor Green
    Write-Host "Swagger : $base/docs" -ForegroundColor Cyan
    exit 0
} else {
    Write-Host "$($echecs.Count) controle(s) en echec." -ForegroundColor Yellow
    Write-Host "La solution la plus simple : .\lancer_demo.ps1 -Reset" -ForegroundColor Yellow
    exit 1
}
