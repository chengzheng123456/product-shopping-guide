# 配置结构说明（config-schema）

`config.json` 是**唯一需要为新品类编写的文件**。引擎和 HTML 生成器完全由它驱动，新增品类时二者零改动。

---

## 1. 顶层结构

```json
{
  "category": "人体工学椅",                         // 品类名（用于标题/表头）
  "budget_basis": "median_price",                  // 预算基准方式（当前仅 median_price）
  "missing_tokens": ["", "未披露", "待核", "na", "n/a", "-", "无数据"],
  "categories": ["否决项", "必选项", "重点项", "一般项", "选配项"],  // 五层顺序
  "dimensions": [ /* 见下 */ ]
}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `category` | 是 | 品类名称，出现在汇总表标题与 HTML 标题。 |
| `budget_basis` | 否 | 预算基准策略，默认 `median_price`（取候选参考价中位数）。 |
| `missing_tokens` | 否 | 视为"缺失/未披露"的 token 列表，大小写不敏感；不写则用引擎内置默认值。 |
| `categories` | 是 | 五层框架名称数组，**顺序即展示顺序**，引擎按 `tier` 字段归类。 |
| `dimensions` | 是 | 维度数组，总分 = 所有 `weight` 之和（建议凑整到 100）。 |

---

## 2. 维度（dimensions）字段

每个维度对象：

| 字段 | 必填 | 说明 |
|------|------|------|
| `name` | 是 | 维度中文名（展示用，如"气压棒安全认证"）。 |
| `field` | 是 | 对应 `data.csv` 的列名（英文 snake_case，如 `gas_cert`）。 |
| `tier` | 是 | 所属层级，必须是 `categories` 中之一。 |
| `weight` | 是 | 该维度满分值（整数）。同层权重之和即该层总分。 |
| `veto` | 否 | `true` 时为本维度设为否决项（得分 0 → 整体不合格）。仅"否决项"层一般设 true。 |
| `type` | 否 | `keyword`（默认）或 `numeric`。 |
| `options` | type=keyword 时必填 | 关键词匹配选项列表（见 2.1）。 |
| `default_score` | 否 | keyword 无命中时的默认分，默认 0。 |
| `thresholds` | type=numeric 时必填 | 数值阈值列表（见 2.2）。 |

### 2.1 keyword 维度示例

```json
{
  "name": "气压棒安全认证", "field": "gas_cert", "tier": "否决项",
  "weight": 6, "veto": true, "type": "keyword",
  "options": [
    {"label": "SGS/TÜV/BIFMA + Class3/4", "score": 6,
     "patterns": [["sgs"], ["tuv"], ["bifma"], ["class 3"], ["class3"], ["class 4"], ["class4"]]},
    {"label": "无认证/不达标", "score": 0, "patterns": [["无认证"], ["不达标"]]}
  ],
  "default_score": 0
}
```

`options[].patterns` 语义：**任一子数组内关键词全部出现即命中**（OR-of-AND）。也可用 `all`/`any` 简写（见 scoring-framework.md §4.1）。

### 2.2 numeric 维度示例

```json
{
  "name": "长保修与售后", "field": "warranty", "tier": "选配项",
  "weight": 4, "type": "numeric",
  "thresholds": [{"min": 5, "score": 4}, {"min": 3, "score": 2}, {"min": 0, "score": 0}]
}
```

`thresholds` 按 `min` 降序匹配，取"值 ≥ min 的最高档"得分；提取不到数字得 0。

---

## 3. 候选数据表（data.csv）结构

表头 = `name, source, price` + 每个维度的 `field`（顺序随意，引擎按字段名对齐）。

```
name,source,price,gas_cert,anti_explosion,lumbar_basic,...
西昊Doro C300 Pro,评测榜,¥1599,SGS BIFMA Class4,防爆钢板,腰托,...
```

- `name` 商品名、`source` 出处、`price` 参考价（含 ¥ 或纯数字均可）。
- 维度列填**能核实的证据关键词**；查不到填 `未披露`（或 `待核`/`na`/`-`）。
- 文件顶部可用 `#` 写采集口径说明，引擎自动跳过 `#` 开头的行。

---

## 4. 新增品类实操步骤

1. **定大类**：在 `presets/<大类>/` 下建子目录，大类取 `home`（家居用品）/ `electronics`（智能电子产品）/ `gift`（礼品）之一；全新跨类可新建大类目录。
2. **写 config.json**：
   - 先列"底线硬条件"→ 否决项（`veto: true`）；
   - 再列"基础必备"→ 必选项；"体验核心"→ 重点项；"常规"→ 一般项；"加分"→ 选配项。
   - 给每个维度定 `weight`，让五层权重之和 = 100。
   - 每个 keyword 维度写清 `patterns`（用真实评测里出现的关键词）；numeric 维度定 `thresholds`。
3. **填 sample_data.csv**：放 3–5 款代表候选，能查到的写证据、查不到写 `未披露`。
4. **本地验证**：
   ```bash
   python scripts/score_engine.py --config presets/<大类>/<品类>/config.json \
     --data presets/<大类>/<品类>/sample_data.csv --out /tmp/verify
   python scripts/gen_html_scorer.py --config presets/<大类>/<品类>/config.json \
     --data presets/<大类>/<品类>/sample_data.csv --out presets/<大类>/<品类>/打分器.html
   ```
   检查排名是否合理、否决项是否生效、HTML 能否打开。
5. **（可选）联网调研**：新品类建议在写 `config.json` 前用公开评测/选购指南梳理"行家看重点"，再和用户确认权重，避免闭门造车。

---

## 5. 内置范例速查

| 大类目录 | 品类 | config 维度数 | 关键否决项 |
|----------|------|---------------|------------|
| `presets/home/ergo-chair/` | 人体工学椅 | 20 | 气压棒安全认证、防爆底盘 |
| `presets/electronics/smartwatch/` | 智能手表 | 19 | 安全认证(3C/CE)、防水等级 |
| `presets/gift/jigsaw-puzzle/` | 拼图 | 18 | 材质安全、正版授权 |
