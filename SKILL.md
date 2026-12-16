---
name: value-estimator
description: 统计当前 WorkBuddy 任务的 token 用量，按公开大模型 API 刊例价折算成人民币，让用户直观看到这次任务的价值。当用户询问"这次任务花了多少钱/价值评估/token 用量/成本/消耗了多少"时触发。
---

# 任务价值评估 · Value Estimator

统计 WorkBuddy 会话的 token 用量，按公开 API 价折算成人民币，让用户在任务完成后直观看到这次任务的真实价值。

## 何时使用

- "这次任务花了多少" / "这次值多少钱" / "用了多少 token"
- "价值评估" / "算算成本" / "看看这次消耗" / "性价比如何"

## 核心原理（不要重新推导）

1. 会话记录是 JSONL，位于 `~/.workbuddy/projects/<项目目录>/<会话id>.jsonl`。每条记录的 token 用量在 `providerData.usage`（`inputTokens`、`outputTokens`、`inputTokensDetails[].cached_tokens`），模型名在 `providerData.model`。
2. 每条 usage 是**一次独立模型调用**（inputTokens 递增只是因为每轮带上更长历史）。必须对全部记录**求和**，不能只取最后一条。
3. **缓存命中 token 必须按优惠价单列**：实际计费输入 = inputTokens − cached_tokens。缓存价通常只有输入价的 5%~10%。不区分会把价格高估近 20 倍。
4. 价目表 `pricing.json`，单位元/百万 token，可自行编辑增删；模型名模糊匹配，未命中用 `_default`。

## 执行步骤

1. 运行脚本（自动定位当前工作区对应的最近会话）：

   ```bash
   python3 <技能目录>/scripts/estimate.py --scope turn --json
   ```

   - `--scope turn`：仅当前一轮（默认，最贴合"这次任务"）
   - `--scope all`：整个会话累计
   - 也可显式指定文件：`python3 .../estimate.py /path/to/session.jsonl --scope turn --json`
   - 若自动定位不准：从当前 workspace 路径推导项目目录名（路径里的 `/` 换成 `-`），在 `~/.workbuddy/projects/` 下找对应目录里最新修改的 `.jsonl` 传给脚本。

2. 拿到 JSON 后，用 `show_widget` 渲染价值卡片（Apple 极简风：白/浅灰背景、系统蓝强调、中英双语小标题、0.5px 边框、大留白）。**本技能已配 Stop 钩子，每轮结束会自动注入一条统计消息并明确要求渲染卡片——收到这类消息时立即渲染，不必等用户开口。** 用户手动说"价值评估"时同样渲染。**卡片采用两层折叠**：
   - **常驻主行**（折叠区外）：`本轮对话价值：¥X，输入 token：N，输出 token：N。`（数字按 K/M 缩写：≥1000 用 `xx.xK`，≥1,000,000 用 `xx.xxM`）
   - **折叠区**（`<details><summary>展开成本明细 / Cost details</summary>…</details>`，默认收起）：把下列**全部内容**放进折叠区，主行之外不常驻任何明细：
     - 三张指标卡：缓存命中率、调用次数、耗时
     - Conversation：按模型+渠道分组估值
     - Request details：Token 合计/输入/输出、缓存 read/write/hit rate、reasoning 占比、TPS、耗时、平均首字
     - 脚注：按公开 API 刊例价估算，非实际扣费
   - 颜色只用 host 提供的 CSS 变量（`--card`、`--muted`、`--border`、`--status-info`、`--muted-foreground`），不硬编码色值。

3. 数值全部取自脚本 JSON（`/worth`、`/total.*`、`/groups`），**不要自行计算或编造**。

## 注意

- 金额是**公开 API 价估算**，不是平台实际积分扣费，措辞要说清。
- 缓存命中率高时（常见 90%+），即使输入 token 总量很大，实际费用也很低，属正常。
- 若报"未找到会话记录"或"没有 token 用量记录"，如实告知用户，不要编造数字。
