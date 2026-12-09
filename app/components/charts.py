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
        f'<div class="gauge-card"><div style="font-size:0.7rem;font-weight:700;color:#64748B;text-transform:uppercase;letter-spacing:0.06em;">{html.escape(version_badge)}</div>'
        f'<div class="gauge-svg-wrap"><svg viewBox="0 0 110 110" width="128" height="128">'
        f'<circle cx="55" cy="55" r="{r}" fill="none" stroke="#F1F5F9" stroke-width="9"/>'
        f'<circle cx="55" cy="55" r="39" fill="none" stroke="#E2E8F0" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<circle cx="55" cy="55" r="{r}" fill="none" stroke="{col}" stroke-width="9" stroke-linecap="round" '
        f'stroke-dasharray="{circ:.2f}" stroke-dashoffset="{circ * (1.0 - clamped / 100.0):.2f}" transform="rotate(-90 55 55)" '
        f'style="transition:stroke-dashoffset 0.7s cubic-bezier(0.22,1,0.36,1);"/></svg>'
        f'<div class="gauge-center-text"><div class="gauge-score-num">{clamped:.1f}</div><div class="gauge-score-den">/ 100 điểm</div></div></div>'
        f'<div class="grade-pill-solid" style="background:{col};">HẠNG {html.escape(grade)} · {html.escape(grade_title)}</div></div>'
    )


def build_radar_svg_html(breakdown_current: Dict[str, Any], breakdown_v1: Optional[Dict[str, Any]] = None) -> str:
    """SVG Radar 4 trục (Hook, Bám tin, Cấu trúc, CTA) với lớp đối chiếu v1 vs v2 và vòng chuẩn 85đ."""
    cx, cy, max_r = 128.0, 96.0, 62.0
    axes = [("Hook (25%)", "hook_score", -math.pi / 2), ("Bám tin (35%)", "trend_similarity_score", 0.0), ("Cấu trúc (20%)", "pacing_score", math.pi / 2), ("CTA (20%)", "cta_score", math.pi)]
    pts = lambda sc: " ".join(f"{cx + max_r * (max(0.0, min(100.0, s)) / 100.0) * math.cos(a):.1f},{cy + max_r * (max(0.0, min(100.0, s)) / 100.0) * math.sin(a):.1f}" for (_, _, a), s in zip(axes, sc))
    cur_s = [float(breakdown_current.get(k, 0.0)) for _, k, _ in axes]
    v1_s = [float(breakdown_v1.get(k, 0.0)) for _, k, _ in axes] if breakdown_v1 else None
    is_v2 = v1_s is not None
    main_col, main_fill = ("#10B981", "rgba(16,185,129,0.22)") if is_v2 else ("#4F46E5", "rgba(79,70,229,0.20)")
    grid = "".join(f'<polygon points="{pts([lv]*4)}" fill="none" stroke="#E2E8F0" stroke-width="1"/>' for lv in (25, 50, 75, 100))
    ref85 = f'<polygon points="{pts([85.0]*4)}" fill="none" stroke="#10B981" stroke-width="1" stroke-dasharray="3 3" opacity="0.65"/>'
    spokes = "".join(f'<line x1="{cx}" y1="{cy}" x2="{cx + max_r * math.cos(a):.1f}" y2="{cy + max_r * math.sin(a):.1f}" stroke="#E2E8F0" stroke-width="1"/>' for _, _, a in axes)
    v1_poly = f'<polygon points="{pts(v1_s)}" fill="rgba(148,163,184,0.16)" stroke="#94A3B8" stroke-width="1.6" stroke-dasharray="4 3"/>' if v1_s else ""
    cur_poly = f'<polygon points="{pts(cur_s)}" fill="{main_fill}" stroke="{main_col}" stroke-width="2.2"/>'
    dots = "".join(
        f'<circle cx="{cx + max_r * (max(0.0, min(100.0, s)) / 100.0) * math.cos(a):.1f}" cy="{cy + max_r * (max(0.0, min(100.0, s)) / 100.0) * math.sin(a):.1f}" r="3.4" fill="{main_col}" stroke="#FFF" stroke-width="1.3"/>'
        for (_, _, a), s in zip(axes, cur_s)
    )
    lpos = [(cx, cy - max_r - 17, "middle"), (cx + max_r + 10, cy - 3, "start"), (cx, cy + max_r + 14, "middle"), (cx - max_r - 10, cy - 3, "end")]
    labels = "".join(
        f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{an}" font-size="9.5" font-weight="700" fill="#334155">{lb}</text>'
        f'<text x="{lx:.1f}" y="{ly + 11.5:.1f}" text-anchor="{an}" font-size="9" font-weight="700" fill="{main_col}">{s:.0f}đ</text>'
        for (lb, _, _), (lx, ly, an), s in zip(axes, lpos, cur_s)
    )
    legend = (
        '<span style="color:#64748B;">--- v1 Trước</span> · <span style="color:#059669;font-weight:700;">● v2 Sau</span> · <span style="color:#10B981;">--- Chuẩn 85đ</span>'
        if is_v2 else '<span style="color:#4F46E5;font-weight:700;">● Hiện tại</span> · <span style="color:#10B981;">--- Chuẩn 85đ</span>'
    )
    return f'<div class="radar-card"><svg viewBox="0 0 256 196" width="100%" style="max-width:270px;height:auto;">{grid}{ref85}{spokes}{v1_poly}{cur_poly}{dots}{labels}</svg><div style="font-size:0.7rem;color:#64748B;margin-top:2px;">{legend}</div></div>'


def build_four_pillars_html(breakdown_current: Dict[str, Any], breakdown_v1: Optional[Dict[str, Any]] = None) -> str:
    """Hiển thị 4 thanh tiến trình trụ cột với mốc chuẩn 85đ và huy hiệu Δ (v1 → v2)."""
    pillars = [("Hook mở đầu", "25%", "hook_score"), ("Độ bám tin gốc (Cosine)", "35%", "trend_similarity_score"), ("Cấu trúc & Nhịp điệu", "20%", "pacing_score"), ("Kêu gọi tương tác (CTA)", "20%", "cta_score")]
    rows: List[str] = []
    for name, w, key in pillars:
        cur = max(0.0, min(100.0, float(breakdown_current.get(key, 0.0))))
        col = "#10B981" if cur >= 85 else ("#4F46E5" if cur >= 65 else "#F59E0B")
        d_html = ""
        if breakdown_v1 is not None:
            d = round(cur - float(breakdown_v1.get(key, 0.0)), 1)
            if abs(d) >= 0.5:
                d_html = f'<span class="pillar-delta {"up" if d > 0 else "down"}">{"+" if d > 0 else ""}{d:.0f}đ</span>'
        rows.append(
            f'<div class="pillar-item"><div class="pillar-head"><div class="pillar-name">{name} <span class="pillar-weight">{w}</span></div>'
            f'<div class="pillar-score-wrap">{d_html}<span class="pillar-score" style="color:{col};">{cur:.0f}/100</span></div></div>'
            f'<div class="pillar-track"><div class="pillar-fill" style="width:{cur:.1f}%;background:{col};"></div><div class="pillar-target" title="Ngưỡng Hạng S: 85đ"></div></div></div>'
        )
    return f'<div class="pillar-list">{"".join(rows)}<div class="pillar-foot"><span>Vạch xanh lá = mốc Hạng S (85đ)</span><span><b style="color:#10B981;">■ ≥85đ</b> · <b style="color:#4F46E5;">■ 65–84đ</b> · <b style="color:#F59E0B;">■ &lt;65đ</b></span></div></div>'


def build_experiment_trend_html(history: List[Dict[str, Any]]) -> str:
    """Biểu đồ SVG đối chứng điểm Viral v1 → v2 theo từng mẫu thực nghiệm (thay thế hoàn toàn Altair)."""
    recent = history[-10:]
    if not recent:
        return '<div style="padding:1rem;text-align:center;color:#64748B;font-size:0.84rem;">Chưa có dữ liệu thực nghiệm.</div>'
    w, h, ml, mr, mt, mb = 680.0, 236.0, 36.0, 16.0, 24.0, 34.0
    pw, ph = w - ml - mr, h - mt - mb
    y_of = lambda s: mt + ph * (1.0 - max(0.0, min(100.0, s)) / 100.0)
    grid = "".join(f'<line x1="{ml}" y1="{y_of(v):.1f}" x2="{w - mr}" y2="{y_of(v):.1f}" stroke="#E2E8F0" stroke-width="1"/><text x="{ml - 6}" y="{y_of(v) + 3.5:.1f}" text-anchor="end" font-size="9.5" fill="#94A3B8">{v}</text>' for v in (0, 25, 50, 75, 100))
    y85 = y_of(85.0)
    ref85 = f'<line x1="{ml}" y1="{y85:.1f}" x2="{w - mr}" y2="{y85:.1f}" stroke="#10B981" stroke-width="1.4" stroke-dasharray="4 3"/><text x="{w - mr - 2}" y="{y85 - 4:.1f}" text-anchor="end" font-size="9.5" font-weight="700" fill="#059669">Mốc Hạng S (85đ)</text>'
    slot, bw = pw / max(1, len(recent)), min(22.0, (pw / max(1, len(recent))) * 0.30)
    bars: List[str] = []
    for i, rec in enumerate(recent):
        cx = ml + slot * (i + 0.5)
        for dx, val, col in ((-bw - 2, float(rec.get("score_v1", 0.0)), "#94A3B8"), (2, float(rec.get("score_v2", 0.0)), "#4F46E5")):
            by = y_of(val)
            bars.append(f'<rect x="{cx + dx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{max(2.0, mt + ph - by):.1f}" rx="4" fill="{col}"><title>#{i + 1}: {val:.1f}đ</title></rect><text x="{cx + dx + bw / 2:.1f}" y="{by - 4:.1f}" text-anchor="middle" font-size="9.5" font-weight="700" fill="{col}">{val:.0f}</text>')
        bars.append(f'<text x="{cx:.1f}" y="{h - 12:.1f}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#475569">#{i + 1}</text>')
    return (
        f'<div style="background:#FFF;border:1px solid #E2E8F0;border-radius:12px;padding:0.75rem 0.9rem 0.5rem;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.25rem;font-size:0.75rem;color:#475569;">'
        f'<span><strong>So sánh điểm Viral theo từng mẫu thử</strong></span><span><b style="color:#94A3B8;">■ v1 Ban đầu</b> &nbsp; <b style="color:#4F46E5;">■ v2 Đã tối ưu</b></span></div>'
        f'<svg viewBox="0 0 {w:.0f} {h:.0f}" width="100%" style="height:245px;display:block;">{grid}{ref85}{"".join(bars)}</svg></div>'
    )


def build_keywords_bi_html(keywords: List[Tuple[str, float]]) -> str:
    """Biểu đồ xếp hạng Top Từ Khóa TF-IDF chuẩn BI (hiệu ứng trượt theo tầng & count-up)."""
    items = [{"rank": i, "kw": str(kw), "val": round(float(v), 1)} for i, (kw, v) in enumerate(keywords[:8], 1)]
    scale_max = max(12.0, max((it["val"] for it in items), default=15.0) * 1.12)
    payload = json.dumps(items, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e")
    return (
        f"""<!DOCTYPE html><html><head><meta charset="utf-8"/><style>*{{box-sizing:border-box;margin:0;padding:0;font-family:'Plus Jakarta Sans',-apple-system,sans-serif}}html,body{{background:transparent;color:#0F172A;overflow:hidden;padding:2px 2px 0 0}}.board{{display:flex;flex-direction:column;gap:7px}}.row{{display:grid;grid-template-columns:28px minmax(110px,142px) 1fr 48px;align-items:center;gap:10px;padding:4px 8px;border-radius:10px;transition:background .18s,transform .18s;cursor:default}}.row:hover{{background:#F8FAFC;transform:translateX(3px)}}.rank{{width:24px;height:22px;border-radius:6px;display:flex;align-items:center;justify-content:center;font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:700;background:#F1F5F9;color:#64748B}}.rank.top1{{background:#EEF2FF;color:#4338CA;border:1px solid #C7D2FE}}.rank.top2{{background:#EFF6FF;color:#2563EB}}.rank.top3{{background:#ECFEFF;color:#0891B2}}.kw{{font-size:12.5px;font-weight:700;color:#1E293B;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}.track{{position:relative;height:14px;background:#F1F5F9;border-radius:999px;overflow:hidden}}.fill{{height:100%;width:0%;border-radius:999px;background:linear-gradient(90deg,#6366F1,#4F46E5);transition:width .85s cubic-bezier(.22,1,.36,1)}}.fill.top1{{background:linear-gradient(90deg,#4F46E5,#06B6D4)}}.row:hover .fill{{filter:brightness(1.08);box-shadow:0 0 10px rgba(79,70,229,.32)}}.val{{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:700;color:#312E81;text-align:right}}.axis-note{{margin-top:3px;padding:0 8px;display:flex;justify-content:space-between;font-size:10.5px;color:#94A3B8}}</style></head><body>"""
        f"""<div class="board" id="board"></div><div class="axis-note"><span>Thang điểm trọng số TF-IDF (%)</span><span>0% ···· {scale_max:.0f}%</span></div><script>"""
        f"""const DATA={payload};const MAX_V={scale_max:.4f};const board=document.getElementById('board');DATA.forEach((it,i)=>{{const r=document.createElement('div');r.className='row';r.title=`#${{it.rank}} "${{it.kw}}" — Trọng số TF-IDF: ${{it.val.toFixed(1)}}%`;const rc=it.rank===1?'top1':(it.rank===2?'top2':(it.rank===3?'top3':''));r.innerHTML=`<div class="rank ${{rc}}">#${{it.rank}}</div><div class="kw"></div><div class="track"><div class="${{it.rank===1?'fill top1':'fill'}}" id="f_${{i}}"></div></div><div class="val" id="v_${{i}}">0.0%</div>`;r.querySelector('.kw').textContent=it.kw;board.appendChild(r);}});"""
        """requestAnimationFrame(()=>{DATA.forEach((it,i)=>{const p=Math.max(4,Math.min(100,(it.val/MAX_V)*100));setTimeout(()=>{const f=document.getElementById('f_'+i);if(f)f.style.width=p.toFixed(1)+'%';const v=document.getElementById('v_'+i),t0=performance.now();function tick(n){const t=Math.min(1,(n-t0)/720),e=1-Math.pow(1-t,3);if(v)v.textContent=(it.val*e).toFixed(1)+'%';if(t<1)requestAnimationFrame(tick);}requestAnimationFrame(tick);},i*65);});});</script></body></html>"""
    )


def build_sentiment_bi_html(sentiment: Dict[str, Any]) -> str:
    """Biểu đồ Donut sắc thái dư luận chuẩn BI (animation xoay mượt, hover nổi lát cắt & đồng bộ 3 thẻ KPI)."""
    slices = [
        {"key": "pos", "label": "Tích cực", "val": round(float(sentiment.get("positive", 50.0)), 1), "color": "#10B981", "text": "#059669", "border": "#A7F3D0", "bg": "#ECFDF5"},
        {"key": "neu", "label": "Trung tính", "val": round(float(sentiment.get("neutral", 40.0)), 1), "color": "#F59E0B", "text": "#D97706", "border": "#FDE68A", "bg": "#FFFBEB"},
        {"key": "neg", "label": "Tiêu cực", "val": round(float(sentiment.get("negative", 10.0)), 1), "color": "#F43F5E", "text": "#E11D48", "border": "#FECDD3", "bg": "#FFF1F2"},
    ]
    dom = max(slices, key=lambda s: s["val"])
    payload = json.dumps(slices, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e")
    dom_json = json.dumps(dom, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e")
    return (
        """<!DOCTYPE html><html><head><meta charset="utf-8"/><style>*{box-sizing:border-box;margin:0;padding:0;font-family:'Plus Jakarta Sans',-apple-system,sans-serif}html,body{background:transparent;color:#0F172A;overflow:hidden}.shell{display:flex;flex-direction:column;align-items:center;gap:12px;padding-top:2px}.donut-wrap{position:relative;width:184px;height:184px;display:flex;align-items:center;justify-content:center}svg{width:184px;height:184px;overflow:visible}.arc{fill:none;stroke-width:24;cursor:pointer;transition:stroke-dashoffset .95s cubic-bezier(.22,1,.36,1),stroke-width .2s,opacity .2s}.arc.dim{opacity:.38}.arc.active{stroke-width:28;filter:drop-shadow(0 3px 8px rgba(15,23,42,.18))}.center{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;pointer-events:none;text-align:center}.c-val{font-family:'JetBrains Mono',monospace;font-size:26px;font-weight:800;color:#0F172A;line-height:1.05}.c-lbl{font-size:11.5px;font-weight:700;color:#64748B;margin-top:3px}.pills{width:100%;display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.pill{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:7px 8px;text-align:center;cursor:pointer;transition:transform .16s,border-color .16s,background .16s}.pill:hover,.pill.active{transform:translateY(-2px)}.p-val{font-family:'JetBrains Mono',monospace;font-size:14.5px;font-weight:800;line-height:1.2}.p-lbl{font-size:11px;font-weight:600;color:#64748B;margin-top:2px;display:flex;align-items:center;justify-content:center;gap:5px}.dot{width:7px;height:7px;border-radius:50%;display:inline-block}</style></head><body>"""
        f"""<div class="shell"><div class="donut-wrap"><svg viewBox="0 0 184 184" id="donut"><circle cx="92" cy="92" r="68" fill="none" stroke="#F1F5F9" stroke-width="24"/></svg><div class="center"><div class="c-val" id="cVal">0.0%</div><div class="c-lbl" id="cLbl">{dom['label']}</div></div></div><div class="pills" id="pills"></div></div><script>"""
        f"""const SLICES={payload};const DOM={dom_json};const NS='http://www.w3.org/2000/svg',svg=document.getElementById('donut'),pills=document.getElementById('pills'),cVal=document.getElementById('cVal'),cLbl=document.getElementById('cLbl'),R=68,C=2*Math.PI*R,tot=SLICES.reduce((a,b)=>a+b.val,0)||100,arcs=[],pillEls=[];let acc=0;"""
        """function focusSlice(k){const t=k?SLICES.find(s=>s.key===k):DOM;cVal.textContent=t.val.toFixed(1)+'%';cVal.style.color=k?t.text:'#0F172A';cLbl.textContent=t.label;arcs.forEach((a,i)=>{const s=SLICES[i];a.classList.toggle('active',k===s.key);a.classList.toggle('dim',!!k&&k!==s.key);});pillEls.forEach((p,i)=>{const s=SLICES[i],on=k===s.key;p.classList.toggle('active',on);p.style.background=on?s.bg:'#F8FAFC';p.style.borderColor=on?s.border:'#E2E8F0';});}"""
        """SLICES.forEach(s=>{const sl=(s.val/tot)*C,rot=-90+(acc/tot)*360;acc+=s.val;const c=document.createElementNS(NS,'circle');c.setAttribute('cx','92');c.setAttribute('cy','92');c.setAttribute('r',String(R));c.setAttribute('class','arc');c.setAttribute('stroke',s.color);c.setAttribute('stroke-dasharray',`${Math.max(0,sl-2).toFixed(2)} ${C.toFixed(2)}`);c.setAttribute('stroke-dashoffset',C.toFixed(2));c.setAttribute('transform',`rotate(${rot.toFixed(2)} 92 92)`);c.addEventListener('mouseenter',()=>focusSlice(s.key));c.addEventListener('mouseleave',()=>focusSlice(null));svg.appendChild(c);arcs.push(c);const p=document.createElement('div');p.className='pill';p.innerHTML=`<div class="p-val" style="color:${s.text}">${s.val.toFixed(1)}%</div><div class="p-lbl"><span class="dot" style="background:${s.color}"></span>${s.label}</div>`;p.addEventListener('mouseenter',()=>focusSlice(s.key));p.addEventListener('mouseleave',()=>focusSlice(null));pills.appendChild(p);pillEls.push(p);});"""
        """requestAnimationFrame(()=>{arcs.forEach((a,i)=>setTimeout(()=>a.setAttribute('stroke-dashoffset','0'),60+i*120));const t0=performance.now();function tick(n){const t=Math.min(1,(n-t0)/820),e=1-Math.pow(1-t,3);cVal.textContent=(DOM.val*e).toFixed(1)+'%';if(t<1)requestAnimationFrame(tick);}requestAnimationFrame(tick);});</script></body></html>"""
    )
