"""
민기 일보 통합 빌드 스크립트
- 기본 실행: 최신 호의 캐릭터 동기화 + PWA 아이콘 + A4 PDF/PNG 렌더링
- --generate 옵션: 오늘 날짜 실제 뉴스 수집 + Gemini AI 기사 생성 후 렌더링까지 일괄 실행
"""

from __future__ import annotations

import argparse
from generate_news import generate_today_issue
from render_exports import render_issue


def main() -> None:
    parser = argparse.ArgumentParser(description="민기 일보 통합 빌드")
    parser.add_argument("--generate", action="store_true", help="실제 RSS + Gemini API로 오늘 신문 새로 생성")
    parser.add_argument("--date", help="대상 날짜 (YYYY-MM-DD)")
    args = parser.parse_args()

    target_date = args.date
    if args.generate:
        issue_path = generate_today_issue(target_date)
        target_date = issue_path.stem

    render_issue(target_date)


if __name__ == "__main__":
    main()
