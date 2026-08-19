# AGENTS.md — product-shopping-guide

本项目是「商品选购决策助手」工具集，帮助用户把选购决策从"凭感觉"变成"按维度打分"。

## 可用命令

- `/product-shopping-guide`：启动一次选购流程（定义见 `prompts/product-shopping-guide.md`）。该命令会**先向你澄清需求**，再走六步产出评分大表与可交互 HTML 打分器。

## 项目结构

- `scripts/`：`score_engine.py`（评分引擎）、`gen_html_scorer.py`（离线 HTML 打分器生成器），仅依赖 Python 标准库。
- `presets/`：内置范例（人体工学椅 / 智能手表 / 拼图 / 篮球鞋 / 纯电家用车），各含 `config.json` + `sample_data.csv`。
- `references/`：`scoring-framework.md`（五层框架原理）、`config-schema.md`（如何新增品类）。
- `assets/`：HTML 打分器模板。

## 约定

- 运行脚本用 `python scripts/<name>.py ...`（Python 3.10+，无需第三方包）。
- 新增品类只需写 `config.json`，引擎零改动。
- 信息缺失透明处理：评测未写清的维度记"—"，不计入得分、也不判不合格。
- 引擎不输出"自动推荐文案"，只给分数 / 排名 / 判定，买哪个由用户决定。
- 不自动爬取商品页；候选数据由用户提供，或基于公开资料整理后请用户核实。
