# Windows'un kendi yazi okuyucusu (OCR). Internet gerekmez, ek kurulum yoktur.
# Girdi: her satirinda bir resim yolu olan liste dosyasi.
# Cikti: her resim icin tek satirlik bir JSON yazi (okunamazsa bos yazi), ayni sirada.
param([Parameter(Mandatory = $true)][string]$Liste, [string]$Dil = 'tr')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]

# Windows'un "bitince haber ver" islemlerini beklemek icin kucuk yardimci.
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Wait-Islem($islem, $tur) {
    $gorev = $asTask.MakeGenericMethod($tur).Invoke($null, @($islem))
    $null = $gorev.Wait(-1)
    $gorev.Result
}

$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language $Dil))
if ($null -eq $motor) { $motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($null -eq $motor) { exit 3 }

foreach ($yol in Get-Content -LiteralPath $Liste -Encoding UTF8) {
    $metin = ''
    try {
        $dosya = Wait-Islem ([Windows.Storage.StorageFile]::GetFileFromPathAsync($yol)) ([Windows.Storage.StorageFile])
        $akis = Wait-Islem ($dosya.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        try {
            $cozucu = Wait-Islem ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($akis)) ([Windows.Graphics.Imaging.BitmapDecoder])
            $resim = Wait-Islem ($cozucu.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
            $sonuc = Wait-Islem ($motor.RecognizeAsync($resim)) ([Windows.Media.Ocr.OcrResult])
            $metin = ($sonuc.Lines | ForEach-Object { $_.Text }) -join "`n"
            $resim.Dispose()
        }
        finally { $akis.Dispose() }
    }
    catch { $metin = '' }
    ConvertTo-Json -Compress -InputObject ([string]$metin)
}
