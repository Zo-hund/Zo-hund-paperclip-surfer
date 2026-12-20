# Runs a command at BelowNormal priority on 16 of the 32 threads, leaving the rest for the PC.
# It uses the CPU only; the GPU is not used by compiling.
param([Parameter(Mandatory=$true)][string]$Command)
$p = Start-Process -FilePath "pwsh" -ArgumentList "-NoProfile","-Command",$Command -PassThru -NoNewWindow
$p.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
$p.ProcessorAffinity = [IntPtr]0x0000FFFF
# Watch the ON_AIR flag: if a stream starts, pause by stopping the job; the next run resumes from the build cache.
while (-not $p.HasExited) {
  if (Test-Path "D:\AMX-Build\ON_AIR") { Stop-Process -Id $p.Id -Force; Write-Error "Went on air: build stopped, will resume next run."; exit 1 }
  Start-Sleep -Seconds 20
}
exit $p.ExitCode
