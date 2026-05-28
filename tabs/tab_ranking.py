import streamlit as st

from data_loader import agg_complex
from utils import add_display_cols, select_year


def render_tab_ranking(df_area: "pd.DataFrame", selected_area: str):
    st.subheader("연도별 단지 순위")
    st.markdown("선택 연도 · 면적 구간 기준 단지별 평균 거래가 순위입니다.")

    col_y, col_m = st.columns([3, 1])
    with col_y:
        year1 = select_year(df_area, key="tab1_year")
    with col_m:
        min_count = st.slider(
            "최소 거래건수", min_value=1, max_value=50, value=3, step=1,
            key="tab1_min",
        )

    if year1 is None:
        st.warning(f"{selected_area} 해당 데이터가 없습니다.")
        return

    df1 = df_area[df_area["_년도"] == year1]

    if df1.empty:
        st.warning(f"{year1}년 · {selected_area} 해당 데이터가 없습니다.")
        return

    rank_df = agg_complex(df1)
    rank_df = rank_df[rank_df["거래건수"] >= min_count]
    rank_df = rank_df.sort_values("평균금액", ascending=False).reset_index(drop=True)
    rank_df.index += 1
    rank_df = add_display_cols(rank_df)

    # 건축년도 표시 정리
    rank_df["건축년도"] = rank_df["건축년도"].apply(
        lambda x: f"{int(x)}년" if x == x else "-"
    )

    st.markdown(
        f"**{year1}년 · {selected_area}** — "
        f"총 **{len(rank_df):,}개** 단지 (최소 거래건수 {min_count}건 이상)"
    )
    st.dataframe(
        rank_df[["단지명", "구", "동", "건축년도", "평균금액(만원)", "참고(억/만)", "거래건수"]],
        use_container_width=True,
        height=600,
    )
