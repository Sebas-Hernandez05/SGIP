#Requires -Version 7.4
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$RuntimeRoot,
    [Parameter(Mandatory)]
    [ValidateSet('postgres', 'detener-postgres', 'api', 'web', 'movil', 'qa')]
    [string]$Componente,
    [ValidateRange(1024, 65535)]
    [int]$PgPort = 55432,
    [ValidateRange(1024, 65535)]
    [int]$ApiPort = 8000,
    [ValidateRange(1024, 65535)]
    [int]$WebPort = 5173,
    [ValidateRange(1024, 65535)]
    [int]$ExpoPort = 8081
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
. "$PSScriptRoot/Entorno-Local.ps1"
$context = Get-SgipContext -RuntimeRoot $RuntimeRoot -PgPort $PgPort
Assert-SgipInstance -Context $context

$apiUrl = "http://127.0.0.1:$ApiPort"
$pgVariables = Get-SgipPostgresEnvironment -Context $context
$variables = switch ($Componente) {
    'api' {
        $pgVariables + @{
            DATABASE_URL = "postgresql://sgip_app@127.0.0.1:$PgPort/sgip_dev"
            APP_ENV = 'development'
            CORS_ORIGINS = "http://127.0.0.1:$WebPort,http://localhost:$WebPort,http://127.0.0.1:$ExpoPort,http://localhost:$ExpoPort"
        }
    }
    'web' { @{ VITE_API_URL = $apiUrl } }
    'movil' { @{ EXPO_PUBLIC_API_URL = $apiUrl; EXPO_NO_TELEMETRY = '1' } }
    'qa' {
        $qaDb = 'sgip_qa_' + [guid]::NewGuid().ToString('N')
        $pgVariables + @{
            TEST_DATABASE_URL = "postgresql://sgip_qa@127.0.0.1:$PgPort/$qaDb"
        }
    }
    default { @{} }
}

$previous = Set-SgipProcessEnvironment -Values $variables

Push-Location $context.Repo
try {
    switch ($Componente) {
        'postgres' { Start-SgipPostgres -Context $context }
        'detener-postgres' { & "$($context.PgBin)/pg_ctl.exe" -D $context.PgData -m fast -w stop }
        'api' {
            Set-Location backend
            & $context.VenvPython -B -m uvicorn app.main:app --host 127.0.0.1 --port $ApiPort --reload
        }
        'web' { npm.cmd --prefix web run dev -- --host 127.0.0.1 --port $WebPort --strictPort }
        'movil' {
            Set-Location mobile
            node.exe --dns-result-order=ipv4first ./node_modules/expo/bin/cli start --web --localhost --port $ExpoPort
        }
        'qa' {
            $pgOptions = @('-h', '127.0.0.1', '-p', $PgPort, '-U', 'sgip_qa', '-w', '--maintenance-db=postgres')
            & "$($context.PgBin)/createdb.exe" @pgOptions --template=template0 $qaDb
            try {
                Set-Location backend
                & $context.VenvPython -B -m pytest -q -s
            } finally {
                & "$($context.PgBin)/dropdb.exe" @pgOptions $qaDb
                Write-Output "Base temporal eliminada: $qaDb"
            }
        }
    }
} finally {
    Pop-Location
    [void](Set-SgipProcessEnvironment -Values $previous)
}
