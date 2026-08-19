# codex-claude 版（适配 OpenAI Codex 与 Anthropic Claude Code）

本目录是 `product-shopping-guide` 的跨 agent 适配版：去掉了 WorkBuddy 私有字段 `agent_created`，提供两种 agent 的**直接加载入口**。脚本、配置、范例与原始版完全共用，评分逻辑一致。

## 目录结构

```
codex-claude/
├── README.md
├── claude-code/                # ← 给 Claude Code 用
│   └── .claude/
│       └── skills/
│           └── product-shopping-guide/
│               ├── SKILL.md          # Claude Code skill（frontmatter: name / description / allowed-tools）
│               ├── scripts/          # Python 标准库评分引擎（与原始版相同）
│               ├── assets/
│               ├── references/
│               └── presets/
└── codex/                       # ← 给 Codex 用
    ├── AGENTS.md                # Codex 项目级自动加载（进入项目即知本仓库能力）
    ├── prompts/
    │   └── product-shopping-guide.md   # Codex 按需命令 /product-shopping-guide（自包含、无参数）
    ├── scripts/
    ├── assets/
    ├── references/
    └── presets/
```

## 给 Claude Code 用

把 `claude-code/` 下的 `.claude/` 目录复制出去即可（用户级或项目级都行）：

```bash
# 用户级：所有项目可用
cp -r claude-code/.claude ~/.claude

# 或项目级：放进某项目根目录，随仓库分发
cp -r claude-code/.claude <你的项目>/.claude
```

重启 Claude Code 后，输入 `/product-shopping-guide` 即可触发。脚本执行权限由 `SKILL.md` 的 `allowed-tools` 控制（已包含 Bash / Read / Write / Edit / WebFetch / WebSearch）。

## 给 Codex 用

把 `codex/` 目录内容作为项目根（或把 `AGENTS.md` 与 `prompts/` 放进你的项目）：

- `AGENTS.md` 会被 Codex 自动加载——进入项目即知道有此选购能力。
- 在 Codex 会话中输入 `/product-shopping-guide` 触发按需流程。该命令文件必须**自包含、无参数**，已按要求写成"先向用户提问澄清需求，再执行六步"。
- `AGENTS.md` 与 `codex.md` 二者 Codex 都认（`AGENTS.md` 优先）；如需用 `codex.md`，把 `AGENTS.md` 改名即可。

## 共用资源

两套入口共享同一套 Python 引擎（`scripts/`，仅依赖标准库）与 `presets/`、`references/`、`assets/`，评分逻辑与原始 WorkBuddy 版完全一致。

## 注意事项

- Codex 的 prompt 文件**不支持参数**，因此 `/product-shopping-guide` 命令内写成"先澄清需求再执行"的自包含流程。
- 运行脚本需 Python 3.10+，**无需安装任何第三方包**。
- 不联网自动爬取商品页；候选数据由用户提供，或基于公开资料整理后请用户核实。
