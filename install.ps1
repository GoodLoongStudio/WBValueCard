# value-estimator 一键安装脚本 (Windows PowerShell)
# 默认安装技能 + Stop 钩子（每轮自动显示）
# 用法:
#   powershell -ExecutionPolicy Bypass -File install.ps1           # 装技能 + 配 Stop 钩子（默认）
#   powershell -ExecutionPolicy Bypass -File install.ps1 -NoHook   # 只装技能（手动触发）
param([switch]$NoHook)

$ErrorActionPreference = "Stop"
$withHook = -not $NoHook
$repo = "https://github.com/GoodLoongStudio/value-estimator.git"
$dest = Join-Path $env:USERPROFILE ".workbuddy\skills\value-estimator"

New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null

if (Test-Path (Join-Path $dest ".git")) {
    Write-Host "-> 技能目录已存在, 拉取更新..."
    git -C $dest pull --ff-only
} elseif (Test-Path $dest) {
    Write-Host "-> 目录已存在(非 git 仓库), 跳过克隆: $dest"
} else {
    Write-Host "-> 克隆技能到 $dest ..."
    git clone $repo $dest
}

if ($withHook) {
    $script = @'
import json, os, sys
dest = sys.argv[1]
cmd = 'python "%s/scripts/stop_hook.py"' % dest.replace('\\', '/')
for name in ('.workbuddy', '.codebuddy'):
    path = os.path.join(os.path.expanduser('~'), name, 'settings.json')
    if not os.path.isdir(os.path.dirname(path)):
        continue
    try:
        d = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
    except Exception:
        d = {}
    stop = d.setdefault('hooks', {}).setdefault('Stop', [])
    if any(h.get('command') == cmd for g in stop for h in g.get('hooks', [])):
        print('  %s: already exists, skipped' % path)
        continue
    stop.append({'hooks': [{'type': 'command', 'command': cmd, 'timeout': 30}]})
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print('  %s: Stop hook added' % path)
'@
    $tmp = Join-Path $env:TEMP "ve_install_hook.py"
    [System.IO.File]::WriteAllText($tmp, $script, (New-Object System.Text.UTF8Encoding($false)))
    python $tmp $dest
    Remove-Item $tmp -ErrorAction SilentlyContinue
    Write-Host "-> 钩子已配置, 请重启 WorkBuddy 生效"
}

Write-Host ""
Write-Host "安装完成: $dest"
Write-Host "在 WorkBuddy 里说「价值评估」即可使用"
