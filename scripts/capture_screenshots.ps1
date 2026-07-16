param(
    [string]$Pythonw = ".\.venv\Scripts\pythonw.exe"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class WindowCapture {
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }
    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr handle, out RECT rectangle);
    [DllImport("user32.dll")]
    public static extern bool PrintWindow(IntPtr handle, IntPtr deviceContext, uint flags);
}
"@

function Save-CrawlerScreenshot {
    param(
        [ValidateSet("dark", "light")]
        [string]$Theme,
        [string]$Destination
    )

    $env:NINJA_CRAWLER_THEME = $Theme
    $env:DEFAULT_BASE_URL = "https://example.com"
    $env:OUTPUT_DIR = "data/demo"
    $env:PDF_OUTPUT_DIR = "pdf/demo"
    $startedAt = Get-Date
    $launcher = Start-Process $Pythonw -ArgumentList "app.py" -WorkingDirectory $PWD -PassThru
    $windowProcess = $null

    try {
        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            Start-Sleep -Milliseconds 200
            $windowProcess = Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object {
                $_.StartTime -ge $startedAt.AddSeconds(-1) -and
                $_.MainWindowTitle -eq "Ninja Crawler · NinjaSoft"
            } | Select-Object -First 1
            if ($windowProcess) { break }
        }
        if (-not $windowProcess) {
            throw "A janela do tema $Theme não foi encontrada."
        }

        Start-Sleep -Milliseconds 600
        $rectangle = New-Object WindowCapture+RECT
        [WindowCapture]::GetWindowRect(
            $windowProcess.MainWindowHandle,
            [ref]$rectangle
        ) | Out-Null
        $width = $rectangle.Right - $rectangle.Left
        $height = $rectangle.Bottom - $rectangle.Top
        $bitmap = New-Object System.Drawing.Bitmap($width, $height)
        $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
        $deviceContext = $graphics.GetHdc()

        try {
            $captured = [WindowCapture]::PrintWindow(
                $windowProcess.MainWindowHandle,
                $deviceContext,
                2
            )
            if (-not $captured) {
                throw "O Windows não conseguiu capturar o tema $Theme."
            }
        }
        finally {
            $graphics.ReleaseHdc($deviceContext)
        }

        $path = Join-Path $PWD $Destination
        $bitmap.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
        $graphics.Dispose()
        $bitmap.Dispose()
        Get-Item $path | Select-Object Name, Length
    }
    finally {
        if ($windowProcess) {
            Stop-Process -Id $windowProcess.Id -Force -ErrorAction SilentlyContinue
        }
        Stop-Process -Id $launcher.Id -Force -ErrorAction SilentlyContinue
    }
}

Save-CrawlerScreenshot "dark" "docs\assets\ninja-crawler-escuro.png"
Save-CrawlerScreenshot "light" "docs\assets\ninja-crawler-claro.png"
