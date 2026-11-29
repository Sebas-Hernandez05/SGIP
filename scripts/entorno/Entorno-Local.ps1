function Get-SgipContext {
    param([string]$RuntimeRoot, [int]$PgPort)

    if (-not [IO.Path]::IsPathFullyQualified($RuntimeRoot)) {
        throw 'RuntimeRoot debe ser una ruta absoluta.'
    }

    $repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
    $runtime = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($RuntimeRoot))
    $comparison = [StringComparison]::OrdinalIgnoreCase
    $separator = [IO.Path]::DirectorySeparatorChar
    if ($runtime -eq [IO.Path]::GetPathRoot($runtime) -or
        $runtime.Equals($repo, $comparison) -or
        $runtime.StartsWith("$repo$separator", $comparison) -or
        $repo.StartsWith("$runtime$separator", $comparison)) {
        throw 'RuntimeRoot debe ser un directorio dedicado fuera del repositorio.'
    }

    # Un enlace en un ancestro podría redirigir la escritura al repositorio.
    for ($directory = [IO.DirectoryInfo]::new($runtime); $directory; $directory = $directory.Parent) {
        if ($directory.Exists -and ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "RuntimeRoot no puede atravesar enlaces ni uniones: $($directory.FullName)"
        }
    }
    foreach ($name in 'privado', 'pgdata', 'python-3.13.17', 'postgresql-16.16', 'descargas') {
        $path = Join-Path $runtime $name
        if ((Test-Path -LiteralPath $path) -and ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "El directorio de entorno no puede ser un enlace: $path"
        }
    }

    [pscustomobject]@{
        Repo = $repo
        Runtime = $runtime
        PgPort = $PgPort
        PgBin = Join-Path $runtime 'postgresql-16.16/pgsql/bin'
        PgData = Join-Path $runtime 'pgdata'
        PgLog = Join-Path $runtime 'postgresql.log'
        Passfile = Join-Path $runtime 'privado/pgpass.conf'
        Instance = Join-Path $runtime 'sgip-local.json'
        VenvPython = Join-Path $repo 'backend/.venv/Scripts/python.exe'
    }
}

function Get-SgipPostgresEnvironment {
    param($Context)

    @{
        PGHOSTADDR = '127.0.0.1'
        PGPASSFILE = $Context.Passfile
        PGPASSWORD = $null
        PGOPTIONS = $null
        PGSERVICE = $null
        PGSERVICEFILE = $null
        PGSSLMODE = 'disable'
    }
}

function Set-SgipProcessEnvironment {
    param([hashtable]$Values)

    $previous = @{}
    foreach ($name in $Values.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name)
        if ($null -eq $Values[$name]) {
            Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($name, $Values[$name])
        }
    }
    return $previous
}

function Assert-SgipInstance {
    param($Context)

    if (!(Test-Path -LiteralPath $Context.Instance -PathType Leaf)) {
        throw 'Primero ejecuta Preparar-Entorno.ps1 para inicializar esta instancia local.'
    }
    $instance = Get-Content -LiteralPath $Context.Instance -Raw | ConvertFrom-Json
    if ($instance.repo -ne $Context.Repo -or $instance.pgPort -ne $Context.PgPort -or
        !(Test-Path -LiteralPath $Context.Passfile -PathType Leaf)) {
        throw 'El RuntimeRoot o PgPort no coincide con la instancia preparada para este checkout.'
    }
}

function Start-SgipPostgres {
    param($Context)

    $PSNativeCommandUseErrorActionPreference = $false
    & "$($Context.PgBin)/pg_ctl.exe" -D $Context.PgData status
    $status = $LASTEXITCODE
    $PSNativeCommandUseErrorActionPreference = $true
    switch ($status) {
        0 { return }
        3 { & "$($Context.PgBin)/pg_ctl.exe" -D $Context.PgData -l $Context.PgLog -w start }
        default { throw "No se pudo comprobar la instancia PostgreSQL local (código $status)." }
    }
}
