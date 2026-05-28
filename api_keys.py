"""API 키 중앙 관리.

우선순위: 앱에서 직접 입력한 값(세션) > st.secrets > 환경변수(.env)
웹 배포 시 .env 없이 사이드바에서 키를 입력해 사용할 수 있게 한다.
세션(st.session_state) 기반이라 클라우드에서 사용자 간 키가 섞이지 않는다.
"""

import os

import streamlit as st

KEY_DEFS: dict[str, dict[str, str]] = {
    "MOLIT_API_KEY": {
        "label": "국토교통부 실거래가 서비스키",
        "help": "공공데이터포털(data.go.kr) → '아파트매매 실거래가 자료' 활용신청 → 일반 인증키(Encoding)",
    },
    "KAKAO_API_KEY": {
        "label": "카카오 REST API 키",
        "help": "Kakao Developers → 내 애플리케이션 → 앱 키 → REST API 키 (지도용)",
    },
}

# .env.example 의 플레이스홀더 값 (실제 키로 오인하지 않도록 무시)
_PLACEHOLDERS = {
    "여기에_공공데이터포털_인코딩_서비스키",
    "여기에_카카오_REST_API_키",
    "여기에_공공데이터포털_인코딩_서비스키_입력",
    "your_kakao_rest_api_key_here",
}


def _from_secrets(name: str) -> str:
    try:
        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return ""


def get_api_key(name: str) -> str:
    """세션 입력 > secrets > 환경변수 순으로 키를 반환. 없으면 빈 문자열."""
    for v in (
        st.session_state.get(f"_apikey_{name}", ""),
        _from_secrets(name),
        os.environ.get(name, ""),
    ):
        v = (v or "").strip()
        if v and v not in _PLACEHOLDERS:
            return v
    return ""


def _has_external(name: str) -> bool:
    """secrets/env 에 이미 유효한 키가 있는지(세션 입력 제외)."""
    for v in (_from_secrets(name), os.environ.get(name, "")):
        v = (v or "").strip()
        if v and v not in _PLACEHOLDERS:
            return True
    return False


def render_key_inputs() -> None:
    """사이드바 등에 API 키 입력 UI 를 렌더한다."""
    st.caption("웹에서 쓸 땐 여기에 키를 입력하세요. (.env / secrets 가 있으면 자동 인식)")
    for name, meta in KEY_DEFS.items():
        external = _has_external(name)
        st.text_input(
            meta["label"],
            type="password",
            help=meta["help"],
            placeholder=("secrets/.env 에서 자동 인식됨" if external else "키 입력"),
            key=f"_apikey_{name}",
        )
        ok = bool(get_api_key(name))
        st.caption(f"{'✅ 설정됨' if ok else '⚠️ 미설정'} · `{name}`")
