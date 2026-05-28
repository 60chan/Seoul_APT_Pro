import itertools

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import CHART_COLORS
from utils import fmt_price, ym_to_str


def render_tab_trend(df_area: pd.DataFrame, selected_area: str):
    st.subheader("단지별 가격 추이 비교 차트")
    st.markdown("최대 **5개** 단지의 2006~2025년 월별 평균 거래가를 비교합니다.")

    # ── 단지 추가 UI ──────────────────────────────────────────────
    with st.expander(
        "➕ 단지 추가",
        expanded=(len(st.session_state.selected_complexes) == 0),
    ):
        c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.6, 0.7])

        gu_list3 = sorted(df_area["구"].dropna().unique().tolist())
        with c1:
            sel_gu3 = st.selectbox("구", gu_list3, key="tab3_gu")

        dong_list3 = sorted(
            df_area[df_area["구"] == sel_gu3]["동"].dropna().unique().tolist()
        )
        with c2:
            sel_dong3 = st.selectbox("동", dong_list3, key="tab3_dong")

        complex_list3 = sorted(
            df_area[
                (df_area["구"] == sel_gu3) & (df_area["동"] == sel_dong3)
            ]["단지명"].dropna().unique().tolist()
        )
        with c3:
            sel_complex3 = st.selectbox("단지명", complex_list3, key="tab3_complex")

        with c4:
            st.markdown("<div style='margin-top:28px'></div>", unsafe_allow_html=True)
            can_add = len(st.session_state.selected_complexes) < 5
            add_clicked = st.button(
                "추가",
                disabled=not can_add,
                use_container_width=True,
                key="tab3_add_btn",
                help="최대 5개까지 추가 가능",
            )

        if add_clicked:
            item = (sel_complex3, sel_gu3, sel_dong3)
            if item not in st.session_state.selected_complexes:
                st.session_state.selected_complexes.append(item)
                st.rerun()
            else:
                st.warning("이미 추가된 단지입니다.")

    # ── 선택된 단지 목록 & 제거 버튼 ─────────────────────────────
    if not st.session_state.selected_complexes:
        st.info(
            "단지 추가 패널에서 구 → 동 → 단지를 선택하고 **추가** 버튼을 눌러주세요. "
            "(최대 5개, 선택한 면적 구간 적용)"
        )
        return

    st.markdown("**선택된 단지:**")
    remove_idx = None
    n = len(st.session_state.selected_complexes)
    cols = st.columns(n)
    for i, (cname, cgu, cdong) in enumerate(st.session_state.selected_complexes):
        color = CHART_COLORS[i % len(CHART_COLORS)]
        # 건축년도 조회
        build_year_vals = df_area[
            (df_area["단지명"] == cname) & (df_area["구"] == cgu) & (df_area["동"] == cdong)
        ]["건축년도"].dropna()
        build_year = f"{int(build_year_vals.iloc[0])}년" if len(build_year_vals) > 0 else "-"

        with cols[i]:
            st.markdown(
                f'<div style="border-left:4px solid {color};'
                f'padding:6px 10px;border-radius:4px;'
                f'background:#f8f9fa;margin-bottom:4px">'
                f"<b>{cname}</b><br>"
                f"<small style='color:#666'>{cgu} {cdong} · 건축 {build_year}</small>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if st.button("❌ 제거", key=f"remove_{i}", use_container_width=True):
                remove_idx = i

    if remove_idx is not None:
        st.session_state.selected_complexes.pop(remove_idx)
        st.rerun()

    st.markdown("---")

    # ── 차트 ──────────────────────────────────────────────────────
    fig = go.Figure()
    complex_trace_map = []  # (cname, cgu, cdong) per trace index

    for idx, (cname, cgu, cdong) in enumerate(st.session_state.selected_complexes):
        df3 = df_area[
            (df_area["단지명"] == cname)
            & (df_area["구"] == cgu)
            & (df_area["동"] == cdong)
        ].copy()

        if df3.empty:
            complex_trace_map.append((cname, cgu, cdong))
            continue

        monthly = (
            df3.groupby("계약년월")
            .agg(
                평균금액=("거래금액(만원)", "mean"),
                거래건수=("거래금액(만원)", "count"),
            )
            .reset_index()
            .sort_values("계약년월")
        )
        monthly["x"] = monthly["계약년월"].apply(ym_to_str)

        fig.add_trace(
            go.Scatter(
                x=monthly["x"],
                y=monthly["평균금액"],
                mode="lines+markers",
                name=f"{cname} ({cgu} {cdong})",
                line=dict(color=CHART_COLORS[idx % len(CHART_COLORS)], width=2),
                marker=dict(size=5),
                hovertemplate=(
                    f"<b>{cname}</b><br>"
                    "계약년월: %{x}<br>"
                    "평균금액: %{y:,.0f}만원<br>"
                    "거래건수: %{customdata}건<extra></extra>"
                ),
                customdata=monthly["거래건수"],
            )
        )
        complex_trace_map.append((cname, cgu, cdong))

    fig.update_layout(
        title=dict(
            text="단지별 월별 평균 거래가 추이 (2006~2025)",
            font=dict(size=16),
        ),
        xaxis_title="계약년월",
        yaxis_title="평균 거래금액 (만원)",
        hovermode="closest",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
        height=560,
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    fig.update_xaxes(showgrid=True, gridcolor="#eeeeee", tickangle=45, nticks=40)
    fig.update_yaxes(showgrid=True, gridcolor="#eeeeee", tickformat=",")

    event = st.plotly_chart(fig, use_container_width=True, on_select="rerun", key="trend_chart")

    # ── 거래 디테일 (차트 포인트 클릭) ──────────────────────────
    _render_transaction_detail(event, complex_trace_map, df_area)

    # ── 단지 간 평균 가격 차이 % ────────────────────────────────
    st.markdown("---")
    _render_price_comparison(df_area)


def _render_transaction_detail(event, complex_trace_map, df_area):
    """차트에서 선택한 포인트의 개별 거래 내역 표시."""
    if not event or not hasattr(event, "selection") or not event.selection:
        return

    points = event.selection.get("points", [])
    if not points:
        return

    point = points[0]
    curve_idx = point.get("curve_number", 0)
    x_value = point.get("x", "")

    if curve_idx >= len(complex_trace_map):
        return

    cname, cgu, cdong = complex_trace_map[curve_idx]

    # "2024-06" → "202406"
    ym = str(x_value).replace("-", "")

    detail_df = df_area[
        (df_area["단지명"] == cname)
        & (df_area["구"] == cgu)
        & (df_area["동"] == cdong)
        & (df_area["계약년월"] == ym)
    ][["계약년월", "계약일", "층", "전용면적(㎡)", "거래금액(만원)", "건축년도"]].copy()

    if detail_df.empty:
        return

    detail_df["거래금액_표시"] = detail_df["거래금액(만원)"].apply(fmt_price)
    detail_df["층"] = detail_df["층"].apply(lambda x: f"{int(x)}층" if x == x else "-")
    detail_df = detail_df.sort_values("거래금액(만원)", ascending=False).reset_index(drop=True)
    detail_df.index += 1

    st.markdown(f"#### 📋 {cname} — {ym_to_str(ym)} 개별 거래 내역")
    st.dataframe(
        detail_df[["계약일", "층", "전용면적(㎡)", "거래금액(만원)", "거래금액_표시"]].rename(
            columns={"거래금액_표시": "참고(억/만)"}
        ),
        use_container_width=True,
    )


def _render_price_comparison(df_area):
    """선택된 단지들 간 평균 가격 차이 % 비교."""
    selected = st.session_state.selected_complexes
    if len(selected) < 2:
        return

    st.markdown("#### 💰 단지 간 평균 가격 차이")

    # 각 단지의 월별 평균 계산
    monthly_data = {}
    for cname, cgu, cdong in selected:
        df_c = df_area[
            (df_area["단지명"] == cname)
            & (df_area["구"] == cgu)
            & (df_area["동"] == cdong)
        ]
        monthly = df_c.groupby("계약년월")["거래금액(만원)"].mean()
        monthly_data[(cname, cgu, cdong)] = monthly

    # 모든 쌍 비교
    pairs = list(itertools.combinations(selected, 2))

    comparison_rows = []
    for (n1, g1, d1), (n2, g2, d2) in pairs:
        s1 = monthly_data[(n1, g1, d1)]
        s2 = monthly_data[(n2, g2, d2)]
        common = s1.index.intersection(s2.index)

        if len(common) == 0:
            comparison_rows.append({
                "단지 A": n1,
                "단지 B": n2,
                "가격 차이": "-",
                "겹치는 기간": "0개월",
            })
            continue

        avg1 = s1[common].mean()
        avg2 = s2[common].mean()
        diff_pct = (avg1 - avg2) / avg2 * 100

        if diff_pct > 0:
            desc = f"{n1}이(가) {abs(diff_pct):.1f}% 비쌈"
        elif diff_pct < 0:
            desc = f"{n2}이(가) {abs(diff_pct):.1f}% 비쌈"
        else:
            desc = "동일"

        comparison_rows.append({
            "단지 A": f"{n1} ({g1})",
            "단지 B": f"{n2} ({g2})",
            "A 평균": fmt_price(avg1),
            "B 평균": fmt_price(avg2),
            "가격 차이": desc,
            "겹치는 기간": f"{len(common)}개월",
        })

    comparison_df = pd.DataFrame(comparison_rows)
    st.dataframe(comparison_df, use_container_width=True, hide_index=True)
