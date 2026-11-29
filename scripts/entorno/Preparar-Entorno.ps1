#Requires -Version 7.4
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$RuntimeRoot,
    [ValidateRange(1024, 65535)]
    [int]$PgPort = 55432,
    [string]$ArchiveCache
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
. "$PSScriptRoot/Entorno-Local.ps1"
$context = Get-SgipContext -RuntimeRoot $RuntimeRoot -PgPort $PgPort

function Get-SgipArchive {
    param([string]$Name, [string]$Uri, [string]$Sha256)

    if ($ArchiveCache) {
        $archive = Join-Path $ArchiveCache $Name
    } else {
        $downloadDirectory = Join-Path $context.Runtime 'descargas'
        New-Item -ItemType Directory -Path $downloadDirectory -Force | Out-Null
        $archive = Join-Path $downloadDirectory $Name
        if (!(Test-Path -LiteralPath $archive -PathType Leaf)) {
            curl.exe --fail --location --silent --show-error --retry 2 --output "$archive.download" $Uri
            if ((Get-FileHash -LiteralPath "$archive.download" -Algorithm SHA256).Hash -ne $Sha256) {
                throw "La descarga de $Name no coincide con el SHA-256 esperado."
            }
            Move-Item -LiteralPath "$archive.download" -Destination $archive
        }
    }
    if (!(Test-Path -LiteralPath $archive -PathType Leaf)) {
        throw "El archivo $Name no está en ArchiveCache."
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $Sha256) {
        throw "$Name no coincide con el SHA-256 esperado."
    }
    Write-Host "SHA-256 verificado para $Name."
    return (Resolve-Path -LiteralPath $archive).Path
}

function Initialize-SgipPostgres {
    if ((Test-Path -LiteralPath $context.PgData) -or (Test-Path -LiteralPath $context.Passfile)) {
        throw 'RuntimeRoot contiene datos existentes o una inicialización parcial. Conserva esos archivos y usa un directorio nuevo.'
    }

    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $PgPort)
    try {
        $listener.Start()
    } catch {
        throw "El puerto $PgPort no está libre en loopback. Selecciona otro."
    } finally {
        $listener.Stop()
    }

    $privateDirectory = Split-Path -Parent $context.Passfile
    New-Item -ItemType Directory -Path $privateDirectory -Force | Out-Null
    $windowsUser = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    icacls.exe $privateDirectory /inheritance:r /grant:r "*${windowsUser}:(OI)(CI)F" | Out-Null
    $bootstrapPassword = Join-Path $privateDirectory 'initdb-password'
    $passwords = @{}
    foreach ($role in 'sgip_admin', 'sgip_app', 'sgip_qa') {
        $passwords[$role] = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    }
    $passwords['sgip_admin'] | Set-Content -LiteralPath $bootstrapPassword -Encoding ascii
    try {
        & "$($context.PgBin)/initdb.exe" -D $context.PgData -U sgip_admin -A scram-sha-256 --locale=C --encoding=UTF8 "--pwfile=$bootstrapPassword"
    } finally {
        Remove-Item -LiteralPath $bootstrapPassword -ErrorAction SilentlyContinue
    }
    $passEntries = foreach ($role in 'sgip_admin', 'sgip_app', 'sgip_qa') {
        "127.0.0.1:${PgPort}:*:${role}:$($passwords[$role])"
    }
    $passEntries | Set-Content -LiteralPath $context.Passfile -Encoding ascii
    @("listen_addresses = '127.0.0.1'", "port = $PgPort") |
        Add-Content -LiteralPath (Join-Path $context.PgData 'postgresql.conf') -Encoding ascii

    Start-SgipPostgres -Context $context
    $variables = Get-SgipPostgresEnvironment -Context $context
    $variables.SGIP_LOCAL_APP_PASSWORD = $passwords['sgip_app']
    $variables.SGIP_LOCAL_QA_PASSWORD = $passwords['sgip_qa']
    $previous = Set-SgipProcessEnvironment -Values $variables
    try {
        @'
\getenv app_password SGIP_LOCAL_APP_PASSWORD
\getenv qa_password SGIP_LOCAL_QA_PASSWORD
CREATE ROLE sgip_app LOGIN PASSWORD :'app_password';
CREATE ROLE sgip_qa LOGIN CREATEDB PASSWORD :'qa_password';
CREATE DATABASE sgip_dev OWNER sgip_app TEMPLATE template0;
'@ | & "$($context.PgBin)/psql.exe" -X -w -h 127.0.0.1 -p $PgPort -U sgip_admin -d postgres -v ON_ERROR_STOP=1 -f -
        $migration = Join-Path $context.Repo 'backend/migrations/001_ciudadanos.up.sql'
        & "$($context.PgBin)/psql.exe" -X -w -h 127.0.0.1 -p $PgPort -U sgip_app -d sgip_dev -v ON_ERROR_STOP=1 -f $migration
        @{ repo = $context.Repo; pgPort = $PgPort } | ConvertTo-Json |
            Set-Content -LiteralPath $context.Instance -Encoding utf8
    } finally {
        [void](Set-SgipProcessEnvironment -Values $previous)
        $variables.Clear()
        $passwords.Clear()
        if (!(Test-Path -LiteralPath $context.Instance -PathType Leaf)) {
            $PSNativeCommandUseErrorActionPreference = $false
            & "$($context.PgBin)/pg_ctl.exe" -D $context.PgData -m fast -w stop
        }
    }
}

git.exe --version
$nodeVersion = (node.exe --version).TrimStart('v')
if ($nodeVersion -notmatch '^24\.\d+\.\d+$' -or ([version]$nodeVersion) -lt ([version]'24.3.0')) {
    throw 'Instala Node.js 24.3.0 o posterior de la línea 24 LTS antes de continuar.'
}
"Node.js $nodeVersion"
npm.cmd --version
if (Test-Path -LiteralPath $context.Instance -PathType Leaf) {
    Assert-SgipInstance -Context $context
}
New-Item -ItemType Directory -Path $context.Runtime -Force | Out-Null

$pythonRoot = Join-Path $context.Runtime 'python-3.13.17'
$python = Join-Path $pythonRoot 'tools/python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    $archive = Get-SgipArchive -Name 'python-3.13.17.zip' `
        -Uri 'https://api.nuget.org/v3-flatcontainer/python/3.13.17/python.3.13.17.nupkg' `
        -Sha256 'DCE409744B088F94C6E37BA41F8100C384C27E029E843237364C602D30D475E5'
    Expand-Archive -LiteralPath $archive -DestinationPath $pythonRoot
}
& $python --version

if (!(Test-Path -LiteralPath "$($context.PgBin)/postgres.exe" -PathType Leaf)) {
    $archive = Get-SgipArchive -Name 'postgresql-16.16-2-windows-x64-binaries.zip' `
        -Uri 'https://get.enterprisedb.com/postgresql/postgresql-16.16-2-windows-x64-binaries.zip' `
        -Sha256 'ADD1DE261B150E6923266ABEE293F05050795E73F5356158AEE4221A2170C073'
    Expand-Archive -LiteralPath $archive -DestinationPath (Join-Path $context.Runtime 'postgresql-16.16')
}
& "$($context.PgBin)/postgres.exe" --version

$venv = Join-Path $context.Repo 'backend/.venv'
if (!(Test-Path -LiteralPath $context.VenvPython -PathType Leaf)) {
    if (Test-Path -LiteralPath $venv) {
        throw 'backend/.venv existe pero falta su ejecutable. Conserva la instalación y usa un checkout limpio.'
    }
    & $python -m venv $venv
}
$basePython = & $context.VenvPython -c 'import sys; print(sys._base_executable)'
if ($basePython -ne $python) {
    throw 'backend/.venv usa otro intérprete. Conserva esa instalación y usa un checkout limpio.'
}
& $context.VenvPython -m pip install --index-url https://pypi.org/simple -r (Join-Path $context.Repo 'backend/requirements.txt')
& $context.VenvPython -m pip check
foreach ($client in 'web', 'mobile') {
    npm.cmd --prefix (Join-Path $context.Repo $client) ci --registry=https://registry.npmjs.org --no-audit --no-fund
}

if (Test-Path -LiteralPath $context.Instance -PathType Leaf) {
    Start-SgipPostgres -Context $context
} else {
    Initialize-SgipPostgres
}
"Entorno local listo en 127.0.0.1:$PgPort."
