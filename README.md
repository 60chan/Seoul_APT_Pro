# 서울시 아파트 매매 실거래가 분석 Pro

국토교통부 실거래가 API + 과거 CSV(2006~현재)를 합쳐 서울 25개 자치구 아파트 매매가를
분석하는 Streamlit 앱입니다. 연도별 순위 · 구/동별 대장·서열 · **저평가 단지 찾기** ·
가격 추이 · 카카오 지도 · 데이터 내보내기 탭을 제공합니다.

## 설치

```bash
pip install -r requirements.txt
```

요구사항: Python 3.12+

## API 키 설정

이 앱은 **2개의 API 키**가 필요합니다.

| 키 | 용도 | 발급처 |
|----|------|--------|
| `MOLIT_API_KEY` | 실거래가 데이터 조회 | [공공데이터포털](https://www.data.go.kr) |
| `KAKAO_API_KEY` | 지도(주소→좌표 변환) | [Kakao Developers](https://developers.kakao.com) |

### 1) 키 발급

**MOLIT (국토교통부 실거래가)**
1. [data.go.kr](https://www.data.go.kr) 회원가입/로그인
2. **"국토교통부_아파트매매 실거래가 자료"** 검색 → **활용신청**
3. 마이페이지 → 데이터활용 → 인증키에서 **"일반 인증키(Encoding)"** 복사
   > ⚠️ 반드시 **인코딩(Encoding)** 키를 사용하세요. 디코딩 키를 넣으면 인증 실패합니다.

**KAKAO (지도)**
1. [developers.kakao.com](https://developers.kakao.com) 로그인 → **내 애플리케이션** → **애플리케이션 추가하기**
2. 생성된 앱 → **앱 키** 탭 → **REST API 키** 복사

### 2) 키 입력 (로컬 실행)

`.env.example` 을 복사해 `.env` 를 만들고 값을 채웁니다.

```bash
# PowerShell
Copy-Item .env.example .env
# bash / zsh
cp .env.example .env
```

`.env` 내용:
```
KAKAO_API_KEY=발급받은_카카오_REST_API_키
MOLIT_API_KEY=발급받은_공공데이터포털_인코딩_서비스키
```

> `.env` 는 `.gitignore` 로 제외되어 깃에 올라가지 않습니다. 실제 키를 커밋하지 마세요.

### 3) 웹에서 쓸 때 — 앱에서 직접 입력 (.env 불필요)

배포본/웹에서는 `.env` 없이도 됩니다. 앱 사이드바의 **"🔑 API 키 설정"** 을 열고
`MOLIT_API_KEY`, `KAKAO_API_KEY` 를 붙여넣으면 즉시 적용됩니다.
입력값은 해당 브라우저 세션에만 보관되어 다른 사용자와 섞이지 않습니다.

우선순위는 **앱 입력값 > secrets > .env** 입니다. (Streamlit Cloud 배포 시
Settings → Secrets 에 키를 넣어두면 입력 없이도 자동 인식됩니다.)

### 4) (선택) 카카오 키만 secrets.toml 로

지도 키는 `.env` 대신 `.streamlit/secrets.toml` 로도 인식됩니다
(`.streamlit/secrets.toml.example` 참고). 단 `MOLIT_API_KEY` 는 `.env`(또는 OS 환경변수)에 있어야 합니다.

```toml
KAKAO_API_KEY = "발급받은_카카오_REST_API_키"
```

## 실행

```bash
streamlit run app.py
```

## 데이터

- **최신 데이터**: 실행 시 `MOLIT_API_KEY` 로 최근 월 데이터를 API로 자동 보충합니다.
- **과거 데이터(2006~)**: `config.py` 의 `DATA_DIR`(`../03. Real-estate_Seoul/매매실거래가/`)
  에 있는 연도별 CSV에서 로드합니다. 이 CSV는 용량 문제로 레포에 포함되지 않습니다.
  CSV가 없으면 API로 받은 최근 3개월만 표시됩니다.
