# 任务价值评估 · Value Estimator

> 让每一次 AI 任务的价值看得见。
> Make the value of every AI task visible.
>
> 适用范围：面向**国内版 WorkBuddy**（`~/.workbuddy/` 目录结构、中文界面）。海外版/其他版本未验证。

一个 WorkBuddy 技能：统计当前任务的 token 用量，按公开大模型 API 刊例价折算成人民币，直观看到这次任务"值多少钱"。

A WorkBuddy skill that measures a task's token usage and converts it to CNY at public API list prices — so you can see what a task is worth.

## 效果 / What you get

```
本轮对话价值：¥0.25，输入 token：516.2K，输出 token：1.2K。
```

展开明细可见：模型分组估值、Token 合计/输入/输出、缓存命中率、推理占比、TPS、耗时。

Expandable details: per-model cost, token breakdown, cache hit rate, reasoning ratio, TPS, latency.

## 为什么做 / Why

平台显示的是"消耗了多少积分"，但积分不等于钱。这个技能用公开 API 价把 token 折算成人民币，让你对任务成本有直观概念——适合 Vibe Coding 演示、成本复盘、向别人解释 AI 任务的价值。

Platforms show "credits consumed", not money. This skill converts tokens to CNY at public API prices, giving you an intuitive sense of task cost — useful for demos, cost reviews, and explaining AI task value.

## 关键设计 / Key design decisions

- **缓存 token 单独计价**：缓存命中按优惠价（混元 Hy4 是 0.3 元 vs 输入 6 元/百万），不区分会把成本**高估近 20 倍**。
  **Cache tokens priced separately**: cache hits use a discounted rate; ignoring this overestimates cost ~20x.
- **逐次调用求和**：每条 usage 是一次独立模型调用，不是累计快照。
  **Sum per-call usage**: each usage record is one model call, not a running total.
- **公开价估算，非实际扣费**：金额是参考值，不是平台账单。
  **Estimate, not a bill**: amounts are references, not actual platform charges.

## 安装 / Install

### 方式一：让 WorkBuddy 自己装（零命令行）

在 WorkBuddy 对话里粘贴：

> 帮我安装这个技能：https://github.com/GoodLoongStudio/value-estimator

### 方式二：一键脚本（推荐）

**macOS / Linux：**

```bash
# 只装技能（手动触发）
curl -fsSL https://raw.githubusercontent.com/GoodLoongStudio/value-estimator/main/install.sh | bash

# 同时配置 Stop 钩子（每轮自动显示）
curl -fsSL https://raw.githubusercontent.com/GoodLoongStudio/value-estimator/main/install.sh | bash -s -- --with-hook
```

**Windows PowerShell：**

```powershell
# 只装技能（手动触发）
irm https://raw.githubusercontent.com/GoodLoongStudio/value-estimator/main/install.ps1 | iex

# 同时配置 Stop 钩子（每轮自动显示）
iex "& { $(irm https://raw.githubusercontent.com/GoodLoongStudio/value-estimator/main/install.ps1) } -WithHook"
```

### 方式三：手动 git clone

Put this repo into your WorkBuddy skills directory (user-level, global):

```bash
git clone https://github.com/GoodLoongStudio/value-estimator.git ~/.workbuddy/skills/value-estimator
```

Or tell WorkBuddy "install this skill" with the repo URL.

## 使用 / Usage

对话里说"价值评估""这次任务花了多少""用了多少 token"即可触发。

Say "value estimate" / "how much did this task cost" in the conversation.

命令行独立运行 / Standalone CLI:

```bash
python3 scripts/estimate.py --scope turn --json      # 当前一轮 / current turn
python3 scripts/estimate.py --scope all              # 整个会话 / whole session
```

## 自定义 / Customize

编辑 `pricing.json` 调整单价或增删模型（单位：元/百万 token）。内置混元 Hy4、Claude、GPT、DeepSeek、Gemini 等公开价。

Edit `pricing.json` to change prices or add models (CNY per 1M tokens). Includes public prices for Hy4, Claude, GPT, DeepSeek, Gemini, etc.

## 可选：每轮自动显示 / Optional: auto-show every turn

默认需手动触发。仓库里附带了 `scripts/stop_hook.py`，把它挂到 WorkBuddy 的 Stop 钩子上，就能在每轮回答结束后自动显示本轮价值。

Add the included `scripts/stop_hook.py` as a Stop hook in `~/.workbuddy/settings.json`:

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.workbuddy/skills/value-estimator/scripts/stop_hook.py",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

重启 WorkBuddy 后生效。注意：

- 这是客户端未公开文档化的能力，不同版本支持情况不一，请自行评估。
- 钩子用 `stop_hook_active` 防循环——**不要移除这段判断**，否则会无限循环。
- 不同对话的 UI 渲染行为可能不同（有的对话可能不显示钩子输出），这属于平台行为，脚本无法控制。

### Windows 说明

脚本已做 Windows 兼容（路径分隔符、UTF-8 管道、临时目录）。Windows 上：

- 安装路径是 `C:\Users\<用户名>\.workbuddy\skills\value-estimator`。
- 命令里把 `python3` 换成 `python`（或 `py`），路径用正斜杠或双反斜杠：

```json
"command": "python C:/Users/<用户名>/.workbuddy/skills/value-estimator/scripts/stop_hook.py"
```

- 首次测试可直接在命令行里运行 `python scripts\estimate.py --scope turn` 看能否正常输出。

## 许可 / License

MIT

## 作者 / Author

GoodLoongStudio（古德龙 GoodLoong）
