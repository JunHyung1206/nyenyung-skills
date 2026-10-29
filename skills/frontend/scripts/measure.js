// 현재 페이지에서 글자 크기, 대비, 터치 영역, 접근 가능한 이름, 가로 넘침 후보를 모은다.
// 브라우저 도구의 JavaScript 실행에 파일 내용을 그대로 넣으면 결과 객체를 돌려준다.
// 배경은 DOM 조상만 보고 합성하므로, 겹쳐 놓인 요소 위의 글자는 화면에서 다시 확인한다.
(() => {
  const LIMIT = 40;

  const styles = new Map();
  const styleOf = (el) => {
    if (!styles.has(el)) styles.set(el, getComputedStyle(el));
    return styles.get(el);
  };

  const visible = (el) => {
    if (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 1 && rect.height > 1;
  };

  const describe = (el) => {
    const parts = [];
    for (let n = el; n && n !== document.body && parts.length < 3; n = n.parentElement) {
      if (n.id) {
        parts.unshift(`#${CSS.escape(n.id)}`);
        break;
      }
      const classes = [...n.classList].slice(0, 2).map((c) => `.${CSS.escape(c)}`).join('');
      parts.unshift(n.tagName.toLowerCase() + classes);
    }
    return parts.join(' > ');
  };
  const snippet = (value) => (value ?? '').replace(/\s+/g, ' ').trim().slice(0, 40);
  const first = (...values) => values.map((v) => (v ?? '').trim()).find(Boolean) ?? '';
  const cap = (list) => ({ total: list.length, items: list.slice(0, LIMIT) });

  // rgb()·rgba()는 그대로 읽고, oklch 같은 다른 색 공간은 1px 캔버스에 그려 sRGB 값으로 읽는다.
  // 캔버스는 알파를 1/255 단위로 반올림하므로 rgba()를 먼저 처리한다.
  const ctx = Object.assign(document.createElement('canvas'), { width: 1, height: 1 })
    .getContext('2d', { willReadFrequently: true });
  const colors = new Map();
  const rgba = (value) => {
    const legacy = value.match(/^rgba?\(([^)]+)\)$/);
    if (legacy) {
      const [r, g, b, a = 1] = legacy[1].split(/[\s,/]+/).filter(Boolean).map(Number);
      return { r, g, b, a };
    }
    if (!colors.has(value)) {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = value;
      ctx.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
      colors.set(value, { r, g, b, a: a / 255 });
    }
    return colors.get(value);
  };
  const over = (top, bottom) => ({
    r: top.r * top.a + bottom.r * (1 - top.a),
    g: top.g * top.a + bottom.g * (1 - top.a),
    b: top.b * top.a + bottom.b * (1 - top.a),
    a: 1,
  });
  const luminance = ({ r, g, b }) => {
    const [R, G, B] = [r, g, b].map((c) => {
      const s = c / 255;
      return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * R + 0.7152 * G + 0.0722 * B;
  };
  const ratio = (a, b) => {
    const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
    return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
  };
  const hex = ({ r, g, b }) => `#${[r, g, b].map((c) => Math.round(c).toString(16).padStart(2, '0')).join('')}`;

  // 요소에서 루트까지 배경색과 opacity를 합성한다. 불투명한 배경에 닿기 전에 배경 이미지를 만나면 계산하지 않는다.
  const colorsOf = (el) => {
    const chain = [];
    for (let n = el; n; n = n.parentElement) chain.push(n);
    const opacity = [];
    for (let i = chain.length - 1, acc = 1; i >= 0; i--) {
      acc *= parseFloat(styleOf(chain[i]).opacity);
      opacity[i] = acc;
    }
    const layers = [];
    for (let i = 0; i < chain.length; i++) {
      const s = styleOf(chain[i]);
      if (s.backgroundImage !== 'none') return null;
      const bg = rgba(s.backgroundColor);
      if (bg.a === 0) continue;
      layers.push({ ...bg, a: bg.a * opacity[i] });
      if (bg.a * opacity[i] >= 1) break;
    }
    let background = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = layers.length - 1; i >= 0; i--) background = over(layers[i], background);
    const color = rgba(styleOf(el).color);
    return { text: over({ ...color, a: color.a * opacity[0] }, background), background };
  };

  // 글자: 직접 텍스트를 가진 요소마다 크기, 줄 높이, 대비를 본다.
  const owners = new Map();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const el = node.parentElement;
    if (!el || !node.textContent.trim() || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'OPTION'].includes(el.tagName)) continue;
    if (!owners.has(el)) owners.set(el, []);
    owners.get(el).push(node);
  }

  const text = [];
  const unknownBackground = [];
  const scale = new Map();
  const range = document.createRange();
  for (const [el, nodes] of owners) {
    if (!visible(el)) continue;
    const lines = new Set();
    for (const node of nodes) {
      range.selectNodeContents(node);
      for (const r of range.getClientRects()) if (r.width > 0) lines.add(Math.round(r.top));
    }
    // font-size: 0 같은 방식으로 숨긴 글자는 그려진 줄이 없다.
    if (!lines.size) continue;
    const s = styleOf(el);
    const size = parseFloat(s.fontSize);
    const weight = parseInt(s.fontWeight, 10);
    scale.set(`${size}px/${weight}`, (scale.get(`${size}px/${weight}`) ?? 0) + 1);

    const lineHeight = s.lineHeight === 'normal'
      ? 'normal'
      : Math.round((s.lineHeight.endsWith('px') ? parseFloat(s.lineHeight) / size : parseFloat(s.lineHeight)) * 100) / 100;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const content = snippet(nodes.map((n) => n.textContent).join(' '));

    const issues = [];
    if (size < 12) issues.push('text<12px');
    // 줄 높이 기준은 본문용이므로 큰 텍스트(제목)는 제외한다.
    if (!large && lines.size >= 2 && (lineHeight === 'normal' || lineHeight < 1.4)) issues.push('line-height<1.4');
    const c = colorsOf(el);
    const contrast = c && ratio(c.text, c.background);
    if (!c) unknownBackground.push({ selector: describe(el), text: content, fontSize: size });
    else if (contrast < (large ? 3 : 4.5)) issues.push(large ? 'contrast<3' : 'contrast<4.5');
    if (!issues.length) continue;
    text.push({
      selector: describe(el),
      text: content,
      fontSize: size,
      fontWeight: weight,
      lineHeight,
      lines: lines.size,
      contrast,
      color: c && hex(c.text),
      background: c && hex(c.background),
      large,
      disabled: Boolean(el.closest(':disabled, [aria-disabled="true"]')),
      issues,
    });
  }

  const nameOf = (el) => {
    const labelledby = el.getAttribute('aria-labelledby');
    return first(
      labelledby && labelledby.split(/\s+/).map((id) => document.getElementById(id)?.textContent ?? '').join(' '),
      el.getAttribute('aria-label'),
      [...(el.labels ?? [])].map((l) => l.textContent).join(' '),
      el.textContent,
      [...el.querySelectorAll('img[alt]')].map((img) => img.alt).join(' '),
      el.getAttribute('alt'),
      el.getAttribute('title'),
      ['button', 'submit', 'reset'].includes(el.type) && el.tagName === 'INPUT' ? el.value : '',
    );
  };

  // 터치 영역: 24px 미만은 WCAG 2.5.8, 44px 미만은 플랫폼 권장 기준의 후보다.
  // Label은 체크박스·라디오를 누르는 실제 대상인 경우만 포함한다.
  const interactive = 'a[href], button, input:not([type="hidden"]), select, textarea, summary, label, '
    + '[role="button"], [role="link"], [role="tab"], [role="checkbox"], [role="radio"], [role="switch"], '
    + '[role="menuitem"], [tabindex]:not([tabindex="-1"])';
  const targets = [...document.querySelectorAll(interactive)]
    .filter((el) => !(el.tagName === 'LABEL' && !['checkbox', 'radio'].includes(el.control?.type)) && visible(el))
    .map((el) => ({ el, rect: el.getBoundingClientRect() }));

  const small = [];
  for (const t of targets) {
    const { width, height } = t.rect;
    if (width >= 44 && height >= 44) continue;
    const undersized = width < 24 || height < 24;
    const issues = [undersized ? 'target<24' : 'target<44'];
    if (undersized) {
      // 대상 중심의 24px 원이 다른 대상이나 다른 작은 대상의 원과 겹치지 않으면 간격 예외일 수 있다.
      const cx = t.rect.left + width / 2;
      const cy = t.rect.top + height / 2;
      const crowded = targets.some((o) => {
        if (o === t || o.el.contains(t.el) || t.el.contains(o.el)) return false;
        const r = o.rect;
        const dx = Math.max(r.left - cx, 0, cx - r.right);
        const dy = Math.max(r.top - cy, 0, cy - r.bottom);
        if (Math.hypot(dx, dy) < 12) return true;
        return (r.width < 24 || r.height < 24)
          && Math.hypot(cx - (r.left + r.width / 2), cy - (r.top + r.height / 2)) < 24;
      });
      if (!crowded) issues.push('spacing-exception-possible');
      // 문장 속 링크처럼 부모가 직접 글자를 가진 인라인 요소는 인라인 예외일 수 있다.
      const inSentence = [...(t.el.parentElement?.childNodes ?? [])].some((n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim());
      if (styleOf(t.el).display === 'inline' && inSentence) issues.push('inline-exception-possible');
      const labels = [...(t.el.labels ?? [])].map((l) => l.getBoundingClientRect());
      if (labels.some((r) => r.width >= 24 && r.height >= 24)) issues.push('label-equivalent-possible');
    }
    small.push({
      selector: describe(t.el),
      text: snippet(nameOf(t.el)),
      width: Math.round(width),
      height: Math.round(height),
      issues,
    });
  }
  // 예외 후보가 없는 24px 미만, 예외 후보가 있는 24px 미만, 44px 미만 순서로 보여준다.
  const rank = (item) => (item.issues[0] === 'target<44' ? 2 : item.issues.length > 1 ? 1 : 0);
  small.sort((a, b) => rank(a) - rank(b));

  // 이름: 아이콘만 있는 버튼·링크와 화면에 보이는 Label이 없는 입력창 후보를 찾는다.
  const names = [];
  for (const el of document.querySelectorAll('button, a[href], [role="button"], [role="link"], input, select, textarea')) {
    if ((el.tagName === 'INPUT' && el.type === 'hidden') || !visible(el)) continue;
    const field = ['INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName) && !['button', 'submit', 'reset', 'image'].includes(el.type);
    const issues = [];
    if (field) {
      const visibleLabel = [...(el.labels ?? [])].some((l) => l.textContent.trim()) || el.hasAttribute('aria-labelledby');
      if (!visibleLabel) issues.push(first(el.getAttribute('aria-label'), el.getAttribute('title')) ? 'no-visible-label' : 'no-label');
    } else if (!nameOf(el)) {
      issues.push('no-accessible-name');
    }
    if (issues.length) names.push({ selector: describe(el), placeholder: el.getAttribute('placeholder'), issues });
  }

  // 가로 넘침: 화면 오른쪽 밖으로 나간 가장 바깥 요소를 찾는다. 스크롤·잘림 컨테이너 안의 요소는 제외한다.
  const viewportWidth = document.documentElement.clientWidth;
  const insideClippingContainer = (el) => {
    for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) {
      if (styleOf(n).overflowX !== 'visible') return true;
    }
    return false;
  };
  const beyond = [];
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    if (r.right <= viewportWidth + 1 || r.left >= viewportWidth || !visible(el)) continue;
    if (el.parentElement !== document.body && el.parentElement.getBoundingClientRect().right > viewportWidth + 1) continue;
    if (insideClippingContainer(el)) continue;
    beyond.push({ selector: describe(el), right: Math.round(r.right), width: Math.round(r.width) });
  }

  return {
    viewport: { width: viewportWidth, height: window.innerHeight },
    pageScrollsHorizontally: document.documentElement.scrollWidth > viewportWidth,
    typeScale: [...scale].sort((a, b) => b[1] - a[1]).map(([style, count]) => ({ style, count })),
    text: cap(text),
    unknownBackground: cap(unknownBackground),
    targets: cap(small),
    names: cap(names),
    beyondViewport: cap(beyond),
  };
})();
