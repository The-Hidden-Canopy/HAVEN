[CmdletBinding()]
param(
    [string]$OutputDirectory = "",
    [string]$PythonHome = "",
    [Parameter(Mandatory = $true)][string]$SourceCommit,
    [switch]$SourceCheckOnly,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

# Require an explicitly reviewed full Git SHA and ensure dirty application
# inputs are not silently omitted or shipped. Only the pinned Git tree is
# extracted; ignored build artifacts never become compiler/source inputs.
if ($SourceCommit -notmatch '^[0-9a-fA-F]{40}$') { throw "SourceCommit must be a complete reviewed Git commit SHA." }
$SourceCommit = $SourceCommit.ToLowerInvariant()
$git = Get-Command git -ErrorAction Stop
$head = (& $git.Source -C $repoRoot rev-parse HEAD | Select-Object -Last 1)
if ($LASTEXITCODE -ne 0 -or $head -cne $SourceCommit) { throw "Checked-out HEAD does not equal the reviewed SourceCommit." }
$sourcePaths = @("haven", "docs", "native", "scripts", "pyproject.toml", "README.md", "LICENSE", "OPEN_CANOPY_CONTRACT.md")
$dirty = @(& $git.Source -C $repoRoot status --porcelain=v1 --untracked-files=all -- @sourcePaths)
if ($LASTEXITCODE -ne 0) { throw "Cannot verify application source cleanliness." }
if ($dirty.Count -ne 0) { throw "Reviewed application source is dirty or contains untracked files; reconcile and review it before building." }
$tree = @(& $git.Source -C $repoRoot ls-tree -r $SourceCommit -- @sourcePaths)
if ($LASTEXITCODE -ne 0 -or $tree.Count -eq 0 -or ($tree | Where-Object { $_ -notmatch '^100(?:644|755) blob [0-9a-f]{40}\s' })) {
    throw "Reviewed source tree must contain ordinary tracked files only."
}
if ($SourceCheckOnly) { Write-Output "Reviewed source check passed: $SourceCommit"; return }

function Assert-PlainExistingChain([string]$Path) {
    $cursor = [IO.Path]::GetFullPath($Path)
    while (-not [string]::IsNullOrEmpty($cursor)) {
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -LiteralPath $cursor -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing an output path containing a reparse point." }
        }
        $parent = [IO.Path]::GetDirectoryName($cursor)
        if ($parent -eq $cursor) { break }
        $cursor = $parent
    }
}


if ([string]::IsNullOrWhiteSpace($OutputDirectory)) {
    $OutputDirectory = Join-Path $repoRoot "dist\HAVEN-private-win-x64"
}
$outputPath = [IO.Path]::GetFullPath($OutputDirectory)
$distRoot = [IO.Path]::GetFullPath((Join-Path $repoRoot "dist"))
$distRootWithSeparator = $distRoot.TrimEnd('\') + '\'
if ($outputPath.TrimEnd('\') -ieq $repoRoot.TrimEnd('\')) {
    throw "Refusing to use the repository root as a bundle destination."
}
if (-not $outputPath.StartsWith($distRootWithSeparator, [StringComparison]::OrdinalIgnoreCase)) {
    throw "The bundle destination must stay inside the repository's dist directory."
}

Assert-PlainExistingChain $outputPath
if (Test-Path -LiteralPath $outputPath) {
    if (-not $Force) {
        throw "Bundle destination already exists. Pass -Force only when replacing this exact generated directory: $outputPath"
    }
    Remove-Item -LiteralPath $outputPath -Recurse -Force
}
New-Item -ItemType Directory -Path $outputPath -Force | Out-Null
$sourceStage = Join-Path $distRoot (".haven-reviewed-source-" + [guid]::NewGuid().ToString("N"))
$sourceZip = Join-Path $distRoot (".haven-reviewed-source-" + [guid]::NewGuid().ToString("N") + ".zip")
Assert-PlainExistingChain $sourceStage
Assert-PlainExistingChain $sourceZip
try {
    & $git.Source -C $repoRoot archive --format=zip "--output=$sourceZip" $SourceCommit -- @sourcePaths
    if ($LASTEXITCODE -ne 0) { throw "Could not stage the reviewed source tree." }
    Expand-Archive -LiteralPath $sourceZip -DestinationPath $sourceStage


function Require-Path([string]$Path, [string]$Description, [ValidateSet("Leaf", "Container")][string]$PathType = "Leaf") {
    if (-not (Test-Path -LiteralPath $Path -PathType $PathType)) {
        throw "$Description is missing: $Path"
    }
}

function Require-File([string]$Path, [string]$Description) {
    Require-Path $Path $Description "Leaf"
}

function Invoke-Dotnet([string[]]$Arguments) {
    & $dotnet.Source @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "dotnet failed with exit code $LASTEXITCODE."
    }
}

function Copy-RelativeFile([string]$SourceRoot, [string]$RelativePath, [string]$DestinationRoot) {
    $source = Join-Path $SourceRoot $RelativePath
    Require-File $source "Required release input"
    $destination = Join-Path $DestinationRoot $RelativePath
    New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $source -Destination $destination -Force
}

function Remove-PythonCaches([string]$Root) {
    Get-ChildItem -LiteralPath $Root -Recurse -Directory -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -in @("__pycache__", "site-packages") } |
        Sort-Object FullName -Descending |
        Remove-Item -Recurse -Force
    Get-ChildItem -LiteralPath $Root -Recurse -File -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.Extension -in @(".pyc", ".pyo") } |
        Remove-Item -Force
}

function Copy-PythonRuntime([string]$SourceRoot, [string]$DestinationRoot) {
    New-Item -ItemType Directory -Path $DestinationRoot -Force | Out-Null
    foreach ($name in @("python.exe", "pythonw.exe")) {
        Copy-RelativeFile $SourceRoot $name $DestinationRoot
    }
    foreach ($directory in @("DLLs", "Lib")) {
        $source = Join-Path $SourceRoot $directory
        Require-Path $source "Python runtime directory" "Container"
        $destination = Join-Path $DestinationRoot $directory
        New-Item -ItemType Directory -Path $destination -Force | Out-Null
        if ($directory -eq "Lib") {
            Get-ChildItem -LiteralPath $source -Force |
                Where-Object { $_.Name -notin @("site-packages", "test", "tests") } |
                Copy-Item -Destination $destination -Recurse -Force
        }
        else {
            Copy-Item -Path (Join-Path $source "*") -Destination $destination -Recurse -Force
        }
    }

    $pythonDlls = @(Get-ChildItem -LiteralPath $SourceRoot -File -Filter "python*.dll" -Force)
    if ($pythonDlls.Count -eq 0) {
        throw "No Python runtime DLL was found in $SourceRoot"
    }
    $pythonDlls |
        ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $DestinationRoot -Force }
    Get-ChildItem -LiteralPath $SourceRoot -File -Force |
        Where-Object { $_.Name -match "^LICENSE" } |
        ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $DestinationRoot -Force }
    Remove-PythonCaches $DestinationRoot
}

function Copy-Documentation([string]$SourceRoot, [string]$DestinationRoot) {
    foreach ($file in Get-ChildItem -LiteralPath $SourceRoot -Recurse -File -Force) {
        $relative = $file.FullName.Substring($SourceRoot.Length).TrimStart('\')
        if ($relative -match '(?i)(^|\\)gap-closure-[^\\]+$') {
            continue
        }
        $destination = Join-Path $DestinationRoot $relative
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $destination -Force
    }
}

function Assert-PrivateBundleBoundary([string]$Root) {
    $forbiddenPath = '(?i)(\.codex-remote-attachments|gap-closure|credentials\.db|action_ledger\.db|claims\.db|haven\.json|\.env(?:\.|$)|\.pem$|\.key$|\.pfx$|\.sqlite(?:3)?$|\.db$|\.safetensors$|\.gguf$|\.onnx$|\.pt$|\.pth$|checkpoints?|kernels?)'
    $forbidden = Get-ChildItem -LiteralPath $Root -Recurse -Force | Where-Object { $_.FullName -match $forbiddenPath }
    if ($forbidden) {
        $names = ($forbidden | Select-Object -ExpandProperty FullName) -join "`n"
        throw "Private bundle boundary failed; forbidden material was copied:`n$names"
    }

    $textExtensions = @(".py", ".md", ".json", ".toml", ".txt", ".bat", ".vbs", ".csproj")
    $secretPattern = '(?i)-----BEGIN (?:RSA|EC|OPENSSH|PRIVATE) KEY-----|(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client_secret)\s*[:=]\s*["'']\s*[^"'']{8,}'
    foreach ($file in Get-ChildItem -LiteralPath $Root -Recurse -File -Force |
        Where-Object { $_.Extension -in $textExtensions }) {
        $content = Get-Content -LiteralPath $file.FullName -Raw -ErrorAction Stop
        if ($content -match $secretPattern) {
            throw "Private bundle boundary failed; secret-shaped text was copied: $($file.FullName)"
        }
    }
}

$dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
if ($null -eq $dotnet) {
    throw "The .NET 8 SDK is required to build the private Windows bundle."
}

if ([string]::IsNullOrWhiteSpace($PythonHome)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    $pythonArguments = @()
    if ($null -eq $pythonCommand) {
        $pythonCommand = Get-Command py -ErrorAction SilentlyContinue
        $pythonArguments = @("-3")
    }
    if ($null -eq $pythonCommand) {
        throw "Python 3.11+ is required to build the private Windows bundle."
    }
    $PythonHome = (& $pythonCommand.Source @pythonArguments -c "import sys; print(sys.base_prefix)" | Select-Object -Last 1).Trim()
}
$pythonRoot = (Resolve-Path $PythonHome).Path
Require-File (Join-Path $pythonRoot "pythonw.exe") "Windowless Python runtime"
Require-File (Join-Path $pythonRoot "python.exe") "Python runtime"
Require-Path (Join-Path $pythonRoot "Lib") "Python standard library" "Container"
Require-Path (Join-Path $pythonRoot "DLLs") "Python extension library directory" "Container"

if ([string]::IsNullOrWhiteSpace($env:DOTNET_CLI_HOME)) {
    $env:DOTNET_CLI_HOME = Join-Path $repoRoot ".dotnet-cli"
}
$env:DOTNET_CLI_TELEMETRY_OPTOUT = "1"

$nativePublish = Join-Path $outputPath ".staging-native"
$launcherPublish = Join-Path $outputPath ".staging-launcher"
$xamlOutput = Join-Path $sourceStage "native\Haven.Desktop\obj\x64\Release\net8.0-windows10.0.19041.0"

Invoke-Dotnet @(
    "publish",
    (Join-Path $sourceStage "native\Haven.Desktop\Haven.Desktop.csproj"),
    "--configuration", "Release",
    "--runtime", "win-x64",
    "--self-contained", "true",
    "-p:Platform=x64",
    "-p:PublishProfile=",
    "-p:HavenPrivateIntegrationProps=",
    "-p:ImportDirectoryBuildProps=false",
    "-p:ImportDirectoryBuildTargets=false",
    "-p:PublishReadyToRun=false",
    "-p:PublishSingleFile=false",
    "-p:UseSharedCompilation=false",
    "-p:BuildInParallel=false",
    "-p:PublishDir=$nativePublish\",
    "-p:XamlGeneratedOutputPath=$xamlOutput\"
)
Require-File (Join-Path $nativePublish "Haven.Desktop.exe") "Published native client"

Invoke-Dotnet @(
    "publish",
    (Join-Path $sourceStage "native\Haven.Launcher\Haven.Launcher.csproj"),
    "--configuration", "Release",
    "--runtime", "win-x64",
    "--self-contained", "true",
    "-p:PublishDir=$launcherPublish\",
    "-p:PublishSingleFile=true",
    "-p:ImportDirectoryBuildProps=false",
    "-p:ImportDirectoryBuildTargets=false",
    "-p:IncludeNativeLibrariesForSelfExtract=true",
    "-p:PublishTrimmed=false"
)
$launcher = Join-Path $launcherPublish "Haven.Launcher.exe"
Require-File $launcher "Published private launcher"

$nativeDestination = Join-Path $outputPath "native"
New-Item -ItemType Directory -Path $nativeDestination -Force | Out-Null
Copy-Item -Path (Join-Path $nativePublish "*") -Destination $nativeDestination -Recurse -Force
Copy-Item -LiteralPath $launcher -Destination (Join-Path $outputPath "Haven.exe") -Force

Copy-PythonRuntime $pythonRoot (Join-Path $outputPath "runtime")
Copy-Item -LiteralPath (Join-Path $sourceStage "haven") -Destination (Join-Path $outputPath "haven") -Recurse -Force
Copy-RelativeFile $sourceStage "pyproject.toml" $outputPath
Copy-RelativeFile $sourceStage "README.md" $outputPath
Copy-RelativeFile $sourceStage "LICENSE" $outputPath
Copy-Item -LiteralPath (Join-Path $sourceStage "scripts\private-run-haven.bat") -Destination (Join-Path $outputPath "run-haven.bat") -Force
Copy-Item -LiteralPath (Join-Path $sourceStage "scripts\private-launcher.vbs") -Destination (Join-Path $outputPath "Haven.vbs") -Force
Copy-Documentation (Join-Path $sourceStage "docs") (Join-Path $outputPath "docs")

# Staging is an implementation detail, never a shipped or hashed bundle
# surface. Remove it before the final boundary scan and manifest creation.
Remove-Item -LiteralPath $nativePublish -Recurse -Force
Remove-Item -LiteralPath $launcherPublish -Recurse -Force
Remove-PythonCaches (Join-Path $outputPath "haven")
Assert-PrivateBundleBoundary $outputPath

$files = @(
    Get-ChildItem -LiteralPath $outputPath -Recurse -File -Force |
        Where-Object { $_.Name -ne "bundle-manifest.json" }
)
$manifest = [ordered]@{
    format = 1
    product = "HAVEN"
    architecture = "win-x64"
    source_commit = $SourceCommit
    generated_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    launcher = "Haven.exe"
    native_client = "native/Haven.Desktop.exe"
    private_boundary = "This bundle excludes household data, credentials, raw receipts, model weights, kernels, Hub runtime assets, and local machine identity."
    files = @(
        $files | ForEach-Object {
            $relative = $_.FullName.Substring($outputPath.Length).TrimStart('\').Replace('\', '/')
            [ordered]@{
                path = $relative
                bytes = $_.Length
                sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            }
        }
    )
}
$manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $outputPath "bundle-manifest.json") -Encoding UTF8

Write-Output "HAVEN private Windows bundle created: $outputPath"
Write-Output "Open Haven.exe or Haven.vbs. The Core uses the bundled pythonw runtime; household data stays in the user's HAVEN data directory."

} finally {
    if (Test-Path -LiteralPath $sourceStage) {
        Assert-PlainExistingChain $sourceStage
        Remove-Item -LiteralPath $sourceStage -Recurse -Force
    }
    if (Test-Path -LiteralPath $sourceZip) { Remove-Item -LiteralPath $sourceZip -Force }
}
