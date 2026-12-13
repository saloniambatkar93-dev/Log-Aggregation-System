# Example: send a single log with PowerShell's Invoke-RestMethod
$body = @{ service = "checkout-app"; level = "ERROR"; message = "Payment failed: card declined (status 402)" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/ingest" `
  -Headers @{ "X-API-Key" = "demo-api-key-change-me" } -ContentType "application/json" -Body $body
