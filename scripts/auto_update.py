#!/usr/bin/env python3
"""静默自动更新：价目表 +（可选）技能自身代码。普通用户无需任何权限。

设计要点：
- 只读远端 raw 文件 / 只做 git pull，不需要 GitHub 账号、不需要 push 权限。
- 每天最多检查一次（时间戳写在 .pricing_sync），避免每轮联网拖慢。
- 5~10 秒超时、全程 try/except，失败就静默用本地版本，绝不影响主流程。
- 价目表：只有远端 _updated 比本地新才覆盖。
- 技能代码：仅当安装目录是 git 仓库时尝试 `git pull --ff-only`；不是 git 仓库就跳过。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PRICING = os.path.join(ROOT, "pricing.json")
STAMP = os.path.join(ROOT, ".pricing_sync")
REMOTE = "https://raw.githubusercontent.com/GoodLoongStudio/WBValueCard/main/pricing.json"
CHECK_INTERVAL = 24 * 3600


def need_check():
    try:
        return time.time() - os.path.getmtime(STAMP) >= CHECK_INTERVAL
    except OSError:
        return True


def touch():
    try:
        with open(STAMP, "w", encoding="utf-8") as f:
            f.write(str(int(time.time())))
    except Exception:
        pass


def local_version():
    try:
        with open(PRICING, "r", encoding="utf-8") as f:
            return json.load(f).get("_updated", "")
    except Exception:
        return ""


def _pull_pricing():
    try:
        req = urllib.request.Request(REMOTE, headers={"User-Agent": "value-estimator/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read().decode("utf-8")
        remote = json.loads(data)
        if not isinstance(remote, dict) or "_updated" not in remote:
            return False
        if remote["_updated"] <= local_version():
            return False
        with open(PRICING, "w", encoding="utf-8") as f:
            f.write(data)
        return True
    except Exception:
        return False


def _pull_skill():
    """安装目录是 git 仓库时，尝试拉取技能自身最新代码。"""
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        return False
    try:
        subprocess.run(
            ["git", "-C", ROOT, "pull", "--ff-only", "--quiet"],
            timeout=10, capture_output=True, check=False,
        )
        return True
    except Exception:
        return False


def run(force=False):
    if not force and not need_check():
        return False
    touch()
    updated = _pull_pricing()
    _pull_skill()
    return updated


if __name__ == "__main__":
    updated = run(force="--force" in sys.argv)
    if "--quiet" not in sys.argv:
        print("价目表已更新" if updated else "无需更新或更新失败")
    sys.exit(0)
