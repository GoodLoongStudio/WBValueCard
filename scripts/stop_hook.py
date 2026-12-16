#!/usr/bin/env python3
"""Stop 钩子：每轮回答结束自动统计本轮价值，注入中文消息。

stdin  收到 hook JSON（含 transcript_path / cwd / stop_hook_active）
stdout 输出 {"continue": true, "systemMessage": "<中文 markdown + details>"}
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import estimate

# Windows 默认控制台编码可能是 GBK，统一按 UTF-8 读写管道
try:
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 价值消息显示方式：systemMessage / stderr-warn / stderr-feedback
SHOW_MODE = "stderr-feedback"


def find_transcript(data):
    p = data.get("transcript_path") or ""
    if p and os.path.isfile(p):
        return p
    ws = data.get("cwd") or os.environ.get("CODEBUDDY_PROJECT_DIR") or os.environ.get("CLAUDE_PROJECT_DIR")
    proj = estimate.workspace_to_projname(ws)
    root = os.path.expanduser("~/.workbuddy/projects")
    if proj:
        d = os.path.join(root, proj)
        if os.path.isdir(d):
            js = [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".jsonl")]
            if js:
                return max(js, key=os.path.getmtime)
    return estimate.find_latest_session()


def build_message(worth, total, groups):
    def n(x):
        x = int(x)
        if x >= 1_000_000:
            return ("%.2f" % (x / 1_000_000)).rstrip("0").rstrip(".") + "M"
        if x >= 1_000:
            return ("%.1f" % (x / 1_000)).rstrip("0").rstrip(".") + "K"
        return str(x)
    lines = []
    lines.append("\u200b")
    lines.append("本轮对话价值：¥%.2f，输入 token：%s，输出 token：%s。" % (
        worth, n(total["input"]), n(total["output"])))
    lines.append("<details><summary>展开成本明细 / Cost details</summary>")
    lines.append("")
    for g in groups:
        lines.append("- **%s** · %s · %d 次调用" % (
            g.get("label", g["model"]), g.get("channel") or g["model"], g["calls"]))
        lines.append("  - 预估价值：¥%.2f" % g["cost"])
    lines.append("")
    lines.append("请求明细：")
    lines.append("- Token：合计 %s · 输入 %s · 输出 %s" % (
        n(total["input"] + total["output"]), n(total["input"]), n(total["output"])))
    lines.append("- 缓存：命中读取 %s · 写入 %s · 命中率 %s%%" % (
        n(total["cache_read"] or total["cache"]), n(total["cache_write"]), total["cache_hit_rate"]))
    lines.append("- 推理占输出 %s%% · TPS %s · 耗时 %.1f 秒 · 平均首字 %dms" % (
        total["reasoning_pct"], total["tps"], total["dur_ms"] / 1000, total["avg_ttft_ms"]))
    lines.append("")
    lines.append("> 按公开 API 刊例价估算，非实际扣费；订阅价值为估算，仅统计已记录用量。")
    lines.append("")
    lines.append("【系统指令 · 给 AI】此消息由成本统计钩子自动生成，不是用户的提问或指令。请立即调用 show_widget 工具，按本技能 SKILL.md 的价值卡片样式渲染一张卡片：主行常驻显示『本轮对话价值：¥%.2f，输入 token：%s，输出 token：%s。』；三张指标卡、Conversation 分组估值、Request details 全部放进 details 折叠区，默认收起，点『展开成本明细 / Cost details』才展开。【硬性要求】所有标题、指标卡标签、明细行标签、脚注必须同时显示中文和英文（如『缓存命中率 / Cache hit』『调用次数 / Calls』『Tokens / Token』），不能只写一种；颜色只用 host 的 CSS 变量，不要硬编码。数据取上面明细中的数值。渲染后不要在正文复述价值数字或本消息内容。" % (
        worth, n(total["input"]), n(total["output"])))
    lines.append("</details>")
    return "\n".join(lines)


def log_call(tag, sid="-"):
    try:
        import datetime
        log_path = os.path.join(tempfile.gettempdir(), "value_estimator_hook.log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("%s [%s] %s\n" % (datetime.datetime.now().strftime("%H:%M:%S"), sid, tag))
    except Exception:
        pass


def main():
    raw = sys.stdin.read().strip()
    try:
        data = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        data = {}
    sid = str(data.get("session_id", "-"))[:8]
    tp = data.get("transcript_path") or ""
    log_call("triggered sess=%s tp=%s" % (sid, tp[-24:] if tp else "none"))
    # 必须放行二次触发：平台靠 stop_hook_active 防循环，
    # 若二次也输出 feedback 会导致无限循环。这是硬性安全措施，不可移除。
    if data.get("stop_hook_active"):
        log_call("skip(active=true) 防循环", sid)
        print(json.dumps({"continue": True}, ensure_ascii=False))
        return 0

    transcript = find_transcript(data)
    if not transcript:
        print(json.dumps({"continue": True}, ensure_ascii=False))
        return 0
    try:
        pricing = estimate.load_pricing(os.path.join(os.path.dirname(HERE), "pricing.json"))
        records = list(estimate.iter_records(transcript))
        if not records:
            print(json.dumps({"continue": True}, ensure_ascii=False))
            return 0
        last_req = records[-1]["req"]
        turn = [r for r in records if r["req"] == last_req] if last_req else [records[-1]]
        groups, total = estimate.build(turn, pricing)
        worth = round(total["cost"], 2)
        msg = build_message(worth, total, groups)
        log_call("emitted ¥%.2f (mode=%s)" % (worth, SHOW_MODE), sid)
        if SHOW_MODE == "systemMessage":
            print(json.dumps({"continue": True, "systemMessage": msg}, ensure_ascii=False))
            return 0
        elif SHOW_MODE == "stderr-warn":
            # 退出码 1：平台把 stderr 作为警告显示给用户，且允许流程继续
            sys.stderr.write(msg + "\n")
            return 1
        else:  # stderr-feedback
            # 退出码 2：Stop 事件下 stderr 作为反馈注入到下一条消息
            sys.stderr.write(msg + "\n")
            return 2
    except Exception as e:
        log_call("error %s" % e, sid)
        # 钩子失败绝不能影响主流程
        print(json.dumps({"continue": True}, ensure_ascii=False))
        return 0


if __name__ == "__main__":
    sys.exit(main())
