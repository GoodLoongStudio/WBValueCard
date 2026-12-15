#!/usr/bin/env bash
# value-estimator 一键安装脚本 (macOS / Linux)
# 默认安装技能 + Stop 钩子（每轮自动显示）
# 用法:
#   bash install.sh            # 装技能 + 配 Stop 钩子（默认）
#   bash install.sh --no-hook  # 只装技能（手动触发）
set -e

REPO="https://github.com/GoodLoongStudio/value-estimator.git"
DEST="$HOME/.workbuddy/skills/value-estimator"
WITH_HOOK=1
for arg in "$@"; do
  [ "$arg" = "--no-hook" ] && WITH_HOOK=0
done

mkdir -p "$(dirname "$DEST")"

if [ -d "$DEST/.git" ]; then
  echo "→ 技能目录已存在，拉取更新..."
  git -C "$DEST" pull --ff-only
elif [ -d "$DEST" ]; then
  echo "→ 目录已存在（非 git 仓库），跳过克隆: $DEST"
else
  echo "→ 克隆技能到 $DEST ..."
  git clone "$REPO" "$DEST"
fi

if [ "$WITH_HOOK" = "1" ]; then
  python3 - "$DEST" <<'PY'
import json, os, sys
dest = sys.argv[1]
cmd = "python3 %s/scripts/stop_hook.py" % dest
for name in (".workbuddy", ".codebuddy"):
    path = os.path.expanduser("~/%s/settings.json" % name)
    if not os.path.isdir(os.path.dirname(path)):
        continue
    try:
        d = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    except Exception:
        d = {}
    stop = d.setdefault("hooks", {}).setdefault("Stop", [])
    if any(h.get("command") == cmd for g in stop for h in g.get("hooks", [])):
        print("  %s: 钩子已存在，跳过" % path)
        continue
    stop.append({"hooks": [{"type": "command", "command": cmd, "timeout": 30}]})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print("  %s: 已添加 Stop 钩子" % path)
PY
  echo "→ 钩子已配置，请重启 WorkBuddy 生效"
fi

echo ""
echo "✅ 安装完成: $DEST"
echo "   在 WorkBuddy 里说「价值评估」即可使用"
