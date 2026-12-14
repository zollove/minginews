"""
민기 일보 통합 빌드 스크립트
- 기본 실행: 최신 호의 캐릭터 동기화 + PWA 아이콘 + A4 PDF/PNG 렌더링
- --generate 옵션: 오늘 날짜 실제 뉴스 수집 + Gemini AI 기사 생성 후 렌더링까지 일괄 실행
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
from generate_news import KST, ISSUES_DIR, generate_today_issue
from render_exports import DOCS_EXPORTS_DIR, render_issue


def issue_already_published(date_str: str) -> bool:
    return (
        (ISSUES_DIR / f"{date_str}.json").exists()
        and (DOCS_EXPORTS_DIR / f"{date_str}.pdf").exists()
        and (DOCS_EXPORTS_DIR / f"{date_str}.png").exists()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="민기 일보 통합 빌드")
    parser.add_argument("--generate", action="store_true", help="실제 RSS + Gemini API로 오늘 신문 새로 생성")
    parser.add_argument("--date", help="대상 날짜 (YYYY-MM-DD)")
    parser.add_argument(
        "--skip-if-exists",
        action="store_true",
        help="해당 날짜 신문과 PDF/PNG가 이미 있으면 재생성 없이 종료 (중복 스케줄용)",
    )
    args = parser.parse_args()

    target_date = args.date or dt.datetime.now(KST).strftime("%Y-%m-%d")
    if args.skip_if_exists and issue_already_published(target_date):
        print(f"[건너뜀] {target_date} 민기 일보가 이미 발행되어 있습니다.")
        return

    if args.generate:
        issue_path = generate_today_issue(target_date)
        target_date = issue_path.stem

    render_issue(args.date if not args.generate else target_date)


if __name__ == "__main__":
    main()
