# Local Windows OCR worker (Windows.Media.Ocr.OcrEngine).
# Reads either "CAPTURE" (captures the screen under the mouse cursor) or an image path from stdin,
# runs local Traditional Chinese OCR, deletes any temporary screenshot immediately, and writes JSON to stdout.
$ErrorActionPreference = 'Stop'
$out = New-Object System.IO.StreamWriter([Console]::OpenStandardOutput(), (New-Object System.Text.UTF8Encoding($false)))
$out.AutoFlush = $true
$in = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), (New-Object System.Text.UTF8Encoding($false)))

function Say($o) { $out.WriteLine((ConvertTo-Json $o -Compress -Depth 5)) }

try {
  Add-Type -AssemblyName System.Drawing
  Add-Type -AssemblyName System.Windows.Forms
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
  $null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType = WindowsRuntime]
  $null = [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType = WindowsRuntime]
  $null = [Windows.Media.Ocr.OcrResult, Windows.Media.Ocr, ContentType = WindowsRuntime]
  $null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]

  $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
  })[0]
  function Await($op, $type) {
    $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
    $null = $t.Wait(15000)
    $t.Result
  }

  $all = @([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag })
  $tag = @($all | Where-Object { $_ -match '^zh-(Hant|TW|HK)' }) + @($all | Where-Object { $_ -match '^zh' }) | Select-Object -First 1
  if (-not $tag) {
    Say @{ ready = $false; why = 'no chinese'; have = ($all -join ',') }
    exit 0
  }
  $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language($tag)))
  Say @{ ready = $true; lang = $tag; max = [int][Windows.Media.Ocr.OcrEngine]::MaxImageDimension }
} catch {
  Say @{ ready = $false; why = [string]$_.Exception.Message }
  exit 0
}

function Capture-CursorScreen([string]$destPath) {
  $pt = [System.Windows.Forms.Cursor]::Position
  $scr = [System.Windows.Forms.Screen]::FromPoint($pt)
  $b = $scr.Bounds
  $bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  try {
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $maxDim = [Math]::Max($b.Width, $b.Height)
    $scale = [Math]::Min(1.5, 3800.0 / [Math]::Max(1, $maxDim))
    if ($scale -gt 1.05) {
      $nw = [int][Math]::Round($b.Width * $scale)
      $nh = [int][Math]::Round($b.Height * $scale)
      $scaled = New-Object System.Drawing.Bitmap($nw, $nh)
      $sg = [System.Drawing.Graphics]::FromImage($scaled)
      try {
        $sg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $sg.DrawImage($bmp, 0, 0, $nw, $nh)
        $scaled.Save($destPath, [System.Drawing.Imaging.ImageFormat]::Png)
      } finally {
        $sg.Dispose()
        $scaled.Dispose()
      }
    } else {
      $bmp.Save($destPath, [System.Drawing.Imaging.ImageFormat]::Png)
    }
  } finally {
    $g.Dispose()
    $bmp.Dispose()
  }
}

while ($null -ne ($cmd = $in.ReadLine())) {
  $cmd = $cmd.Trim()
  if (-not $cmd) { continue }
  $tmp = $null
  $st = $null
  $sb = $null
  try {
    if ($cmd -eq 'CAPTURE') {
      $tmp = [System.IO.Path]::Combine([System.IO.Path]::GetTempPath(), "poe2price-ocr-$([Guid]::NewGuid().ToString('N')).png")
      Capture-CursorScreen $tmp
      $imgPath = $tmp
    } else {
      $imgPath = $cmd
    }
    $f = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($imgPath)) ([Windows.Storage.StorageFile])
    $st = Await ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $d = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $sb = Await ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $r = Await ($eng.RecognizeAsync($sb)) ([Windows.Media.Ocr.OcrResult])

    $rows = New-Object System.Collections.ArrayList
    foreach ($line in $r.Lines) {
      $words = New-Object System.Collections.ArrayList
      foreach ($one in $line.Words) {
        $q = $one.BoundingRect
        $null = $words.Add(@([string]$one.Text, [int]$q.X, [int]$q.Y, [int]$q.Width, [int]$q.Height))
      }
      $null = $rows.Add(@{ w = $words })
    }
    Say @{ ok = $true; lines = $rows }
  } catch {
    Say @{ ok = $false; why = [string]$_.Exception.Message }
  } finally {
    if ($sb) { $sb.Dispose(); $sb = $null }
    $d = $null
    $f = $null
    if ($st) { $st.Dispose(); $st = $null }
    if ($tmp -and (Test-Path $tmp)) {
      try { Remove-Item -Force $tmp } catch {}
    }
    [GC]::Collect()
  }
}
