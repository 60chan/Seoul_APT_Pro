import pandas as pd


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
