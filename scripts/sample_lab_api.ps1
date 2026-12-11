param(
    [Parameter(Mandatory = $true)][int]$ApiProcessId,
    [Parameter(Mandatory = $true)][string]$RunDirectory
)

$samples = [System.Collections.Generic.List[object]]::new()
$deadline = [DateTime]::UtcNow.AddSeconds(175)
$latencyFile = Join-Path $RunDirectory 'latency.json'
while ([DateTime]::UtcNow -lt $deadline) {
    $process = Get-Process -Id $ApiProcessId -ErrorAction SilentlyContinue
    if ($null -eq $process -or $null -eq $process.CPU) { break }
    $samples.Add([pscustomobject]@{
        utc = [DateTime]::UtcNow.ToString('o')
        cpu_seconds = [double]$process.CPU
        working_set_bytes = [long]$process.WorkingSet64
    })
    if (Test-Path -LiteralPath $latencyFile) { break }
    Start-Sleep -Milliseconds 150
}
if ($samples.Count -gt 0) {
    ConvertTo-Json -InputObject ($samples.ToArray()) -Depth 3 |
        Set-Content -LiteralPath (Join-Path $RunDirectory 'api-process-samples.json') -Encoding utf8
}
