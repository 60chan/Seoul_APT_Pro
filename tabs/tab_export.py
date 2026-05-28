import io

import pandas as pd
import streamlit as st

from utils import ym_to_str


def render_tab_export(df_area: pd.DataFrame, selected_area: str):
    st.subheader("데이터 내보내기")
    st.info(f"현재 선택된 면적 구간: **{selected_area}** 기준으로 내보냅니다.")

    # ── 1. 구별 연도별 평균가 요약 CSV ────────────────────────────
    st.markdown("### 1. 구별 연도별 평균가 요약")
    st.markdown("연도 · 구 · 단지명별 평균금액 및 거래건수를 CSV로 다운로드합니다.")

    summary_gu = (
        df_area.groupby(["_년도", "구", "단지명"])
        .agg(평균금액=("거래금액(만원)", "mean"), 거래건수=("거래금액(만원)", "count"))
        .reset_index()
        .rename(columns={"_년도": "연도"})
        .sort_values(["연도", "구", "평균금액"], ascending=[True, True, False])
    )
    summary_gu["평균금액"] = summary_gu["평균금액"].round(0).astype(int)
    csv1 = summary_gu.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")

    st.download_button(
        label="📥 CSV 다운로드 (구별 연도별)",
        data=csv1,
        file_name=f"구별_연도별_평균가_{selected_area[:1]}.csv",
        mime="text/csv",
        key="dl1",
    )

    st.markdown("---")

    # ── 2. 동별 연도별 평균가 요약 Excel ─────────────────────────
    st.markdown("### 2. 동별 연도별 평균가 요약")
    st.markdown(
        "연도 · 동 · 단지명별 평균금액과 거래건수를 **구별 시트**로 Excel 다운로드합니다."
    )

    if st.button("🔄 Excel 파일 생성", key="gen_excel"):
        with st.spinner("Excel 생성 중... (10~30초 소요)"):
            summary_dong = (
                df_area.groupby(["_년도", "구", "동", "단지명"])
                .agg(
                    평균금액=("거래금액(만원)", "mean"),
                    거래건수=("거래금액(만원)", "count"),
                )
                .reset_index()
                .rename(columns={"_년도": "연도"})
                .sort_values(
                    ["연도", "구", "동", "평균금액"],
                    ascending=[True, True, True, False],
                )
            )
            summary_dong["평균금액"] = summary_dong["평균금액"].round(0).astype(int)

            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine="openpyxl") as writer:
                for gu_name in sorted(summary_dong["구"].unique()):
                    df_sheet = summary_dong[summary_dong["구"] == gu_name][
                        ["연도", "동", "단지명", "평균금액", "거래건수"]
                    ]
                    sheet_name = gu_name[:31]
                    df_sheet.to_excel(writer, sheet_name=sheet_name, index=False)

            st.session_state["excel_bytes"] = buf.getvalue()
        st.success("Excel 생성 완료! 아래 버튼으로 다운로드하세요.")

    if "excel_bytes" in st.session_state:
        st.download_button(
            label="📥 Excel 다운로드 (동별 연도별)",
            data=st.session_state["excel_bytes"],
            file_name=f"동별_연도별_평균가_{selected_area[:1]}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="dl2",
        )

    st.markdown("---")

    # ── 3. 탭3 선택 단지 월별 데이터 CSV ─────────────────────────
    st.markdown("### 3. 선택 단지 월별 데이터")

    has_complexes = len(st.session_state.get("selected_complexes", [])) > 0

    if not has_complexes:
        st.info("'단지별 가격 추이' 탭에서 단지를 1개 이상 추가하면 다운로드 버튼이 활성화됩니다.")
    else:
        selected = st.session_state.selected_complexes
        st.markdown(f"선택된 단지 **{len(selected)}개**:")
        for c, g, d in selected:
            st.markdown(f"- **{c}** ({g} {d})")

        monthly_all = []
        for cname, cgu, cdong in selected:
            df_c = df_area[
                (df_area["단지명"] == cname)
                & (df_area["구"] == cgu)
                & (df_area["동"] == cdong)
            ]
            monthly = (
                df_c.groupby("계약년월")
                .agg(
                    평균금액=("거래금액(만원)", "mean"),
                    거래건수=("거래금액(만원)", "count"),
                )
                .reset_index()
            )
            monthly["단지명"] = cname
            monthly_all.append(monthly)

        if monthly_all:
            result = pd.concat(monthly_all, ignore_index=True)
            result["평균금액"] = result["평균금액"].round(0).astype(int)
            result = result[["계약년월", "단지명", "평균금액", "거래건수"]].sort_values(
                ["계약년월", "단지명"]
            )
            csv3 = result.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
            st.download_button(
                label="📥 CSV 다운로드 (선택 단지 월별)",
                data=csv3,
                file_name="선택단지_월별데이터.csv",
                mime="text/csv",
                key="dl3",
            )
