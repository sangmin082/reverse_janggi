#!/usr/bin/env python3
"""App Store Connect API로 앱 가격을 바꾼다 (심사 없이 바로 적용).

  python3 scripts/asc_price.py --bundle-id com.reversejanggi.game --price free
  python3 scripts/asc_price.py --bundle-id com.reversejanggi.game --price 2200   # 원화

기준 국가는 대한민국(KOR). 다른 나라 가격은 애플이 환율에 맞춰 자동으로 정한다.
환경 변수: ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_PATH (asc.py와 같음)
"""

import argparse
import sys
import urllib.parse

from asc import call, find_app, summary

TERRITORY = "KOR"


def get_all(path, params):
    """페이지를 따라가며 data를 모두 모은다."""
    items = []
    page = call("GET", path, params)
    while True:
        items += page["data"]
        next_url = page.get("links", {}).get("next")
        if not next_url:
            return items
        parsed = urllib.parse.urlparse(next_url)
        page = call("GET", parsed.path, dict(urllib.parse.parse_qsl(parsed.query)))


def find_price_point(app_id, krw):
    points = get_all(f"/v1/apps/{app_id}/appPricePoints", {"filter[territory]": TERRITORY, "limit": 200})
    for point in points:
        if float(point["attributes"]["customerPrice"]) == krw:
            return point
    available = sorted({float(p["attributes"]["customerPrice"]) for p in points})[:20]
    sys.exit(f"::error::₩{krw:,.0f} 가격대가 없습니다. 가능한 가격 예: {available}")


def set_price(app_id, point_id):
    call("POST", "/v1/appPriceSchedules", body={
        "data": {
            "type": "appPriceSchedules",
            "relationships": {
                "app": {"data": {"type": "apps", "id": app_id}},
                "baseTerritory": {"data": {"type": "territories", "id": TERRITORY}},
                "manualPrices": {"data": [{"type": "appPrices", "id": "${price}"}]},
            },
        },
        "included": [{
            "type": "appPrices",
            "id": "${price}",
            # startDate 없음 = 지금 바로 적용
            "attributes": {"startDate": None},
            "relationships": {"appPricePoint": {"data": {"type": "appPricePoints", "id": point_id}}},
        }],
    })


def current_prices(app_id):
    schedule = call("GET", f"/v1/apps/{app_id}/appPriceSchedule")["data"]
    prices = call("GET", f"/v1/appPriceSchedules/{schedule['id']}/manualPrices",
                  {"include": "appPricePoint", "limit": 50})
    points = {p["id"]: p for p in prices.get("included", [])}
    rows = []
    for price in prices["data"]:
        point_ref = price["relationships"]["appPricePoint"]["data"]
        point = points.get(point_ref["id"], {}).get("attributes", {})
        rows.append((price["attributes"].get("startDate") or "지금", point.get("customerPrice", "?")))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--price", required=True, help='"free" 또는 원화 금액 (예: 2200)')
    args = parser.parse_args()

    krw = 0.0 if args.price.strip().lower() in ("free", "0", "무료") else float(args.price.replace(",", ""))

    app = find_app(args.bundle_id)
    if app is None:
        sys.exit(f"::error::App Store Connect에 {args.bundle_id} 앱이 없습니다.")

    point = find_price_point(app["id"], krw)
    set_price(app["id"], point["id"])

    label = "무료" if krw == 0 else f"₩{krw:,.0f}"
    lines = "\n".join(f"| {start} | ₩{float(price):,.0f} |" for start, price in current_prices(app["id"]))
    summary(f"## 가격 변경 완료: {label}\n\n기준 국가 대한민국. 스토어 반영까지 최대 24시간.\n\n"
            f"| 시작 | 가격(KRW) |\n|---|---|\n{lines}")


if __name__ == "__main__":
    main()
