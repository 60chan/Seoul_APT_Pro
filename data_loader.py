import os
from datetime import datetime

import pandas as pd
import streamlit as st

from config import DATA_DIR, YEARS
from utils import get_area_cat

# 정제된 전체 데이터 캐시 (build_data.py 로 생성). 웹 배포 시 CSV 대신 이걸 로드.
PARQUET_PATH = os.path.join(os.path.dirname(__file__), "data", "seoul_apt_trades.parquet")

# parquet 저장/로드에 필요한 컬럼 (앱에서 실제 사용하는 것만)
KEEP_COLS = [
    "거래금액(만원)", "건축년도", "단지명", "전용면적(㎡)", "층",
    "도로명", "계약일", "계약년월", "구", "동", "_년도", "면적구간", "_소스",
]


@st.cache_data(show_spinner="📂 데이터 로딩 중...")
def _load_csv_data() -> pd.DataFrame:
    """전체 데이터 로드. parquet 가 있으면 우선 사용(웹), 없으면 CSV 폴더에서 읽음(로컬)."""
    if os.path.exists(PARQUET_PATH):
        return pd.read_parquet(PARQUET_PATH)
    return _read_csv_dir()


def _read_csv_dir() -> pd.DataFrame:
    """CSV 폴더(DATA_DIR)에서 연도별 파일을 읽어 정제."""
    dfs = []
    for year in YEARS:
        path = os.path.join(DATA_DIR, f"아파트(매매)_실거래가_{year}.csv")
        if not os.path.exists(path):
            continue
        loaded = False
        for enc in ["cp949", "euc-kr", "utf-8"]:
            try:
                df = pd.read_csv(
                    path, encoding=enc, header=15, dtype=str, low_memory=False
                )
                df["_년도"] = year
                dfs.append(df)
                loaded = True
                break
            except Exception:
                continue
        if not loaded:
            st.warning(f"⚠️ {year}년 CSV 파일 로드 실패")

    if not dfs:
        return pd.DataFrame()

    df = pd.concat(dfs, ignore_index=True)
    df.columns = df.columns.str.strip()

    # 시군구 파싱 → 구, 동
    def parse_sigungu(s):
        if pd.isna(s):
            return None, None
        parts = str(s).strip().split()
        gu = parts[1] if len(parts) > 1 else None
        dong = parts[2] if len(parts) > 2 else None
        return gu, dong

    parsed = df["시군구"].apply(parse_sigungu)
    df["구"] = [x[0] for x in parsed]
    df["동"] = [x[1] for x in parsed]

    # 거래금액 전처리
    df["거래금액(만원)"] = (
        df["거래금액(만원)"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .str.replace(" ", "", regex=False)
        .str.strip()
    )
    df["거래금액(만원)"] = pd.to_numeric(df["거래금액(만원)"], errors="coerce")

    # 층 전처리
    df["층"] = pd.to_numeric(df["층"].astype(str).str.strip(), errors="coerce")

    # 전용면적 전처리
    df["전용면적(㎡)"] = pd.to_numeric(
        df["전용면적(㎡)"].astype(str).str.strip(), errors="coerce"
    )

    # 건축년도 전처리 (신규)
    df["건축년도"] = pd.to_numeric(df["건축년도"].astype(str).str.strip(), errors="coerce")

    # 도로명 전처리 (지도용)
    df["도로명"] = df["도로명"].astype(str).str.strip()

    # 계약일 전처리 (거래 디테일용)
    df["계약일"] = df["계약일"].astype(str).str.strip()

    # 해제사유발생일이 있는 거래(취소건) 제거
    cancel = df["해제사유발생일"].astype(str).str.strip()
    cancelled = cancel.str.contains(r"\d", regex=True, na=False)
    df = df[~cancelled].copy()

    # 3층 이하 제거
    df = df[df["층"].isna() | (df["층"] > 3)].copy()

    # 계약년월 정리
    df["계약년월"] = df["계약년월"].astype(str).str.strip()

    # 면적구간 분류
    df["면적구간"] = df["전용면적(㎡)"].apply(get_area_cat)

    # 단지명 정리
    df["단지명"] = df["단지명"].astype(str).str.strip()

    # 유효 행만 유지
    df = df.dropna(subset=["거래금액(만원)", "구", "동"]).copy()
    df = df[df["단지명"].notna() & (df["단지명"] != "nan")].copy()

    # 데이터 소스 표시
    df["_소스"] = "CSV"

    return df


def _get_csv_max_yearmonth(csv_df: pd.DataFrame) -> str | None:
    """CSV 데이터의 최대 계약년월 반환."""
    if csv_df.empty:
        return None
    ym = csv_df["계약년월"].dropna()
    ym = ym[ym.str.match(r"^\d{6}$", na=False)]
    if ym.empty:
        return None
    return ym.max()


def load_data() -> pd.DataFrame:
    """CSV + API 데이터를 병합하여 반환.

    1) CSV 데이터 로드
    2) CSV에 없는 최신 연월 데이터를 API로 보충
    3) 병합 후 반환
    """
    csv_df = _load_csv_data()

    # API 키가 없으면 CSV만 반환 (세션 입력 > secrets > .env)
    from api_keys import get_api_key

    api_key = get_api_key("MOLIT_API_KEY")
    if not api_key:
        if csv_df.empty:
            st.info(
                "💡 데이터가 없습니다. 사이드바 '🔑 API 키 설정'에서 MOLIT_API_KEY를 "
                "입력하면 API에서 최신 실거래가를 가져옵니다."
            )
        return csv_df

    # CSV 최대 연월 이후부터 현재까지 API로 보충
    csv_max_ym = _get_csv_max_yearmonth(csv_df)
    now = datetime.now()
    current_ym = f"{now.year}{now.month:02d}"

    if csv_max_ym:
        # CSV 마지막 달의 다음 달부터
        y, m = int(csv_max_ym[:4]), int(csv_max_ym[4:])
        m += 1
        if m > 12:
            m = 1
            y += 1
        start_ym = f"{y}{m:02d}"
    else:
        # CSV가 없으면 최근 3개월만
        y, m = now.year, now.month
        for _ in range(2):
            m -= 1
            if m < 1:
                m = 12
                y -= 1
        start_ym = f"{y}{m:02d}"

    # 보충할 기간이 없으면 CSV만 반환
    if start_ym > current_ym:
        return csv_df

    from api_loader import fetch_api_data, process_api_df

    st.info(f"📡 API로 {start_ym[:4]}-{start_ym[4:]} ~ {current_ym[:4]}-{current_ym[4:]} 데이터를 보충합니다.")
    api_raw = fetch_api_data(start_ym, current_ym, api_key)
    api_df = process_api_df(api_raw)

    if api_df.empty:
        return csv_df

    api_df["_소스"] = "API"

    # 공통 컬럼으로 병합
    common_cols = [
        "거래금액(만원)", "건축년도", "단지명", "전용면적(㎡)", "층",
        "도로명", "계약일", "계약년월", "구", "동", "_년도",
        "면적구간", "_소스",
    ]
    csv_cols = [c for c in common_cols if c in csv_df.columns]
    api_cols = [c for c in common_cols if c in api_df.columns]

    merged = pd.concat(
        [csv_df[csv_cols], api_df[api_cols]],
        ignore_index=True,
    )

    st.success(f"✅ API 데이터 {len(api_df):,}건 병합 완료 (총 {len(merged):,}건)")
    return merged


# ─── 집계 헬퍼 ─────────────────────────────────���────────────��──────────────────

def agg_complex(df: pd.DataFrame) -> pd.DataFrame:
    """단지명+구+동별 평균금액, 거래건수, 건축년도 집계."""
    return (
        df.groupby(["단지명", "구", "동"])
        .agg(
            평균금액=("거래금액(만원)", "mean"),
            거래건수=("거래금액(만원)", "count"),
            건축년도=("건축년도", "first"),
        )
        .reset_index()
    )


def top1_per_gu(agg_df: pd.DataFrame) -> pd.DataFrame:
    """구별 1위 단지 추출."""
    idx = agg_df.groupby("구")["평균금액"].idxmax()
    return agg_df.loc[idx].sort_values("평균금액", ascending=False).reset_index(drop=True)


def top1_per_dong(agg_df: pd.DataFrame) -> pd.DataFrame:
    """구+동별 1위 단지 추출."""
    idx = agg_df.groupby(["구", "동"])["평균금액"].idxmax()
    return agg_df.loc[idx].sort_values("평균금액", ascending=False).reset_index(drop=True)


def compute_hierarchy(agg_df: pd.DataFrame, group_col: str = "구", min_count: int = 3) -> pd.DataFrame:
    """대장 대비 비율 서열화 계산."""
    results = []
    for _name, group in agg_df.groupby(group_col):
        group = group[group["거래건수"] >= min_count].copy()
        if group.empty:
            continue
        max_price = group["평균금액"].max()
        group["대장대비(%)"] = (group["평균금액"] / max_price * 100).round(1)
        group["대장여부"] = group["평균금액"] == max_price
        results.append(group)
    if not results:
        return pd.DataFrame()
    return pd.concat(results, ignore_index=True)
