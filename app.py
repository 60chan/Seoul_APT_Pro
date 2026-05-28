import streamlit as st
from dotenv import load_dotenv

from config import PAGE_TITLE, PAGE_ICON, LAYOUT, AREA_CATEGORIES
from data_loader import load_data
from api_keys import render_key_inputs, get_api_key

# .env 파일 로드 (카카오 API 키 등)
load_dotenv()

st.set_page_config(page_title=PAGE_TITLE, page_icon=PAGE_ICON, layout=LAYOUT)


def main():
    st.title("🏢 서울시 아파트 매매 실거래가 분석 Pro")
    st.caption("2006년~현재 국토교통부 실거래가 데이터 기반 (CSV + API 실시간 보충)")

    # 세션 스테이트 초기화
    if "selected_complexes" not in st.session_state:
        st.session_state.selected_complexes = []

    # ─── API 키 입력 (load_data 전에 렌더해야 키가 즉시 반영됨) ───
    with st.sidebar:
        with st.expander(
            "🔑 API 키 설정", expanded=not get_api_key("MOLIT_API_KEY")
        ):
            render_key_inputs()

    # 데이터 로딩
    df_all = load_data()
    if df_all.empty:
        st.warning(
            "표시할 데이터가 없습니다. 사이드바 **'🔑 API 키 설정'** 에서 "
            "`MOLIT_API_KEY` 를 입력하면 API로 최신 실거래가를 불러옵니다."
        )
        return

    # ─── 사이드바 ──────────────────────────────────────────────────
    with st.sidebar:
        st.header("🔍 전역 필터")
        st.markdown("선택한 면적 구간이 **모든 탭**에 공통 적용됩니다.")

        selected_area = st.selectbox(
            "전용면적 구간",
            options=AREA_CATEGORIES,
            index=3,
        )

        if st.session_state.get("_last_area") != selected_area:
            st.session_state.pop("excel_bytes", None)
            st.session_state["_last_area"] = selected_area

        st.markdown("---")

        df_area = df_all[df_all["면적구간"] == selected_area].copy()

        st.metric("해당 면적 총 거래건수", f"{len(df_area):,}건")
        if not df_area.empty:
            yr_min = int(df_area["_년도"].min())
            yr_max = int(df_area["_년도"].max())
            st.caption(f"데이터 기간: {yr_min}년 ~ {yr_max}년")
            st.caption(f"자치구 수: {df_area['구'].nunique()}개")
            st.caption(f"단지 수: {df_area['단지명'].nunique():,}개")

    # ─── 탭 ──────────────────────────────────────────────────────
    from tabs.tab_ranking import render_tab_ranking
    from tabs.tab_champion import render_tab_champion
    from tabs.tab_undervalued import render_tab_undervalued
    from tabs.tab_trend import render_tab_trend
    from tabs.tab_map import render_tab_map
    from tabs.tab_export import render_tab_export

    tab1, tab2, tab_uv, tab3, tab4, tab5 = st.tabs([
        "📊 연도별 단지 순위",
        "🏆 구/동별 대장 · 서열",
        "💎 저평가 단지 찾기",
        "📈 단지별 가격 추이",
        "🗺️ 지도 보기",
        "💾 데이터 내보내기",
    ])

    with tab1:
        render_tab_ranking(df_area, selected_area)
    with tab2:
        render_tab_champion(df_area, selected_area)
    with tab_uv:
        render_tab_undervalued(df_area, selected_area)
    with tab3:
        render_tab_trend(df_area, selected_area)
    with tab4:
        render_tab_map(df_area, selected_area)
    with tab5:
        render_tab_export(df_area, selected_area)


if __name__ == "__main__":
    main()
