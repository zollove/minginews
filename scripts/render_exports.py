"""
민기 일보 - A4 1장 PDF & 고화질 PNG 자동 생성기 + 캐릭터/아이콘 동기화
- GitHub Actions(Playwright)와 로컬 Windows(Chrome/Edge Headless) 모두 지원합니다.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
ASSETS_CHAR_DIR = ROOT_DIR / "assets" / "characters"
DOCS_CHAR_DIR = DOCS_DIR / "characters"
DOCS_ICONS_DIR = DOCS_DIR / "icons"
DOCS_EXPORTS_DIR = DOCS_DIR / "exports"

HERO_IDS = [
    "ironman",
    "spiderman",
    "hulk",
    "captain",
    "thor",
    "blackpanther",
    "doctorstrange",
    "antman",
    "groot",
    "rocket",
    "blackwidow",
    "hawkeye",
    "vision",
    "scarletwitch",
    "captainmarvel",
    "falcon",
]

PWA_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0f2557"/>
      <stop offset="100%" stop-color="#1d428a"/>
    </linearGradient>
  </defs>
  <rect width="512" height="512" rx="108" fill="url(#bg)"/>
  <rect x="66" y="74" width="380" height="364" rx="28" fill="#ffffff"/>
  <rect x="92" y="102" width="328" height="54" rx="12" fill="#0f2557"/>
  <text x="256" y="140" text-anchor="middle" font-family="'Noto Sans KR','Malgun Gothic',sans-serif" font-size="34" font-weight="900" fill="#ffffff">민기 일보</text>
  <rect x="92" y="176" width="150" height="114" rx="12" fill="#e8f0fe" stroke="#0f2557" stroke-width="5"/>
  <circle cx="167" cy="233" r="34" fill="#d32f2f"/>
  <polygon points="167,208 174,226 193,227 178,238 183,257 167,246 151,257 156,238 141,227 160,226" fill="#ffd54f"/>
  <rect x="262" y="182" width="158" height="18" rx="9" fill="#0f2557"/>
  <rect x="262" y="216" width="142" height="14" rx="7" fill="#5b73a3"/>
  <rect x="262" y="244" width="152" height="14" rx="7" fill="#5b73a3"/>
  <rect x="262" y="272" width="120" height="14" rx="7" fill="#5b73a3"/>
  <rect x="92" y="314" width="328" height="18" rx="9" fill="#1d428a"/>
  <rect x="92" y="348" width="286" height="14" rx="7" fill="#6d83b0"/>
  <rect x="92" y="378" width="244" height="14" rx="7" fill="#6d83b0"/>
  <circle cx="404" cy="396" r="36" fill="#ffd54f" stroke="#0f2557" stroke-width="6"/>
  <text x="404" y="408" text-anchor="middle" font-family="'Noto Sans KR','Malgun Gothic',sans-serif" font-size="28" font-weight="900" fill="#0f2557">5살</text>
</svg>
"""


def sync_characters() -> dict[str, str]:
    """assets/characters/의 어벤져스 에셋을 docs/characters/로 복사합니다.
    사용자가 같은 이름의 .png를 넣으면 .svg보다 자동으로 우선 적용됩니다.
    """
    DOCS_CHAR_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = {}

    for hero_id in HERO_IDS:
        chosen_ext = None
        for ext in ("png", "webp", "jpg", "jpeg", "svg"):
            src = ASSETS_CHAR_DIR / f"{hero_id}.{ext}"
            if src.exists():
                dst = DOCS_CHAR_DIR / f"{hero_id}.{ext}"
                shutil.copy2(src, dst)
                if chosen_ext is None:
                    chosen_ext = ext
        if chosen_ext:
            manifest[hero_id] = f"./characters/{hero_id}.{chosen_ext}"

    manifest_path = DOCS_CHAR_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[캐릭터 동기화 완료] {manifest}")
    return manifest


def find_chromium_binary() -> str | None:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("msedge"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    return None


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server(directory: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def ensure_pwa_icons(chrome_bin: str | None) -> None:
    DOCS_ICONS_DIR.mkdir(parents=True, exist_ok=True)
    icon192 = DOCS_ICONS_DIR / "icon-192.png"
    icon512 = DOCS_ICONS_DIR / "icon-512.png"
    if icon192.exists() and icon512.exists():
        return

    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "icon.html"
        html_path.write_text(
            f"""<!DOCTYPE html><html><body style="margin:0;padding:0;background:transparent;overflow:hidden;">
            <div style="width:100vw;height:100vh;">{PWA_ICON_SVG}</div></body></html>""",
            encoding="utf-8",
        )
        file_url = html_path.as_uri()

        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser = p.chromium.launch()
                for size, out_path in ((192, icon192), (512, icon512)):
                    page = browser.new_page(viewport={"width": size, "height": size})
                    page.goto(file_url)
                    page.screenshot(path=str(out_path), omit_background=True)
                browser.close()
            print("[PWA 아이콘 생성 완료 - Playwright]")
            return
        except Exception:
            pass

        if chrome_bin:
            for size, out_path in ((192, icon192), (512, icon512)):
                subprocess.run(
                    [
                        chrome_bin,
                        "--headless=new",
                        "--disable-gpu",
                        "--hide-scrollbars",
                        "--default-background-color=00000000",
                        f"--window-size={size},{size}",
                        f"--screenshot={out_path}",
                        file_url,
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            print("[PWA 아이콘 생성 완료 - Chrome Headless]")


def render_with_playwright(url: str, pdf_path: Path, png_path: Path) -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # A4 at 96dpi = 794x1123px; device_scale_factor=2 -> 1588x2246px 고해상도 PNG
        context = browser.new_context(viewport={"width": 794, "height": 1123}, device_scale_factor=2)
        page = context.new_page()
        page.goto(url, wait_until="networkidle")
        page.wait_for_function("() => window.__PRINT_READY__ === true", timeout=15000)

        page.screenshot(path=str(png_path), full_page=False)
        page.pdf(
            path=str(pdf_path),
            format="A4",
            print_background=True,
            margin={"top": "0mm", "right": "0mm", "bottom": "0mm", "left": "0mm"},
            page_ranges="1",
        )
        browser.close()
    return True


def render_with_chrome_cli(chrome_bin: str, url: str, pdf_path: Path, png_path: Path) -> None:
    # 1) 고해상도 A4 PNG (2x 스케일 = 1588x2246)
    subprocess.run(
        [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            "--window-size=794,1123",
            "--virtual-time-budget=6000",
            f"--screenshot={png_path}",
            url,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2) A4 1장 PDF
    subprocess.run(
        [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--virtual-time-budget=6000",
            f"--print-to-pdf={pdf_path}",
            url,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def render_issue(date_str: str | None = None) -> tuple[Path, Path]:
    sync_characters()
    DOCS_EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    index_path = DOCS_DIR / "data" / "index.json"
    if not date_str:
        idx = json.loads(index_path.read_text(encoding="utf-8"))
        date_str = idx["latest"]

    pdf_path = DOCS_EXPORTS_DIR / f"{date_str}.pdf"
    png_path = DOCS_EXPORTS_DIR / f"{date_str}.png"

    chrome_bin = find_chromium_binary()
    ensure_pwa_icons(chrome_bin)

    server, port = start_static_server(DOCS_DIR)
    url = f"http://127.0.0.1:{port}/print.html?date={date_str}"

    try:
        if render_with_playwright(url, pdf_path, png_path):
            print(f"[렌더링 완료 - Playwright] {pdf_path.name}, {png_path.name}")
        elif chrome_bin:
            render_with_chrome_cli(chrome_bin, url, pdf_path, png_path)
            print(f"[렌더링 완료 - Chrome Headless] {pdf_path.name}, {png_path.name}")
        else:
            raise RuntimeError("Playwright 또는 Chrome/Edge 브라우저를 찾을 수 없습니다.")
    finally:
        server.shutdown()
        server.server_close()

    return pdf_path, png_path


def main() -> None:
    parser = argparse.ArgumentParser(description="민기 일보 A4 PDF 및 PNG 생성")
    parser.add_argument("--date", help="렌더링할 발행일 (YYYY-MM-DD). 생략 시 최신 호")
    args = parser.parse_args()
    render_issue(args.date)


if __name__ == "__main__":
    main()
