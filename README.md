# product-shopping-guide

通用商品选购决策助手 —— 把"凭感觉买"变成"按维度打分"。

**品类无关、配置驱动**：不同商品的差异只写在 `config.json`，打分引擎一模一样。引导用户走完"定需求 → 选/建品类 → 采候选 → 算分排名 → 交互微调 → 解读结论"六步，产出评分汇总表（.md/.csv）、细项明细表（.csv）、可交互离线 HTML 打分器。

## 本仓库含两个版本（适配不同 agent）

| 版本 | 目录 | 适用 agent | 安装方式 |
|------|------|-----------|----------|
| 原始版（WorkBuddy 格式） | [`workbuddy/`](./workbuddy) | WorkBuddy / CodeBuddy 等兼容 `SKILL.md` 协议的客户端 | 整目录放入 `~/.workbuddy/skills/product-shopping-guide/` |
| 适配版（Codex / Claude Code 格式） | [`codex-claude/`](./codex-claude) | OpenAI Codex CLI、Anthropic Claude Code | 见 [`codex-claude/README.md`](./codex-claude/README.md) |

两个版本**评分逻辑完全一致**，仅入口文件格式不同（去掉了 WorkBuddy 私有字段 `agent_created`，改为对应 agent 能直接加载的规范）。

## 核心能力

- **五层筛选框架**：否决项 → 必选项 → 重点项 → 一般项 → 选配项，总分 100。
- **信息缺失透明**：评测未写清的维度记"—"，不计入得分、也不据此判不合格——避免用"没数据"冤枉好产品。
- **不替你拍板**：引擎只输出分数 / 排名 / 判定（优·良·合格·不合格·待核），把"买哪个"的决定权留给你。
- **内置范例**：人体工学椅、智能手表、拼图、篮球鞋、纯电家用车；新增品类只需写一个 `config.json`，引擎零改动。
- **离线 HTML 打分器**：单文件，无需联网、无需会命令行，鼠标点选即实时出排名，还能自己加候选。

## 快速预览（任选版本）

```bash
# 原始版（WorkBuddy）
python workbuddy/scripts/score_engine.py \
  --config workbuddy/presets/home/ergo-chair/config.json \
  --data   workbuddy/presets/home/ergo-chair/sample_data.csv \
  --out    /tmp/out

# 适配版（codex-claude 下对应路径，命令相同）
python codex-claude/codex/scripts/score_engine.py \
  --config codex-claude/codex/presets/home/ergo-chair/config.json \
  --data   codex-claude/codex/presets/home/ergo-chair/sample_data.csv \
  --out    /tmp/out
```
