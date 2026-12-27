# resize-images.ps1 — 图片定尺压缩（Windows System.Drawing）
# 章节封面：按 2.35:1 居中裁切并定尺输出 900×383，不拉伸变形
# 正文配图：等比缩宽到 1080，JPEG 质量 85
# 默认预演（只报告不改动），-Apply 才写回
#
# 用法：
#   powershell -File resize-images.ps1 -Root "D:\path\to\公众号-XXXX"
#   powershell -File resize-images.ps1 -Root "..." -Apply

param(
  [Parameter(Mandatory = $true)][string]$Root,
  [switch]$Apply,
  [int]$Quality = 85
)

Add-Type -AssemblyName System.Drawing

$ErrorActionPreference = 'Stop'
$coverW = 900
$coverH = 383
$bodyW = 1080

function Resize-Cover {
  param([string]$Path)
  $img = [System.Drawing.Image]::FromFile($Path)
  try {
    $sw = $img.Width; $sh = $img.Height
    $targetRatio = $coverW / $coverH
    $srcRatio = $sw / $sh
    # 居中裁切到 2.35:1
    if ($srcRatio -gt $targetRatio) {
      $cropW = [int]($sh * $targetRatio); $cropH = $sh
      $x = [int](($sw - $cropW) / 2); $y = 0
    } else {
      $cropW = $sw; $cropH = [int]($sw / $targetRatio)
      $x = 0; $y = [int](($sh - $cropH) / 2)
    }
    $rect = New-Object System.Drawing.Rectangle($x, $y, $cropW, $cropH)
    $bmp = New-Object System.Drawing.Bitmap($coverW, $coverH)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.DrawImage($img, (New-Object System.Drawing.Rectangle(0, 0, $coverW, $coverH)), $rect, [System.Drawing.GraphicsUnit]::Pixel)
    $g.Dispose()
    return $bmp
  } finally { $img.Dispose() }
}

function Resize-Body {
  param([string]$Path)
  $img = [System.Drawing.Image]::FromFile($Path)
  try {
    if ($img.Width -le $bodyW) { return $null }  # 已达标无需处理
    $h = [int]($img.Height * $bodyW / $img.Width)
    $bmp = New-Object System.Drawing.Bitmap($bodyW, $h)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.DrawImage($img, 0, 0, $bodyW, $h)
    $g.Dispose()
    return $bmp
  } finally { $img.Dispose() }
}

function Save-Jpeg {
  param([System.Drawing.Bitmap]$Bmp, [string]$Path, [int]$Qual)
  $codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
  $ep = New-Object System.Drawing.Imaging.EncoderParameters(1)
  $ep.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter([System.Drawing.Imaging.Encoder]::Quality, [long]$Qual)
  $tmp = $Path + '.tmp'
  $Bmp.Save($tmp, $codec, $ep)
  $Bmp.Dispose()
  if ($Apply) {
    Move-Item -Force $tmp $Path
  } else {
    Remove-Item -Force $tmp
  }
}

$dirs = Get-ChildItem -Path $Root -Directory | Where-Object { $_.Name -match '^\d+$' } | Sort-Object Name
$checked = 0; $changed = 0; $alerts = 0

foreach ($d in $dirs) {
  Get-ChildItem -Path $d.FullName -File | Where-Object { $_.Extension -match '^\.(jpg|jpeg|png)$' } | ForEach-Object {
    $f = $_
    $checked++
    if ($f.Name -match '^00[-_]') {
      # 章节封面
      $bmp = Resize-Cover -Path $f.FullName
      $kb = [math]::Round((Get-Item $f.FullName).Length / 1KB, 0)
      if ($Apply) { Save-Jpeg -Bmp $bmp -Path $f.FullName -Qual $Quality }
      else { $bmp.Dispose() }
      $changed++
      Write-Host ("封面 {0}/{1} -> {2}x{3} | 原 {4}KB | {5}" -f $d.Name, $f.Name, $coverW, $coverH, $kb, $(if ($Apply) { '已写入' } else { '预演' }))
      # 硬校验：写入后尺寸必须等于 900×383
      if ($Apply) {
        $verify = [System.Drawing.Image]::FromFile($f.FullName)
        if ($verify.Width -ne $coverW -or $verify.Height -ne $coverH) {
          Write-Warning ("尺寸校验失败 {0}/{1}：实测 {2}x{3}" -f $d.Name, $f.Name, $verify.Width, $verify.Height)
          $alerts++
        }
        $verify.Dispose()
      }
    } else {
      # 正文配图
      $img = [System.Drawing.Image]::FromFile($f.FullName)
      $ow = $img.Width; $img.Dispose()
      if ($ow -gt $bodyW) {
        $bmp = Resize-Body -Path $f.FullName
        if ($bmp) {
          Save-Jpeg -Bmp $bmp -Path $f.FullName -Qual $Quality
          $changed++
          Write-Host ("配图 {0}/{1} -> {2}宽 | {3}" -f $d.Name, $f.Name, $bodyW, $(if ($Apply) { '已写入' } else { '预演' }))
        }
      }
    }
  }
}

Write-Host "`n检查 $checked 张 | 需处理 $changed 张 | 尺寸告警 $alerts | 模式 $(if ($Apply) {'已写入'} else {'预演，加 -Apply 生效'})"
if ($alerts -gt 0) { exit 2 }
