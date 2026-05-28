import pandas as pd
import streamlit as st


def select_year(df_area: pd.DataFrame, key: str, label: str = "연도 선택"):
    """데이터에 실제 존재하는 연도로 연도 선택 위젯을 만든다.

    - 연도가 여러 개면 슬라이더(기본값=최신 연도)
    - 1개뿐이면 슬라이더 대신 안내 문구 + 그 연도 반환 (슬라이더 min==max 오류 방지)
    - 데이터가 없으면 None 반환
    """
    ys = pd.to_numeric(df_area["_년도"], errors="coerce").dropna()
    years = sorted({int(y) for y in ys})
    if not years:
        return None
    if len(years) == 1:
        st.caption(f"📅 {label}: **{years[0]}년** (이 면적 구간은 {years[0]}년 데이터만 있습니다)")
        return years[0]
    return st.slider(label, min(years), max(years), max(years), key=key)


def get_area_cat(area) -> str | None:
    """전용면적 → 면적구간 분류."""
    if pd.isna(area):
        return None
    if area <= 40:
        return "① 40㎡ 이하"
    elif area <= 55:
        return "② 41~55㎡"
    elif area <= 60:
        return "③ 56~60㎡"
    elif area <= 80:
        return "④ 61~80㎡"
    elif area <= 85:
        return "⑤ 81~85㎡"
    else:
        return "⑥ 86㎡ 이상"


def fmt_price(v) -> str:
    """숫자 → '3억 2,500만' 형식."""
    if pd.isna(v) or v == 0:
        return "-"
    v = int(round(v))
    uk = v // 10000
    rem = v % 10000
    if uk == 0:
        return f"{rem:,}만"
    elif rem == 0:
        return f"{uk}억"
    else:
        return f"{uk}억 {rem:,}만"


def ym_to_str(ym: str) -> str:
    """'202412' → '2024-12'."""
    s = str(ym).strip()
    if len(s) == 6 and s.isdigit():
        return f"{s[:4]}-{s[4:]}"
    return s


def add_display_cols(df: pd.DataFrame) -> pd.DataFrame:
    """집계 DataFrame에 표시용 컬럼 추가."""
    df = df.copy()
    df["평균금액(만원)"] = df["평균금액"].round(0).astype(int).apply(lambda x: f"{x:,}")
    df["참고(억/만)"] = df["평균금액"].apply(fmt_price)
    return df
