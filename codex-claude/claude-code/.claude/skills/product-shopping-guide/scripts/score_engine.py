#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
通用商品选购评分引擎 v1（品类无关 · 配置驱动）
================================================================
读取：品类配置 config.json  +  候选数据 data.csv
输出：评分汇总表.md / 评分汇总表.csv / 细项明细.csv  + 终端摘要

设计原则（通用化要点）：
  - 评分逻辑全部由 config.json 定义（维度/权重/五层分类/评分规则），引擎不含任何品类硬编码。
  - 缺失项透明：事实为空/未披露/待核/na/-  → 记 None（不计入得分、也不据此判不合格）。
  - 否决项独立判定：score==0 → 不达标(整体不合格)；score==None(缺失) → 待核；否则过。
  - 预算锚定：默认取候选参考价中位数，亦可 --budget N 覆盖。
  - 排名：否决失败(垫底) → 否决待核(中) → 否决通过(按得分率降序)。

评分规则类型：
  type=keyword : dim.options 列表，每项 {label, score, patterns?|all?|any?}；
                 命中规则 = 任一 pattern 内关键词全中(OR-of-AND)；首个命中取分；
                 无命中 → dim.default_score（默认 0）。
  type=numeric : dim.thresholds 列表，每项 {min, score}；取满足 min<=值 的最高 min 对应 score。

config.json 字段见 references/config-schema.md。
"""

import argparse
import csv
import io
import json
import os
import sys

DEFAULT_MISSING = ["", "未披露", "待核", "na", "n/a", "-", "无数据", "none", "null"]


# ---------------- 基础工具 ----------------
def is_missing(v, tokens):
    return (v or "").strip().lower() in tokens


def extract_int(text):
    try:
        s = "".join(ch for ch in str(text) if ch.isdigit())
        return int(s) if s else None
    except Exception:
        return None


def _patterns_of(opt):
    """把 option 的匹配描述归一为 patterns: list[list]，语义为『任一 pattern 内关键词全中』。"""
    if opt.get("patterns"):
        return opt["patterns"]
    if "all" in opt:
        return [opt["all"]]
    if "any" in opt:
        return [[k] for k in opt["any"]]
    return []


def keyword_match(opt, text):
    t = (text or "").lower()
    for pat in _patterns_of(opt):
        if pat and all(k.lower() in t for k in pat):
            return True
    return False


# ---------------- 单项打分 ----------------
def score_dimension(dim, fact, missing_tokens):
    """返回 int（得分）或 None（缺失/未披露）。"""
    if is_missing(fact, missing_tokens):
        return None
    dtype = dim.get("type", "keyword")
    if dtype == "numeric":
        v = extract_int(fact)
        if v is None:
            return 0
        best = None
        for th in sorted(dim.get("thresholds", []), key=lambda x: x["min"], reverse=True):
            if v >= th["min"]:
                best = th["score"]
                break
        return best if best is not None else 0
    # keyword（默认）
    for opt in dim.get("options", []):
        if keyword_match(opt, fact):
            return opt.get("score", 0)
    return dim.get("default_score", 0)


# ---------------- 汇总 ----------------
def evaluate(config, rows):
    dims = config["dimensions"]
    cats = config["categories"]
    missing_tokens = set(t.lower() for t in config.get("missing_tokens", DEFAULT_MISSING))
    cat_weight = {c: sum(d["weight"] for d in dims if d["tier"] == c) for c in cats}

    out = []
    for r in rows:
        scores = {}
        cat_sc = {c: 0 for c in cats}
        cat_full = {c: 0 for c in cats}
        for d in dims:
            f = r["facts"].get(d.get("field", d["name"]), "")
            sc = score_dimension(d, f, missing_tokens)
            scores[d["name"]] = sc
            if sc is not None:
                cat_sc[d["tier"]] += sc
                cat_full[d["tier"]] += d["weight"]
        veto_dims = [d for d in dims if d.get("veto")]
        veto_vals = [scores[d["name"]] for d in veto_dims]
        veto_failed = any(v == 0 for v in veto_vals)
        veto_unknown = any(v is None for v in veto_vals)
        total = sum(v for v in scores.values() if v is not None)
        verified_full = sum(d["weight"] for d in dims if scores[d["name"]] is not None)
        rate = round(total / verified_full * 100) if verified_full else 0

        if veto_failed:
            vstatus, verdict = "不达标", "不合格(否决项不达标)"
        elif veto_unknown:
            vstatus, verdict = "待核", "待核(否决项需核实)"
        else:
            vstatus, verdict = "过", "合格"
        if vstatus == "过":
            if rate >= 80:
                verdict = "优"
            elif rate >= 60:
                verdict = "良"
            else:
                verdict = "合格(得分率偏低)"

        out.append({
            "name": r["name"], "source": r.get("source", ""), "price": r.get("price", ""),
            "scores": scores, "cat_sc": cat_sc, "cat_full": cat_full,
            "total": total, "verified_full": verified_full, "rate": rate,
            "vstatus": vstatus, "verdict": verdict,
        })
    # 排序：否决失败(垫底) → 否决待核(中) → 否决通过(按得分率降序)
    out.sort(key=lambda x: (0 if x["vstatus"] == "过" else (1 if x["vstatus"] == "待核" else 2), -x["rate"]))
    for i, o in enumerate(out, 1):
        o["rank"] = i
    return out, cat_weight


def budget_median(rows):
    prices = []
    for r in rows:
        p = r.get("price", "")
        if p and not is_missing(p, set(DEFAULT_MISSING)):
            v = extract_int(p)
            if v and v > 0:
                prices.append(v)
    if not prices:
        return None
    prices.sort()
    n = len(prices)
    mid = prices[n // 2] if n % 2 else (prices[n // 2 - 1] + prices[n // 2]) / 2
    return mid, prices


# ---------------- 读取数据 ----------------
def load_rows(csv_path, config):
    dims = config["dimensions"]
    fields = [d.get("field", d["name"]) for d in dims]
    rows = []
    with open(csv_path, "r", encoding="utf-8-sig") as fh:
        text = "".join(ln for ln in fh if not ln.lstrip().startswith("#"))
    reader = csv.DictReader(io.StringIO(text))
    for r in reader:
        name = (r.get("name") or "").strip().lstrip("\ufeff")
        if not name:
            continue
        facts = {f: (r.get(f) or "").strip().lstrip("\ufeff") for f in fields}
        rows.append({
            "name": name,
            "source": (r.get("source") or "").strip().lstrip("\ufeff"),
            "price": (r.get("price") or "").strip().lstrip("\ufeff"),
            "facts": facts,
        })
    return rows


# ---------------- 导出 ----------------
def _cell(v):
    return "—" if v is None else str(v)


def export_markdown(config, results, cat_weight, path, budget, budget_is_user=False):
    cats = config["categories"]
    dims = config["dimensions"]
    lines = []
    lines.append("# {} 综合评分汇总表（{}分制）\n".format(config.get("category", "商品"), sum(cat_weight.values())))
    if budget is not None:
        if budget_is_user:
            lines.append("> **预算基准**：¥{}（用户指定）。得分率 = 实际得分 / 已核实项满分；"
                         "「—」=该维度公开信息未披露（不计入得分、也不判不合格）。".format(budget))
        else:
            lines.append("> **预算基准**：默认取候选参考价中位数 ¥{}。真实爆款销量价位常低于推荐中位数，"
                         "请结合自身预算判断。得分率 = 实际得分 / 已核实项满分；"
                         "「—」=该维度公开信息未披露（不计入得分、也不判不合格）。".format(budget))
    lines.append("> **判定**：否决项全过 + 得分率≥80 优 / 60–79 良 / <60 合格偏低；"
                 "任一否决项不达标 → 不合格；否决项缺失 → 待核（购买前须核实）。\n")

    # 汇总表
    head = "| 排名 | 商品 | 来源 | 参考价 | 否决 | " + " | ".join(
        "{}得/满".format(c) for c in cats) + " | 总分 | 已核满分 | 得分率 | 判定 |"
    sep = "|" + "---|" * (5 + len(cats) + 4)
    lines.append(head)
    lines.append(sep)
    for o in results:
        cells = [str(o["rank"]), o["name"], o["source"], o["price"], o["vstatus"]]
        cells += ["{}/{}".format(o["cat_sc"][c], o["cat_full"][c]) for c in cats]
        cells += [str(o["total"]), str(o["verified_full"]), "{}%".format(o["rate"]), o["verdict"]]
        lines.append("| " + " | ".join(cells) + " |")

    # 细项明细
    lines.append("")
    lines.append("## 细项得分明细（「—」为未披露）\n")
    dhead = "| 商品 | " + " | ".join(d["name"] for d in dims) + " | 得分率 |"
    dsep = "|" + "---|" * (len(dims) + 2)
    lines.append(dhead)
    lines.append(dsep)
    for o in results:
        row = [o["name"]] + [_cell(o["scores"][d["name"]]) for d in dims] + ["{}%".format(o["rate"])]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    lines.append("> 数据来源以各候选商品公开评测/商品页为准；未披露项已透明标注，购买前请以商品详情页/官方信息最终核实。\n")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def export_csv(config, results, path):
    cats = config["categories"]
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["排名", "商品", "来源", "参考价", "否决认证"] +
                   ["{}得".format(c) for c in cats] + ["{}满".format(c) for c in cats] +
                   ["总分", "已核满分", "得分率%", "判定"])
        for o in results:
            w.writerow([o["rank"], o["name"], o["source"], o["price"], o["vstatus"]] +
                       [o["cat_sc"][c] for c in cats] + [o["cat_full"][c] for c in cats] +
                       [o["total"], o["verified_full"], o["rate"], o["verdict"]])


def export_detail_csv(config, results, path):
    dims = config["dimensions"]
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["商品", "参考价"] + [d["name"] for d in dims] + ["总分", "得分率%", "判定"])
        for o in results:
            w.writerow([o["name"], o["price"]] + [_cell(o["scores"][d["name"]]) for d in dims] +
                       [o["total"], o["rate"], o["verdict"]])


# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser(description="通用商品选购评分引擎")
    ap.add_argument("--config", required=True, help="品类配置 config.json")
    ap.add_argument("--data", required=True, help="候选数据 data.csv")
    ap.add_argument("--out", default=".", help="输出目录（默认当前目录）")
    ap.add_argument("--budget", type=int, default=None, help="预算基准覆盖值（默认取参考价中位数）")
    args = ap.parse_args()

    with open(args.config, "r", encoding="utf-8") as fh:
        config = json.load(fh)
    rows = load_rows(args.data, config)
    if not rows:
        print("错误：未读取到任何候选数据，请检查 --data 文件。")
        sys.exit(1)

    results, cat_weight = evaluate(config, rows)
    median_info = budget_median(rows)
    budget_is_user = args.budget is not None
    budget = args.budget if budget_is_user else (median_info[0] if median_info else None)

    os.makedirs(args.out, exist_ok=True)
    export_markdown(config, results, cat_weight,
                    os.path.join(args.out, "评分汇总表.md"), budget, budget_is_user)
    export_csv(config, results, os.path.join(args.out, "评分汇总表.csv"))
    export_detail_csv(config, results, os.path.join(args.out, "细项明细.csv"))

    print("候选数: {}".format(len(rows)))
    if median_info:
        print("参考价中位数(预算基准): ¥{}".format(median_info[0]))
    if args.budget:
        print("用户指定预算: ¥{}".format(args.budget))
    print("-" * 70)
    for o in results:
        print("{} | {} | ¥{} | 否决{} | 总分{} | 已核满分{} | 得分率{}% | {}".format(
            o["rank"], o["name"], o["price"], o["vstatus"], o["total"],
            o["verified_full"], o["rate"], o["verdict"]))
    print("-" * 70)
    print("已生成: 评分汇总表.md / 评分汇总表.csv / 细项明细.csv")


if __name__ == "__main__":
    main()
