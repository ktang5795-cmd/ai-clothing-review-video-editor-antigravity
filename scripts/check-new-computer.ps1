param(
    [Parameter(Mandatory = $true)][string]$Sources,
    [Parameter(Mandatory = $true)][string]$TaskOutput,
    [string]$Python = 'python',
    [string]$Ffmpeg,
    [string]$Ffprobe
)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$doctorCode = 'import sys,runpy; sys.path.insert(0,sys.argv[1]); sys.argv=[sys.argv[0]]+sys.argv[2:]; runpy.run_module("backend.doctor",run_name="__main__")'
$doctorArgs = @('-c', $doctorCode, $repoRoot, '--sources', $Sources,
                '--task-output', $TaskOutput)
$localConfig = Join-Path $repoRoot 'config/runtime.local.json'
if (Test-Path -LiteralPath $localConfig -PathType Leaf) {
    $doctorArgs += @('--config', $localConfig)
}
if ($Ffmpeg) { $doctorArgs += @('--ffmpeg', $Ffmpeg) }
if ($Ffprobe) { $doctorArgs += @('--ffprobe', $Ffprobe) }

try {
    & $Python @doctorArgs
    $result = $LASTEXITCODE
} catch {
    Write-Error "Python 无法运行：$($_.Exception.Message)。请安装 Python 3.11+，或用 -Python 指定真实 python.exe；WindowsApps 商店别名不能代替安装。"
    exit 1
}
if ($result -ne 0) {
    Write-Error '基础环境检查未通过。根据上方 JSON 的 error 修正 Python、FFmpeg、原素材或结果目录，然后重跑。'
    exit 1
}
Write-Output '基础处理环境已通过；连续视觉审片仍须单独完成。'
