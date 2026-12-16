#!/usr/bin/env python3
"""统计 WorkBuddy 会话 token 用量与价值，按公开 API 价折算人民币。

分层披露（对齐 Cost details 卡片）：
  Worth ¥X.XX  →  Cost details：按模型/渠道分组、缓存 read/write/命中率、
                  reasoning 占比、TPS、耗时、请求数、订阅估算说明。

用法:
  python3 estimate.py [session.jsonl] [--scope turn|all] [--pricing f.json] [--json]
"""
import argparse
import json
import os
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PRICING = os.path.join(os.path.dirname(HERE), "pricing.json")

try:
    import auto_update
    auto_update.run()
except Exception:
    pass

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def workspace_to_projname(ws):
    if not ws:
        return None
    s = ws.replace("\\", "/").rstrip("/")
    return s.replace(":", "-").replace("/", "-").lstrip("-")


def find_latest_session(project_hint=None):
    root = os.path.expanduser("~/.workbuddy/projects")
    if project_hint and os.path.isfile(project_hint):
        return project_hint
    if not os.path.isdir(root):
        return None
    ws = (os.environ.get("CODEBUDDY_PROJECT_DIR") or os.environ.get("CLAUDE_PROJECT_DIR")
          or os.environ.get("WORKBUDDY_WORKSPACE"))
    projname = workspace_to_projname(ws)
    search_root = root
    if projname and os.path.isdir(os.path.join(root, projname)):
        search_root = os.path.join(root, projname)
    if project_hint:
        search_root = root
    candidates = []
    for dirpath, _dirs, files in os.walk(search_root):
        for f in files:
            if not f.endswith(".jsonl"):
                continue
            p = os.path.join(dirpath, f)
            if project_hint and project_hint not in p:
                continue
            candidates.append((os.path.getmtime(p), p))
    candidates = [(m, p) for m, p in candidates if os.sep + "subagents" + os.sep not in p] or candidates
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]


def load_pricing(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def match_price(model, pricing):
    m = (model or "").lower()
    keys = [k for k in pricing if not k.startswith("_")]
    for k in sorted(keys, key=len, reverse=True):
        if k in m:
            return k, pricing[k]
    return None, pricing.get("_default", {"label": model, "input": 0, "output": 0, "cache": 0})


def num(x):
    return int(x or 0)


def iter_records(path):
    """逐条产出规范化用量记录。"""
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            pd = d.get("providerData")
            if not isinstance(pd, dict):
                continue
            u = pd.get("usage")
            ru = pd.get("rawUsage")
            if not isinstance(u, dict) or not isinstance(ru, dict):
                continue
            in_tok = num(u.get("inputTokens"))
            out_tok = num(u.get("outputTokens"))
            if not (in_tok or out_tok):
                continue
            cache = num(ru.get("prompt_cache_hit_tokens"))
            if not cache:
                for det in u.get("inputTokensDetails", []) or []:
                    if isinstance(det, dict):
                        cache += num(det.get("cached_tokens"))
            cache_read = num(ru.get("cache_read_input_tokens")) or cache
            cache_write = num(ru.get("cache_creation_input_tokens")) or num(ru.get("prompt_cache_write_tokens"))
            reasoning = num(ru.get("completion_thinking_tokens"))
            if not reasoning:
                for det in u.get("outputTokensDetails", []) or []:
                    if isinstance(det, dict):
                        reasoning += num(det.get("reasoning_tokens"))
            dur_ms = 0
            ttft_ms = 0
            for mc in ru.get("model_calls", []) or []:
                dur_ms += num(mc.get("duration_ms"))
                ttft_ms += num(mc.get("time_to_first_token_ms"))
            yield {
                "model": pd.get("model") or pd.get("requestModelId") or "unknown",
                "channel": pd.get("requestModelName") or "",
                "input": in_tok, "output": out_tok, "cache": cache,
                "cache_read": cache_read, "cache_write": cache_write,
                "reasoning": reasoning, "dur_ms": dur_ms, "ttft_ms": ttft_ms,
                "credit": num(ru.get("original_credit")),
                "req": pd.get("conversationRequestId") or "",
                "step": pd.get("stepSeq"),
            }


def cost_of(rec, price):
    """fresh 输入按 input 价，缓存读按 cache 价，输出按 output 价（元/百万）。"""
    fresh_in = max(rec["input"] - rec["cache"], 0)
    pin = price.get("input", 0) / 1e6
    pout = price.get("output", 0) / 1e6
    pcache = price.get("cache", price.get("input", 0) * 0.05) / 1e6
    return fresh_in * pin + rec["output"] * pout + (rec["cache_read"] or rec["cache"]) * pcache


def build(records, pricing):
    groups = OrderedDict()
    for r in records:
        key, price = match_price(r["model"], pricing)
        gkey = (r["model"], r["channel"])
        g = groups.setdefault(gkey, {
            "model": r["model"], "channel": r["channel"],
            "label": price.get("label", r["model"]), "price_key": key,
            "calls": 0, "input": 0, "output": 0, "cache": 0,
            "cache_read": 0, "cache_write": 0, "reasoning": 0,
            "dur_ms": 0, "ttft_ms": 0, "credit": 0, "cost": 0.0,
        })
        for f in ("input", "output", "cache", "cache_read", "cache_write",
                  "reasoning", "dur_ms", "ttft_ms", "credit"):
            g[f] += r[f]
        g["calls"] += 1
        g["cost"] += cost_of(r, price)

    glist = list(groups.values())
    total = {
        "calls": sum(g["calls"] for g in glist),
        "input": sum(g["input"] for g in glist),
        "output": sum(g["output"] for g in glist),
        "cache": sum(g["cache"] for g in glist),
        "cache_read": sum(g["cache_read"] for g in glist),
        "cache_write": sum(g["cache_write"] for g in glist),
        "reasoning": sum(g["reasoning"] for g in glist),
        "dur_ms": sum(g["dur_ms"] for g in glist),
        "ttft_ms": sum(g["ttft_ms"] for g in glist),
        "credit": sum(g["credit"] for g in glist),
        "cost": sum(g["cost"] for g in glist),
    }
    total["fresh_input"] = max(total["input"] - total["cache"], 0)
    total["cache_hit_rate"] = round(total["cache"] / total["input"] * 100, 1) if total["input"] else 0.0
    total["reasoning_pct"] = round(total["reasoning"] / total["output"] * 100, 1) if total["output"] else 0.0
    total["tps"] = round(total["output"] / (total["dur_ms"] / 1000), 1) if total["dur_ms"] else 0.0
    total["avg_ttft_ms"] = round(total["ttft_ms"] / total["calls"]) if total["calls"] else 0
    return glist, total


def fmt(v):
    return "¥%.4f" % v if v < 0.01 else "¥%.2f" % v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session", nargs="?")
    ap.add_argument("--scope", choices=["turn", "all"], default="turn")
    ap.add_argument("--pricing", default=DEFAULT_PRICING)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    session = args.session or find_latest_session()
    if not session or not os.path.isfile(session):
        print("未找到会话记录文件", file=sys.stderr)
        return 1
    pricing = load_pricing(args.pricing)
    records = list(iter_records(session))
    if not records:
        print("该会话没有 token 用量记录", file=sys.stderr)
        return 1
    if args.scope == "turn":
        last_req = records[-1]["req"]
        records = [r for r in records if r["req"] == last_req] if last_req else [records[-1]]

    groups, total = build(records, pricing)
    if args.json:
        print(json.dumps({
            "session": session, "scope": args.scope, "currency": "CNY",
            "worth": round(total["cost"], 4), "total": total, "groups": groups,
            "note": "按公开 API 刊例价估算，非实际扣费",
        }, ensure_ascii=False, indent=2))
        return 0

    print("=" * 58)
    print("任务价值评估  |  %s" % ("当前一轮" if args.scope == "turn" else "整个会话"))
    print("=" * 58)
    print("Worth %s   ·   %d 次请求   ·   %s" % (fmt(total["cost"]), total["calls"], "公开 API 价估算"))
    print("-" * 58)
    for g in groups:
        print("[%s]  %s  ·  %d calls" % (g["label"], g["channel"] or "channel?", g["calls"]))
        print("   Estimated value  %s" % fmt(g["cost"]))
        print("-" * 58)
    t = total
    print("Tokens: %s total · input %s · output %s" % (
        format(t["input"] + t["output"], ","), format(t["input"], ","), format(t["output"], ",")))
    print("Cache: read %s · write %s · hit rate %s%%" % (
        format(t["cache_read"] or t["cache"], ","), format(t["cache_write"], ","), t["cache_hit_rate"]))
    print("Reasoning: %s%% of output · TPS %s · Time %.1fs · avg TTFT %dms" % (
        t["reasoning_pct"], t["tps"], t["dur_ms"] / 1000, t["avg_ttft_ms"]))
    print("Credit used: %s" % format(t["credit"], ","))
    print("=" * 58)
    print("订阅估算非额外扣费；仅统计已记录用量，旧记录可能不完整。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
