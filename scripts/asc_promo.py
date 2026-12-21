#!/usr/bin/env python3
"""App Store Connect API로 프로모션 텍스트를 바꾼다 (심사 없이 바로 적용).

판매 중인 버전(없으면 가장 최근 버전)의 현지화마다 프로모션 텍스트를 바꾼다.
  python3 scripts/asc_promo.py --bundle-id com.reversejanggi.game --ko "..." --en "..."
환경 변수: ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_PATH (asc.py와 같음)
"""

import argparse
import sys

from asc import call, find_app, summary

LIMIT = 170


def target_version(app_id):
    versions = call("GET", f"/v1/apps/{app_id}/appStoreVersions",
                    {"filter[platform]": "IOS", "limit": 20})["data"]
    if not versions:
        sys.exit("::error::App Store 버전이 없습니다.")
    live = [v for v in versions if v["attributes"].get("appStoreState") == "READY_FOR_SALE"]
    return (live or versions)[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--ko", default="")
    parser.add_argument("--en", default="")
    args = parser.parse_args()

    texts = {"ko": args.ko.strip(), "en": args.en.strip()}
    for lang, text in texts.items():
        if len(text) > LIMIT:
            sys.exit(f"::error::{lang} 프로모션 텍스트가 {len(text)}자입니다 (최대 {LIMIT}자).")

    app = find_app(args.bundle_id)
    if app is None:
        sys.exit(f"::error::App Store Connect에 {args.bundle_id} 앱이 없습니다.")
    version = target_version(app["id"])
    attrs = version["attributes"]

    localizations = call("GET", f"/v1/appStoreVersions/{version['id']}/appStoreVersionLocalizations")["data"]
    rows = []
    for loc in localizations:
        locale = loc["attributes"]["locale"]           # 예: ko, en-US
        text = texts.get(locale.split("-")[0].lower(), "")
        if not text:
            rows.append(f"| {locale} | (그대로) |")
            continue
        call("PATCH", f"/v1/appStoreVersionLocalizations/{loc['id']}", body={
            "data": {"type": "appStoreVersionLocalizations", "id": loc["id"],
                     "attributes": {"promotionalText": text}},
        })
        rows.append(f"| {locale} | {text} |")

    summary(f"## 프로모션 텍스트 변경 완료\n\n버전 {attrs['versionString']} ({attrs.get('appStoreState')})\n\n"
            "| 언어 | 프로모션 텍스트 |\n|---|---|\n" + "\n".join(rows))


if __name__ == "__main__":
    main()
