param(
    [switch]$Help
)

if ($Help) {
    Write-Host "Usage: .\runapp.ps1"
    Write-Host "Starts the Stat-Sheet backend on http://localhost:8000 and frontend on http://localhost:5173."
    exit 0
}

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendPath = Join-Path $Root "backend"
$FrontendPath = Join-Path $Root "frontend"

$jobs = @()

function Stop-StatSheetJobs {
    if ($jobs.Count -eq 0) {
        return
    }

    Write-Host ""
    Write-Host "Stopping Stat-Sheet dev servers..."
    foreach ($job in $jobs) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
        Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    }
}

try {
    Write-Host "Starting Stat-Sheet backend and frontend..."
    Write-Host "Backend:  http://localhost:8000"
    Write-Host "Frontend: http://localhost:5173"
    Write-Host "Press Ctrl+C to stop both servers."
    Write-Host ""

    $backendJob = Start-Job -Name "stat-sheet-backend" -ScriptBlock {
        param($BackendPath)
        Set-Location $BackendPath
        python -m uvicorn app.main:app --reload --port 8000
    } -ArgumentList $BackendPath

    $frontendJob = Start-Job -Name "stat-sheet-frontend" -ScriptBlock {
        param($FrontendPath)
        Set-Location $FrontendPath
        npm run dev
    } -ArgumentList $FrontendPath

    $jobs = @($backendJob, $frontendJob)

    while ($true) {
        foreach ($job in $jobs) {
            # uvicorn/npm write INFO lines to stderr; don't treat that as fatal
            Receive-Job -Job $job -ErrorAction SilentlyContinue | ForEach-Object { $_ }
            if ($job.State -in @("Failed", "Stopped", "Completed")) {
                $jobErrors = @(Receive-Job -Job $job -ErrorAction SilentlyContinue 2>&1)
                $detail = if ($jobErrors) { ($jobErrors | Out-String).Trim() } else { $job.State }
                throw "$($job.Name) exited: $detail"
            }
        }
        Start-Sleep -Seconds 1
    }
}
finally {
    Stop-StatSheetJobs
}
