import os

PAGE_TITLE = "서울시 아파트 매매 실거래가 분석 Pro"
PAGE_ICON = "🏢"
LAYOUT = "wide"

# 데이터 경로 — 기존 프로젝트의 CSV 폴더 참조
DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "03. Real-estate_Seoul", "매매실거래가")

YEARS = list(range(2006, 2027))

AREA_CATEGORIES = [
    "① 40㎡ 이하",
    "② 41~55㎡",
    "③ 56~60㎡",
    "④ 61~80㎡",
    "⑤ 81~85㎡",
    "⑥ 86㎡ 이상",
]

CHART_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"]
