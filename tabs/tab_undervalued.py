"""저평가 단지 찾기 탭.

방법론 (대장 대비 같은 기간 서열% 비교):
  - 대장 = 그룹(구 또는 동) 내 장기(전체 기간) 평균가 1위 단지 → 장기 서열 100% 기준
  - 장기% = 단지 장기평균 / 대장 장기평균 × 100  (대장=100, 예: A 80%, B 70%)
  - 단기% = 단지 단기평균 / 대장 단기평균 × 100  (최근 거래 기준 대장 대비 서열)
  - 판정: 단기% < 장기% → 저평가(서열 하락) / 단기% > 장기% → 고평가(서열 상승)
    예) A: 80%→75% 저평가, B: 70%→75% 고평가
"""

import io
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils import fmt_price


def _ym_window_start(end_ym: str, months: int) -> str:
    """end_ym(YYYYMM)에서 months개월 구간의 시작 연월 반환."""
    y, m = int(end_ym[:4]), int(end_ym[4:])
    start_idx = y * 12 + (m - 1) - (months - 1)
    sy, sm = divmod(start_idx, 12)
    return f"{sy}{sm + 1:02d}"


def _agg(df: pd.DataFrame, with_meta: bool = False) -> pd.DataFrame:
    """단지별 평균/거래건수 집계. with_meta=True면 건축년도/도로명도 포함."""
    spec = {
        "평균": ("거래금액(만원)", "mean"),
        "거래": ("거래금액(만원)", "count"),
    }
    if with_meta:
        spec["건축년도"] = ("건축년도", "first")
        spec["도로명"] = ("도로명", "first")
    return df.groupby(["구", "동", "단지명"]).agg(**spec).reset_index()


def render_tab_undervalued(df_area: pd.DataFrame, selected_area: str):
    st.subheader("💎 저평가 단지 찾기")
    st.markdown(
        "**대장 단지(그룹 내 장기 평균가 1위 = 100% 기준)** 대비 서열%를 "
        "**장기 기간**과 **최근 기간**에서 각각 구해 비교합니다.\n\n"
        "예) 장기 서열 80%였던 A가 최근 75%에 거래 → **저평가(▼)** · "
        "장기 70%였던 B가 최근 75%에 거래 → **고평가(▲)**.  "
        "즉 **최근 대장대비% < 장기 대장대비% → 저평가**."
    )

    # ─── 계약년월 정제 ───────────────────────────────────────────
    df = df_area.copy()
    df = df[df["계약년월"].notna()]
    df["계약년월"] = df["계약년월"].astype(str).str.strip()
    df = df[df["계약년월"].str.match(r"^\d{6}$", na=False)]
    if df.empty:
        st.warning(f"{selected_area} 데이터가 없습니다.")
        return

    latest_ym = df["계약년월"].max()
    earliest_ym = df["계약년월"].min()

    # ─── 입력 ────────────────────────────────────────────────────
    c1, c2, c3 = st.columns([1.2, 1, 1])
    with c1:
        level = st.radio(
            "분석 단위", ["구 단위", "동 단위"], horizontal=True, key="uv_level"
        )
    with c2:
        gu_options = sorted(df["구"].dropna().unique().tolist())
        gu_select_options = (["전체"] + gu_options) if level == "구 단위" else gu_options
        selected_gu = st.selectbox("구 선택", gu_select_options, key="uv_gu")
    with c3:
        months = st.selectbox(
            "단기 기간(개월)", [6, 12, 18, 24, 36], index=1, key="uv_months"
        )

    c4, c5, c6 = st.columns(3)
    with c4:
        min_long = st.slider("최소 장기 거래건수", 1, 50, 5, key="uv_min_long")
    with c5:
        min_recent = st.slider("최소 단기 거래건수", 1, 10, 1, key="uv_min_recent")
    with c6:
        top_n = st.slider("차트 표시 개수", 5, 50, 20, key="uv_topn")

    recent_start = _ym_window_start(latest_ym, months)
    st.caption(
        f"📅 장기: {earliest_ym[:4]}-{earliest_ym[4:]} ~ {latest_ym[:4]}-{latest_ym[4:]} (전체) · "
        f"단기: {recent_start[:4]}-{recent_start[4:]} ~ {latest_ym[:4]}-{latest_ym[4:]} (최근 {months}개월) · "
        f"면적: {selected_area}"
    )

    # ─── 스코프 필터링 ───────────────────────────────────────────
    if selected_gu != "전체":
        df = df[df["구"] == selected_gu]
        if df.empty:
            st.warning(f"{selected_gu} 데이터가 없습니다.")
            return

    long_df = df
    recent_df = df[(df["계약년월"] >= recent_start) & (df["계약년월"] <= latest_ym)]
    if recent_df.empty:
        st.warning(f"최근 {months}개월 거래가 없습니다. 기간을 늘려보세요.")
        return

    # ─── 집계 및 병합 ────────────────────────────────────────────
    long_agg = _agg(long_df, with_meta=True)
    recent_agg = _agg(recent_df)

    m = long_agg.merge(
        recent_agg, on=["구", "동", "단지명"], suffixes=("_장기", "_단기")
    )
    m = m[(m["거래_장기"] >= min_long) & (m["거래_단기"] >= min_recent)].copy()
    if m.empty:
        st.warning("조건(최소 거래건수)을 만족하는 단지가 없습니다. 기준을 낮춰보세요.")
        return

    # ─── 대장 선정 (그룹별 장기 평균가 1위 = 100% 기준) ──────────
    champ_keys = ["구"] if level == "구 단위" else ["구", "동"]
    champ_rows = m.loc[
        m.groupby(champ_keys)["평균_장기"].idxmax(),
        champ_keys + ["단지명", "평균_장기", "평균_단기"],
    ].rename(
        columns={
            "단지명": "대장단지",
            "평균_장기": "대장_장기평균",
            "평균_단기": "대장_단기평균",
        }
    )
    m = m.merge(champ_rows, on=champ_keys, how="left")

    # ─── 서열% 및 변동 계산 ──────────────────────────────────────
    # 장기%/단기% = 대장(100%) 대비 같은 기간 서열. 변동<0 → 최근에 서열 하락 → 저평가
    m["장기%"] = (m["평균_장기"] / m["대장_장기평균"] * 100).round(1)
    m["단기%"] = (m["평균_단기"] / m["대장_단기평균"] * 100).round(1)
    m["변동"] = (m["단기%"] - m["장기%"]).round(1)

    # 대장 단지 자신은 제외 (기준점)
    result = m[m["단지명"] != m["대장단지"]].copy()
    if result.empty:
        st.warning("비교 대상 단지가 없습니다. 구/동에 단지가 1개뿐일 수 있습니다.")
        return

    result = result.sort_values("변동").reset_index(drop=True)

    # ─── 대장 정보 안내 ──────────────────────────────────────────
    n_under = int((result["변동"] < 0).sum())
    n_over = int((result["변동"] > 0).sum())
    if len(champ_rows) == 1:
        ch = champ_rows.iloc[0]
        st.info(
            f"🏆 **{ch.get('구','')}** 대장: **{ch['대장단지']}** "
            f"(장기 {fmt_price(ch['대장_장기평균'])} · 단기 {fmt_price(ch['대장_단기평균'])}) | "
            f"비교 단지 {len(result)}개 · 저평가(▼) **{n_under}개** / 고평가(▲) {n_over}개"
        )
    else:
        st.info(
            f"🏆 그룹별 대장 {len(champ_rows)}개 기준 | "
            f"비교 단지 {len(result)}개 · 저평가(▼) **{n_under}개** / 고평가(▲) {n_over}개"
        )

    # ─── 바 차트 (저평가 Top N) ──────────────────────────────────
    chart_df = result.head(top_n).iloc[::-1]  # 가장 저평가가 위로
    labels = [f"{r['단지명']} ({r['동']})" for _, r in chart_df.iterrows()]
    colors = ["#c62828" if g < 0 else "#2e7d32" for g in chart_df["변동"]]

    fig = go.Figure(
        go.Bar(
            x=chart_df["변동"],
            y=labels,
            orientation="h",
            marker_color=colors,
            text=chart_df["변동"].apply(lambda x: f"{x:+.1f}%p"),
            textposition="outside",
            customdata=chart_df[["단기%", "장기%", "평균_단기"]].round(1).values,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "서열변동: %{x:+.1f}%p<br>"
                "최근 대장대비: %{customdata[0]}%<br>"
                "장기 대장대비: %{customdata[1]}%<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title=f"저평가 상위 {len(chart_df)}개 단지 (최근 서열% − 장기 서열%, 음수 = 저평가)",
        xaxis_title="서열 변동 (%p)  ◀ 저평가 | 고평가 ▶",
        height=max(400, len(chart_df) * 28),
        plot_bgcolor="white",
        paper_bgcolor="white",
        margin=dict(l=10, r=80),
    )
    fig.add_vline(x=0, line_width=1, line_color="#999")
    fig.update_xaxes(showgrid=True, gridcolor="#eeeeee")
    st.plotly_chart(fig, use_container_width=True)

    # ─── 테이블 ──────────────────────────────────────────────────
    table = result.copy()
    table["건축년도"] = table["건축년도"].apply(
        lambda x: f"{int(x)}년" if x == x else "-"
    )
    table["장기평균"] = table["평균_장기"].apply(fmt_price)
    table["단기평균"] = table["평균_단기"].apply(fmt_price)
    table["서열변동(%p)"] = table["변동"].apply(lambda x: f"{x:+.1f}")
    table["판정"] = table["변동"].apply(
        lambda x: "▼저평가" if x < 0 else ("▲고평가" if x > 0 else "─")
    )
    table["장기 대장대비%"] = table["장기%"]
    table["최근 대장대비%"] = table["단기%"]
    table.index = range(1, len(table) + 1)

    show_cols = [
        "구", "동", "단지명", "건축년도",
        "거래_장기", "장기평균", "장기 대장대비%",
        "거래_단기", "단기평균", "최근 대장대비%", "서열변동(%p)", "판정",
    ]
    rename = {"거래_장기": "장기거래", "거래_단기": "단기거래"}
    st.dataframe(
        table[show_cols].rename(columns=rename),
        use_container_width=True,
        height=min(620, len(table) * 36 + 40),
    )

    # ─── CSV 다운로드 ────────────────────────────────────────────
    csv_buf = io.StringIO()
    table[show_cols].rename(columns=rename).to_csv(csv_buf, index=True, encoding="utf-8-sig")
    scope = selected_gu if selected_gu != "전체" else "서울전체"
    st.download_button(
        "📥 저평가 분석 CSV 다운로드",
        data=csv_buf.getvalue().encode("utf-8-sig"),
        file_name=f"저평가_{scope}_{level}_{selected_area[1:].strip()}_{months}개월.csv",
        mime="text/csv",
        key="uv_download",
    )

    # ─── 지도 보기 (선택) ────────────────────────────────────────
    with st.expander("🗺️ 저평가 Top N 지도에서 보기 (카카오)", expanded=False):
        _render_map(result.head(top_n), selected_gu, level)


def _render_map(df_top: pd.DataFrame, selected_gu: str, level: str):
    import os

    api_key = None
    try:
        api_key = st.secrets.get("KAKAO_API_KEY")
    except Exception:
        pass
    if not api_key:
        api_key = os.environ.get("KAKAO_API_KEY")
    if not api_key:
        st.warning("카카오 API 키가 설정되지 않아 지도를 표시할 수 없습니다.")
        return

    geo = df_top[
        df_top["도로명"].notna()
        & (df_top["도로명"].astype(str).str.strip() != "")
        & (df_top["도로명"].astype(str) != "nan")
    ].copy()
    if geo.empty:
        st.info("도로명 주소가 있는 단지가 없어 지도를 그릴 수 없습니다.")
        return

    if not st.button("지도 생성", key="uv_map_btn"):
        st.caption("버튼을 누르면 좌표 변환 후 지도를 표시합니다.")
        return

    geo["full_address"] = "서울특별시 " + geo["구"] + " " + geo["도로명"].astype(str)
    from geocoding import batch_geocode

    with st.spinner(f"주소 → 좌표 변환 중... ({geo['full_address'].nunique()}개)"):
        coords = batch_geocode(geo["full_address"].unique().tolist(), api_key)

    geo["lat"] = geo["full_address"].map(lambda a: coords[a][0] if coords.get(a) else None)
    geo["lng"] = geo["full_address"].map(lambda a: coords[a][1] if coords.get(a) else None)
    geo = geo.dropna(subset=["lat", "lng"])
    if geo.empty:
        st.error("좌표 변환에 실패했습니다. 카카오 REST 키/카카오맵 활성화를 확인하세요.")
        return

    try:
        import folium
        from streamlit_folium import st_folium
    except ImportError:
        st.error("`pip install folium streamlit-folium` 가 필요합니다.")
        return

    m = folium.Map(location=[geo["lat"].mean(), geo["lng"].mean()], zoom_start=14)
    for _, row in geo.iterrows():
        chg = row["변동"]
        color = "#c62828" if chg < 0 else "#2e7d32"
        built = f"{int(row['건축년도'])}년" if row["건축년도"] == row["건축년도"] else "-"
        popup = (
            f"<div style='font-family:sans-serif;min-width:170px'>"
            f"<b>{row['단지명']}</b><br>"
            f"<span style='color:#666'>{row['동']} · {built}</span><hr style='margin:4px 0'>"
            f"단기시세: <b>{fmt_price(row['평균_단기'])}</b><br>"
            f"서열변동: <b style='color:{color}'>{chg:+.1f}%p</b> "
            f"({'저평가' if chg < 0 else '고평가'})<br>"
            f"장기 {row['장기%']}% → 최근 {row['단기%']}%"
            f"</div>"
        )
        folium.CircleMarker(
            location=[row["lat"], row["lng"]],
            radius=10,
            popup=folium.Popup(popup, max_width=260),
            tooltip=f"{row['단지명']} | 변동 {chg:+.1f}%p",
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.6,
            weight=2,
        ).add_to(m)
        folium.Marker(
            location=[row["lat"], row["lng"]],
            icon=folium.DivIcon(
                html=(
                    f'<div style="font-size:10px;font-weight:bold;white-space:nowrap;'
                    f'text-shadow:1px 1px 2px white,-1px -1px 2px white">'
                    f'{row["단지명"]} {chg:+.0f}%p</div>'
                ),
                icon_size=(150, 20),
                icon_anchor=(75, -5),
            ),
        ).add_to(m)

    legend = (
        "<div style='position:fixed;bottom:30px;right:30px;z-index:1000;background:white;"
        "padding:8px 12px;border-radius:8px;box-shadow:0 2px 6px rgba(0,0,0,0.3);"
        "font-size:12px;font-family:sans-serif'>"
        "<b>범례</b><br><span style='color:#c62828'>●</span> 저평가 (서열 ▼)<br>"
        "<span style='color:#2e7d32'>●</span> 고평가 (서열 ▲)</div>"
    )
    m.get_root().html.add_child(folium.Element(legend))
    st_folium(m, width=None, height=600, returned_objects=[])
