# Genera trafico contra orders-service para que Prometheus, Jaeger y Grafana tengan datos.
# Uso (PowerShell):  .\tests\generar-trafico.ps1 -Base http://localhost:8002 -Veces 40
param(
  [string]$Base = "http://localhost:8002",
  [int]$Veces = 40
)
$espacios = "ESP001","ESP002","ESP003","ESP004","ESP005"
$nombres  = "Mile","Ana","Luis","Sofia","Carlos"
for ($i = 0; $i -lt $Veces; $i++) {
  $dia = (Get-Date).AddDays(1 + [math]::Floor($i / 5)).ToString("yyyy-MM-dd")
  $body = @{ space_id = $espacios[$i % 5]; date = $dia; start_hour = 8 + ($i % 4) * 3; hours = 2; name = $nombres[$i % 5] } | ConvertTo-Json
  try { Invoke-RestMethod -Method Post -Uri "$Base/orders" -ContentType "application/json" -Body $body | Out-Null } catch { Write-Host "POST /orders -> $($_.Exception.Response.StatusCode.value__)" }
  Invoke-RestMethod "$Base/orders" | Out-Null
  Invoke-RestMethod "$Base/spaces" | Out-Null
  Start-Sleep -Milliseconds 400
}
# Un par de errores a proposito (aparecen como 404 en las metricas)
try { Invoke-RestMethod -Method Post -Uri "$Base/orders" -ContentType "application/json" -Body '{"space_id":"ESP999","date":"2030-01-01","start_hour":9,"hours":1,"name":"x"}' } catch { Write-Host "404 esperado" }
Write-Host "Listo. Revisa $Base/metrics"
