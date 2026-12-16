"""
민기 일보 - 매일 아침 8시(KST) 자동 기사 수집 & 5살 맞춤 신문 생성기
- 연합뉴스 RSS에서 실제 뉴스 & 실제 보도사진 수집
- 어린이에게 부적합한 사건·사고·정치 갈등 기사 자동 제외
- Google Gemini API로 5살 김민기 맞춤 6개 분야(시사·경제·문화·역사·스포츠·과학) 기사,
  어려운 단어 미니 사전, 표·그래프, 사자성어(한자 훈음), 속담, 응원+작은 미션 생성
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import random
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
ISSUES_DIR = DOCS_DIR / "data" / "issues"
INDEX_PATH = DOCS_DIR / "data" / "index.json"

KST = dt.timezone(dt.timedelta(hours=9))
WEEKDAYS_KO = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]

RSS_FEEDS = {
    "시사": "https://www.yna.co.kr/rss/society.xml",
    "경제": "https://www.yna.co.kr/rss/economy.xml",
    "문화": "https://www.yna.co.kr/rss/culture.xml",
    "스포츠": "https://www.yna.co.kr/rss/sports.xml",
    "과학": "https://www.yna.co.kr/rss/industry.xml",
    "세계": "https://www.yna.co.kr/rss/international.xml",
}

BANNED_KEYWORDS = [
    "사망", "살인", "폭행", "폭발", "화재", "추락", "충돌", "침수", "실종", "부상",
    "체포", "구속", "징역", "재판", "검찰", "경찰", "혐의", "사기", "마약", "음주",
    "탄핵", "정당", "국힘", "민주당", "대통령", "국회", "선거", "의원", "공천",
    "전쟁", "미사일", "공습", "테러", "별세", "부고", "자살", "성폭력", "학대",
    "해킹", "논란", "비판", "규탄", "고발", "파업", "먹튀", "불법", "도박",
]

HERO_CATALOG = [
    {"id": "ironman", "label": "아이언맨", "speeches": ["민기 최고!", "똑똑 민기!", "하늘로 슝!"]},
    {"id": "spiderman", "label": "스파이더맨", "speeches": ["출동하자!", "야호 신난다!", "거미줄 슝!"]},
    {"id": "hulk", "label": "헐크", "speeches": ["힘이 불끈!", "튼튼 민기!", "으라차차!"]},
    {"id": "captain", "label": "캡틴 아메리카", "speeches": ["용기 팡팡!", "멋진 하루!", "씩씩하게!"]},
    {"id": "thor", "label": "토르", "speeches": ["번개 찌릿!", "파워 팡팡!", "천둥 출동!"]},
    {"id": "blackpanther", "label": "블랙팬서", "speeches": ["와칸다 최고!", "재빠르게!", "멋쟁이 민기!"]},
    {"id": "doctorstrange", "label": "닥터 스트레인지", "speeches": ["마법 얍!", "신기하지?", "지혜 반짝!"]},
    {"id": "antman", "label": "앤트맨", "speeches": ["작아져라 뿅!", "커져라 짠!", "개미 친구!"]},
    {"id": "groot", "label": "베이비 그루트", "speeches": ["나는 그루트!", "새싹 쑥쑥!", "안녕 민기!"]},
    {"id": "rocket", "label": "로켓", "speeches": ["우주 출발!", "뚝딱뚝딱!", "신나게 가자!"]},
    {"id": "blackwidow", "label": "블랙 위도우", "speeches": ["척척 해결!", "멋진 도전!", "민기 파이팅!"]},
    {"id": "hawkeye", "label": "호크아이", "speeches": ["명중 팡!", "집중 반짝!", "딱 맞췄다!"]},
    {"id": "vision", "label": "비전", "speeches": ["똑똑 박사!", "마음 따뜻!", "잘했어 민기!"]},
    {"id": "scarletwitch", "label": "스칼렛 위치", "speeches": ["반짝 마법!", "행복 가득!", "소원 뿅!"]},
    {"id": "captainmarvel", "label": "캡틴 마블", "speeches": ["우주 파워!", "더 높이 슝!", "반짝반짝!"]},
    {"id": "falcon", "label": "팔콘", "speeches": ["날아올라!", "시원하게 슝!", "어벤져스 고!"]},
]


def pick_daily_heroes(date_str: str) -> dict:
    """어제 등장한 4명은 피해서 16명 어벤져스 중 오늘의 4명을 골고루 뽑습니다."""
    recent_ids: set[str] = set()
    if ISSUES_DIR.exists():
        past_files = sorted(p for p in ISSUES_DIR.glob("*.json") if p.stem != date_str)
        if past_files:
            try:
                prev = json.loads(past_files[-1].read_text(encoding="utf-8"))
                for slot in (prev.get("heroes") or {}).values():
                    if isinstance(slot, dict) and slot.get("id"):
                        recent_ids.add(slot["id"])
            except Exception:
                pass

    pool = [h for h in HERO_CATALOG if h["id"] not in recent_ids]
    if len(pool) < 4:
        pool = list(HERO_CATALOG)

    rng = random.Random(date_str)
    chosen = rng.sample(pool, 4)
    slots = ["headerLeft", "headerRight", "cornerBottomLeft", "cornerBottomRight"]
    result = {}
    for slot_name, hero in zip(slots, chosen):
        result[slot_name] = {
            "id": hero["id"],
            "label": hero["label"],
            "speech": rng.choice(hero["speeches"]),
        }
    return result


def clean_text(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fetch_rss_candidates() -> list[dict]:
    candidates: list[dict] = []
    seen_titles: set[str] = set()
    idx = 1

    for feed_cat, url in RSS_FEEDS.items():
        raw = None
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (MingiNewsBot/1.0)"})
                raw = urllib.request.urlopen(req, timeout=15).read()
                break
            except Exception as exc:
                print(f"[RSS 경고] {feed_cat} 피드 수집 시도 {attempt + 1} 실패: {exc}")
                time.sleep(2)
        if not raw:
            continue
        try:
            root = ET.fromstring(raw)
        except Exception as exc:
            print(f"[RSS 경고] {feed_cat} XML 파싱 실패: {exc}")
            continue

        picked_for_cat = 0
        for item in root.findall(".//item"):
            title = clean_text(item.findtext("title") or "")
            desc = clean_text(item.findtext("description") or "")
            link = (item.findtext("link") or "").strip()
            if not title or title in seen_titles:
                continue
            if title.startswith("[게시판]") or title.startswith("[인사]") or title.startswith("[부고]") or "헤드라인" in title:
                continue
            if any(bad in title or bad in desc for bad in BANNED_KEYWORDS):
                continue

            img_url = ""
            for child in item:
                if "content" in child.tag and child.attrib.get("url"):
                    img_url = child.attrib["url"].strip()
                    break
            if not img_url:
                continue

            seen_titles.add(title)
            candidates.append(
                {
                    "cid": f"C{idx}",
                    "feedCategory": feed_cat,
                    "title": title,
                    "summary": desc[:260],
                    "link": link,
                    "imageUrl": img_url,
                }
            )
            idx += 1
            picked_for_cat += 1
            if picked_for_cat >= 8:
                break

    print(f"[RSS 수집 완료] 어린이 안전 후보 기사 {len(candidates)}건")
    return candidates


def load_used_wisdom() -> tuple[list[str], list[str]]:
    used_idioms: list[str] = []
    used_proverbs: list[str] = []
    if not ISSUES_DIR.exists():
        return used_idioms, used_proverbs
    for p in sorted(ISSUES_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("idiom", {}).get("hanja"):
                used_idioms.append(d["idiom"]["hanja"])
            if d.get("proverb", {}).get("text"):
                used_proverbs.append(d["proverb"]["text"])
        except Exception:
            pass
    return used_idioms[-30:], used_proverbs[-30:]


def download_image(url: str, dst_path: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=15).read()
        if len(data) < 3000:
            return False
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        dst_path.write_bytes(data)
        return True
    except Exception as exc:
        print(f"[이미지 다운로드 실패] {url}: {exc}")
        return False


def build_prompt(date_str: str, weekday: str, candidates: list[dict], used_idioms: list[str], used_proverbs: list[str]) -> str:
    cand_lines = "\n".join(
        f"- [{c['cid']}] ({c['feedCategory']}) {c['title']} :: {c['summary']}"
        for c in candidates
    )
    return f"""당신은 5살 어린이 '김민기'를 위해 매일 아침 어린이 일간 신문 <민기 일보>를 만드는 따뜻한 아동 신문 편집장입니다.
오늘 날짜는 {date_str} ({weekday})입니다.

아래 [오늘의 실제 뉴스 후보] 중에서 5살 아이가 호기심을 느끼고 배울 점이 있는 밝고 유익한 기사를 골라 **정확히 6개** 작성해 주세요.
분야는 반드시 **과학, 시사, 경제, 문화, 스포츠, 역사** 6개를 각각 1개씩 골고루 구성하세요.
(역사 기사는 후보 중 박물관·문화유산·전통·도시 역사 기사가 있으면 그것을 쓰고, 없다면 오늘 날짜({date_str[5:]})와 관련된 어린이용 '오늘의 역사' 이야기로 작성하면서 어울리는 후보 사진 cid를 연결하거나 imageCid를 null로 두세요.)

[작성 규칙 — 만 5세 유치원생 맞춤 5줄 신문!]
1. 대상: 만 5세(유치원생) '김민기' 어린이. 그림책을 읽어주듯 아주 쉽고 다정한 해요체를 쓰세요.
   - 어른스러운 추상 표현("경제가 튼튼해져요", "과거의 소중한 지혜", "행복한 세상을 만들기 위해 노력해요")은 절대 쓰지 마세요!
   - 아이 눈앞에 그림처럼 그려지는 쉬운 말과 재미있는 의성어·의태어(부릉부릉, 쏙쏙, 반짝반짝, 씽씽, 냠냠 등)를 자연스럽게 넣으세요.
2. 분량 엄수: 각 기사 본문(`body`)은 **정확히 5개의 아주 짧은 문장(딱 5줄)** 배열로 작성하세요.
   - **한 문장(1줄)은 공백 포함 15~26자 이내**로 짧게 끊어 쓰세요! (5살 아이가 한 줄씩 또박또박 따라 읽을 수 있게!)
   - 좋은 예시 (정확히 5줄):
     1) "서울 도로에 스스로 달리는 택시가 나왔어요."
     2) "운전석에 사람이 없어도 부릉부릉 잘 가요."
     3) "똑똑한 카메라와 센서가 길을 잘 보거든요."
     4) "신호등 빨간불이 켜지면 스스로 딱 멈춰요."
     5) "우리 민기도 커서 타 보면 정말 신기하겠죠?"
3. 역사 기사: 후보 중 박물관·한옥·유물·전통 기사가 있으면 쓰고, 없다면 추상적인 교훈 대신 오늘 날짜({date_str[5:]}) 또는 계절과 어울리는 **구체적인 역사 이야기**(예: 세종대왕과 한글, 이순신 장군 거북선, 옛날 겨울 썰매·팽이 놀이, 최초의 비행기·우주선 등)를 5살 눈높이 5줄로 재미있게 써 주세요.
4. 각 기사마다 본문에 실제로 등장하는 어려운 단어 **1~2개**만 `words` 배열에 뽑고, 5살이 이해할 아주 쉬운 뜻풀이를 써 주세요. (`word`는 본문 문자열에 정확히 그대로 포함되어 있어야 합니다!)
5. `cheerMessage`: "민기야, ..." 로 시작하는 따뜻한 아침 응원 1문장 (28자 이내).
6. `dailyMission`: "오늘의 미션: ..." 으로 시작하는 5살이 오늘 실천할 수 있는 귀여운 미션 1줄 (25자 이내).
7. `charts`: 오늘 기사 내용 속 숫자나 개념을 아이 눈높이로 비교한 시각자료 **정확히 2개**:
   - 첫 번째 (`column: 1`, `type: "bar"`): 막대그래프 1개 (`items` 4개, 하나는 `highlight: true`)
   - 두 번째 (`column: 2`, `type: "table"`): 비교표 1개 (`headers` 3열, `rows` 3행)
8. `idiom`: 사자성어 1개 (한자 4자, 읽기, 글자별 훈/음 4개, 5살용 쉬운 뜻 1문장). 이미 쓴 사자성어 제외: {used_idioms}
9. `proverb`: 속담 1개 (속담, 5살용 쉬운 뜻 1문장). 이미 쓴 속담 제외: {used_proverbs}
10. 배치:
   - `column: 1`: 기사 3개 (첫 번째 기사만 `featured: true`)
   - `column: 2`: 기사 3개 (`featured: false`)
11. 반드시 유효한 JSON 객체만 출력하세요.

[출력 JSON 스키마 예시]
{{
  "weather": "맑고 포근한 하루 · 물 자주 마셔요",
  "cheerMessage": "민기야, ...",
  "dailyMission": "오늘의 미션: ...",
  "articles": [
    {{
      "id": "science",
      "category": "과학",
      "column": 1,
      "featured": true,
      "imageCid": "C1",
      "imageCaption": "사진 설명 (사진=연합뉴스)",
      "title": "아이 눈높이 제목",
      "summary": "한 줄 요약",
      "body": ["짧은문장1", "짧은문장2", "짧은문장3", "짧은문장4", "짧은문장5"],
      "words": [
        {{"word": "본문속단어", "meaning": "5살용 쉬운 뜻"}}
      ]
    }}
  ],
  "charts": [
    {{
      "id": "chart-1",
      "type": "bar",
      "column": 1,
      "title": "그래프 쏙쏙: ...",
      "unit": "단위",
      "items": [
        {{"label": "항목1", "value": 10, "note": "10"}},
        {{"label": "항목2", "value": 20, "note": "20", "highlight": true}}
      ]
    }},
    {{
      "id": "table-1",
      "type": "table",
      "column": 2,
      "title": "표로 보는 오늘의 숫자",
      "headers": ["주제", "숫자", "민기 눈높이 비교"],
      "rows": [["...", "...", "..."]]
    }}
  ],
  "idiom": {{
    "hanja": "一石二鳥",
    "reading": "일석이조",
    "chars": [
      {{"char": "一", "hun": "한", "eum": "일"}},
      {{"char": "石", "hun": "돌", "eum": "석"}},
      {{"char": "二", "hun": "두", "eum": "이"}},
      {{"char": "鳥", "hun": "새", "eum": "조"}}
    ],
    "meaning": "..."
  }},
  "proverb": {{
    "text": "...",
    "meaning": "..."
  }}
}}

[오늘의 실제 뉴스 후보]
{cand_lines}
"""


def collect_existing_issues() -> dict[str, dict]:
    """docs/data/issues/*.json 폴더를 직접 스캔해 모든 발행 호수를 복원·유지합니다."""
    issue_map: dict[str, dict] = {}
    if INDEX_PATH.exists():
        try:
            idx = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
            for item in idx.get("issues", []):
                if item.get("date"):
                    issue_map[item["date"]] = item
        except Exception:
            pass

    if ISSUES_DIR.exists():
        for p in sorted(ISSUES_DIR.glob("*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                dt_str = d.get("date") or p.stem
                articles = d.get("articles") or []
                headline = articles[0].get("title", "오늘의 민기 일보") if articles else "오늘의 민기 일보"
                issue_map[dt_str] = {
                    "date": dt_str,
                    "issueNumber": int(d.get("issueNumber") or 0),
                    "headline": headline,
                    "pdf": f"./exports/{dt_str}.pdf",
                    "png": f"./exports/{dt_str}.png",
                }
            except Exception:
                pass
    return issue_map


def resolve_issue_number(date_str: str, existing_map: dict[str, dict]) -> int:
    """날짜별 발행 호수를 결정합니다. 다른 날짜와 호수가 겹치면 새 호수를 부여합니다."""
    other_numbers = {
        info.get("issueNumber", 0)
        for d, info in existing_map.items()
        if d != date_str and info.get("issueNumber")
    }
    if date_str in existing_map:
        cur_num = existing_map[date_str].get("issueNumber", 0)
        if cur_num and cur_num not in other_numbers:
            return cur_num
    max_num = max((info.get("issueNumber", 0) for info in existing_map.values()), default=0)
    return max_num + 1


def parse_json_response(raw_text: str) -> dict:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def generate_today_issue(date_str: str | None = None) -> Path:
    now_kst = dt.datetime.now(KST)
    if not date_str:
        date_str = now_kst.strftime("%Y-%m-%d")
    target_dt = dt.date.fromisoformat(date_str)
    weekday = WEEKDAYS_KO[target_dt.weekday()]

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY 환경 변수가 설정되지 않았습니다.")

    candidates = fetch_rss_candidates()
    if len(candidates) < 5:
        raise RuntimeError("충분한 뉴스 후보를 수집하지 못했습니다.")

    cand_map = {c["cid"]: c for c in candidates}
    used_idioms, used_proverbs = load_used_wisdom()

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    primary_model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    attempt_plan = [
        (primary_model, 8),
        ("gemini-3.5-flash", 15),
        (primary_model, 25),
        (primary_model, 35),
        (primary_model, 0),
    ]
    prompt = build_prompt(date_str, weekday, candidates, used_idioms, used_proverbs)

    data = None
    last_err: Exception | None = None
    for attempt, (model_name, wait_sec) in enumerate(attempt_plan, start=1):
        try:
            print(f"[Gemini 생성 요청 #{attempt}] model={model_name}, date={date_str}")
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.6,
                ),
            )
            data = parse_json_response(resp.text or "")
            break
        except Exception as exc:
            last_err = exc
            print(f"[Gemini 오류 #{attempt} ({model_name})] {type(exc).__name__}: {exc}")
            if wait_sec > 0:
                print(f"[재시도 대기] {wait_sec}초 후 다시 시도합니다...")
                time.sleep(wait_sec)

    if data is None:
        raise RuntimeError(f"Gemini 기사 생성 {len(attempt_plan)}회 시도 모두 실패: {last_err}")

    # 발행 호수 계산 (폴더 내 모든 과거 신문 JSON 기준)
    existing_map = collect_existing_issues()
    issue_number = resolve_issue_number(date_str, existing_map)

    # 실제 뉴스 사진 로컬 저장
    media_dir = DOCS_DIR / "media" / date_str
    media_dir.mkdir(parents=True, exist_ok=True)

    final_articles = []
    for i, art in enumerate(data.get("articles", [])[:6]):
        cid = art.pop("imageCid", None)
        caption = art.pop("imageCaption", "")
        cand = cand_map.get(cid) if cid else None
        img_obj = None
        if cand and cand.get("imageUrl"):
            ext = ".png" if cand["imageUrl"].lower().endswith(".png") else ".jpg"
            img_name = f"art_{i + 1}_{art.get('id', 'news')}{ext}"
            if download_image(cand["imageUrl"], media_dir / img_name):
                img_obj = {
                    "src": f"./media/{date_str}/{img_name}",
                    "caption": caption or f"{art.get('title', '')} (사진=연합뉴스)",
                    "credit": "연합뉴스",
                }
        art["image"] = img_obj
        art["sourceUrl"] = cand["link"] if cand else ""
        final_articles.append(art)

    hero_preset = pick_daily_heroes(date_str)
    issue_payload = {
        "date": date_str,
        "weekday": weekday,
        "issueNumber": issue_number,
        "masthead": "민기 일보",
        "subtitle": "5살 김민기를 위한 매일 아침 어린이 신문",
        "weather": data.get("weather", "오늘도 씩씩하고 건강한 하루 보내요"),
        "cheerMessage": data.get("cheerMessage", "민기야, 오늘도 멋진 하루 보내자!"),
        "dailyMission": data.get("dailyMission", "오늘의 미션: 가족에게 사랑한다고 말하기"),
        "heroes": hero_preset,
        "articles": final_articles,
        "charts": data.get("charts", []),
        "idiom": data.get("idiom", {}),
        "proverb": data.get("proverb", {}),
    }

    ISSUES_DIR.mkdir(parents=True, exist_ok=True)
    issue_path = ISSUES_DIR / f"{date_str}.json"
    issue_path.write_text(json.dumps(issue_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 아카이브 index.json 갱신
    headline = final_articles[0]["title"] if final_articles else "오늘의 민기 일보"
    existing_map[date_str] = {
        "date": date_str,
        "issueNumber": issue_number,
        "headline": headline,
        "pdf": f"./exports/{date_str}.pdf",
        "png": f"./exports/{date_str}.png",
    }
    sorted_issues = sorted(existing_map.values(), key=lambda x: x["date"], reverse=True)
    new_index = {"latest": sorted_issues[0]["date"], "issues": sorted_issues}
    INDEX_PATH.write_text(json.dumps(new_index, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[신문 JSON 생성 완료] {issue_path} (제{issue_number}호)")
    return issue_path


if __name__ == "__main__":
    generate_today_issue()
