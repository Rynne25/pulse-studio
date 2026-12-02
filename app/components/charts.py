"""
HỆ THỐNG BIỂU ĐỒ TRỰC QUAN (ALTAIR & SVG)
- Top từ khóa TF-IDF có track nền, xếp hạng #1-#8 và nhãn % trực tiếp
- Donut sắc thái cộng đồng có KPI trung tâm & nền trong suốt hoàn toàn
- Animated SVG Radial Score Gauge đa vòng
- Interactive SVG 4-Axis Radar Chart (hỗ trợ chồng lớp v1 vs v2)
- Altair Grouped Bar 4 Trụ Cột có nhãn điểm trực tiếp + ngưỡng 85đ Hạng S
- Biểu đồ xu hướng cải thiện thực nghiệm v1 -> v2 (Tab 3)
"""

import html
import json
import math
from typing import Dict, List, Optional, Tuple, Any
import pandas as pd
import altair as alt


def build_keywords_bar_chart(keywords: List[Tuple[str, float]]) -> alt.LayerChart:
    """Biểu đồ cột ngang có track nền & nhãn trực tiếp cho Top từ khóa TF-IDF (%)."""
    records = [
        {"Nhãn": f"#{idx}. {kw}", "Từ khóa": f"#{kw}", "Độ nóng (%)": round(float(val), 1), "Hạng": idx}
        for idx, (kw, val) in enumerate(keywords[:8], start=1)
    ]
    df = pd.DataFrame(records)
    max_val = max((r["Độ nóng (%)"] for r in records), default=20.0)
    x_max = max(18.0, round(max_val * 1.25, 1))
    df["track_max"] = x_max

    hover = alt.selection_point(on="pointerover", empty=True)

    base = alt.Chart(df).encode(
        y=alt.Y(
            "Nhãn:N",
            sort=alt.SortField(field="Hạng", order="ascending"),
            title=None,
            axis=alt.Axis(
                labelLimit=165,
                labelOverlap=False,
                labelPadding=10,
                labelFont="Plus Jakarta Sans",
                labelFontSize=12,
                labelFontWeight="bold",
                labelColor="#1E293B",
                ticks=False,
                domain=False,
            ),
        )
    )

    tracks = base.mark_bar(cornerRadius=6, height=22, color="#F1F5F9").encode(
        x=alt.X("track_max:Q", scale=alt.Scale(domain=[0, x_max]), title=None)
    )

    bars = base.mark_bar(cornerRadius=6, height=22).encode(
        x=alt.X(
            "Độ nóng (%):Q",
            scale=alt.Scale(domain=[0, x_max]),
            title="Trọng số TF-IDF (%)",
            axis=alt.Axis(gridColor="#F1F5F9", labelColor="#64748B", titleColor="#64748B", titleFontSize=11),
        ),
        color=alt.Color(
            "Độ nóng (%):Q",
            scale=alt.Scale(range=["#818CF8", "#4F46E5"]),
            legend=None,
        ),
        opacity=alt.condition(hover, alt.value(1.0), alt.value(0.82)),
        tooltip=[
            alt.Tooltip("Hạng:Q", title="Xếp hạng"),
            alt.Tooltip("Từ khóa:N", title="Cụm từ khóa"),
            alt.Tooltip("Độ nóng (%):Q", format=".1f", title="Trọng số (%)"),
        ],
    ).add_params(hover)

    labels = base.mark_text(
        align="left",
        baseline="middle",
        dx=7,
        font="JetBrains Mono",
        fontSize=11,
        fontWeight="bold",
        color="#312E81",
    ).encode(
        x=alt.X("Độ nóng (%):Q"),
        text=alt.Text("Độ nóng (%):Q", format=".1f"),
    )

    return (
        alt.layer(tracks, bars, labels)
        .properties(height=252)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
    )


def build_sentiment_donut_chart(sentiment: Dict[str, Any]) -> alt.LayerChart:
    """Biểu đồ Donut sắc thái dư luận có KPI lớn ở tâm."""
    pos = round(float(sentiment.get("positive", 50.0)), 1)
    neu = round(float(sentiment.get("neutral", 40.0)), 1)
    neg = round(float(sentiment.get("negative", 10.0)), 1)

    df = pd.DataFrame([
        {"Sắc thái": "Tích cực", "Tỷ lệ": pos},
        {"Sắc thái": "Trung tính", "Tỷ lệ": neu},
        {"Sắc thái": "Tiêu cực", "Tỷ lệ": neg},
    ])

    dominant = max(
        [("Tích cực", pos, "#059669"), ("Trung tính", neu, "#D97706"), ("Tiêu cực", neg, "#E11D48")],
        key=lambda item: item[1],
    )
    df_center = pd.DataFrame([{"val": f"{dominant[1]:.1f}%", "lbl": dominant[0]}])

    hover = alt.selection_point(on="pointerover", empty=True)

    arc = (
        alt.Chart(df)
        .mark_arc(innerRadius=52, outerRadius=78, cornerRadius=5, padAngle=0.035)
        .encode(
            theta=alt.Theta("Tỷ lệ:Q", stack=True),
            color=alt.Color(
                "Sắc thái:N",
                scale=alt.Scale(
                    domain=["Tích cực", "Trung tính", "Tiêu cực"],
                    range=["#10B981", "#F59E0B", "#F43F5E"],
                ),
                legend=None,
            ),
            opacity=alt.condition(hover, alt.value(1.0), alt.value(0.86)),
            tooltip=["Sắc thái:N", alt.Tooltip("Tỷ lệ:Q", format=".1f", title="Tỷ lệ (%)")],
        )
        .add_params(hover)
    )

    center_val = (
        alt.Chart(df_center)
        .mark_text(font="JetBrains Mono", fontSize=17, fontWeight="bold", dy=-7, color=dominant[2])
        .encode(text="val:N")
    )
    center_lbl = (
        alt.Chart(df_center)
        .mark_text(font="Plus Jakarta Sans", fontSize=11, fontWeight="bold", dy=11, color="#64748B")
        .encode(text="lbl:N")
    )

    return (
        alt.layer(arc, center_val, center_lbl)
        .properties(height=182, padding={"left": 4, "right": 4, "top": 2, "bottom": 2})
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
    )


def build_radial_gauge_html(
    score: float,
    grade: str,
    grade_title: str,
    grade_color: str,
    version_badge: str,
) -> str:
    """Tạo SVG Radial Gauge động cho điểm Viral Hero (0 - 100)."""
    clamped = max(0.0, min(100.0, float(score)))
    radius = 46.0
    circumference = 2.0 * math.pi * radius
    dashoffset = round(circumference * (1.0 - clamped / 100.0), 2)

    safe_grade = html.escape(str(grade))
    safe_title = html.escape(str(grade_title))
    safe_color = html.escape(str(grade_color))
    safe_ver = html.escape(str(version_badge))

    return f"""
    <div style="background:linear-gradient(180deg,#FFFFFF 0%,#F8FAFC 100%);border:1px solid #E2E8F0;border-radius:12px;padding:0.8rem 0.65rem;text-align:center;min-height:228px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;">
        <div style="font-size:0.68rem;font-weight:700;letter-spacing:0.06em;color:#64748B;text-transform:uppercase;">
            {safe_ver}
        </div>
        <div style="position:relative;width:124px;height:124px;margin:0.1rem auto;">
            <svg viewBox="0 0 120 120" width="124" height="124" style="transform:rotate(-90deg);">
                <circle cx="60" cy="60" r="54" fill="none" stroke="#E2E8F0" stroke-width="1" stroke-dasharray="2 4" />
                <circle cx="60" cy="60" r="{radius}" fill="none" stroke="#E2E8F0" stroke-width="9.5" />
                <circle
                    class="svg-ring-progress"
                    cx="60" cy="60" r="{radius}" fill="none"
                    stroke="{safe_color}" stroke-width="9.5" stroke-linecap="round"
                    stroke-dasharray="{circumference:.2f}"
                    stroke-dashoffset="{dashoffset}"
                />
            </svg>
            <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;">
                <span style="font-family:'JetBrains Mono',monospace;font-size:1.72rem;font-weight:700;color:#0F172A;line-height:1;">{clamped:.1f}</span>
                <span style="font-size:0.68rem;font-weight:600;color:#64748B;margin-top:3px;">/ 100 điểm</span>
            </div>
        </div>
        <div style="display:inline-block;background:{safe_color};color:#FFFFFF;font-weight:700;font-size:0.7rem;padding:4px 10px;border-radius:999px;letter-spacing:0.02em;white-space:nowrap;">
            HẠNG {safe_grade} · {safe_title}
        </div>
    </div>
    """


def build_radar_svg_html(
    breakdown_current: Dict[str, Any],
    breakdown_v1: Optional[Dict[str, Any]] = None,
) -> str:
    """Vẽ biểu đồ mạng nhện SVG 4 Trụ Cột Vàng (rộng thoáng, không cắt chữ, hỗ trợ chồng lớp v1 vs v2)."""
    cx, cy, max_r = 195.0, 124.0, 68.0
    axes = [
        ("Hook (25%)", "hook_score", 0.0, -1.0, "middle", -18.0),
        ("Bám tin (35%)", "trend_similarity_score", 1.0, 0.0, "start", 12.0),
        ("Cấu trúc (20%)", "pacing_score", 0.0, 1.0, "middle", 14.0),
        ("CTA (20%)", "cta_score", -1.0, 0.0, "end", -12.0),
    ]

    grid_polys: List[str] = []
    for level in (25, 50, 75, 100):
        r = max_r * (level / 100.0)
        pts = " ".join(f"{cx + ax * r:.1f},{cy + ay * r:.1f}" for _, _, ax, ay, _, _ in axes)
        grid_polys.append(f'<polygon points="{pts}" fill="none" stroke="#E2E8F0" stroke-width="1" />')

    target_r = max_r * 0.85
    target_pts = " ".join(f"{cx + ax * target_r:.1f},{cy + ay * target_r:.1f}" for _, _, ax, ay, _, _ in axes)
    grid_polys.append(
        f'<polygon points="{target_pts}" fill="rgba(16, 185, 129, 0.06)" stroke="#10B981" stroke-width="1.3" stroke-dasharray="4 3" opacity="0.85" />'
    )

    axis_lines = "".join(
        f'<line x1="{cx}" y1="{cy}" x2="{cx + ax * max_r:.1f}" y2="{cy + ay * max_r:.1f}" stroke="#CBD5E1" stroke-width="1" />'
        for _, _, ax, ay, _, _ in axes
    )

    def _poly_coords(b: Dict[str, Any]) -> Tuple[str, List[Tuple[float, float, float]]]:
        pts_str_list: List[str] = []
        coords: List[Tuple[float, float, float]] = []
        for _, key, ax, ay, _, _ in axes:
            val = max(0.0, min(100.0, float(b.get(key, 0.0))))
            r = max_r * (max(6.0, val) / 100.0)
            px = cx + ax * r
            py = cy + ay * r
            pts_str_list.append(f"{px:.1f},{py:.1f}")
            coords.append((px, py, val))
        return " ".join(pts_str_list), coords

    v1_layer = ""
    if breakdown_v1 is not None:
        v1_pts, _ = _poly_coords(breakdown_v1)
        v1_layer = (
            f'<polygon class="radar-poly" points="{v1_pts}" fill="rgba(148, 163, 184, 0.18)" '
            f'stroke="#94A3B8" stroke-width="1.8" stroke-dasharray="4 3" />'
        )

    cur_color = "#10B981" if breakdown_v1 is not None else "#4F46E5"
    cur_fill = "rgba(16, 185, 129, 0.24)" if breakdown_v1 is not None else "rgba(79, 70, 229, 0.20)"
    cur_pts, cur_coords = _poly_coords(breakdown_current)
    cur_layer = f'<polygon class="radar-poly" points="{cur_pts}" fill="{cur_fill}" stroke="{cur_color}" stroke-width="2.4" />'

    dots = "".join(
        f'<circle class="radar-dot" cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="{cur_color}" stroke="#FFFFFF" stroke-width="1.6" />'
        for px, py, _ in cur_coords
    )

    labels_svg = ""
    for (lbl, _key, ax, ay, anchor, off), (_, _, val) in zip(axes, cur_coords):
        lx = cx + ax * (max_r + 10.0)
        ly = cy + ay * (max_r + 10.0) + (off if ax == 0 else -4.0)
        if ax != 0:
            lx += off
        labels_svg += (
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
            f'font-family="Plus Jakarta Sans, sans-serif" font-size="11" font-weight="600" fill="#334155">{html.escape(lbl)}</text>'
            f'<text x="{lx:.1f}" y="{ly + 13.0:.1f}" text-anchor="{anchor}" '
            f'font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="{cur_color}">{val:.0f}đ</text>'
        )

    legend_html = (
        '<span style="color:#64748B;">--- v1 Trước</span> · <span style="color:#059669;font-weight:700;">● v2 Sau</span> · <span style="color:#10B981;">┄ Chuẩn 85đ</span>'
        if breakdown_v1 is not None
        else '<span style="color:#4F46E5;font-weight:700;">● Điểm hiện tại</span> · <span style="color:#10B981;">┄ Vùng Hạng S (≥85đ)</span>'
    )

    return f"""
    <div style="background:linear-gradient(180deg,#FFFFFF 0%,#F8FAFC 100%);border:1px solid #E2E8F0;border-radius:12px;padding:0.65rem 0.7rem;text-align:center;min-height:228px;display:flex;flex-direction:column;justify-content:space-between;">
        <svg viewBox="0 0 390 252" style="width:100%;max-height:186px;overflow:visible;">
            {''.join(grid_polys)}
            {axis_lines}
            {v1_layer}
            {cur_layer}
            {dots}
            {labels_svg}
        </svg>
        <div style="font-size:0.7rem;color:#64748B;margin-top:2px;">
            {legend_html}
        </div>
    </div>
    """


def build_four_pillars_html(
    breakdown_current: Dict[str, Any],
    breakdown_v1: Optional[Dict[str, Any]] = None,
) -> str:
    """Hiển thị 4 thanh tiến trình trụ cột với mốc chuẩn 85đ và huy hiệu Δ (v1 → v2)."""
    pillars = [
        ("Hook mở đầu", "25%", "hook_score"),
        ("Độ bám tin gốc (Cosine)", "35%", "trend_similarity_score"),
        ("Cấu trúc & Nhịp điệu", "20%", "pacing_score"),
        ("Kêu gọi tương tác (CTA)", "20%", "cta_score"),
    ]
    rows_html: List[str] = []
    for label, weight, key in pillars:
        cur_val = round(max(0.0, min(100.0, float(breakdown_current.get(key, 0.0)))), 1)
        bar_color = "#10B981" if cur_val >= 85.0 else ("#4F46E5" if cur_val >= 65.0 else "#F59E0B")

        v1_fill_html = ""
        delta_html = ""
        if breakdown_v1 is not None:
            v1_val = round(max(0.0, min(100.0, float(breakdown_v1.get(key, 0.0)))), 1)
            diff = round(cur_val - v1_val, 1)
            v1_fill_html = f'<div class="pillar-fill-v1" style="width:{v1_val:.1f}%;"></div>'
            if diff > 0:
                delta_html = f'<span class="pillar-delta" style="background:#DCFCE7;color:#15803D;">+{diff:.0f}đ</span>'
            elif diff < 0:
                delta_html = f'<span class="pillar-delta" style="background:#FEE2E2;color:#B91C1C;">{diff:.0f}đ</span>'

        rows_html.append(
            f"""
            <div>
                <div class="pillar-header-row">
                    <span class="pillar-name">{html.escape(label)} <span class="pillar-weight">{weight}</span></span>
                    <span class="pillar-score-grp" style="color:{bar_color};">
                        {delta_html}
                        <span>{cur_val:.0f}/100</span>
                    </span>
                </div>
                <div class="pillar-track">
                    {v1_fill_html}
                    <div class="pillar-fill-cur" style="width:{cur_val:.1f}%;background:{bar_color};"></div>
                    <div class="pillar-target-mark" title="Chuẩn Hạng S (85đ)"></div>
                </div>
            </div>
            """
        )

    legend = (
        '<div style="display:flex;justify-content:space-between;align-items:center;font-size:0.69rem;color:#64748B;margin-top:0.2rem;">'
        '<span>Vạch xanh lá = mốc Hạng S (85đ)</span>'
        '<span><span style="color:#059669;font-weight:700;">■ ≥85đ</span> · <span style="color:#4F46E5;font-weight:700;">■ 65–84đ</span> · <span style="color:#D97706;font-weight:700;">■ &lt;65đ</span></span>'
        '</div>'
    )
    return f'<div class="pillar-list">{"".join(rows_html)}{legend}</div>'


def build_four_pillars_altair(
    breakdown_current: Dict[str, Any],
    breakdown_v1: Optional[Dict[str, Any]] = None,
) -> alt.LayerChart:
    """Biểu đồ Altair 4 Trụ Cột kèm nhãn điểm trực tiếp & vạch ngưỡng 85đ Hạng S."""
    standards = [
        ("1. Hook (25%)", "hook_score"),
        ("2. Độ bám tin (35%)", "trend_similarity_score"),
        ("3. Cấu trúc (20%)", "pacing_score"),
        ("4. CTA (20%)", "cta_score"),
    ]

    rule_df = pd.DataFrame([{"target": 85.0}])
    target_rule = alt.Chart(rule_df).mark_rule(
        strokeDash=[5, 4], color="#10B981", strokeWidth=1.8
    ).encode(x="target:Q")

    y_axis_cfg = alt.Axis(
        labelLimit=175,
        labelOverlap=False,
        labelPadding=8,
        labelFont="Plus Jakarta Sans",
        labelFontWeight="bold",
        labelColor="#1E293B",
        domain=False,
        ticks=False,
    )

    if breakdown_v1 is not None:
        rows = []
        for label, key in standards:
            rows.append({
                "Trụ cột": label,
                "Phiên bản": "v1 (Trước)",
                "Điểm": round(float(breakdown_v1.get(key, 0.0)), 1),
            })
            rows.append({
                "Trụ cột": label,
                "Phiên bản": "v2 (Sau tối ưu)",
                "Điểm": round(float(breakdown_current.get(key, 0.0)), 1),
            })
        df = pd.DataFrame(rows)
        bars = (
            alt.Chart(df)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                y=alt.Y("Trụ cột:N", sort=None, title=None, axis=y_axis_cfg),
                x=alt.X("Điểm:Q", scale=alt.Scale(domain=[0, 112]), title="Điểm số (0 - 100 · Vạch xanh = 85đ)"),
                color=alt.Color(
                    "Phiên bản:N",
                    scale=alt.Scale(domain=["v1 (Trước)", "v2 (Sau tối ưu)"], range=["#94A3B8", "#10B981"]),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                yOffset="Phiên bản:N",
                tooltip=["Trụ cột:N", "Phiên bản:N", alt.Tooltip("Điểm:Q", format=".1f")],
            )
        )
        labels = (
            alt.Chart(df)
            .mark_text(align="left", baseline="middle", dx=4, font="JetBrains Mono", fontSize=10, fontWeight="bold", color="#334155")
            .encode(
                y=alt.Y("Trụ cột:N", sort=None),
                yOffset="Phiên bản:N",
                x=alt.X("Điểm:Q"),
                text=alt.Text("Điểm:Q", format=".0f"),
            )
        )
        return (
            alt.layer(bars, labels, target_rule)
            .properties(height=230)
            .configure(background="transparent")
            .configure_view(strokeWidth=0)
        )

    rows = [
        {"Trụ cột": label, "Điểm": round(float(breakdown_current.get(key, 0.0)), 1)}
        for label, key in standards
    ]
    df = pd.DataFrame(rows)
    base = alt.Chart(df).encode(y=alt.Y("Trụ cột:N", sort=None, title=None, axis=y_axis_cfg))
    bars = base.mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5, height=22).encode(
        x=alt.X("Điểm:Q", scale=alt.Scale(domain=[0, 110]), title="Điểm số (Vạch xanh nét đứt = 85đ Hạng S)"),
        color=alt.condition(alt.datum["Điểm"] >= 85, alt.value("#10B981"), alt.value("#4F46E5")),
        tooltip=["Trụ cột:N", alt.Tooltip("Điểm:Q", format=".1f")],
    )
    labels = base.mark_text(
        align="left", baseline="middle", dx=6, font="JetBrains Mono", fontSize=11, fontWeight="bold", color="#1E293B"
    ).encode(
        x=alt.X("Điểm:Q"),
        text=alt.Text("Điểm:Q", format=".1f"),
    )
    return (
        alt.layer(bars, labels, target_rule)
        .properties(height=188)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
    )


def build_experiment_trend_altair(history: List[Dict[str, Any]]) -> alt.LayerChart:
    """Biểu đồ tăng trưởng thực nghiệm v1 -> v2 kèm vùng Hạng S và nhãn trực tiếp (Tab 3)."""
    rows = []
    for idx, rec in enumerate(history, start=1):
        label = f"Mẫu #{idx}"
        rows.append({"Mẫu": label, "Thứ tự": idx, "Phiên bản": "Trước tối ưu (v1)", "Điểm": round(float(rec.get("score_v1", 0.0)), 1)})
        rows.append({"Mẫu": label, "Thứ tự": idx, "Phiên bản": "Sau tối ưu (v2)", "Điểm": round(float(rec.get("score_v2", 0.0)), 1)})

    df = pd.DataFrame(rows)
    order = [f"Mẫu #{i}" for i in range(1, len(history) + 1)]

    bars = (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(
            x=alt.X("Mẫu:N", sort=order, title="Thứ tự mẫu thực nghiệm", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Điểm:Q", scale=alt.Scale(domain=[0, 110]), title="Điểm Viral (0 - 100)"),
            color=alt.Color(
                "Phiên bản:N",
                scale=alt.Scale(domain=["Trước tối ưu (v1)", "Sau tối ưu (v2)"], range=["#94A3B8", "#4F46E5"]),
                legend=alt.Legend(orient="top", title=None),
            ),
            xOffset="Phiên bản:N",
            tooltip=["Mẫu:N", "Phiên bản:N", alt.Tooltip("Điểm:Q", format=".1f")],
        )
    )

    labels = (
        alt.Chart(df)
        .mark_text(dy=-7, font="JetBrains Mono", fontSize=10.5, fontWeight="bold", color="#1E293B")
        .encode(
            x=alt.X("Mẫu:N", sort=order),
            xOffset="Phiên bản:N",
            y=alt.Y("Điểm:Q"),
            text=alt.Text("Điểm:Q", format=".1f"),
        )
    )

    rule_s = alt.Chart(pd.DataFrame([{"y": 85.0}])).mark_rule(
        strokeDash=[5, 4], color="#10B981", strokeWidth=1.8
    ).encode(y="y:Q")

    return (
        alt.layer(bars, labels, rule_s)
        .properties(height=265)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
    )


def build_keywords_bi_html(keywords: List[Tuple[str, float]]) -> str:
    """Biểu đồ xếp hạng Top Từ Khóa TF-IDF chuẩn Dashboard BI (không cắt chữ, hiệu ứng trượt theo tầng & count-up)."""
    items = [
        {"rank": idx, "kw": str(kw), "val": round(float(val), 1)}
        for idx, (kw, val) in enumerate(keywords[:8], start=1)
    ]
    max_val = max((it["val"] for it in items), default=15.0)
    scale_max = max(12.0, max_val * 1.12)
    payload_json = json.dumps(items, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e")

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@600;700&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap');
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: transparent;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: #0F172A;
    overflow: hidden;
  }}
  .wrap {{
    display: flex;
    flex-direction: column;
    gap: 7px;
    padding: 4px 2px 2px 2px;
    position: relative;
  }}
  .row {{
    display: grid;
    grid-template-columns: 32px minmax(118px, 162px) 1fr 50px;
    align-items: center;
    gap: 9px;
    padding: 4px 7px;
    border-radius: 9px;
    transition: background-color 0.18s ease, transform 0.18s ease;
    cursor: default;
  }}
  .row:hover {{
    background: #F8FAFC;
    transform: translateX(2px);
  }}
  .badge {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    font-weight: 700;
    text-align: center;
    padding: 2px 0;
    border-radius: 6px;
    border: 1px solid #E2E8F0;
    background: #F8FAFC;
    color: #475569;
  }}
  .badge.r1 {{ background: #FEF3C7; color: #B45309; border-color: #FDE68A; }}
  .badge.r2 {{ background: #F1F5F9; color: #334155; border-color: #CBD5E1; }}
  .badge.r3 {{ background: #FFEDD5; color: #C2410C; border-color: #FDBA74; }}
  .kw {{
    font-size: 12.5px;
    font-weight: 600;
    color: #1E293B;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .track {{
    position: relative;
    height: 11px;
    background: #F1F5F9;
    border-radius: 999px;
    overflow: hidden;
  }}
  .fill {{
    height: 100%;
    width: 0%;
    border-radius: 999px;
    background: linear-gradient(90deg, #818CF8 0%, #4F46E5 100%);
    transition: width 0.72s cubic-bezier(0.22, 1, 0.36, 1), filter 0.2s ease;
  }}
  .row.top .fill {{
    background: linear-gradient(90deg, #6366F1 0%, #4338CA 100%);
  }}
  .row:hover .fill {{
    filter: brightness(1.08);
    box-shadow: 0 0 10px rgba(79, 70, 229, 0.32);
  }}
  .val {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    font-weight: 700;
    color: #312E81;
    text-align: right;
  }}
  .axis-note {{
    margin-top: 3px;
    padding: 0 8px;
    display: flex;
    justify-content: space-between;
    font-size: 10.5px;
    color: #94A3B8;
  }}
  .tip {{
    position: fixed;
    pointer-events: none;
    background: rgba(15, 23, 42, 0.94);
    color: #FFFFFF;
    font-size: 11.5px;
    padding: 6px 10px;
    border-radius: 8px;
    box-shadow: 0 8px 20px rgba(15, 23, 42, 0.22);
    opacity: 0;
    transform: translateY(4px);
    transition: opacity 0.16s ease, transform 0.16s ease;
    z-index: 20;
    white-space: nowrap;
  }}
  .tip.show {{ opacity: 1; transform: translateY(0); }}
</style>
</head>
<body>
  <div class="wrap" id="list"></div>
  <div class="axis-note">
    <span>Xếp hạng cụm từ khóa nổi bật</span>
    <span>Đơn vị: Trọng số TF-IDF (%)</span>
  </div>
  <div class="tip" id="tip"></div>
  <script>
    const DATA = {payload_json};
    const SCALE_MAX = {scale_max:.2f};
    const list = document.getElementById('list');
    const tip = document.getElementById('tip');

    DATA.forEach((item, idx) => {{
      const row = document.createElement('div');
      row.className = 'row' + (item.rank === 1 ? ' top' : '');
      const bCls = item.rank <= 3 ? 'badge r' + item.rank : 'badge';
      const pct = Math.max(4, Math.min(100, (item.val / SCALE_MAX) * 100));
      row.innerHTML =
        '<span class="' + bCls + '">#' + item.rank + '</span>' +
        '<span class="kw" title="' + item.kw + '">' + item.kw + '</span>' +
        '<div class="track"><div class="fill" data-target="' + pct.toFixed(1) + '"></div></div>' +
        '<span class="val" data-val="' + item.val.toFixed(1) + '">0.0%</span>';

      row.addEventListener('mousemove', (e) => {{
        tip.innerHTML = '<strong>#' + item.rank + ' · ' + item.kw + '</strong> — TF-IDF: <b>' + item.val.toFixed(1) + '%</b>';
        tip.style.left = Math.min(window.innerWidth - 220, e.clientX + 12) + 'px';
        tip.style.top = Math.max(6, e.clientY - 34) + 'px';
        tip.classList.add('show');
      }});
      row.addEventListener('mouseleave', () => tip.classList.remove('show'));
      list.appendChild(row);
    }});

    requestAnimationFrame(() => {{
      const fills = document.querySelectorAll('.fill');
      const vals = document.querySelectorAll('.val');
      fills.forEach((el, i) => {{
        setTimeout(() => {{
          el.style.width = el.dataset.target + '%';
        }}, 40 + i * 42);
      }});
      const start = performance.now();
      const dur = 640;
      function tick(now) {{
        const t = Math.min(1, (now - start) / dur);
        const ease = 1 - Math.pow(1 - t, 3);
        vals.forEach((el) => {{
          const target = parseFloat(el.dataset.val);
          el.textContent = (target * ease).toFixed(1) + '%';
        }});
        if (t < 1) requestAnimationFrame(tick);
      }}
      requestAnimationFrame(tick);
    }});
  </script>
</body>
</html>"""


def build_sentiment_bi_html(sentiment: Dict[str, Any]) -> str:
    """Biểu đồ Donut sắc thái dư luận chuẩn BI (animation xoay mượt, hover nổi lát cắt & đồng bộ 3 thẻ KPI)."""
    pos = round(float(sentiment.get("positive", 50.0)), 1)
    neu = round(float(sentiment.get("neutral", 40.0)), 1)
    neg = round(float(sentiment.get("negative", 10.0)), 1)
    slices = [
        {"key": "pos", "label": "Tích cực", "val": pos, "color": "#10B981", "text": "#059669", "border": "#A7F3D0", "bg": "#ECFDF5"},
        {"key": "neu", "label": "Trung tính", "val": neu, "color": "#F59E0B", "text": "#D97706", "border": "#FDE68A", "bg": "#FFFBEB"},
        {"key": "neg", "label": "Tiêu cực", "val": neg, "color": "#F43F5E", "text": "#E11D48", "border": "#FECDD3", "bg": "#FFF1F2"},
    ]
    dominant = max(slices, key=lambda s: s["val"])
    slices_json = json.dumps(slices, ensure_ascii=True)
    dom_json = json.dumps(dominant, ensure_ascii=True)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@600;700&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap');
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: transparent;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: #0F172A;
    overflow: hidden;
  }}
  .shell {{
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    height: 274px;
    padding: 4px 2px 2px 2px;
  }}
  .donut-wrap {{
    position: relative;
    width: 184px;
    height: 184px;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  svg {{
    width: 184px;
    height: 184px;
    transform: rotate(-90deg);
    overflow: visible;
  }}
  .arc {{
    fill: none;
    stroke-width: 24;
    stroke-linecap: butt;
    cursor: pointer;
    transform-origin: 92px 92px;
    transition: stroke-dasharray 0.85s cubic-bezier(0.22, 1, 0.36, 1), stroke-width 0.22s ease, opacity 0.22s ease, filter 0.22s ease;
  }}
  .arc.active {{
    stroke-width: 29;
    filter: drop-shadow(0 4px 10px rgba(15, 23, 42, 0.16));
  }}
  .arc.dim {{ opacity: 0.38; }}
  .center {{
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    pointer-events: none;
    text-align: center;
  }}
  .c-val {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 24px;
    font-weight: 700;
    line-height: 1.1;
    transition: color 0.2s ease;
  }}
  .c-lbl {{
    font-size: 11.5px;
    font-weight: 700;
    color: #64748B;
    margin-top: 3px;
  }}
  .pills {{
    width: 100%;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }}
  .pill {{
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 8px 6px;
    text-align: center;
    cursor: pointer;
    transition: transform 0.18s ease, box-shadow 0.18s ease, background-color 0.18s ease;
  }}
  .pill:hover, .pill.active {{
    transform: translateY(-2px);
    box-shadow: 0 6px 14px rgba(15, 23, 42, 0.06);
  }}
  .p-val {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 14px;
    font-weight: 700;
    line-height: 1.2;
  }}
  .p-lbl {{
    font-size: 11px;
    font-weight: 600;
    color: #64748B;
    margin-top: 2px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
  }}
  .dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}
</style>
</head>
<body>
  <div class="shell">
    <div class="donut-wrap">
      <svg viewBox="0 0 184 184" id="donut">
        <circle cx="92" cy="92" r="68" fill="none" stroke="#F1F5F9" stroke-width="24" />
      </svg>
      <div class="center">
        <div class="c-val" id="cVal">0.0%</div>
        <div class="c-lbl" id="cLbl">{dominant['label']}</div>
      </div>
    </div>
    <div class="pills" id="pills"></div>
  </div>
  <script>
    const SLICES = {slices_json};
    const DOM = {dom_json};
    const R = 68;
    const C = 2 * Math.PI * R;
    const svg = document.getElementById('donut');
    const pills = document.getElementById('pills');
    const cVal = document.getElementById('cVal');
    const cLbl = document.getElementById('cLbl');
    const total = Math.max(0.01, SLICES.reduce((a, b) => a + b.val, 0));

    let accPct = 0;
    const arcs = [];
    const pillEls = [];

    SLICES.forEach((s, idx) => {{
      const frac = s.val / total;
      const segLen = Math.max(0, frac * C - 3);
      const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      circle.setAttribute('cx', '92');
      circle.setAttribute('cy', '92');
      circle.setAttribute('r', String(R));
      circle.setAttribute('stroke', s.color);
      circle.setAttribute('stroke-dasharray', '0 ' + C.toFixed(2));
      circle.setAttribute('stroke-dashoffset', '0');
      circle.style.transform = 'rotate(' + (accPct * 360).toFixed(2) + 'deg)';
      circle.classList.add('arc');
      circle.dataset.targetDash = segLen.toFixed(2) + ' ' + C.toFixed(2);
      svg.appendChild(circle);
      arcs.push(circle);
      accPct += frac;

      const pill = document.createElement('div');
      pill.className = 'pill';
      pill.style.borderColor = s.border;
      pill.innerHTML =
        '<div class="p-val" data-val="' + s.val.toFixed(1) + '" style="color:' + s.text + ';">0.0%</div>' +
        '<div class="p-lbl"><span class="dot" style="background:' + s.color + ';"></span>' + s.label + '</div>';
      pills.appendChild(pill);
      pillEls.push(pill);

      const activate = () => {{
        arcs.forEach((a, j) => {{
          a.classList.toggle('active', j === idx);
          a.classList.toggle('dim', j !== idx);
        }});
        pillEls.forEach((p, j) => {{
          p.classList.toggle('active', j === idx);
          p.style.background = j === idx ? s.bg : '#F8FAFC';
        }});
        cVal.textContent = s.val.toFixed(1) + '%';
        cVal.style.color = s.text;
        cLbl.textContent = s.label;
      }};
      const reset = () => {{
        arcs.forEach((a) => {{ a.classList.remove('active', 'dim'); }});
        pillEls.forEach((p) => {{ p.classList.remove('active'); p.style.background = '#F8FAFC'; }});
        cVal.textContent = DOM.val.toFixed(1) + '%';
        cVal.style.color = DOM.text;
        cLbl.textContent = DOM.label;
      }};
      circle.addEventListener('mouseenter', activate);
      circle.addEventListener('mouseleave', reset);
      pill.addEventListener('mouseenter', activate);
      pill.addEventListener('mouseleave', reset);
    }});

    cVal.style.color = DOM.text;
    requestAnimationFrame(() => {{
      arcs.forEach((a, i) => {{
        setTimeout(() => {{ a.setAttribute('stroke-dasharray', a.dataset.targetDash); }}, 50 + i * 90);
      }});
      const start = performance.now();
      const dur = 680;
      const pVals = document.querySelectorAll('.p-val');
      function tick(now) {{
        const t = Math.min(1, (now - start) / dur);
        const ease = 1 - Math.pow(1 - t, 3);
        cVal.textContent = (DOM.val * ease).toFixed(1) + '%';
        pVals.forEach((el) => {{
          el.textContent = (parseFloat(el.dataset.val) * ease).toFixed(1) + '%';
        }});
        if (t < 1) requestAnimationFrame(tick);
      }}
      requestAnimationFrame(tick);
    }});
  </script>
</body>
</html>"""
