# Stops the build job if the studio is on air.
# The session operator (or the show controller) creates the ON_AIR flag when going live and deletes it after.
$flag = "D:\AMX-Build\ON_AIR"
if (Test-Path $flag) {
  Write-Error "On air: build skipped. Delete $flag after the stream to allow builds."
  exit 1
}
Write-Output "Off air: build allowed."
