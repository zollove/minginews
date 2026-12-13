/* ============================================================
   민기 일보 - PWA 앱 컨트롤러 (날짜 아카이브, 미니 사전, A4 스케일, PWA 설치)
   ============================================================ */

(() => {
  const issueSelect = document.getElementById('issueSelect');
  const mobileView = document.getElementById('mobileView');
  const a4PreviewWrapper = document.getElementById('a4PreviewWrapper');
  const a4ScaleBox = document.getElementById('a4ScaleBox');
  const btnModeMobile = document.getElementById('btnModeMobile');
  const btnModePaper = document.getElementById('btnModePaper');
  const btnPdf = document.getElementById('btnPdf');
  const btnPng = document.getElementById('btnPng');
  const btnPrint = document.getElementById('btnPrint');

  // 미니 사전 플로팅 호버 팝오버 요소
  const dictPopover = document.getElementById('dictPopover');
  const dictTerm = document.getElementById('dictTerm');
  const dictMeaning = document.getElementById('dictMeaning');
  const dictNaverLink = document.getElementById('dictNaverLink');
  const dictKoreanLink = document.getElementById('dictKoreanLink');
  const dictClose = document.getElementById('dictClose');
  let activeWordBtn = null;
  let hideTimer = null;

  // PWA 설치 배너
  const installBanner = document.getElementById('installBanner');
  const btnInstallPwa = document.getElementById('btnInstallPwa');
  let deferredPrompt = null;

  let indexData = null;
  let characterManifest = {};
  let currentMode = 'mobile';

  async function fetchJson(url) {
    const res = await fetch(`${url}?t=${Date.now()}`, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  function positionPopover(targetEl) {
    const rect = targetEl.getBoundingClientRect();
    const margin = 10;
    const popW = dictPopover.offsetWidth || 290;
    const popH = dictPopover.offsetHeight || 135;

    let left = rect.left + rect.width / 2 - popW / 2;
    left = Math.max(margin, Math.min(left, window.innerWidth - popW - margin));

    // 기본은 단어 바로 위, 공간 부족 시 단어 바로 아래
    let top = rect.top - popH - 8;
    if (top < margin) {
      top = rect.bottom + 8;
    }
    if (top + popH > window.innerHeight - margin) {
      top = Math.max(margin, window.innerHeight - popH - margin);
    }

    dictPopover.style.left = `${Math.round(left)}px`;
    dictPopover.style.top = `${Math.round(top)}px`;
  }

  function openDictionary(targetEl) {
    clearTimeout(hideTimer);
    const word = targetEl.dataset.word || '';
    const meaning = targetEl.dataset.meaning || '';
    activeWordBtn = targetEl;
    dictTerm.textContent = word;
    dictMeaning.textContent = meaning;
    const encoded = encodeURIComponent(word);
    dictNaverLink.href = `https://ko.dict.naver.com/#/search?query=${encoded}`;
    dictKoreanLink.href = `https://stdict.korean.go.kr/search/searchResult.do?searchKeyword=${encoded}`;
    dictPopover.classList.add('open');
    dictPopover.setAttribute('aria-hidden', 'false');
    positionPopover(targetEl);
  }

  function closeDictionary() {
    clearTimeout(hideTimer);
    activeWordBtn = null;
    dictPopover.classList.remove('open');
    dictPopover.setAttribute('aria-hidden', 'true');
  }

  function scheduleCloseDictionary() {
    clearTimeout(hideTimer);
    hideTimer = setTimeout(closeDictionary, 180);
  }

  function fitA4Preview() {
    const sheet = a4ScaleBox.querySelector('.a4-sheet');
    if (!sheet) return;
    const sheetWidthPx = sheet.offsetWidth || 794;
    const sheetHeightPx = sheet.offsetHeight || 1123;
    const availW = Math.min(window.innerWidth - 20, 820);
    const scale = Math.min(1, availW / sheetWidthPx);
    a4ScaleBox.style.width = `${sheetWidthPx}px`;
    a4ScaleBox.style.transform = `scale(${scale})`;
    a4ScaleBox.style.marginBottom = `-${Math.round(sheetHeightPx * (1 - scale))}px`;
  }

  function setMode(mode) {
    currentMode = mode;
    if (mode === 'paper') {
      mobileView.style.display = 'none';
      a4PreviewWrapper.classList.add('active');
      btnModePaper.classList.add('active');
      btnModeMobile.classList.remove('active');
      requestAnimationFrame(fitA4Preview);
    } else {
      mobileView.style.display = 'block';
      a4PreviewWrapper.classList.remove('active');
      btnModeMobile.classList.add('active');
      btnModePaper.classList.remove('active');
    }
  }

  async function loadIssue(dateStr) {
    const issue = await fetchJson(`./data/issues/${dateStr}.json`);
    mobileView.innerHTML = window.MingiRenderer.renderMobileReading(issue, characterManifest);
    a4ScaleBox.innerHTML = window.MingiRenderer.renderA4Newspaper(issue, characterManifest);

    const meta = (indexData.issues || []).find((i) => i.date === dateStr);
    const pdfHref = meta?.pdf || `./exports/${dateStr}.pdf`;
    const pngHref = meta?.png || `./exports/${dateStr}.png`;
    btnPdf.href = pdfHref;
    btnPdf.setAttribute('download', `민기일보_${dateStr}.pdf`);
    btnPng.href = pngHref;
    btnPng.setAttribute('download', `민기일보_${dateStr}.png`);

    if (currentMode === 'paper') {
      requestAnimationFrame(fitA4Preview);
    }
  }

  async function init() {
    // 어벤져스 캐릭터 매니페스트(PNG 우선 적용 여부) 로드
    try {
      characterManifest = await fetchJson('./characters/manifest.json');
    } catch {
      characterManifest = {};
    }

    try {
      indexData = await fetchJson('./data/index.json');
      const issues = indexData.issues || [];
      issueSelect.innerHTML = issues
        .map((it) => `<option value="${it.date}">${it.date} (제${it.issueNumber}호)</option>`)
        .join('');

      const params = new URLSearchParams(window.location.search);
      const requested = params.get('date');
      const initialDate =
        requested && issues.some((i) => i.date === requested)
          ? requested
          : indexData.latest || issues[0]?.date;

      if (initialDate) {
        issueSelect.value = initialDate;
        await loadIssue(initialDate);
      }
    } catch (err) {
      mobileView.innerHTML = `<div class="m-article-card"><p>신문을 불러오는 중 문제가 생겼어요. (${err.message})</p></div>`;
    }
  }

  // 이벤트 바인딩: 모바일 터치/클릭 + 데스크톱 마우스 호버 모두 지원
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.dict-word');
    if (btn) {
      e.preventDefault();
      e.stopPropagation();
      if (activeWordBtn === btn && dictPopover.classList.contains('open')) {
        closeDictionary();
      } else {
        openDictionary(btn);
      }
      return;
    }
    if (!e.target.closest('#dictPopover')) {
      closeDictionary();
    }
  });

  document.addEventListener('mouseover', (e) => {
    const btn = e.target.closest('.dict-word');
    if (btn) {
      openDictionary(btn);
    }
  });

  document.addEventListener('mouseout', (e) => {
    const btn = e.target.closest('.dict-word');
    if (btn && !dictPopover.contains(e.relatedTarget)) {
      scheduleCloseDictionary();
    }
  });

  dictPopover.addEventListener('mouseenter', () => clearTimeout(hideTimer));
  dictPopover.addEventListener('mouseleave', scheduleCloseDictionary);
  dictClose.addEventListener('click', closeDictionary);
  window.addEventListener('scroll', () => {
    if (activeWordBtn && dictPopover.classList.contains('open')) {
      positionPopover(activeWordBtn);
    }
  }, { passive: true });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeDictionary();
  });

  btnModeMobile.addEventListener('click', () => setMode('mobile'));
  btnModePaper.addEventListener('click', () => setMode('paper'));
  btnPrint.addEventListener('click', () => window.print());
  issueSelect.addEventListener('change', (e) => loadIssue(e.target.value));
  window.addEventListener('resize', () => {
    if (currentMode === 'paper') fitA4Preview();
  });

  // 안드로이드 PWA 설치 유도
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    installBanner.classList.add('show');
  });

  btnInstallPwa.addEventListener('click', async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    await deferredPrompt.userChoice;
    deferredPrompt = null;
    installBanner.classList.remove('show');
  });

  // Service Worker 등록
  if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('./sw.js').catch(() => {});
    });
  }

  init();
})();
