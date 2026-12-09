"""Hệ thống biểu đồ trực quan Pure SVG/HTML (Zero Altair / Zero Pandas): Gauge, Radar, 4 Pillars, BI & Trend."""

import html
import json
import math
from typing import Any, Dict, List, Optional, Tuple


def build_radial_gauge_html(score: float, grade: str, grade_title: str, grade_color: str, version_badge: str) -> str:
    """SVG Radial Gauge động cho điểm Viral Hero (0 - 100)."""
    clamped = max(0.0, min(100.0, float(score)))
    r, circ = 46.0, 2.0 * math.pi * 46.0
    col = grade_color if clamped > 0 else "#94A3B8"
    return (
        f'<div style="background:linear-gradient(180deg,#FFFFFF 0%,#F8FAFC 100%);border:1px solid #E2E8F0;border-radius:12px;padding:0.85rem 0.75rem 0.75rem;text-align:center;min-height:228px;display:flex;flex-direction:column;justify-content:space-between;align-items:center;">'
        f'<div style="font-size:0.71rem;font-weight:700;color:#64748B;text-transform:uppercase;letter-spacing:0.06em;">{html.escape(version_badge)}</div>'
        f'<div style="position:relative;width:136px;height:136px;margin:0.15rem auto;">'
        f'<svg viewBox="0 0 116 116" style="width:136px;height:136px;transform:rotate(-90deg);">'
        f'<circle cx="58" cy="58" r="53" fill="none" stroke="#EEF2F6" stroke-width="1.2" stroke-dasharray="3 4"/>'
        f'<circle cx="58" cy="58" r="{r}" fill="none" stroke="#E2E8F0" stroke-width="8.5"/>'
        f'<circle class="svg-ring-progress" cx="58" cy="58" r="{r}" fill="none" stroke="{col}" stroke-width="8.5" stroke-linecap="round" stroke-dasharray="{circ:.2f}" stroke-dashoffset="{circ * (1.0 - clamped / 100.0):.2f}"/>'
        f'</svg><div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;">'
        f'<div style="font-family:\'JetBrains Mono\',monospace;font-size:2rem;font-weight:700;color:#0F172A;line-height:1;letter-spacing:-0.03em;">{clamped:.1f}</div>'
        f'<div style="font-size:0.7rem;color:#64748B;font-weight:600;margin-top:3px;">/ 100 điểm</div></div></div>'
        f'<div style="display:inline-flex;align-items:center;gap:0.35rem;background:{col};color:#FFFFFF;font-size:0.72rem;font-weight:700;padding:4px 12px;border-radius:999px;letter-spacing:0.03em;box-shadow:0 2px 8px rgba(15,23,42,0.12);">'
        f'HẠNG {html.escape(grade)} · {html.escape(grade_title)}</div></div>'
    )


def build_radar_svg_html(breakdown_current: Dict[str, Any], breakdown_v1: Optional[Dict[str, Any]] = None) -> str:
    """SVG 4-Axis Radar Chart: Hook, Cosine, Pacing, CTA (chồng lớp v1 vs v2 + mốc 85đ)."""
    cx, cy, max_r = 195.0, 126.0, 74.0
    axes: List[Tuple[str, str, float, float, str, float]] = [
        ("Hook (25%)", "hook_score", 0.0, -1.0, "middle", -14.0),
        ("Bám tin (35%)", "trend_similarity_score", 1.0, 0.0, "start", 10.0),
        ("Cấu trúc (20%)", "pacing_score", 0.0, 1.0, "middle", 14.0),
        ("CTA (20%)", "cta_score", -1.0, 0.0, "end", -10.0),
    ]
    grid_parts: List[str] = []
    for lv in (25, 50, 75, 85, 100):
        pts = " ".join(f"{cx + ax * max_r * lv / 100:.1f},{cy + ay * max_r * lv / 100:.1f}" for _, _, ax, ay, _, _ in axes)
        fill_c = "rgba(16,185,129,0.035)" if lv == 85 else "none"
        stroke_c = "#10B981" if lv == 85 else "#E2E8F0"
        sw = "1.25" if lv == 85 else "1"
        dash = ' stroke-dasharray="3 3"' if lv == 85 else ""
        grid_parts.append(f'<polygon points="{pts}" fill="{fill_c}" stroke="{stroke_c}" stroke-width="{sw}"{dash}/>')
    grid = "".join(grid_parts)
    spokes = "".join(f'<line x1="{cx}" y1="{cy}" x2="{cx + ax * max_r:.1f}" y2="{cy + ay * max_r:.1f}" stroke="#E2E8F0" stroke-width="1"/>' for _, _, ax, ay, _, _ in axes)

    def _poly(b: Dict[str, Any]) -> Tuple[str, List[Tuple[float, float, float]]]:
        pts, coords = [], []
        for _, key, ax, ay, _, _ in axes:
            val = max(0.0, min(100.0, float(b.get(key, 0.0))))
            r = max_r * (max(6.0, val) / 100.0)
            px, py = cx + ax * r, cy + ay * r
            pts.append(f"{px:.1f},{py:.1f}")
            coords.append((px, py, val))
        return " ".join(pts), coords

    v1_layer = f'<polygon class="radar-poly" points="{_poly(breakdown_v1)[0]}" fill="rgba(148,163,184,0.18)" stroke="#94A3B8" stroke-width="1.8" stroke-dasharray="4 3"/>' if breakdown_v1 is not None else ""
    cur_col, cur_fill = ("#10B981", "rgba(16,185,129,0.24)") if breakdown_v1 is not None else ("#4F46E5", "rgba(79,70,229,0.20)")
    cur_pts, cur_coords = _poly(breakdown_current)
    dots = "".join(f'<circle class="radar-dot" cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="{cur_col}" stroke="#FFFFFF" stroke-width="1.6"/>' for px, py, _ in cur_coords)
    labels = "".join(
        f'<text x="{cx + ax * (max_r + 10.0) + (off if ax else 0.0):.1f}" y="{cy + ay * (max_r + 10.0) + (off if ax == 0 else -4.0):.1f}" text-anchor="{anc}" font-family="Plus Jakarta Sans,sans-serif" font-size="11" font-weight="600" fill="#334155">{html.escape(lbl)}</text>'
        f'<text x="{cx + ax * (max_r + 10.0) + (off if ax else 0.0):.1f}" y="{cy + ay * (max_r + 10.0) + (off if ax == 0 else -4.0) + 13.0:.1f}" text-anchor="{anc}" font-family="JetBrains Mono,monospace" font-size="11" font-weight="700" fill="{cur_col}">{val:.0f}đ</text>'
        for (lbl, _, ax, ay, anc, off), (_, _, val) in zip(axes, cur_coords)
    )
    legend = (
        '<span style="color:#64748B;">--- v1 Trước</span> · <span style="color:#059669;font-weight:700;">● v2 Sau</span> · <span style="color:#10B981;">┄ Chuẩn 85đ</span>'
        if breakdown_v1 is not None
        else '<span style="color:#4F46E5;font-weight:700;">● Điểm hiện tại</span> · <span style="color:#10B981;">┄ Vùng Hạng S (≥85đ)</span>'
    )
    return (
        f'<div style="background:linear-gradient(180deg,#FFFFFF 0%,#F8FAFC 100%);border:1px solid #E2E8F0;border-radius:12px;padding:0.65rem 0.7rem;text-align:center;min-height:228px;display:flex;flex-direction:column;justify-content:space-between;">'
        f'<svg viewBox="0 0 390 252" style="width:100%;max-height:186px;overflow:visible;">{grid}{spokes}{v1_layer}'
        f'<polygon class="radar-poly" points="{cur_pts}" fill="{cur_fill}" stroke="{cur_col}" stroke-width="2.4"/>{dots}{labels}</svg>'
        f'<div style="font-size:0.7rem;color:#64748B;margin-top:2px;">{legend}</div></div>'
    )


def build_four_pillars_html(breakdown_current: Dict[str, Any], breakdown_v1: Optional[Dict[str, Any]] = None) -> str:
    """4 thanh tiến trình trụ cột XAI kèm mốc chuẩn 85đ và delta v1 -> v2."""
    pillars = (
        ("Hook mở đầu", "25%", "hook_score"),
        ("Độ bám tin gốc (Cosine)", "35%", "trend_similarity_score"),
        ("Cấu trúc & Nhịp điệu", "20%", "pacing_score"),
        ("Kêu gọi tương tác (CTA)", "20%", "cta_score"),
    )
    rows: List[str] = []
    for label, weight, key in pillars:
        cur = round(max(0.0, min(100.0, float(breakdown_current.get(key, 0.0)))), 1)
        col = "#10B981" if cur >= 85.0 else ("#4F46E5" if cur >= 65.0 else "#F59E0B")
        v1_bar, delta_html = "", ""
        if breakdown_v1 is not None:
            v1_val = round(max(0.0, min(100.0, float(breakdown_v1.get(key, 0.0)))), 1)
            diff = round(cur - v1_val, 1)
            v1_bar = f'<div class="pillar-fill-v1" style="width:{v1_val:.1f}%;"></div>'
            if diff > 0:
                delta_html = f'<span class="pillar-delta" style="background:#DCFCE7;color:#15803D;">+{diff:.0f}đ</span>'
            elif diff < 0:
                delta_html = f'<span class="pillar-delta" style="background:#FEE2E2;color:#B91C1C;">{diff:.0f}đ</span>'
        rows.append(
            f'<div><div class="pillar-header-row"><span class="pillar-name">{html.escape(label)} <span class="pillar-weight">{weight}</span></span>'
            f'<span class="pillar-score-grp" style="color:{col};">{delta_html}<span>{cur:.0f}/100</span></span></div>'
            f'<div class="pillar-track">{v1_bar}<div class="pillar-fill-cur" style="width:{cur:.1f}%;background:{col};"></div>'
            f'<div class="pillar-target-mark" title="Chuẩn Hạng S (85đ)"></div></div></div>'
        )
    legend = (
        '<div style="display:flex;justify-content:space-between;align-items:center;font-size:0.69rem;color:#64748B;margin-top:0.2rem;">'
        '<span>Vạch xanh lá = mốc Hạng S (85đ)</span>'
        '<span><span style="color:#059669;font-weight:700;">■ ≥85đ</span> · <span style="color:#4F46E5;font-weight:700;">■ 65–84đ</span> · <span style="color:#D97706;font-weight:700;">■ &lt;65đ</span></span></div>'
    )
    return f'<div class="pillar-list">{"".join(rows)}{legend}</div>'


def build_experiment_trend_html(history: List[Dict[str, Any]]) -> str:
    """Pure SVG grouped bar chart so sánh v1 vs v2 qua các lượt thực nghiệm + đường ngưỡng 85đ."""
    if not history:
        return ""
    n = len(history)
    pad_l, pad_r, pad_t, pad_b, ch = 36, 16, 26, 36, 178
    w = max(560, pad_l + pad_r + n * 76)
    h = pad_t + ch + pad_b
    y_of = lambda v: pad_t + ch * (1.0 - max(0.0, min(100.0, float(v))) / 100.0)
    grid = "".join(
        f'<line x1="{pad_l}" y1="{y_of(lv):.1f}" x2="{w - pad_r}" y2="{y_of(lv):.1f}" stroke="#E2E8F0" stroke-width="1"/>'
        f'<text x="{pad_l - 6}" y="{y_of(lv) + 3:.1f}" text-anchor="end" font-family="JetBrains Mono,monospace" font-size="10" fill="#64748B">{lv}</text>'
        for lv in (0, 25, 50, 75, 100)
    )
    y85 = y_of(85)
    t85 = (
        f'<line x1="{pad_l}" y1="{y85:.1f}" x2="{w - pad_r}" y2="{y85:.1f}" stroke="#10B981" stroke-width="1.6" stroke-dasharray="5 4"/>'
        f'<text x="{w - pad_r - 2}" y="{y85 - 5:.1f}" text-anchor="end" font-family="Plus Jakarta Sans,sans-serif" font-size="10" font-weight="700" fill="#059669">Hạng S (85đ)</text>'
    )
    slot = (w - pad_l - pad_r) / n
    bw = min(22.0, slot * 0.30)
    bars: List[str] = []
    for idx, rec in enumerate(history):
        cx = pad_l + slot * (idx + 0.5)
        v1 = float(rec.get("score_v1", rec.get("v1_score", 0.0)))
        v2 = float(rec.get("score_v2", rec.get("v2_score", 0.0)))
        y1, y2 = y_of(v1), y_of(v2)
        h1, h2 = pad_t + ch - y1, pad_t + ch - y2
        bars.append(
            f'<rect x="{cx - bw - 2:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{max(1.0, h1):.1f}" rx="4" fill="#94A3B8"/>'
            f'<text x="{cx - bw / 2 - 2:.1f}" y="{y1 - 4:.1f}" text-anchor="middle" font-family="JetBrains Mono,monospace" font-size="9.5" fill="#475569">{v1:.1f}</text>'
            f'<rect x="{cx + 2:.1f}" y="{y2:.1f}" width="{bw:.1f}" height="{max(1.0, h2):.1f}" rx="4" fill="#10B981"/>'
            f'<text x="{cx + bw / 2 + 2:.1f}" y="{y2 - 4:.1f}" text-anchor="middle" font-family="JetBrains Mono,monospace" font-size="9.5" font-weight="700" fill="#047857">{v2:.1f}</text>'
            f'<text x="{cx:.1f}" y="{pad_t + ch + 18:.1f}" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="11" font-weight="600" fill="#334155">Lượt #{idx + 1}</text>'
        )
    legend = (
        '<div style="display:flex;justify-content:flex-end;gap:14px;font-size:11.5px;color:#475569;margin-bottom:4px;font-family:\'Plus Jakarta Sans\',sans-serif;">'
        '<span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#94A3B8;margin-right:5px;"></span>v1 (Bản nháp)</span>'
        '<span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#10B981;margin-right:5px;"></span>v2 (Sau tối ưu)</span></div>'
    )
    return (
        f'<div style="background:#FFFFFF;border:1px solid #E2E8F0;border-radius:12px;padding:0.75rem 0.9rem;">{legend}'
        f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:245px;display:block;">{grid}{t85}{"".join(bars)}</svg></div>'
    )


def build_keywords_bi_html(top_keywords: List[Any]) -> str:
    """Interactive BI HTML/CSS/JS cho Top Từ Khóa TF-IDF (hỗ trợ cả tuple (kw, score) và dict)."""
    items: List[Dict[str, Any]] = []
    for i, item in enumerate(top_keywords[:8], start=1):
        if isinstance(item, (tuple, list)) and len(item) >= 2:
            kw, sc = str(item[0]), float(item[1])
        elif isinstance(item, dict):
            kw, sc = str(item.get("keyword", "")), float(item.get("score", 0.0))
        else:
            continue
        items.append({"rank": i, "kw": kw, "score": round(sc, 1)})
    max_s = max((it["score"] for it in items), default=1.0) or 1.0
    for it in items:
        it["pct"] = round((it["score"] / max_s) * 100.0, 1)
    payload = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    return (
        """<!DOCTYPE html><html><head><meta charset="utf-8"/><style>*{box-sizing:border-box;margin:0;padding:0;font-family:'Plus Jakarta Sans',-apple-system,sans-serif}html,body{background:transparent;color:#0F172A;overflow:hidden}.board{display:flex;flex-direction:column;gap:8px;padding:4px 2px 2px}.row{display:grid;grid-template-columns:28px minmax(115px,155px) 1fr 56px;align-items:center;gap:10px;padding:6px 10px;border-radius:10px;border:1px solid transparent;transition:all .18s ease;cursor:pointer}.row:hover{background:#F8FAFC;border-color:#E2E8F0;transform:translateX(2px)}.board.hovering .row:not(:hover){opacity:.48}.rank{width:24px;height:24px;border-radius:7px;display:flex;align-items:center;justify-content:center;font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:700;background:#F1F5F9;color:#475569}.rank.r1{background:linear-gradient(135deg,#4F46E5,#6366F1);color:#FFF;box-shadow:0 2px 6px rgba(79,70,229,.28)}.rank.r2{background:#EEF2FF;color:#4338CA}.rank.r3{background:#ECFEFF;color:#0E7490}.kw{font-size:12.5px;font-weight:600;color:#1E293B;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.row.top1 .kw{font-weight:700;color:#0F172A}.track{position:relative;height:13px;background:#F1F5F9;border-radius:999px;overflow:hidden;box-shadow:inset 0 1px 2px rgba(15,23,42,.05)}.fill{height:100%;width:0%;border-radius:999px;transition:width .72s cubic-bezier(.22,1,.36,1)}.fill.t1{background:linear-gradient(90deg,#4F46E5,#0EA5E9)}.fill.t2{background:linear-gradient(90deg,#6366F1,#38BDF8)}.fill.t3{background:linear-gradient(90deg,#818CF8,#93C5FD)}.val{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:700;color:#334155;text-align:right}.row.top1 .val{color:#4F46E5}.axis-note{display:flex;justify-content:space-between;align-items:center;padding:4px 10px 0;font-size:11px;color:#64748B;border-top:1px dashed #E2E8F0;margin-top:4px}.tip{position:fixed;pointer-events:none;z-index:99;background:#0F172A;color:#F8FAFC;font-size:11.5px;padding:7px 10px;border-radius:8px;box-shadow:0 8px 20px rgba(15,23,42,.22);opacity:0;transition:opacity .12s ease;white-space:nowrap}.tip.show{opacity:1}.tip b{color:#38BDF8}</style></head><body><div class="board" id="board"></div><div class="axis-note"><span>Thang đo: TF-IDF N-grams (1–3) chuẩn hóa 0–100</span><span>Rê chuột vào thanh để soi trọng số</span></div><div class="tip" id="tip"></div><script>"""
        f"const DATA={payload};const board=document.getElementById('board'),tip=document.getElementById('tip');"
        """DATA.forEach((it,idx)=>{const r=document.createElement('div');r.className='row'+(it.rank===1?' top1':'');const rc=it.rank===1?'r1':(it.rank===2?'r2':(it.rank===3?'r3':''));const fc=it.rank===1?'t1':(it.rank<=3?'t2':'t3');r.innerHTML=`<div class="rank ${rc}">#${it.rank}</div><div class="kw" title="${it.kw}">${it.kw}</div><div class="track"><div class="fill ${fc}" data-w="${Math.max(8,it.pct)}%"></div></div><div class="val">${it.score.toFixed(1)}</div>`;r.addEventListener('mouseenter',()=>{board.classList.add('hovering');tip.innerHTML=`#${it.rank} <b>${it.kw}</b> · TF-IDF: <b>${it.score.toFixed(1)}</b> (${it.pct}% đỉnh)`;tip.classList.add('show')});r.addEventListener('mousemove',e=>{tip.style.left=Math.min(window.innerWidth-230,e.clientX+12)+'px';tip.style.top=Math.max(8,e.clientY-36)+'px'});r.addEventListener('mouseleave',()=>{board.classList.remove('hovering');tip.classList.remove('show')});board.appendChild(r);setTimeout(()=>{const f=r.querySelector('.fill');if(f)f.style.width=f.dataset.w},45+idx*55)});</script></body></html>"""
    )


def build_sentiment_bi_html(sentiment: Dict[str, Any]) -> str:
    """Interactive BI SVG Donut cho Sắc Thái Dư Luận (đọc key positive/neutral/negative chuẩn NLP)."""
    pos = round(float(sentiment.get("positive", sentiment.get("positive_pct", 0.0))), 1)
    neu = round(float(sentiment.get("neutral", sentiment.get("neutral_pct", 0.0))), 1)
    neg = round(float(sentiment.get("negative", sentiment.get("negative_pct", 0.0))), 1)
    slices = [
        {"key": "pos", "label": "Tích cực", "val": pos, "color": "#10B981", "bg": "#ECFDF5", "text": "#047857"},
        {"key": "neu", "label": "Trung tính", "val": neu, "color": "#94A3B8", "bg": "#F8FAFC", "text": "#334155"},
        {"key": "neg", "label": "Tiêu cực", "val": neg, "color": "#EF4444", "bg": "#FEF2F2", "text": "#B91C1C"},
    ]
    dom = max(slices, key=lambda x: x["val"])
    payload = json.dumps(slices, ensure_ascii=False).replace("</", "<\\/")
    dom_json = json.dumps(dom, ensure_ascii=False).replace("</", "<\\/")
    return (
        """<!DOCTYPE html><html><head><meta charset="utf-8"/><style>*{box-sizing:border-box;margin:0;padding:0;font-family:'Plus Jakarta Sans',-apple-system,sans-serif}html,body{background:transparent;color:#0F172A;overflow:hidden}.shell{display:flex;flex-direction:column;align-items:center;gap:14px;padding:4px 2px 2px}.donut-wrap{position:relative;width:184px;height:184px;display:flex;align-items:center;justify-content:center}svg{width:184px;height:184px;overflow:visible}.arc{fill:none;stroke-width:24;cursor:pointer;transition:stroke-width .2s ease,opacity .2s ease,stroke-dashoffset .85s cubic-bezier(.22,1,.36,1)}.arc.active{stroke-width:29}.arc.dim{opacity:.32}.center{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;pointer-events:none;text-align:center}.c-val{font-family:'JetBrains Mono',monospace;font-size:28px;font-weight:700;color:#0F172A;line-height:1.05;letter-spacing:-.03em}.c-lbl{font-size:12px;font-weight:700;color:#64748B;margin-top:4px}.pills{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;width:100%}.pill{border-radius:10px;padding:9px 8px;border:1px solid #E2E8F0;background:#FFF;text-align:center;cursor:pointer;transition:all .18s ease}.pill:hover,.pill.active{transform:translateY(-2px);box-shadow:0 6px 14px rgba(15,23,42,.08)}.p-head{display:flex;align-items:center;justify-content:center;gap:5px;margin-bottom:3px}.dot{width:8px;height:8px;border-radius:999px;flex-shrink:0}.p-lbl{font-size:11px;font-weight:600;color:#475569}.p-val{font-family:'JetBrains Mono',monospace;font-size:16px;font-weight:700}</style></head><body>"""
        f"""<div class="shell"><div class="donut-wrap"><svg viewBox="0 0 184 184" id="donut"><circle cx="92" cy="92" r="68" fill="none" stroke="#F1F5F9" stroke-width="24"/></svg><div class="center"><div class="c-val" id="cVal">0.0%</div><div class="c-lbl" id="cLbl">{dom['label']}</div></div></div><div class="pills" id="pills"></div></div><script>"""
        f"""const SLICES={payload};const DOM={dom_json};const NS='http://www.w3.org/2000/svg',svg=document.getElementById('donut'),pills=document.getElementById('pills'),cVal=document.getElementById('cVal'),cLbl=document.getElementById('cLbl'),R=68,C=2*Math.PI*R,tot=SLICES.reduce((a,b)=>a+b.val,0)||100,arcs=[],pillEls=[];let acc=0;"""
        """function focusSlice(k){const t=k?SLICES.find(s=>s.key===k):DOM;cVal.textContent=t.val.toFixed(1)+'%';cVal.style.color=k?t.text:'#0F172A';cLbl.textContent=t.label;arcs.forEach((a,i)=>{const s=SLICES[i];a.classList.toggle('active',k===s.key);a.classList.toggle('dim',Boolean(k&&k!==s.key))});pillEls.forEach((p,i)=>{const s=SLICES[i];p.classList.toggle('active',k===s.key);p.style.borderColor=k===s.key?s.color:'#E2E8F0';p.style.background=k===s.key?s.bg:'#FFF'})}"""
        """SLICES.forEach(s=>{const sl=(s.val/tot)*C,rot=-90+(acc/tot)*360;acc+=s.val;const c=document.createElementNS(NS,'circle');c.setAttribute('cx','92');c.setAttribute('cy','92');c.setAttribute('r',String(R));c.setAttribute('class','arc');c.setAttribute('stroke',s.color);c.setAttribute('stroke-dasharray',`${Math.max(0,sl-2)} ${C}`);c.setAttribute('stroke-dashoffset',String(sl));c.setAttribute('transform',`rotate(${rot} 92 92)`);c.addEventListener('mouseenter',()=>focusSlice(s.key));c.addEventListener('mouseleave',()=>focusSlice(null));svg.appendChild(c);arcs.push(c);const p=document.createElement('div');p.className='pill';p.innerHTML=`<div class="p-head"><span class="dot" style="background:${s.color}"></span><span class="p-lbl">${s.label}</span></div><div class="p-val" style="color:${s.text}">${s.val.toFixed(1)}%</div>`;p.addEventListener('mouseenter',()=>focusSlice(s.key));p.addEventListener('mouseleave',()=>focusSlice(null));pills.appendChild(p);pillEls.push(p)});"""
        """requestAnimationFrame(()=>{arcs.forEach((a,i)=>setTimeout(()=>a.setAttribute('stroke-dashoffset','0'),60+i*120));const t0=performance.now();function tick(n){const t=Math.min(1,(n-t0)/820),e=1-Math.pow(1-t,3);cVal.textContent=(DOM.val*e).toFixed(1)+'%';if(t<1)requestAnimationFrame(tick);else cVal.textContent=DOM.val.toFixed(1)+'%'}requestAnimationFrame(tick)});</script></body></html>"""
    )
