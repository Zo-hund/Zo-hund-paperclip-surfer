# Self-heal for the build stage: one clean retry of the package step after clearing intermediate cook data.
# A second failure stays failed and is reported for a human to look at.
if ($env:AMX_RETRIED -eq "1") { Write-Error "Already retried once; escalating."; exit 1 }
$env:AMX_RETRIED = "1"
Remove-Item -Recurse -Force (Join-Path (Split-Path $env:UPROJECT) "Saved\Cooked") -ErrorAction SilentlyContinue
& "$env:UE_ROOT\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project="$env:UPROJECT" -noP4 -server -serverplatform=Linux -noclient -build -cook -stage -pak -archive -archivedirectory="$env:OUT_DIR" -utf8output
exit $LASTEXITCODE
