"""서울 20년 매매 실거래가 CSV → 압축 parquet 빌드.

DATA_DIR(../03. Real-estate_Seoul/매매실거래가)의 연도별 CSV를 정제해
data/seoul_apt_trades.parquet 로 저장한다. 웹 배포 시 이 parquet 을 로드한다.

사용:
    py build_data.py
CSV 데이터가 갱신되면 다시 실행해 parquet 을 갱신하고 커밋한다.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_loader import _read_csv_dir, PARQUET_PATH, KEEP_COLS


def main() -> None:
    df = _read_csv_dir()
    if df.empty:
        print("CSV 데이터가 비어 있습니다. DATA_DIR 경로를 확인하세요.")
        sys.exit(1)

    cols = [c for c in KEEP_COLS if c in df.columns]
    df = df[cols].copy()

    os.makedirs(os.path.dirname(PARQUET_PATH), exist_ok=True)
    df.to_parquet(PARQUET_PATH, index=False, compression="zstd")

    size_mb = os.path.getsize(PARQUET_PATH) / 1024 / 1024
    yr_min, yr_max = int(df["_년도"].min()), int(df["_년도"].max())
    print(f"저장 완료: {PARQUET_PATH}")
    print(f"  {len(df):,} rows · {len(cols)} cols · {yr_min}~{yr_max} · {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
