# value-estimator 一键安装脚本 (Windows PowerShell)
# 默认安装技能 + Stop 钩子（每轮自动显示）
# 用法:
#   powershell -ExecutionPolicy Bypass -File install.ps1           # 装技能 + 配 Stop 钩子（默认）
#   powershell -ExecutionPolicy Bypass -File install.ps1 -NoHook   # 只装技能（手动触发）
param([switch]$NoHook)

$ErrorActionPreference = "Stop"
$withHook = -not $NoHook
$repo = "https://github.com/GoodLoongStudio/WBValueCard.git"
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

# 钩子由 HookExecutor 启动, 其 PATH 与当前 shell 不同:
# 裸 python 可能命中 WindowsApps 的 Microsoft Store 占位符(退出码 49, 脚本不执行)。
# 因此必须把绝对解释器路径写进钩子命令。
function Resolve-Python {
    $wbRoot = Join-Path $env:USERPROFILE ".workbuddy\binaries\python\versions"
    if (Test-Path $wbRoot) {
        $exe = Get-ChildItem -Path $wbRoot -Directory -ErrorAction SilentlyContinue |
               Where-Object { $_.Name -match '^\d' } |
               Sort-Object { try { [version]$_.Name } catch { [version]'0.0' } } -Descending |
               ForEach-Object { Join-Path $_.FullName 'python.exe' } |
               Where-Object { Test-Path $_ } |
               Select-Object -First 1
        if ($exe) { return @{ exe = $exe; launch = '"' + $exe.Replace('\', '/') + '"' } }
    }

    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCmd) { return @{ exe = $pyCmd.Source; launch = 'py -3'; args = @('-3') } }

    $cands = @()
    $prog = Join-Path $env:LOCALAPPDATA "Programs\Python"
    if (Test-Path $prog) {
        $cands += Get-ChildItem -Path $prog -Directory -ErrorAction SilentlyContinue |
                  ForEach-Object { Join-Path $_.FullName 'python.exe' }
    }
    $cands += Get-ChildItem "C:\Python*" -Directory -ErrorAction SilentlyContinue |
              ForEach-Object { Join-Path $_.FullName 'python.exe' }
    $cands += (Get-Command python -ErrorAction SilentlyContinue |
               Where-Object { $_.Source -notlike '*WindowsApps*' } |
               Select-Object -ExpandProperty Source)
    foreach ($c in $cands) {
        if ($c -and (Test-Path $c)) {
            return @{ exe = $c; launch = '"' + $c.Replace('\', '/') + '"' }
        }
    }
    return $null
}

if ($withHook) {
    $py = Resolve-Python
    if (-not $py) {
        Write-Warning "未找到可用的 Python 解释器, 跳过钩子配置。请安装 Python 后重新运行本脚本。"
        Write-Host ""
        Write-Host "技能已安装: $dest"
        Write-Host "在 WorkBuddy 里说「价值评估」仍可手动使用。"
        return
    }

    $hookScript = $dest.Replace('\', '/') + '/scripts/stop_hook.py'
    $cmd = $py.launch + ' "' + $hookScript + '"'
    $autoScript = $dest.Replace('\', '/') + '/scripts/auto_update.py'
    $autoCmd = $py.launch + ' "' + $autoScript + '" --quiet'
    Write-Host "-> 使用解释器: $($py.exe)"

    $script = @'
import json, os, sys
dest, stop_cmd, auto_cmd = sys.argv[1], sys.argv[2], sys.argv[3]
cmds = {'Stop': ('stop_hook.py', stop_cmd), 'SessionStart': ('auto_update.py', auto_cmd)}
for name in ('.workbuddy', '.codebuddy'):
    path = os.path.join(os.path.expanduser('~'), name, 'settings.json')
    if not os.path.isdir(os.path.dirname(path)):
        continue
    try:
        d = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
    except Exception:
        d = {}
    hooks = d.setdefault('hooks', {})
    for event, (marker, cmd) in cmds.items():
        entries = hooks.setdefault(event, [])
        new_entry = {'hooks': [{'type': 'command', 'command': cmd, 'timeout': 30}]}
        kept, replaced = [], False
        for g in entries:
            hs = g.get('hooks', []) if isinstance(g, dict) else []
            if any(marker in h.get('command', '') for h in hs if isinstance(h, dict)):
                if not replaced:
                    kept.append(new_entry)
                    replaced = True
                continue
            kept.append(g)
        if not replaced:
            kept.append(new_entry)
        hooks[event] = kept
        print('  %s: %s hook %s' % (path, event, 'updated' if replaced else 'added'))
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
'@
    $tmp = Join-Path $env:TEMP "ve_install_hook.py"
    [System.IO.File]::WriteAllText($tmp, $script, (New-Object System.Text.UTF8Encoding($false)))
    if ($py.args) {
        & $py.exe -3 $tmp $dest $cmd $autoCmd
    } else {
        & $py.exe $tmp $dest $cmd $autoCmd
    }
    Remove-Item $tmp -ErrorAction SilentlyContinue
    Write-Host "-> 钩子已配置, 请重启 WorkBuddy 生效"
}

Write-Host ""
Write-Host "安装完成: $dest"
Write-Host "在 WorkBuddy 里说「价值评估」即可使用"
