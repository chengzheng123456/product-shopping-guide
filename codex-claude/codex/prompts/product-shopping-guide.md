# 商品选购决策助手（product-shopping-guide）

帮用户系统化选购商品，把"凭感觉"变成"按维度打分"。

> **执行前必须先澄清需求，不要直接假设。** 本命令无参数，必须自行向用户提问收集信息后再动手。

## 执行前：澄清需求（先问再做）

通过提问弄清以下四点，缺一项就先问：

1. 想买哪一类商品？（家居 / 数码 / 礼品 / 运动 / 出行……便于复用内置范例）
2. 最不能接受的硬条件是什么？（即否决项，如椅子气压棒无认证、手表无 3C、车无双层夹胶玻璃）
3. 心理预算多少？（用于锚定候选与预算基准）
4. 要对比几款？手头有候选清单吗？

## 六步流程

1. **定需求**：把上述澄清结果记下来，明确否决项与重点维度。
2. **选 / 建品类**：
   - 命中内置范例（人体工学椅 `presets/home/ergo-chair`、智能手表 `presets/electronics/smartwatch`、拼图 `presets/gift/jigsaw-puzzle`、篮球鞋 `presets/sports/basketball-shoes`、纯电家用车 `presets/transport/ev-car`），直接用其 `config.json` + `sample_data.csv`，跳到第 4 步。
   - 否则按 `references/config-schema.md` 新建 `config.json`：先用 WebSearch 梳理该类商品的"行家看重点"作为维度草案，再与用户确认权重。
3. **采候选**：按表头 `name, source, price` + 各维度 `field` 写 `data.csv`；查不到的填 `未披露`（或 `待核`/`na`/`-`）。
4. **算分**：运行 `python scripts/score_engine.py --config <C> --data <D> --out <O> [--budget N]`，产出评分汇总表（.md/.csv）与细项明细（.csv）。
5. **生成打分器**：运行 `python scripts/gen_html_scorer.py --config <C> [--data <D>] --out <H>.html`，产出离线可交互 HTML。
6. **解读**：报告否决判定与得分率（≥80 优 / 60–79 良 / <60 合格偏低），但**不要替用户决定买哪款**；标"待核"的项提醒买前必须核实。

## 原则

- 引擎不输出"自动推荐文案"，只给分数 / 排名 / 判定（优·良·合格·不合格·待核）。
- 缺失信息记为"—"，不计入得分、也不据此判不合格。
- 不自动爬取商品页；候选数据由用户提供，或你基于公开资料整理后请用户核实。
- 资源位置：`./scripts/`（引擎）、`./presets/`（范例）、`./references/`（框架与配置说明）、`./assets/`（HTML 模板）。
