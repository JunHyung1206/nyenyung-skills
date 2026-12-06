// 사례 그림 도구. 숫자를 비율대로 그리는 데 필요한 기본 도형만 둔다.
// 폭은 900으로 고정한다. A4 본문 폭에 놓으면 약 0.5배가 되므로 글자는 MIN_FONT 이상만 받는다.
// 색은 뜻이 있을 때만 쓴다. 파랑 = 고른 방법·이후·통과, 주황빨강 = 문제·차단, 나머지는 먹색과 회색.
export const W = 900;
export const MIN_FONT = 15;
export const MAX_LINE = 60;
export const MAX_SENTENCE = 40;
export const K = {
  ink: '#1b1d21',
  gray: '#666c74',
  mid: '#9aa0a8',
  tone: '#b7bcc4',
  line: '#c9cdd3',
  soft: '#dfe2e6',
  faint: '#eef0f3',
  blue: '#1f5fd1',
  blueM: '#8fb1ec',
  blueT: '#e5edfc',
  red: '#d4491f',
};
export const FONT = `'Apple SD Gothic Neo', 'Pretendard', 'Noto Sans KR', sans-serif`;

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const n = (v) => Math.round(v * 10) / 10;
const rich = (line) =>
  String(line)
    .split('**')
    .map((p, i) => (i % 2 ? `<tspan font-weight="700">${esc(p)}</tspan>` : esc(p)))
    .join('');

// 글 한 줄의 폭 어림(px). Apple SD Gothic Neo 렌더링을 재어 맞춘 평균 폭이라 몇 % 어긋날 수 있다.
export function textWidth(str, s, w = 500) {
  let em = 0;
  for (const ch of String(str).replace(/\*\*/g, '')) {
    const c = ch.codePointAt(0);
    if ((c >= 0x1100 && c <= 0x11ff) || (c >= 0x2e80 && c <= 0xd7a3) || (c >= 0xf900 && c <= 0xfaff) || (c >= 0xff00 && c <= 0xff60)) em += 0.87;
    else if (ch === ' ') em += 0.25;
    else if (c >= 0x30 && c <= 0x39) em += 0.58;
    else if (c >= 0x41 && c <= 0x5a) em += 0.66;
    else if (c >= 0x61 && c <= 0x7a) em += 0.53;
    else if (".,:;'|!()".includes(ch)) em += 0.3;
    else if (c > 0x2000) em += 0.9;
    else em += 0.5;
  }
  return em * s * (w >= 600 ? 1.03 : 1);
}

// 그림에 넣은 글 한 줄이 문장형 설명인지 본다. 문제가 없으면 null.
// 길이로만 가르므로 짧은 설명 문장은 잡지 못한다. 그 판단은 SKILL.md의 글 규칙이 맡는다.
export function lintLine(line) {
  const text = String(line).replace(/\*\*/g, '').trim();
  const length = [...text].length;
  if (text.endsWith('.')) return `마침표로 끝나는 문장: "${text}"`;
  if (length > MAX_SENTENCE && text.replace(/\s*\([^)]*\)$/, '').endsWith('다')) return `${MAX_SENTENCE}자를 넘는 서술 문장: "${text}"`;
  if (length > MAX_LINE) return `${MAX_LINE}자를 넘는 글: "${text}"`;
  return null;
}

export class Figure {
  // 높이를 비우면 가장 아래 요소에 맞춘다.
  constructor(h, pad = 20) {
    this.w = W;
    this.fixedH = h;
    this.pad = pad;
    this.o = [];
    this.lines = [];
    this.problems = [];
    this.bottom = 0;
  }
  get h() {
    return this.fixedH ?? Math.ceil(this.bottom);
  }
  #reach(...ys) {
    this.bottom = Math.max(this.bottom, ...ys);
  }
  // 글이 그림(여백 포함) 밖으로 나가는지 폭 어림으로 본다.
  #fit(x, y, width, s, a, str) {
    const left = a === 'end' ? x - width : a === 'middle' ? x - width / 2 : x;
    const over = Math.max(left + width - (this.w + this.pad), -this.pad - left);
    if (over > 0) this.problems.push(`글이 옆으로 약 ${Math.ceil(over)}px 잘린다: "${str}"`);
    if (y - s / 2 < -this.pad) this.problems.push(`글이 위로 잘린다: "${str}"`);
  }
  #size(s, str) {
    if (s < MIN_FONT) throw new Error(`글자 크기 ${s}는 A4 본문 폭에서 읽기 어렵다(최소 ${MIN_FONT}): "${str}"`);
  }
  // y는 첫 줄의 세로 중심. 줄바꿈은 \n, 굵게는 **글**.
  t(x, y, str, { s = 16, w = 500, c = K.ink, a = 'start', lh } = {}) {
    this.#size(s, str);
    const lines = String(str).split('\n');
    this.lines.push(...lines);
    lh = lh || Math.round(s * 1.36);
    lines.forEach((l, i) => this.#fit(x, y + i * lh, textWidth(l, s, w), s, a, l));
    this.#reach(y + (lines.length - 1) * lh + s / 2);
    this.o.push(
      `<text text-anchor="${a}" font-size="${s}" font-weight="${w}" fill="${c}">` +
        lines.map((l, i) => `<tspan x="${n(x)}" y="${n(y + s * 0.36 + i * lh)}">${rich(l)}</tspan>`).join('') +
        `</text>`,
    );
    return this;
  }
  // 크기·색이 다른 조각을 한 줄에 이어 쓴다. parts = [[글, { s, w, c }], ...]. y는 가장 큰 글자의 세로 중심.
  tt(x, y, parts, { a = 'start' } = {}) {
    parts.forEach(([str, o = {}]) => this.#size(o.s || 16, str));
    const whole = parts.map(([str]) => str).join('');
    this.lines.push(whole);
    const big = Math.max(...parts.map(([, o = {}]) => o.s || 16));
    const width = parts.reduce((sum, [str, o = {}]) => sum + textWidth(str, o.s || 16, o.w), 0);
    this.#fit(x, y, width, big, a, whole);
    this.#reach(y + big / 2);
    this.o.push(
      `<text xml:space="preserve" x="${n(x)}" y="${n(y + big * 0.36)}" text-anchor="${a}">` +
        parts.map(([str, o = {}]) => `<tspan font-size="${o.s || 16}" font-weight="${o.w || 500}" fill="${o.c || K.ink}">${esc(str)}</tspan>`).join('') +
        `</text>`,
    );
    return this;
  }
  line(x1, y1, x2, y2, { c = K.ink, w = 1.5, dash } = {}) {
    this.#reach(y1, y2);
    this.o.push(`<line x1="${n(x1)}" y1="${n(y1)}" x2="${n(x2)}" y2="${n(y2)}" stroke="${c}" stroke-width="${w}" stroke-linecap="round"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`);
    return this;
  }
  rect(x, y, w, h, { fill = 'none', stroke = 'none', sw = 1.5, r = 0, dash } = {}) {
    this.#reach(y + h);
    this.o.push(`<rect x="${n(x)}" y="${n(y)}" width="${n(w)}" height="${n(h)}" rx="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`);
    return this;
  }
  circ(cx, cy, r, { fill = 'none', stroke = 'none', sw = 1.5 } = {}) {
    this.#reach(cy + r);
    this.o.push(`<circle cx="${n(cx)}" cy="${n(cy)}" r="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`);
    return this;
  }
  path(d, { fill = 'none', stroke = K.ink, sw = 1.5, dash } = {}) {
    for (const m of String(d).matchAll(/-?[\d.]+,(-?[\d.]+)/g)) this.#reach(Number(m[1]));
    this.o.push(`<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`);
    return this;
  }
  // 점들을 잇는 화살표. 꺾이는 곳은 둥글린다. head: false면 머리 없는 선.
  arrow(pts, { c = K.ink, w = 1.5, dash, head = true, r = 8, len = 8 } = {}) {
    let d = `M${n(pts[0][0])},${n(pts[0][1])}`;
    for (let i = 1; i < pts.length - 1; i++) {
      const [px, py] = pts[i - 1];
      const [cx, cy] = pts[i];
      const [nx, ny] = pts[i + 1];
      const d1 = Math.hypot(cx - px, cy - py);
      const d2 = Math.hypot(nx - cx, ny - cy);
      const rr = Math.min(r, d1 / 2, d2 / 2);
      d += ` L${n(cx - ((cx - px) / d1) * rr)},${n(cy - ((cy - py) / d1) * rr)} Q${n(cx)},${n(cy)} ${n(cx + ((nx - cx) / d2) * rr)},${n(cy + ((ny - cy) / d2) * rr)}`;
    }
    const e = pts[pts.length - 1];
    const p = pts[pts.length - 2];
    const ang = Math.atan2(e[1] - p[1], e[0] - p[0]);
    const tip = head ? [e[0] - Math.cos(ang) * len * 0.7, e[1] - Math.sin(ang) * len * 0.7] : e;
    d += ` L${n(tip[0])},${n(tip[1])}`;
    this.path(d, { stroke: c, sw: w, dash });
    if (head) {
      const q = (a) => `${n(e[0] - len * Math.cos(ang + a))},${n(e[1] - len * Math.sin(ang + a))}`;
      this.o.push(`<path d="M${q(0.45)} L${n(e[0])},${n(e[1])} L${q(-0.45)} Z" fill="${c}" stroke="${c}" stroke-width="1" stroke-linejoin="round"/>`);
    }
    return this;
  }
  // 통과('check')·차단('x') 표시. disc: true면 색 원 안에 흰 표시.
  mark(cx, cy, kind, { c = K.ink, size = 9, w = 2.4, disc = false } = {}) {
    if (disc) this.circ(cx, cy, size + 6, { fill: c });
    const col = disc ? '#fff' : c;
    if (kind === 'x') this.path(`M${cx - size * 0.6},${cy - size * 0.6} L${cx + size * 0.6},${cy + size * 0.6} M${cx + size * 0.6},${cy - size * 0.6} L${cx - size * 0.6},${cy + size * 0.6}`, { stroke: col, sw: w });
    else this.path(`M${cx - size * 0.7},${cy + size * 0.05} L${cx - size * 0.15},${cy + size * 0.6} L${cx + size * 0.75},${cy - size * 0.55}`, { stroke: col, sw: w });
    return this;
  }
  // 문장형 설명과 그림 밖으로 나간 요소를 찾는다.
  lint() {
    const found = [...this.lines.map(lintLine).filter(Boolean), ...this.problems];
    if (this.fixedH != null && this.bottom > this.fixedH + this.pad) found.push(`높이 ${this.fixedH}보다 아래에 그린 요소가 잘린다(가장 아래 ${Math.ceil(this.bottom)})`);
    return found;
  }
  svg() {
    const p = this.pad;
    const w = this.w + p * 2;
    const h = this.h + p * 2;
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${-p} ${-p} ${w} ${h}" font-family="${FONT}"><rect x="${-p}" y="${-p}" width="${w}" height="${h}" fill="#fff"/>${this.o.join('')}</svg>`;
  }
}
