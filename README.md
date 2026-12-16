# 任务价值评估 · Value Estimator

> 让每一次 AI 任务的价值看得见。
> Make the value of every AI task visible.
>
> 非官方个人项目，与腾讯 WorkBuddy 官方无关。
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

**自动卡片 / Auto card**：装了 Stop 钩子后，每轮回答结束会自动在对话里嵌入一张价值卡片——主行常驻，明细默认收起，点"展开成本明细 / Cost details"才展开。钩子指令会要求 AI 调用可视化组件渲染这张卡片。

With the Stop hook installed, a value card is embedded automatically after every turn: the summary line stays visible while all details are collapsed behind "Cost details". The hook instructs the AI to render the card via a visualization component. 注意 / Note: this adds one visualization call per turn (extra token cost). 可在 `stop_hook.py` 的系统指令里改回"只输出文本折叠块"以省开销。

**语言自适应 / Locale-aware**：钩子读取 WorkBuddy 的 `locale` 设置（`~/.workbuddy/app/app-config.json`，回退 `argv.json`）。中文界面出全中文卡片，英文界面出全英文卡片，不中英混用。切换界面语言后重启 WorkBuddy 即生效。

The hook reads the WorkBuddy `locale` setting and renders the card entirely in Chinese or English accordingly.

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

> 安装脚本默认会**同时配好 Stop 钩子**（每轮回答结束自动显示价值），装完重启 WorkBuddy 即生效。

### 方式一：让 WorkBuddy 自己装（零命令行）

在 WorkBuddy 对话里粘贴：

> 帮我安装这个技能，并按 README 配好 Stop 钩子：https://github.com/GoodLoongStudio/WBValueCard

### 方式二：一键脚本（推荐）

**macOS / Linux：**

```bash
# 装技能 + 配 Stop 钩子（默认，之后每轮自动显示）
curl -fsSL https://raw.githubusercontent.com/GoodLoongStudio/WBValueCard/main/install.sh | bash

# 只想装手动版（不配钩子）
curl -fsSL https://raw.githubusercontent.com/GoodLoongStudio/WBValueCard/main/install.sh | bash -s -- --no-hook
```

**Windows PowerShell：**

```powershell
# 装技能 + 配 Stop 钩子（默认，之后每轮自动显示）
irm https://raw.githubusercontent.com/GoodLoongStudio/WBValueCard/main/install.ps1 | iex

# 只想装手动版（不配钩子）
iex "& { $(irm https://raw.githubusercontent.com/GoodLoongStudio/WBValueCard/main/install.ps1) } -NoHook"
```

### 方式三：手动 git clone

Put this repo into your WorkBuddy skills directory (user-level, global):

```bash
git clone https://github.com/GoodLoongStudio/WBValueCard.git ~/.workbuddy/skills/value-estimator
```

手动 clone 不会自动配钩子；要自动显示，再运行 `bash ~/.workbuddy/skills/value-estimator/install.sh`（会检测到目录已存在，只补钩子）。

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

编辑 `pricing.json` 调整单价或增删模型（单位：元/百万 token）。内置 52 个模型档位，覆盖 WorkBuddy 全部可选模型：腾讯混元 Hy4/Hy4 Flash/Hy3、DeepSeek V4.1 Flash/V4 Pro、智谱 GLM 5.x/4.x、Kimi K3/K2、MiniMax M4/M3、阶跃 Step 5、小米 MiMo、Space Bunny、Claude Opus/Sonnet/Haiku、GPT-5.x/4o、Gemini 2.5 等公开价。每条带 `source` 标注出处与时段说明。价格截至 2026-12，请定期核对官方页面。

注意：DeepSeek 采用**峰谷定价**，价目表记的是空闲时段价，高峰时段（工作日 9–12、14–18 点）约为 2 倍；混元 Hy4 Flash 刊例价为 0.5/2 元，早期版本曾误按 Hy4 的 6/18 计，已修正。

### 自动同步 / Auto-sync

安装脚本会额外注册一个 **SessionStart 钩子**：每次启动 WorkBuddy 时静默执行 `scripts/auto_update.py --quiet`，自动做两件事——`git pull --ff-only` 拉取最新技能代码、拉取最新 `pricing.json`。普通用户**不需要 GitHub 账号或推送权限**，只管装完用；更新失败会静默回退到本地版本，不影响使用。

维护端（有推送权限的人）用 `scripts/sync_models.py` 读取 WorkBuddy 本地缓存的当前可选模型列表，对比价目表找出新增缺价模型；配合定时任务自动查官方 API 价 → 写回 `pricing.json` → 推送 GitHub，用户端下次启动即自动拿到。

The installer also registers a **SessionStart hook** that silently runs `scripts/auto_update.py --quiet` on every WorkBuddy launch: `git pull --ff-only` for the latest skill code plus the latest `pricing.json`. End users need no GitHub account or push rights. On the maintainer side, `scripts/sync_models.py` compares the live local model list against the pricing table; a scheduled task looks up official API prices and pushes updates. Prices always come from official list prices, never from credit multipliers.

## 每轮自动显示 / Auto-show every turn

一键安装脚本**默认会**把 `scripts/stop_hook.py` 挂到 WorkBuddy 的 Stop 钩子上，每轮回答结束自动显示本轮价值；无需手配。以下是脚本内部做的事情，供参考或手动配置：

The one-click installer configures this automatically. For reference (or manual setup), the hook is:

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
    ],
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.workbuddy/skills/value-estimator/scripts/auto_update.py --quiet",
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

脚本已做 Windows 兼容（路径分隔符、UTF-8 管道、临时目录）。安装路径是 `C:\Users\<用户名>\.workbuddy\skills\value-estimator`。

**重要：钩子命令绝不能用裸 `python`。** 平台启动钩子时的 shell 环境 PATH 与用户交互 shell 不同，裸 `python` 可能命中 Microsoft Store 占位符（`C:\Users\<用户名>\AppData\Local\Microsoft\WindowsApps\python.exe`），进程以退出码 49 结束，脚本根本不执行——表现为“手动说价值评估正常，但每轮自动显示一直无效”。

`install.ps1` 会自动探测并按以下顺序选用真实解释器，把**绝对路径**写进钩子命令：

1. WorkBuddy 内置 Python：`~/.workbuddy/binaries/python/versions/*/python.exe`
2. `py -3`（若安装了 py launcher）
3. 常规安装目录（`%LOCALAPPDATA%\Programs\Python\*`、`C:\Python*`），并排除 WindowsApps 占位符

手动配置的命令形如：

```json
"command": "\"C:/Users/<用户名>/.workbuddy/binaries/python/versions/3.13.12/python.exe\" \"C:/Users/<用户名>/.workbuddy/skills/value-estimator/scripts/stop_hook.py\""
```

**已经装过但钩子无效**：重新运行一次一键安装脚本即可，脚本会把旧的坏命令自动替换成绝对路径（幂等，不会重复添加）。

要确认本机裸 `python` 是否可信，可在命令行运行：

```powershell
Get-Command python | Select-Object -ExpandProperty Source
```

若输出包含 `WindowsApps`，说明裸 `python` 不可用，钩子必须用绝对路径。

- 首次测试可直接在命令行里运行 `python scripts\estimate.py --scope turn` 看能否正常输出。

## 许可 / License

MIT

## 作者 / Author

GoodLoongStudio（古德龙 GoodLoong）
