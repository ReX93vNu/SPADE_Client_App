# SPADE Risk 2 Evidence Helper - Trigger HTTPS/TLS Traffic for Wireshark Capture
$ErrorActionPreference = "Stop"
$HostName = "spade-backend-ziuf.onrender.com"
$Url = "https://$HostName/api/test-records/"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " SPADE TLS / HTTPS Traffic Generator for Wireshark Evidence" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

$ips = [System.Net.Dns]::GetHostAddresses($HostName) | Where-Object { $_.AddressFamily -eq 'InterNetwork' } | ForEach-Object { $_.IPAddressToString }
$ipFilter = ($ips | ForEach-Object { "ip.addr == $_" }) -join " or "

Write-Host "`n1. Open Wireshark and start capturing on your active Wi-Fi/Ethernet adapter." -ForegroundColor Yellow
Write-Host "2. Copy one of these Wireshark Display Filters:" -ForegroundColor Yellow
Write-Host "   Best (shows TLS handshake + encrypted packets):" -ForegroundColor Green
Write-Host "   tls and ($ipFilter)" -ForegroundColor White
Write-Host "`n   Handshake-only (shows SNI = $HostName):" -ForegroundColor Green
Write-Host "   tls.handshake.extensions_server_name contains `"onrender.com`"" -ForegroundColor White

Write-Host "`n3. Press ENTER once Wireshark is actively capturing..." -ForegroundColor Yellow
Read-Host

Write-Host "Sending HTTPS requests to $Url ..." -ForegroundColor Cyan
for ($i = 1; $i -le 3; $i++) {
    try {
        $resp = Invoke-WebRequest -Uri $Url -Method Get -UseBasicParsing -TimeoutSec 30
        Write-Host "  [$i/3] HTTP $($resp.StatusCode)" -ForegroundColor Green
    } catch {
        $code = $_.Exception.Response.StatusCode.value__
        Write-Host "  [$i/3] HTTP $code (Expected 401 Unauthorized over TLS/HTTPS)" -ForegroundColor Green
    }
    Start-Sleep -Milliseconds 600
}

Write-Host "`nDone! In Wireshark:" -ForegroundColor Cyan
Write-Host "  - Click Stop (red square)"
Write-Host "  - Paste the display filter above"
Write-Host "  - Expand 'Transport Layer Security' -> 'TLSv1.3 Record Layer' -> 'Handshake Protocol: Client Hello' -> 'Extension: server_name'"
Write-Host "  - Take your screenshot showing TLSv1.2/TLSv1.3 encrypted Application Data & SNI!"
