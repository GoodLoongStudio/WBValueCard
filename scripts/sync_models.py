#!/usr/bin/env python3
"""检测 WorkBuddy 模型列表变化，对比 pricing.json，报告新增/缺价模型。

用法:
  python3 sync_models.py             # 只报告
  python3 sync_models.py --json      # 机器可读输出（供 AI / automation 消费）
  python3 sync_models.py --apply     # 把缺价模型写入 pricing.json（占位价，标注待查）

模型列表来源：本地缓存 acc-product-config-*.json（WorkBuddy 每次启动自动刷新）。
价格不会自动抓取——各厂商无统一价格 API；--apply 只加占位条目，需 AI 查官方价后填回。
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PRICING = os.path.join(ROOT, "pricing.json")
sys.path.insert(0, HERE)
import estimate

# Windows 控制台编码
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def latest_config():
    """按修改时间 + 模型数取最新最全的配置缓存。"""
    files = []
    for base in (os.path.expanduser("~/.workbuddy/cache"),
                 os.path.expanduser("~/.codebuddy/cache")):
        files += glob.glob(os.path.join(base, "acc-product-config-*.json"))
    best = None
    for f in files:
        try:
            with open(f, "r", encoding="utf-8") as fh:
                d = json.load(fh)
            models = d.get("models", [])
        except Exception:
            continue
        if not models:
            continue
        key = (os.path.getmtime(f), len(models))
        if best is None or key > best[0]:
            best = (key, models, f)
    return best


def select_models(models):
    """筛出真实可选的对话模型：有 credits 倍率、非限免、非图片/视频。"""
    out = []
    for m in models:
        c = m.get("credits")
        tags = m.get("tags") or []
        if not (isinstance(c, str) and c.startswith("x")):
            continue
        if c == "x0.00":
            continue
        if any(t in ("text-to-image", "image-to-image", "text-to-video", "image-to-video") for t in tags):
            continue
        mid = m.get("id")
        if mid:
            out.append((mid, m.get("name") or mid, c))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="把缺价模型写入价目表（占位价）")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    args = ap.parse_args()

    got = latest_config()
    if not got:
        print("未找到 acc-product-config 缓存", file=sys.stderr)
        return 1
    _, models, src = got
    pricing = estimate.load_pricing(PRICING)
    real = select_models(models)
    missing = [(mid, name) for mid, name, _ in real if not estimate.match_price(mid, pricing)[0]]
    known = len(real) - len(missing)

    if args.json:
        print(json.dumps({
            "source": os.path.basename(src),
            "total": len(real), "known": known, "missing_count": len(missing),
            "missing": [{"id": i, "name": n} for i, n in missing],
        }, ensure_ascii=False))
    else:
        print("模型缓存:", os.path.basename(src))
        print("可选模型: %d | 已有价: %d | 缺价: %d" % (len(real), known, len(missing)))
        for i, n in missing:
            print("  缺价: %-28s %s" % (i, n))
        if not missing:
            print("  ✓ 全部模型都有价格")

    if args.apply and missing:
        default = pricing.get("_default", {"input": 6, "output": 18, "cache": 0.3})
        for mid, name in missing:
            pricing[mid] = {
                "label": name,
                "input": default["input"],
                "output": default["output"],
                "cache": default["cache"],
                "source": "自动检测到新模型，占位价（同 _default），待查官方价后修正",
            }
        with open(PRICING, "w", encoding="utf-8") as fh:
            json.dump(pricing, fh, ensure_ascii=False, indent=2)
        print("已写入 %d 个占位条目到 pricing.json（需查官方价修正）" % len(missing), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
