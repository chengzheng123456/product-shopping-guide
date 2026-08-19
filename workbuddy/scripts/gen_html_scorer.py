#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
可交互 HTML 打分器生成器 v1
读取 config.json（+ 可选 data.csv 示例），生成一个单文件离线 HTML：
  - 每个候选一行，维度作为可编辑控件（keyword→下拉、numeric→数字框）
  - JS 实时复现 score_engine.py 的评分/否决/排名逻辑
  - 可“+ 添加候选”多条，底部自动出排名表
适用：大哥纯鼠标图形化操作，双击即可离线使用。
"""

import argparse
import csv
import io
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(BASE, "..", "assets", "scorer-template.html")

ENGINE_JS = r"""
const MISSING = new Set((CONFIG.missing_tokens && CONFIG.missing_tokens.map(t=>t.toLowerCase())) ||
  ["","未披露","待核","na","n/a","-","无数据"]);
function isMissing(v){ return v===null || v===undefined || MISSING.has(String(v).trim().toLowerCase()); }
function patternsOf(opt){
  if(opt.patterns) return opt.patterns;
  if(opt.all) return [opt.all];
  if(opt.any) return opt.any.map(k=>[k]);
  return [];
}
function scoreDim(dim, fact){
  if(isMissing(fact)) return null;
  if(dim.type === 'numeric'){
    const m = String(fact).match(/\d+/);
    if(!m) return 0;
    const v = parseInt(m[0],10);
    let best = null;
    dim.thresholds.slice().sort((a,b)=>b.min-a.min).forEach(t=>{ if(best===null && v>=t.min) best=t.score; });
    return best===null?0:best;
  }
  for(const opt of (dim.options||[])){
    const pats = patternsOf(opt);
    let hit = false;
    for(const pat of pats){
      if(pat.length>0 && pat.every(k=>String(fact).toLowerCase().includes(String(k).toLowerCase()))){ hit=true; break; }
    }
    if(hit) return opt.score;
  }
  return (dim.default_score!==undefined)?dim.default_score:0;
}
const dims = CONFIG.dimensions;
function dimOptions(dim){
  const opts = [{label:'— 未披露 —', score:null, missing:true}];
  let hasZero = false;
  for(const o of (dim.options||[])){ opts.push({label:o.label, score:o.score}); if(o.score===0) hasZero=true; }
  if(!hasZero) opts.push({label:'明确无 / 不达标', score:0});
  return opts;
}
function esc(s){ return String(s).replace(/[&<>]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c])); }
function buildGrid(){
  const grid = document.getElementById('grid');
  let html = '<table><thead><tr><th>录入序</th><th>商品名称</th><th>参考价</th>';
  for(const d of dims){
    html += '<th title="'+d.tier+'">'+esc(d.name)+'<br><span style="font-size:11px;color:#6b7280">('+d.weight+'分·'+d.tier+')</span></th>';
  }
  html += '<th>总分</th><th>已核满分</th><th>得分率</th><th>判定</th></tr></thead><tbody id="tbody"></tbody></table>';
  grid.innerHTML = html;
  const legend = document.getElementById('legend');
  legend.innerHTML = '五层框架：否决项(一票否决) · 必选项(基础) · 重点项(高权重) · 一般项(常规) · 选配项(加分)。'
    + '得分率 = 实际得分 / 已核实项满分。否决项全过 + 得分率≥80 优 / 60–79 良 / &lt;60 合格偏低；任一否决项不达标→不合格；否决项缺失→待核。';
  if(SAMPLE && SAMPLE.length){ SAMPLE.forEach(rec=>addRow(rec)); }
  else { addRow(); }
  recompute();
}
function setSelectByFact(sel, dim, fact){
  const s = scoreDim(dim, fact);
  if(s === null){ sel.value = '__missing__'; return; }
  for(const op of sel.options){ if(op.value === String(s)){ sel.value = op.value; return; } }
  sel.value = sel.options[sel.options.length-1].value;
}
function addRow(preset){
  const tb = document.getElementById('tbody');
  const tr = document.createElement('tr');
  tr.innerHTML = '<td class="rk"></td>'
    + '<td class="name"><input type="text" class="nm" placeholder="商品名"></td>'
    + '<td><input type="number" class="pr" placeholder="价格" style="width:90px"></td>';
  if(preset){ tr.querySelector('.nm').value = preset.name||''; tr.querySelector('.pr').value = (preset.price||'').replace(/[^\d]/g,''); }
  for(const d of dims){
    const td = document.createElement('td');
    if(d.type === 'numeric'){
      const inp = document.createElement('input');
      inp.type = 'number'; inp.className = 'fact'; inp.dataset.dim = d.name; inp.placeholder = '数值';
      if(preset && preset.facts && preset.facts[d.field]!==undefined) inp.value = String(preset.facts[d.field]).replace(/[^\d]/g,'');
      td.appendChild(inp);
    } else {
      const sel = document.createElement('select');
      sel.className = 'fact'; sel.dataset.dim = d.name;
      for(const o of dimOptions(d)){
        const op = document.createElement('option');
        op.value = (o.score===null)?'__missing__':String(o.score);
        op.textContent = o.label;
        sel.appendChild(op);
      }
      if(preset && preset.facts && preset.facts[d.field]!==undefined){ setSelectByFact(sel, d, preset.facts[d.field]); }
      else { sel.value = '__missing__'; }
      td.appendChild(sel);
    }
    tr.appendChild(td);
  }
  tr.innerHTML += '<td class="col-score ts"></td><td class="col-score vf"></td><td class="col-score rt"></td><td class="col-score vd"></td>';
  tb.appendChild(tr);
  tr.querySelectorAll('input,select').forEach(el=>{
    el.addEventListener('input', recompute);
    el.addEventListener('change', recompute);
  });
  recompute();
}
function rowScores(tr){
  const scores = {};
  for(const d of dims){
    const el = tr.querySelector('.fact[data-dim="'+CSS.escape(d.name)+'"]');
    if(!el) { scores[d.name] = null; continue; }
    if(d.type === 'numeric'){ scores[d.name] = scoreDim(d, el.value); }
    else { scores[d.name] = (el.value === '__missing__') ? null : parseInt(el.value,10); }
  }
  return scores;
}
function recompute(){
  const tb = document.getElementById('tbody');
  const arr = [];
  for(const tr of tb.children){
    const nm = (tr.querySelector('.nm').value || '').trim() || '(未命名)';
    const pr = tr.querySelector('.pr').value;
    const scores = rowScores(tr);
    let total = 0, verified = 0;
    for(const d of dims){ const s = scores[d.name]; if(s!==null){ total += s; verified += d.weight; } }
    const rate = verified ? Math.round(total/verified*100) : 0;
    let failed = false, unknown = false;
    for(const d of dims.filter(x=>x.veto)){ const s = scores[d.name]; if(s===0) failed = true; if(s===null) unknown = true; }
    let vstatus, verdict;
    if(failed){ vstatus = 2; verdict = '不合格(否决项不达标)'; }
    else if(unknown){ vstatus = 1; verdict = '待核(否决项需核实)'; }
    else { vstatus = 0; verdict = rate>=80?'优':(rate>=60?'良':'合格(得分率偏低)'); }
    arr.push({tr, nm, pr, total, verified, rate, vstatus, verdict});
  }
  arr.sort((a,b)=> (a.vstatus-b.vstatus) || (b.rate-a.rate));
  arr.forEach((r,i)=>{ r.tr.querySelector('.rk').textContent = i+1; });
  for(const r of arr){
    r.tr.querySelector('.ts').textContent = r.total;
    r.tr.querySelector('.vf').textContent = r.verified;
    r.tr.querySelector('.rt').textContent = r.rate + '%';
    const vc = r.vstatus===0?'ok':(r.vstatus===1?'warn':'bad');
    r.tr.querySelector('.vd').innerHTML = '<span class="tag '+vc+'">'+r.verdict+'</span>';
  }
  renderRank(arr);
  renderBudget();
}
function renderRank(arr){
  let html = '<table><thead><tr><th>排名</th><th>商品</th><th>参考价</th><th>否决</th><th>总分</th><th>得分率</th><th>判定</th></tr></thead><tbody>';
  arr.forEach((r,i)=>{
    const vc = r.vstatus===0?'ok':(r.vstatus===1?'warn':'bad');
    const vtxt = r.vstatus===0?'过':(r.vstatus===1?'待核':'不达标');
    html += '<tr><td>'+(i+1)+'</td><td>'+esc(r.nm)+'</td><td>'+esc(r.pr)+'</td>'
      + '<td><span class="tag '+vc+'">'+vtxt+'</span></td><td>'+r.total+'</td><td>'+r.rate+'%</td>'
      + '<td><span class="tag '+vc+'">'+r.verdict+'</span></td></tr>';
  });
  html += '</tbody></table>';
  document.getElementById('rankTable').innerHTML = html;
}
function renderBudget(){
  const tb = document.getElementById('tbody');
  const prices = [];
  for(const tr of tb.children){
    const p = tr.querySelector('.pr').value;
    const m = String(p).match(/\d+/);
    if(m) prices.push(parseInt(m[0],10));
  }
  if(prices.length){
    prices.sort((a,b)=>a-b);
    const n = prices.length;
    const mid = n%2 ? prices[(n-1)/2] : Math.round((prices[n/2-1]+prices[n/2])/2);
    document.getElementById('budgetInfo').textContent = '预算基准（参考价中位数）：¥' + mid;
  } else {
    document.getElementById('budgetInfo').textContent = '填入参考价后自动计算预算中位数';
  }
}
document.getElementById('addBtn').addEventListener('click', ()=>addRow());
document.getElementById('recalcBtn').addEventListener('click', recompute);
buildGrid();
"""


def load_sample(path, config):
    dims = config["dimensions"]
    fields = [d.get("field", d["name"]) for d in dims]
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fh:
        text = "".join(ln for ln in fh if not ln.lstrip().startswith("#"))
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        name = (row.get("name") or "").strip().lstrip("\ufeff")
        if not name:
            continue
        rows.append({
            "name": name,
            "price": (row.get("price") or "").strip(),
            "facts": {f: (row.get(f) or "").strip() for f in fields},
        })
    return rows


def main():
    ap = argparse.ArgumentParser(description="生成可交互 HTML 打分器")
    ap.add_argument("--config", required=True, help="品类配置 config.json")
    ap.add_argument("--data", default=None, help="可选示例数据 data.csv（注入初始候选）")
    ap.add_argument("--out", required=True, help="输出 html 路径")
    args = ap.parse_args()

    with open(args.config, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    sample = load_sample(args.data, cfg) if args.data else None

    with open(TEMPLATE, "r", encoding="utf-8") as fh:
        tpl = fh.read()

    html = (tpl
            .replace("__TITLE__", cfg.get("category", "商品"))
            .replace("__CONFIG_JSON__", json.dumps(cfg, ensure_ascii=False))
            .replace("__SAMPLE_JSON__", json.dumps(sample, ensure_ascii=False) if sample is not None else "null")
            .replace("__ENGINE_JS__", ENGINE_JS))

    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("已生成: {}".format(args.out))
    if sample is not None:
        print("已注入 {} 条示例候选".format(len(sample)))


if __name__ == "__main__":
    main()
