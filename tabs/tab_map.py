import os

import pandas as pd
import streamlit as st

from utils import fmt_price


def render_tab_map(df_area: pd.DataFrame, selected_area: str):
    st.subheader("🗺️ 아파트 지도 보기")

    # ─── API 키 확인 ─────────────────────────────────────────────
    api_key = None
    try:
        api_key = st.secrets.get("KAKAO_API_KEY")
    except Exception:
        pass
    if not api_key:
        api_key = os.environ.get("KAKAO_API_KEY")

    if not api_key:
        st.warning("카카오 API 키가 설정되지 않았습니다.")
        with st.expander("🔑 카카오 API 키 설정 방법", expanded=True):
            st.markdown("""
**카카오 REST API 키 발급 순서:**

1. [Kakao Developers](https://developers.kakao.com/) 접속 → 카카오 계정으로 로그인
2. 상단 **'내 애플리케이션'** 클릭 → **'애플리케이션 추가하기'**
3. 앱 이름 입력 (예: `서울아파트분석`) → 생성
4. 생성된 앱 클릭 → **'앱 키'** 탭에서 **'REST API 키'** 복사

**설정 방법 (택1):**

**방법 A)** 프로젝트 루트에 `.env` 파일 생성:
```
KAKAO_API_KEY=여기에_REST_API_키_붙여넣기
```

**방법 B)** `.streamlit/secrets.toml` 파일 생성:
```
KAKAO_API_KEY = "여기에_REST_API_키_붙여넣기"
```
            """)

        api_key = st.text_input(
            "또는 여기에 REST API 키 직접 입력 (테스트용):",
            type="password",
            key="kakao_api_input",
        )
        if not api_key:
            return

    # ─── 필터: 연도, 구, 보기 모드 ──────────────────────────────
    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        year_map = st.slider("연도", 2006, 2025, 2024, key="map_year")
    with col2:
        gu_list = sorted(df_area["구"].dropna().unique().tolist())
        gu_map = st.selectbox("구", gu_list, key="map_gu")
    with col3:
        view_mode = st.radio("비교 기준", ["구 대장 기준", "동 대장 기준"], key="map_view_mode", horizontal=True)

    # ─── 데이터 필터링 및 단지별 집계 ───────────────────────────
    df_map = df_area[(df_area["_년도"] == year_map) & (df_area["구"] == gu_map)]

    if df_map.empty:
        st.warning(f"{year_map}년 {gu_map} 데이터가 없습니다.")
        return

    agg_map = (
        df_map.groupby(["단지명", "구", "동"])
        .agg(
            평균금액=("거래금액(만원)", "mean"),
            거래건수=("거래금액(만원)", "count"),
            건축년도=("건축년도", "first"),
            도로명=("도로명", "first"),
        )
        .reset_index()
    )

    # 도로명 없는 데이터 제거
    agg_map = agg_map[agg_map["도로명"].notna() & (agg_map["도로명"] != "nan") & (agg_map["도로명"] != "")].copy()

    if agg_map.empty:
        st.warning("도로명 주소가 있는 데이터가 없습니다.")
        return

    # ─── 대장 대비 % 계산 ────────────────────────────────────────
    if view_mode == "구 대장 기준":
        champion_price = agg_map["평균금액"].max()
        agg_map["대장대비(%)"] = (agg_map["평균금액"] / champion_price * 100).round(1)
        champion_name = agg_map.loc[agg_map["평균금액"].idxmax(), "단지명"]
    else:
        dong_max = agg_map.groupby("동")["평균금액"].transform("max")
        agg_map["대장대비(%)"] = (agg_map["평균금액"] / dong_max * 100).round(1)
        champion_name = None

    agg_map["대장여부"] = agg_map["대장대비(%)"] == 100.0

    # ─── 동 선택 필터 ────────────────────────────────────────────
    dong_list = sorted(agg_map["동"].dropna().unique().tolist())
    selected_dongs = st.multiselect(
        "동 필터 (미선택 시 전체)",
        dong_list,
        key="map_dong_filter",
    )

    if selected_dongs:
        agg_filtered = agg_map[agg_map["동"].isin(selected_dongs)].copy()
    else:
        agg_filtered = agg_map.copy()

    if agg_filtered.empty:
        st.warning("선택한 동에 데이터가 없습니다.")
        return

    # ─── ① 상세 정보 테이블 먼저 표시 ───────────────────────────
    agg_sorted = agg_filtered.sort_values("평균금액", ascending=False).reset_index(drop=True)

    if view_mode == "구 대장 기준":
        st.caption(f"🏆 **{gu_map} 대장: {champion_name}** ({fmt_price(champion_price)}) | 전체 **{len(agg_sorted)}개** 단지")
    else:
        st.caption(f"🏆 **동별 대장 기준** 비교 | 전체 **{len(agg_sorted)}개** 단지")

    st.markdown("##### 📋 아파트 상세 정보")

    display_df = agg_sorted[["단지명", "동", "평균금액", "대장대비(%)", "대장여부", "건축년도", "거래건수"]].copy()
    display_df["평균금액(표시)"] = display_df["평균금액"].apply(fmt_price)
    display_df["건축년도(표시)"] = display_df["건축년도"].apply(lambda x: f"{int(x)}년" if x == x else "-")

    # 표시용 DataFrame
    show_df = display_df[["단지명", "동", "평균금액(표시)", "대장대비(%)", "대장여부", "건축년도(표시)", "거래건수"]].copy()
    show_df.columns = ["단지명", "동", "평균금액", "대장대비(%)", "대장", "건축년도", "거래건수"]
    show_df["대장"] = show_df["대장"].map({True: "👑", False: ""})
    show_df.index = range(1, len(show_df) + 1)

    st.dataframe(
        show_df,
        use_container_width=True,
        height=min(400, 35 * len(show_df) + 38),
    )

    # ─── ② 지도에 표시할 아파트 선택 ────────────────────────────
    st.markdown("##### 🗺️ 지도에 표시할 아파트 선택")

    # 선택 옵션 라벨 생성 (단지명 + 동)
    select_labels = []
    for _, row in agg_sorted.iterrows():
        champion_mark = " 👑" if row["대장여부"] else ""
        label = f"{row['단지명']} ({row['동']}){champion_mark} — {fmt_price(row['평균금액'])} [{row['대장대비(%)']}%]"
        select_labels.append(label)

    # 빠른 선택 버튼
    bcol1, bcol2, bcol3, bcol4 = st.columns(4)
    with bcol1:
        if st.button("상위 10개", key="map_top10"):
            st.session_state["map_selected_labels"] = select_labels[:10]
    with bcol2:
        if st.button("상위 20개", key="map_top20"):
            st.session_state["map_selected_labels"] = select_labels[:20]
    with bcol3:
        if st.button("대장만", key="map_champs"):
            champ_labels = [l for i, l in enumerate(select_labels) if agg_sorted.iloc[i]["대장여부"]]
            st.session_state["map_selected_labels"] = champ_labels
    with bcol4:
        if st.button("전체 선택", key="map_all"):
            st.session_state["map_selected_labels"] = select_labels

    # 기본값: 상위 20개
    default_labels = st.session_state.get("map_selected_labels", select_labels[:min(20, len(select_labels))])
    # 필터 변경 시 유효한 라벨만 유지
    default_labels = [l for l in default_labels if l in select_labels]
    if not default_labels:
        default_labels = select_labels[:min(20, len(select_labels))]

    selected_labels = st.multiselect(
        f"아파트 선택 ({len(select_labels)}개 중)",
        select_labels,
        default=default_labels,
        key="map_complex_select",
    )

    if not selected_labels:
        st.info("지도에 표시할 아파트를 위에서 선택해주세요.")
        return

    # 선택된 행 추출
    selected_indices = [select_labels.index(l) for l in selected_labels]
    agg_selected = agg_sorted.iloc[selected_indices].copy()

    # ─── ③ 지오코딩 ──────────────────────────────────────────────
    agg_selected["full_address"] = "서울특별시 " + agg_selected["구"] + " " + agg_selected["도로명"]
    unique_addresses = agg_selected["full_address"].unique().tolist()

    from geocoding import batch_geocode

    with st.spinner(f"주소 → 좌표 변환 중... ({len(unique_addresses)}개 주소)"):
        coords = batch_geocode(unique_addresses, api_key)

    agg_selected["lat"] = agg_selected["full_address"].map(lambda a: coords.get(a, (None, None))[0] if coords.get(a) else None)
    agg_selected["lng"] = agg_selected["full_address"].map(lambda a: coords.get(a, (None, None))[1] if coords.get(a) else None)
    agg_selected = agg_selected.dropna(subset=["lat", "lng"])

    if agg_selected.empty:
        test_addr = unique_addresses[0] if unique_addresses else ""
        import requests as _req
        _headers = {"Authorization": f"KakaoAK {api_key}"}
        try:
            _r = _req.get("https://dapi.kakao.com/v2/local/search/address.json",
                          headers=_headers, params={"query": test_addr}, timeout=5)
            st.error(f"좌표 변환 실패 — API 응답 코드: {_r.status_code}")
            st.code(f"테스트 주소: {test_addr}\n응답: {_r.text[:500]}", language="json")
        except Exception as _e:
            st.error(f"좌표 변환 실패 — 네트워크 오류: {_e}")
        st.info("💡 카카오 Developers에서 해당 앱의 **REST API 키**가 맞는지, **카카오맵 서비스 활성화**가 되어 있는지 확인해주세요.")
        return

    st.caption(f"지도에 표시: **{len(agg_selected)}개** 단지")

    # ─── ④ folium 지도 렌더링 ────────────────────────────────────
    try:
        import folium
        from streamlit_folium import st_folium
    except ImportError:
        st.error("folium, streamlit-folium 패키지가 필요합니다: `pip install folium streamlit-folium`")
        return

    center_lat = agg_selected["lat"].mean()
    center_lng = agg_selected["lng"].mean()
    m = folium.Map(location=[center_lat, center_lng], zoom_start=14)

    # 가격 범위 (마커 크기 조절)
    price_min = agg_selected["평균금액"].min()
    price_max = agg_selected["평균금액"].max()
    price_range = price_max - price_min if price_max > price_min else 1

    for _, row in agg_selected.iterrows():
        normalized = (row["평균금액"] - price_min) / price_range
        radius = 8 + normalized * 17

        is_champion = row["대장여부"]
        build_year = f"{int(row['건축년도'])}년" if row["건축년도"] == row["건축년도"] else "-"
        pct = row["대장대비(%)"]

        # 색상: 대장=금색, 나머지=가격에 따라
        if is_champion:
            color = "#FFD700"
            fill_color = "#FFD700"
        elif pct >= 80:
            color = "#d62728"
            fill_color = "#d62728"
        elif pct >= 60:
            color = "#ff7f0e"
            fill_color = "#ff7f0e"
        elif pct >= 40:
            color = "#2ca02c"
            fill_color = "#2ca02c"
        else:
            color = "#1f77b4"
            fill_color = "#1f77b4"

        champion_tag = " 👑" if is_champion else ""
        base_label = "구 대장" if view_mode == "구 대장 기준" else "동 대장"

        popup_html = f"""
        <div style="font-family:sans-serif;min-width:180px">
            <b style="font-size:14px">{row['단지명']}{champion_tag}</b><br>
            <span style="color:#666">{row['동']} · 건축 {build_year}</span><br>
            <hr style="margin:4px 0">
            평균: <b style="font-size:13px">{fmt_price(row['평균금액'])}</b><br>
            {base_label} 대비: <b style="color:{'#FFD700' if is_champion else '#333'}">{pct}%</b><br>
            거래: {int(row['거래건수'])}건
        </div>
        """

        tooltip_text = f"{row['단지명']} | {fmt_price(row['평균금액'])} | {pct}% | {build_year}"

        folium.CircleMarker(
            location=[row["lat"], row["lng"]],
            radius=radius,
            popup=folium.Popup(popup_html, max_width=280),
            tooltip=tooltip_text,
            color=color,
            fill=True,
            fill_color=fill_color,
            fill_opacity=0.6,
            weight=2,
        ).add_to(m)

        # 단지명 + 대장대비% 라벨
        folium.Marker(
            location=[row["lat"], row["lng"]],
            icon=folium.DivIcon(
                html=f'<div style="font-size:10px;font-weight:bold;white-space:nowrap;text-shadow:1px 1px 2px white,-1px -1px 2px white,1px -1px 2px white,-1px 1px 2px white">{row["단지명"]} {pct}%</div>',
                icon_size=(150, 20),
                icon_anchor=(75, -5),
            ),
        ).add_to(m)

    # 범례
    legend_html = """
    <div style="position:fixed;bottom:30px;right:30px;z-index:1000;
                background:white;padding:10px 14px;border-radius:8px;
                box-shadow:0 2px 6px rgba(0,0,0,0.3);font-size:12px;font-family:sans-serif">
        <b>범례</b><br>
        <span style="color:#FFD700">●</span> 대장 (100%)<br>
        <span style="color:#d62728">●</span> 80% 이상<br>
        <span style="color:#ff7f0e">●</span> 60~80%<br>
        <span style="color:#2ca02c">●</span> 40~60%<br>
        <span style="color:#1f77b4">●</span> 40% 미만<br>
        <span style="font-size:10px;color:#888">원 크기 = 가격 비례</span>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    st_folium(m, width=None, height=650, returned_objects=[])
