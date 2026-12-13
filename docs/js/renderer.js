/* ============================================================
   민기 일보 - 공용 렌더러 (A4 2단 신문 + 모바일 읽기 모드 + SVG 그래프)
   ============================================================ */

window.MingiRenderer = (() => {
  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatMission(text) {
    return String(text || '').replace('오늘의 작은 미션', '오늘의 미션');
  }

  function formatKoreanDate(isoDate, weekday) {
    const parts = (isoDate || '').split('-');
    if (parts.length !== 3) return isoDate;
    const y = Number(parts[0]);
    const m = Number(parts[1]);
    const d = Number(parts[2]);
    return `${y}년 ${m}월 ${d}일 (${weekday || ''})`;
  }

  function heroAssetSrc(heroId, assetManifest) {
    if (assetManifest && assetManifest[heroId]) {
      return assetManifest[heroId];
    }
    return `./characters/${heroId}.svg`;
  }

  // 본문 문장 배열을 5살이 읽기 쉽게 한 문장씩 줄바꿈하여 렌더링 (어려운 단어는 미니 사전 버튼)
  function renderBodyLines(sentences, words, lineClass = 'np-line') {
    const list = [...(words || [])].sort((a, b) => b.word.length - a.word.length);
    const usedWordIdx = new Set();

    return (sentences || [])
      .slice(0, 5)
      .map((sentence) => {
        let html = escapeHtml(sentence);
        const matched = [];
        list.forEach((item, idx) => {
          if (usedWordIdx.has(idx)) return;
          const escapedWord = escapeHtml(item.word);
          if (html.includes(escapedWord)) {
            const token = `__DICT_${idx}__`;
            html = html.replace(escapedWord, token);
            usedWordIdx.add(idx);
            matched.push({ idx, item });
          }
        });
        matched.forEach(({ idx, item }) => {
          const token = `__DICT_${idx}__`;
          const btn = `<button type="button" class="dict-word" data-word="${escapeHtml(item.word)}" data-meaning="${escapeHtml(item.meaning)}">${escapeHtml(item.word)}</button>`;
          html = html.replace(token, btn);
        });
        return `<p class="${lineClass}">${html}</p>`;
      })
      .join('');
  }

  // SVG 가로 막대그래프 (인쇄 선명도 100%)
  function renderBarChartSvg(chart, compact = true) {
    const items = chart.items || [];
    const maxVal = Math.max(...items.map((i) => Number(i.value) || 0), 1);
    const rowH = compact ? 18 : 26;
    const width = 300;
    const labelW = 66;
    const noteW = 42;
    const barAreaW = width - labelW - noteW - 10;
    const height = items.length * rowH + 6;

    const bars = items
      .map((item, idx) => {
        const y = idx * rowH + 4;
        const barW = Math.max(8, Math.round(((Number(item.value) || 0) / maxVal) * barAreaW));
        const fill = item.highlight ? '#0f2557' : '#6c87bd';
        const textWeight = item.highlight ? '800' : '600';
        return `
          <text x="${labelW - 5}" y="${y + (compact ? 10 : 14)}" text-anchor="end" font-size="${compact ? 8.6 : 11}" font-weight="${textWeight}" fill="#111111">${escapeHtml(item.label)}</text>
          <rect x="${labelW}" y="${y + 1}" width="${barAreaW}" height="${compact ? 11 : 16}" rx="3" fill="#e6edf9"/>
          <rect x="${labelW}" y="${y + 1}" width="${barW}" height="${compact ? 11 : 16}" rx="3" fill="${fill}"/>
          <text x="${labelW + barAreaW + 5}" y="${y + (compact ? 10 : 14)}" font-size="${compact ? 8.6 : 11}" font-weight="800" fill="${item.highlight ? '#0f2557' : '#222222'}">${escapeHtml(item.note || item.value)}</text>
        `;
      })
      .join('');

    return `<svg class="np-bar-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(chart.title)}">${bars}</svg>`;
  }

  function renderVisualHtml(chart, compact = true) {
    if (!chart) return '';
    if (chart.type === 'bar') {
      return `
        <div class="${compact ? 'np-visual-box' : 'm-visual-card'}">
          <h3 class="${compact ? 'np-visual-title' : ''}">${escapeHtml(chart.title)}</h3>
          ${renderBarChartSvg(chart, compact)}
        </div>
      `;
    }
    if (chart.type === 'table') {
      const headers = (chart.headers || []).map((h) => `<th>${escapeHtml(h)}</th>`).join('');
      const rows = (chart.rows || [])
        .map(
          (r) =>
            `<tr>${r
              .map((cell, ci) => `<td class="${ci === 1 ? 'num-cell' : ''}">${escapeHtml(cell)}</td>`)
              .join('')}</tr>`
        )
        .join('');
      return `
        <div class="${compact ? 'np-visual-box' : 'm-visual-card'}">
          <h3 class="${compact ? 'np-visual-title' : ''}">${escapeHtml(chart.title)}</h3>
          <table class="np-table">
            <thead><tr>${headers}</tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      `;
    }
    return '';
  }

  function renderNewspaperArticle(article) {
    const isFeatured = Boolean(article.featured);
    const hasImg = article.image && article.image.src;
    const photoHtml = hasImg
      ? `
        <figure class="np-photo-wrap ${isFeatured ? 'top' : 'side'}">
          <img class="np-photo" src="${escapeHtml(article.image.src)}" alt="${escapeHtml(article.image.caption || article.title)}" />
          <figcaption class="np-caption">${escapeHtml(article.image.caption || '')}</figcaption>
        </figure>
      `
      : '';

    return `
      <article class="np-article ${isFeatured ? 'featured' : ''}">
        <div class="np-article-head">
          <span class="np-cat-badge">${escapeHtml(article.category)}</span>
          <h2 class="np-article-title">${escapeHtml(article.title)}</h2>
        </div>
        ${photoHtml}
        <div class="np-body">${renderBodyLines(article.body, article.words, 'np-line')}</div>
      </article>
    `;
  }

  // A4 1장 2단 신문 HTML 생성
  function renderA4Newspaper(issue, assetManifest) {
    const heroes = issue.heroes || {};
    const leftH = heroes.headerLeft || { id: 'ironman', speech: '민기 최고!' };
    const rightH = heroes.headerRight || { id: 'spiderman', speech: '출동하자!' };
    const botLeftH = heroes.cornerBottomLeft || { id: 'captain', speech: '용기 팡팡!' };
    const botRightH = heroes.cornerBottomRight || { id: 'hulk', speech: '힘이 불끈!' };

    const leftArticles = (issue.articles || []).filter((a) => a.column === 1);
    const rightArticles = (issue.articles || []).filter((a) => a.column !== 1);
    const leftChart = (issue.charts || []).find((c) => c.column === 1);
    const rightChart = (issue.charts || []).find((c) => c.column !== 1);

    // 1단: 기사 1, 2 -> 그래프 -> 기사 3
    const leftBlocks = [];
    leftArticles.forEach((a, idx) => {
      leftBlocks.push(renderNewspaperArticle(a));
      if (idx === 1 && leftChart) leftBlocks.push(renderVisualHtml(leftChart, true));
    });
    if (leftArticles.length <= 1 && leftChart) leftBlocks.push(renderVisualHtml(leftChart, true));

    // 2단: 기사 1, 2 -> 표 -> 기사 3
    const rightBlocks = [];
    rightArticles.forEach((a, idx) => {
      rightBlocks.push(renderNewspaperArticle(a));
      if (idx === 1 && rightChart) rightBlocks.push(renderVisualHtml(rightChart, true));
    });
    if (rightArticles.length <= 1 && rightChart) rightBlocks.push(renderVisualHtml(rightChart, true));

    const idiom = issue.idiom || { chars: [] };
    const hanjaHtml = (idiom.chars || [])
      .map(
        (c) => `
        <div class="np-hanja-cell">
          <span class="np-hanja-char">${escapeHtml(c.char)}</span>
          <span class="np-hanja-huneum">${escapeHtml(c.hun)} ${escapeHtml(c.eum)}</span>
        </div>
      `
      )
      .join('');

    const proverb = issue.proverb || {};
    const dictWordsPreview = (issue.articles || [])
      .flatMap((a) => (a.words || []).slice(0, 1).map((w) => `${w.word}`))
      .join(' · ');

    return `
      <div class="a4-sheet" id="a4Sheet">
        <header class="np-masthead">
          <div class="np-hero-slot">
            <img class="np-hero-img" src="${escapeHtml(heroAssetSrc(leftH.id, assetManifest))}" alt="${escapeHtml(leftH.label || leftH.id)}" />
            <span class="np-hero-speech">${escapeHtml(leftH.speech)}</span>
          </div>
          <div class="np-title-block">
            <div class="np-meta-top">${escapeHtml(formatKoreanDate(issue.date, issue.weekday))} · 제${escapeHtml(issue.issueNumber)}호 · ${escapeHtml(issue.weather || '')}</div>
            <h1 class="np-title">${escapeHtml(issue.masthead || '민기 일보')}</h1>
            <p class="np-subtitle">${escapeHtml(issue.subtitle || '5살 김민기를 위한 매일 아침 어린이 신문')}</p>
          </div>
          <div class="np-hero-slot">
            <img class="np-hero-img" src="${escapeHtml(heroAssetSrc(rightH.id, assetManifest))}" alt="${escapeHtml(rightH.label || rightH.id)}" />
            <span class="np-hero-speech">${escapeHtml(rightH.speech)}</span>
          </div>
        </header>

        <section class="np-mission-bar">
          <div class="np-cheer">★ ${escapeHtml(issue.cheerMessage)}</div>
          <div class="np-mission">${escapeHtml(formatMission(issue.dailyMission))}</div>
        </section>

        <main class="np-columns">
          <div class="np-col np-col-left">
            ${leftBlocks.join('')}
          </div>
          <div class="np-col np-col-right">
            ${rightBlocks.join('')}
          </div>
        </main>

        <section class="np-footer-wisdom">
          <div class="np-corner-hero">
            <img src="${escapeHtml(heroAssetSrc(botLeftH.id, assetManifest))}" alt="${escapeHtml(botLeftH.label || botLeftH.id)}" />
            <span>${escapeHtml(botLeftH.speech)}</span>
          </div>

          <div class="np-wisdom-card">
            <div class="np-wisdom-label">
              <span>오늘의 사자성어</span>
              <span>${escapeHtml(idiom.hanja)} (${escapeHtml(idiom.reading)})</span>
            </div>
            <div class="np-idiom-row">
              <div class="np-hanja-grid">${hanjaHtml}</div>
            </div>
            <p class="np-wisdom-desc">${escapeHtml(idiom.meaning)}</p>
          </div>

          <div class="np-wisdom-card">
            <div class="np-wisdom-label">
              <span>오늘의 속담</span>
              <span>지혜 쑥쑥</span>
            </div>
            <p class="np-proverb-text">“${escapeHtml(proverb.text)}”</p>
            <p class="np-wisdom-desc">${escapeHtml(proverb.meaning)}</p>
          </div>

          <div class="np-corner-hero">
            <img src="${escapeHtml(heroAssetSrc(botRightH.id, assetManifest))}" alt="${escapeHtml(botRightH.label || botRightH.id)}" />
            <span>${escapeHtml(botRightH.speech)}</span>
          </div>
        </section>

        <footer class="np-print-colophon">
          <span>미니 사전 단어(앱에서 터치하면 뜻과 국어사전이 열려요): ${escapeHtml(dictWordsPreview)}</span>
          <span>발행: 민기 일보 · 매일 아침 8시</span>
        </footer>
      </div>
    `;
  }

  // 모바일 읽기 모드 HTML 생성
  function renderMobileReading(issue, assetManifest) {
    const heroes = issue.heroes || {};
    const leftH = heroes.headerLeft || { id: 'ironman' };
    const rightH = heroes.headerRight || { id: 'spiderman' };
    const botLeftH = heroes.cornerBottomLeft || { id: 'captain' };
    const botRightH = heroes.cornerBottomRight || { id: 'hulk' };

    const articlesHtml = (issue.articles || [])
      .map((article) => {
        const chips = (article.words || [])
          .map(
            (w) =>
              `<button type="button" class="m-word-chip dict-word" data-word="${escapeHtml(w.word)}" data-meaning="${escapeHtml(w.meaning)}">📖 ${escapeHtml(w.word)}</button>`
          )
          .join('');
        return `
          <article class="m-article-card">
            <span class="m-cat">${escapeHtml(article.category)}</span>
            <h2 class="m-article-title">${escapeHtml(article.title)}</h2>
            ${
              article.image && article.image.src
                ? `<img class="m-photo" src="${escapeHtml(article.image.src)}" alt="${escapeHtml(article.image.caption || article.title)}" />
                   <div class="m-caption">${escapeHtml(article.image.caption || '')}</div>`
                : ''
            }
            <div class="m-body">${renderBodyLines(article.body, article.words, 'm-line')}</div>
            ${
              chips
                ? `<div class="m-word-chips"><span class="m-word-chips-label">미니 사전:</span>${chips}</div>`
                : ''
            }
          </article>
        `;
      })
      .join('');

    const chartsHtml = (issue.charts || []).map((c) => renderVisualHtml(c, false)).join('');

    const idiom = issue.idiom || { chars: [] };
    const hanjaHtml = (idiom.chars || [])
      .map(
        (c) => `
        <div class="m-hanja-cell">
          <span class="m-hanja-char">${escapeHtml(c.char)}</span>
          <span class="m-hanja-huneum">${escapeHtml(c.hun)} ${escapeHtml(c.eum)}</span>
        </div>
      `
      )
      .join('');

    const proverb = issue.proverb || {};

    return `
      <section class="m-hero-banner">
        <div class="m-banner-top">
          <div>
            <span class="m-date-pill">${escapeHtml(formatKoreanDate(issue.date, issue.weekday))} · 제${escapeHtml(issue.issueNumber)}호</span>
            <p class="m-cheer-text">${escapeHtml(issue.cheerMessage)}</p>
          </div>
          <div class="m-banner-heroes">
            <img src="${escapeHtml(heroAssetSrc(leftH.id, assetManifest))}" alt="히어로1" />
            <img src="${escapeHtml(heroAssetSrc(rightH.id, assetManifest))}" alt="히어로2" />
          </div>
        </div>
        <div class="m-mission-box">🎯 ${escapeHtml(formatMission(issue.dailyMission))}</div>
      </section>

      ${articlesHtml}
      ${chartsHtml}

      <section class="m-wisdom-grid">
        <div class="m-wisdom-card">
          <div class="m-wisdom-head">
            <h3>🏮 오늘의 사자성어 · ${escapeHtml(idiom.hanja)} (${escapeHtml(idiom.reading)})</h3>
            <img src="${escapeHtml(heroAssetSrc(botLeftH.id, assetManifest))}" alt="캡틴 아메리카" />
          </div>
          <div class="m-hanja-grid">${hanjaHtml}</div>
          <p class="m-body">${escapeHtml(idiom.meaning)}</p>
        </div>

        <div class="m-wisdom-card">
          <div class="m-wisdom-head">
            <h3>🌱 오늘의 속담</h3>
            <img src="${escapeHtml(heroAssetSrc(botRightH.id, assetManifest))}" alt="헐크" />
          </div>
          <p class="m-article-title" style="margin-bottom:6px;">“${escapeHtml(proverb.text)}”</p>
          <p class="m-body">${escapeHtml(proverb.meaning)}</p>
        </div>
      </section>
    `;
  }

  return {
    renderA4Newspaper,
    renderMobileReading,
  };
})();
