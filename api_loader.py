"""국토교통부 아파트매매 실거래가 공공데이터 API 연동 모듈."""

import os
import time
from datetime import datetime

import pandas as pd
import requests
import streamlit as st
import xml.etree.ElementTree as ET


# 서울시 25개 자치구 법정동코드 (앞 5자리)
SEOUL_GU_CODES = {
    "11110": "종로구", "11140": "중구",   "11170": "용산구", "11200": "성동구",
    "11215": "광진구", "11230": "동대문구", "11260": "중랑구", "11290": "성북구",
    "11305": "강북구", "11320": "도봉구", "11350": "노원구", "11380": "은평구",
    "11410": "서대문구", "11440": "마포구", "11470": "양천구", "11500": "강서구",
    "11530": "구로구", "11545": "금천구", "11560": "영등포구", "11590": "동작구",
    "11620": "관악구", "11650": "서초구", "11680": "강남구", "11710": "송파구",
    "11740": "강동구",
}

API_URL = "https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"


def _fetch_one_month(service_key: str, lawd_cd: str, deal_ymd: str) -> list[dict]:
    """특정 구 + 연월 1건 조회."""
    url = (
        f"{API_URL}?serviceKey={service_key}"
        f"&LAWD_CD={lawd_cd}&DEAL_YMD={deal_ymd}"
        f"&pageNo=1&numOfRows=9999"
    )
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        st.warning(f"API 요청 실패 ({lawd_cd}, {deal_ymd}): {e}")
        return []

    # 403/500 등 HTML 응답 체크
    content = resp.content
    text = content.decode("utf-8", errors="replace")
    if text.strip().startswith(("<html", "<!DOCTYPE", "Forbidden")):
        st.warning(f"API 인증 실패 ({lawd_cd}, {deal_ymd}): 서비스키를 확인해주세요.")
        return []

    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        st.warning(f"XML 파싱 실패 ({lawd_cd}, {deal_ymd})")
        return []

    # 에러 응답 체크 (resultCode: "000" = 정상)
    result_code = root.findtext(".//resultCode")
    if result_code and result_code not in ("00", "000"):
        result_msg = root.findtext(".//resultMsg", "알 수 없는 오류")
        st.warning(f"API 오류 ({lawd_cd}, {deal_ymd}): [{result_code}] {result_msg}")
        return []

    rows = []
    for item in root.iter("item"):
        row = {
            "거래금액(만원)": (item.findtext("dealAmount") or "").strip().replace(",", ""),
            "건축년도": (item.findtext("buildYear") or "").strip(),
            "년": (item.findtext("dealYear") or "").strip(),
            "월": (item.findtext("dealMonth") or "").strip(),
            "일": (item.findtext("dealDay") or "").strip(),
            "단지명": (item.findtext("aptNm") or "").strip(),
            "전용면적(㎡)": (item.findtext("excluUseAr") or "").strip(),
            "층": (item.findtext("floor") or "").strip(),
            "법정동": (item.findtext("umdNm") or "").strip(),
            "지번": (item.findtext("jibun") or "").strip(),
            "도로명": (item.findtext("roadNm") or "").strip(),
            "해제사유발생일": (item.findtext("cdealDay") or "").strip(),
            "해제여부": (item.findtext("cdealType") or "").strip(),
            "lawd_cd": lawd_cd,
        }
        rows.append(row)
    return rows


def _build_yearmonth_list(start_ym: str, end_ym: str) -> list[str]:
    """시작~끝 연월 리스트 생성 (YYYYMM 형식)."""
    result = []
    sy, sm = int(start_ym[:4]), int(start_ym[4:])
    ey, em = int(end_ym[:4]), int(end_ym[4:])
    y, m = sy, sm
    while y * 100 + m <= ey * 100 + em:
        result.append(f"{y}{m:02d}")
        m += 1
        if m > 12:
            m = 1
            y += 1
    return result


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_api_data(start_ym: str, end_ym: str) -> pd.DataFrame:
    """API에서 서울시 전 자치구 실거래 데이터를 조회하여 DataFrame으로 반환."""
    service_key = os.getenv("MOLIT_API_KEY", "")
    if not service_key:
        st.error("⚠️ .env 파일에 MOLIT_API_KEY가 설정되지 않았습니다.")
        return pd.DataFrame()

    yearmonths = _build_yearmonth_list(start_ym, end_ym)
    gu_codes = list(SEOUL_GU_CODES.keys())
    total = len(yearmonths) * len(gu_codes)

    all_rows = []
    progress = st.progress(0, text="🔄 국토교통부 API에서 실거래 데이터 수집 중...")
    done = 0

    for ym in yearmonths:
        for code in gu_codes:
            rows = _fetch_one_month(service_key, code, ym)
            gu_name = SEOUL_GU_CODES[code]
            for r in rows:
                r["구"] = gu_name
            all_rows.extend(rows)
            done += 1
            progress.progress(
                done / total,
                text=f"🔄 API 수집 중... {ym[:4]}-{ym[4:]} {gu_name} ({done}/{total})",
            )
            time.sleep(0.05)

    progress.empty()

    if not all_rows:
        st.warning("API에서 조회된 데이터가 없습니다.")
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    return df


def process_api_df(df: pd.DataFrame) -> pd.DataFrame:
    """API 원본 DataFrame을 기존 CSV 데이터와 동일한 포맷으로 변환."""
    if df.empty:
        return df

    from utils import get_area_cat

    df = df.copy()

    # 거래금액
    df["거래금액(만원)"] = pd.to_numeric(df["거래금액(만원)"], errors="coerce")

    # 전용면적
    df["전용면적(㎡)"] = pd.to_numeric(df["전용면적(㎡)"], errors="coerce")

    # 층
    df["층"] = pd.to_numeric(df["층"], errors="coerce")

    # 건축년도
    df["건축년도"] = pd.to_numeric(df["건축년도"], errors="coerce")

    # 동 (법정동)
    df["동"] = df["법정동"]

    # _년도
    df["_년도"] = pd.to_numeric(df["년"], errors="coerce")

    # 계약년월
    df["계약년월"] = df["년"] + df["월"].str.zfill(2)

    # 계약일
    df["계약일"] = df["일"]

    # 해제사유발생일 처리 — 취소 건 제거
    cancel = df["해제사유발생일"].astype(str).str.strip()
    cancelled = cancel.str.contains(r"\d", regex=True, na=False)
    df = df[~cancelled].copy()

    # 3층 이하 제거
    df = df[df["층"].isna() | (df["층"] > 3)].copy()

    # 면적구간 분류
    df["면적구간"] = df["전용면적(㎡)"].apply(get_area_cat)

    # 도로명 정리
    df["도로명"] = df["도로명"].astype(str).str.strip()

    # 유효 행만 유지
    df = df.dropna(subset=["거래금액(만원)", "구", "동"]).copy()
    df = df[df["단지명"].notna() & (df["단지명"] != "") & (df["단지명"] != "nan")].copy()

    return df
