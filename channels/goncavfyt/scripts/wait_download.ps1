# Click "Transferir lote" in Flow, then run this to wait for the browser's
# ZIP in Downloads and move it into the channel inbox with the final name.
# The Orca browser always saves to C:\Users\Utilizador\Downloads (Preferences
# patch is ignored at runtime by Electron), so this is the reliable routing fix.
param(
    [Parameter(Mandatory=$true)][string]$Destination,
    [Parameter(Mandatory=$true)][string]$StartedAt,
    [string]$DownloadsDir = "C:\Users\Utilizador\Downloads",
    [string]$ChannelInbox = "C:\Users\Utilizador\Documents\Default Project\ytVideos\channels\goncavfyt\_downloads",
    [int]$TimeoutSec = 180
)
$started = [DateTimeOffset]::MinValue
if (-not [DateTimeOffset]::TryParse($StartedAt, [ref]$started) -or $StartedAt -notmatch '(Z|[+-]\d{2}:\d{2})$') {
    throw "StartedAt must be an ISO 8601 timestamp with a timezone offset"
}
$started = $started.ToUniversalTime()
$deadline = (Get-Date).AddSeconds($TimeoutSec)
while ((Get-Date) -lt $deadline) {
    $candidates = @(Get-ChildItem -LiteralPath $DownloadsDir -Filter 'transfer*.zip' -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTimeUtc -ge $started.UtcDateTime })
    if ($candidates.Count -gt 1) {
        throw "ambiguous qualifying transfer*.zip archives in ${DownloadsDir}: $($candidates.Count)"
    }
    if ($candidates.Count -eq 1) {
        $f = $candidates[0]
        $size = $f.Length
        Start-Sleep -Milliseconds 1500
        $f.Refresh()
        if (-not $f.Exists -or $f.Length -ne $size) { continue }
        if (Test-Path -LiteralPath $Destination) {
            throw "destination already exists; refusing to overwrite: $Destination"
        }
        New-Item -ItemType Directory -Force -Path (Split-Path $Destination) | Out-Null
        Move-Item -LiteralPath $f.FullName -Destination $Destination
        $hash = (Get-FileHash $Destination -Algorithm SHA256).Hash
        [PSCustomObject]@{ moved = $true; from = $f.FullName; to = $Destination; bytes = $size; sha256 = $hash } |
            ConvertTo-Json -Compress
        exit 0
    }
    Start-Sleep -Milliseconds 1500
}
[PSCustomObject]@{ moved = $false; error = "no qualifying transfer*.zip archive in $DownloadsDir within ${TimeoutSec}s" } | ConvertTo-Json -Compress
exit 1
