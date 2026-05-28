import streamlit as st
import plotly.graph_objects as go

from config import CHART_COLORS
from data_loader import agg_complex, top1_per_gu, top1_per_dong, compute_hierarchy
from utils import add_display_cols, fmt_price, select_year


def render_tab_champion(df_area: "pd.DataFrame", selected_area: str):
    st.subheader("구/동별 대장 아파트 · 서열화")

    col_y2, col_g2 = st.columns([1, 2])
    with col_y2:
        year2 = select_year(df_area, key="tab2_year")
    with col_g2:
        gu_options = ["전체"] + sorted(df_area["구"].dropna().unique().tolist())
        selected_gu2 = st.selectbox("구 선택", gu_options, key="tab2_gu")

    min_count2 = st.slider(
        "최소 거래건수 (서열화 기준)", min_value=1, max_value=30, value=3, step=1,
        key="tab2_min",
    )

    if year2 is None:
        st.warning(f"{selected_area} 해당 데이터가 없습니다.")
        return

    df2 = df_area[df_area["_년도"] == year2]

    if df2.empty:
        st.warning(f"{year2}년 데이터가 없습니다.")
        return

    agg2 = agg_complex(df2)

    # ─── 기존: 구별/동별 대장 아파트 ────────────��─────────────────
    st.markdown("---")
    st.markdown("#### 🏆 구별 · 동별 대장 아파트")
    left_col, right_col = st.columns(2)

    with left_col:
        st.markdown(f"**구별 1위 ({year2}년)**")
        top_gu = top1_per_gu(agg2)
        top_gu = add_display_cols(top_gu)
        top_gu["건축년도"] = top_gu["건축년도"].apply(
            lambda x: f"{int(x)}년" if x == x else "-"
        )
        st.dataframe(
            top_gu[["구", "단지명", "동", "건축년도", "참고(억/만)", "거래건수"]],
            use_container_width=True,
            height=520,
        )

    with right_col:
        if selected_gu2 == "전체":
            df2_dong = df2
            title_dong = f"전체 동별 1위 ({year2}년)"
        else:
            df2_dong = df2[df2["구"] == selected_gu2]
            title_dong = f"{selected_gu2} 동별 1위 ({year2}년)"

        st.markdown(f"**{title_dong}**")
        if df2_dong.empty:
            st.warning("데이터가 없습니다.")
        else:
            agg2_dong = agg_complex(df2_dong)
            top_dong = top1_per_dong(agg2_dong)
            top_dong = add_display_cols(top_dong)
            top_dong["건축년도"] = top_dong["건축년도"].apply(
                lambda x: f"{int(x)}년" if x == x else "-"
            )
            st.dataframe(
                top_dong[["동", "구", "단지명", "건축년도", "참고(억/만)", "거래건수"]],
                use_container_width=True,
                height=520,
            )

    # ─── 신규: 대장 대비 비율 서열화 ────────���─────────────────────
    st.markdown("---")
    st.markdown("#### 📊 대장 대비 비율 서열화")
    st.markdown("대장 아파트(1위) 가격을 100%로 놓고 각 단지의 상대적 가격 비율을 보여줍니다.")

    level = st.radio(
        "분석 단위",
        ["구(District) 단위", "동(Neighborhood) 단위"],
        horizontal=True,
        key="tab2_level",
    )

    if level == "구(District) 단위":
        _render_hierarchy_gu(agg2, selected_gu2, year2, min_count2)
    else:
        _render_hierarchy_dong(agg2, df2, selected_gu2, year2, min_count2)


def _render_hierarchy_gu(agg2, selected_gu2, year2, min_count):
    """구 단위 서열화."""
    if selected_gu2 == "전체":
        st.info("구를 선택하면 해당 구 내 모든 단지의 서열을 볼 수 있습니다.")
        # 전체 모드: 각 구의 대장만 모아서 구 간 서열화
        top_gu = top1_per_gu(agg2)
        top_gu = top_gu[top_gu["거래건수"] >= min_count].copy()
        if top_gu.empty:
            st.warning("조건에 맞는 데이터가 없습니다.")
            return
        max_price = top_gu["평균금액"].max()
        top_gu["대장대비(%)"] = (top_gu["평균금액"] / max_price * 100).round(1)
        top_gu = top_gu.sort_values("평균금액", ascending=False).reset_index(drop=True)
        top_gu.index += 1

        _show_hierarchy_chart(top_gu, label_col="구", sub_col="단지명", title=f"{year2}년 서울시 구별 대장 아파트 서열")
    else:
        # 특정 구 선택: 해당 구 내 모든 단지 서열화
        agg_gu = agg2[agg2["구"] == selected_gu2].copy()
        hierarchy = compute_hierarchy(agg_gu, group_col="구", min_count=min_count)
        if hierarchy.empty:
            st.warning(f"{selected_gu2}에 조건에 맞는 데이터가 없습니다.")
            return
        hierarchy = hierarchy.sort_values("평균금액", ascending=False).reset_index(drop=True)
        hierarchy.index += 1

        _show_hierarchy_chart(hierarchy, label_col="단지명", sub_col="동", title=f"{year2}년 {selected_gu2} 단지 서열")


def _render_hierarchy_dong(agg2, df2, selected_gu2, year2, min_count):
    """동 단위 서열화."""
    if selected_gu2 == "전체":
        st.warning("동 단위 서열화는 구를 먼저 선택해주세요.")
        return

    agg_gu = agg2[agg2["구"] == selected_gu2].copy()
    dong_list = sorted(agg_gu["동"].dropna().unique().tolist())

    selected_dong = st.selectbox("동 선택", dong_list, key="tab2_dong")

    agg_dong = agg_gu[agg_gu["동"] == selected_dong].copy()
    hierarchy = compute_hierarchy(agg_dong, group_col="동", min_count=min_count)
    if hierarchy.empty:
        st.warning(f"{selected_dong}에 조건에 맞는 데이터가 없습니다.")
        return
    hierarchy = hierarchy.sort_values("평균금액", ascending=False).reset_index(drop=True)
    hierarchy.index += 1

    _show_hierarchy_chart(hierarchy, label_col="단지명", sub_col="동", title=f"{year2}년 {selected_gu2} {selected_dong} 단지 서열")


def _show_hierarchy_chart(df, label_col: str, sub_col: str, title: str):
    """서열화 바 차트 + 테이블."""
    # 건축년도 표시 정리
    df = df.copy()
    build_year_display = df["건축년도"].apply(
        lambda x: f"{int(x)}년" if x == x else "-"
    )

    # 상위 30개만 차트에 표시
    chart_df = df.head(30).copy()
    chart_df = chart_df.sort_values("대장대비(%)", ascending=True)

    labels = [
        f"{row[label_col]} ({row[sub_col]})" if sub_col in df.columns else row[label_col]
        for _, row in chart_df.iterrows()
    ]

    colors = [
        "#d62728" if row["대장대비(%)"] == 100.0 else "#1f77b4"
        for _, row in chart_df.iterrows()
    ]

    fig = go.Figure(go.Bar(
        x=chart_df["대장대비(%)"],
        y=labels,
        orientation="h",
        marker_color=colors,
        text=chart_df["대장대비(%)"].apply(lambda x: f"{x}%"),
        textposition="outside",
        hovertemplate=(
            "<b>%{y}</b><br>"
            "대장대비: %{x}%<br>"
            "평균금액: %{customdata}만원<extra></extra>"
        ),
        customdata=chart_df["평균금액"].round(0).astype(int).apply(lambda x: f"{x:,}"),
    ))

    fig.update_layout(
        title=title,
        xaxis_title="대장 대비 비율 (%)",
        height=max(400, len(chart_df) * 28),
        plot_bgcolor="white",
        paper_bgcolor="white",
        margin=dict(l=10, r=80),
        xaxis=dict(range=[0, 110]),
    )
    fig.update_xaxes(showgrid=True, gridcolor="#eeeeee")

    st.plotly_chart(fig, use_container_width=True)

    # 테이블
    df["건축년도"] = build_year_display
    df["참고(억/만)"] = df["평균금액"].apply(fmt_price)
    display_cols = [label_col]
    if sub_col != label_col and sub_col in df.columns:
        display_cols.append(sub_col)
    display_cols += ["건축년도", "참고(억/만)", "대장대비(%)", "거래건수"]

    st.dataframe(
        df[display_cols],
        use_container_width=True,
        height=min(600, len(df) * 38 + 40),
    )
