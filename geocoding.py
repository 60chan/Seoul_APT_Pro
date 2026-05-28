import json
import time
from pathlib import Path

import requests

CACHE_FILE = Path(__file__).parent / "geocode_cache.json"
KAKAO_GEOCODE_URL = "https://dapi.kakao.com/v2/local/search/address.json"


def _load_cache() -> dict:
    if CACHE_FILE.exists():
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_cache(cache: dict):
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def geocode_address(address: str, api_key: str, cache: dict) -> tuple | None:
    """도로명주소 → (lat, lng) 변환. 카카오 Local API 사용."""
    if address in cache:
        val = cache[address]
        return tuple(val) if val else None

    headers = {"Authorization": f"KakaoAK {api_key}"}
    params = {"query": address}

    try:
        resp = requests.get(KAKAO_GEOCODE_URL, headers=headers, params=params, timeout=5)
        resp.raise_for_status()
        data = resp.json()

        if data.get("documents"):
            doc = data["documents"][0]
            lat, lng = float(doc["y"]), float(doc["x"])
            cache[address] = [lat, lng]
            return (lat, lng)
        else:
            cache[address] = None
            return None
    except Exception as e:
        # 첫 번째 에러만 출력 (디버깅용)
        if not getattr(geocode_address, "_error_logged", False):
            print(f"[geocoding] 오류: {e} | 주소: {address}")
            if hasattr(e, "response") and e.response is not None:
                print(f"[geocoding] 응답: {e.response.text}")
            geocode_address._error_logged = True
        return None


def batch_geocode(addresses: list[str], api_key: str) -> dict[str, tuple]:
    """여러 주소를 한번에 지오코딩. 캐시 활용."""
    cache = _load_cache()
    results = {}
    new_calls = 0

    for addr in addresses:
        if addr in cache:
            val = cache[addr]
            if val:
                results[addr] = tuple(val)
            continue

        coords = geocode_address(addr, api_key, cache)
        if coords:
            results[addr] = coords
        new_calls += 1

        # rate limit 대응 (카카오 무료 100req/min)
        if new_calls % 50 == 0:
            time.sleep(1)
        elif new_calls > 0:
            time.sleep(0.02)

    if new_calls > 0:
        _save_cache(cache)

    return results
