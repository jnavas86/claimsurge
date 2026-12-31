# Reads the text in frames of the footage or the finished video and looks for anything private: email addresses, web
# addresses, sign-in pages, tenant domains and the hosted address. Run with Windows PowerShell 5.1:
#   powershell -ExecutionPolicy Bypass -File check_frames.ps1 -Video <file or folder> [-Every 2]
# The hosted address is read from CLAIMSURGE_HOSTED_URL, when set, and is never printed.
param([Parameter(Mandatory)][string]$Video, [double]$Every = 2)
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($operation, $type) { $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation)); $task.Wait(); $task.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()

$patterns = [ordered]@{
    'email or @'      = '@'
    'web address'     = 'https?:|www\.|\.net\b|azurewebsites'
    'sign-in page'    = 'microsoftonline|Pick an account|Sign in to|Enter password|Stay signed in'
    'tenant domain'   = 'onmicrosoft'
}
$hosted = [Environment]::GetEnvironmentVariable('CLAIMSURGE_HOSTED_URL', 'User')
if ($hosted) { $patterns['hosted address'] = [regex]::Escape(([uri]$hosted).Host.Split('.')[0]) }

$files = if (Test-Path $Video -PathType Container) { Get-ChildItem $Video -Include *.webm, *.mp4 -Recurse } else { Get-Item $Video }
$frames = Join-Path $env:TEMP "claimsurge-frames-$([guid]::NewGuid().ToString('n'))"
$found = 0
try {
    foreach ($file in $files) {
        New-Item -ItemType Directory -Force $frames | Out-Null
        Remove-Item "$frames\*" -Force -ErrorAction SilentlyContinue
        ffmpeg -v error -i $file.FullName -vf "fps=1/$Every,scale='min(1920,iw)':-2" "$frames\%04d.png"
        $read = 0; $labelled = 0
        foreach ($image in Get-ChildItem $frames -Filter *.png | Sort-Object Name) {
            $source = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($image.FullName)) ([Windows.Storage.StorageFile])
            $stream = Await ($source.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
            $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
            $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
            $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
            $stream.Dispose()
            $read++
            if ($result.Text -match 'made.?up') { $labelled++ }
            foreach ($line in $result.Lines) {
                foreach ($name in $patterns.Keys) {
                    if ($line.Text -match $patterns[$name]) {
                        $second = ([int]$image.BaseName - 1) * $Every
                        $shown = if ($name -eq 'hosted address') { '(not printed)' } else { $line.Text }
                        Write-Output "  FOUND $name in $($file.Name) at about ${second}s: $shown"
                        $found++
                    }
                }
            }
        }
        Write-Output "$($file.Name): $read frames read, $labelled show the made-up-data label"
    }
} finally {
    Remove-Item $frames -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Output "Private details found: $found"
