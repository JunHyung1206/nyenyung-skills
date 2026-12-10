// 사례 그림의 틀 3종. 데이터만 받고 자리·색·글자 크기는 여기서 정한다.
// 각 틀은 { kind, html, problems, text }를 돌려준다. problems가 있으면 build.mjs가 그 그림을 만들지 않는다.
// 글이 넘치는지, 이름표가 겹치는지는 build.mjs가 Chrome에서 실제 배치를 재서 본다.

export const WIDTH = 680; // A4 본문 폭(여백 15mm). 그림 속 pt가 문서에서 그대로 보인다.
export const LIMIT = { title: 30, name: 12, note: 16, label: 12, rows: 8, lanes: 6, spans: 6, dots: 300 };
export const DOTS_PER_LINE = 40;

// 역할로 나눈 색. 틀 밖에서는 색을 고르지 않는다.
export const TOKEN = {
  ink: '#2b2f36', // 이름, 수치
  muted: '#6b7078', // 제목, 보조 글, 이름표
  rule: '#eceef1', // 행 사이 선
  tick: '#b0b6bf', // 축 눈금
  base: '#d6d9de', // 이전·기준 막대
  baseDot: '#b0b6bf', // 이전·기준 점, 시간선 구간
  accent: '#4a6da8', // 결과
  mark: '#2b2f36', // 실패·사건 같은 작은 표시. 색을 더하지 않고 먹색으로 구분한다
};

export const CSS = `
.fig{width:${WIDTH}px;margin:0;font-family:'Apple SD Gothic Neo','Pretendard','Noto Sans KR',sans-serif;color:${TOKEN.ink};font-size:9.5pt;line-height:1.35}
.fig figcaption{font-size:8.5pt;color:${TOKEN.muted};padding-bottom:6px}
.fig table{border-collapse:collapse;width:100%}
.fig td{padding:8px 0;border-top:1px solid ${TOKEN.rule};vertical-align:top;white-space:nowrap}
.fig tr:last-child td{border-bottom:1px solid ${TOKEN.rule}}
.fig td.k{padding-right:18px;width:1px}
.fig td.k b{font-weight:500}
.fig td.n{font-weight:600}
.fig td.k span,.fig .legend{color:${TOKEN.muted}}
.fig td.n{text-align:right;font-variant-numeric:tabular-nums;padding-right:14px;width:1px}
.fig td.b{vertical-align:middle}
.fig .bar{display:block;height:10px;border-radius:2px;min-width:2px;background:${TOKEN.base}}
.fig .a .bar{background:${TOKEN.accent}}
.fig .dots{display:flex;flex-wrap:wrap;gap:3px 6px;width:${DOTS_PER_LINE * 10 + (DOTS_PER_LINE / 10 - 1) * 6}px;padding:4px 0}
.fig .dots span{display:flex;gap:3px}
.fig .dots i{width:7px;height:7px;border-radius:50%;background:${TOKEN.baseDot}}
.fig .a .dots i{background:${TOKEN.accent}}
.fig .dots i.m,.fig .legend i{background:${TOKEN.mark}}
.fig .legend{font-size:8.5pt;padding-top:6px}
.fig .legend i{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:5px;vertical-align:1px}
.fig .lane{position:relative;height:32px;margin-top:4px}
.fig .lane.bare{height:10px}
.fig .lane::before{content:'';position:absolute;left:0;right:0;top:4px;border-top:1px solid ${TOKEN.rule}}
.fig .lane .s{position:absolute;top:0;height:10px;border-radius:2px;background:${TOKEN.baseDot};box-shadow:1px 0 0 #fff,-1px 0 0 #fff}
.fig .a .lane .s{background:${TOKEN.accent}}
.fig .lane .p{position:absolute;top:-1px;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:${TOKEN.mark}}
.fig .lane .lb{position:absolute;top:15px;font-size:8.5pt;color:${TOKEN.muted}}
.fig .axis{position:relative;height:22px;font-size:8.5pt;color:${TOKEN.muted};font-variant-numeric:tabular-nums}
.fig .axis span{position:absolute;top:7px}
.fig .axis span::before{content:'';position:absolute;top:-7px;left:0;height:5px;border-left:1px solid ${TOKEN.tick}}
.fig .axis span.r::before{left:auto;right:0}
.fig .r{transform:translateX(-100%)}
.fig tr.x td{border-bottom:0;padding:0}
`;

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const len = (s) => [...String(s)].length;
const num = (v) => Number(v).toLocaleString('ko-KR');
const pct = (v) => `${+(v * 100).toFixed(3)}%`;

// 글 한 조각을 검사하고, 그림 속 글 목록에 넣는다.
function word(ctx, text, kind, where) {
  if (text == null || text === '') return '';
  const s = String(text).trim();
  ctx.words.push(s);
  if (/[.。]$/.test(s)) ctx.problems.push(`${where}: 마침표로 끝나는 문장은 본문으로 옮긴다 "${s}"`);
  if (len(s) > LIMIT[kind]) ctx.problems.push(`${where}: ${LIMIT[kind]}자를 넘는다(${len(s)}자) "${s}"`);
  return esc(s);
}

function open(kind, title) {
  const ctx = { kind, problems: [], words: [] };
  if (!title) ctx.problems.push('title이 없다: 무엇을 센 수치인지와 단위를 한 줄로 적는다');
  ctx.caption = `<figcaption data-t>${word(ctx, title, 'title', 'title')}</figcaption>`;
  return ctx;
}

function checkRows(ctx, rows, max, what) {
  if (!Array.isArray(rows) || rows.length === 0) {
    ctx.problems.push('rows가 비었다');
    return [];
  }
  if (rows.length > max) ctx.problems.push(`${what} ${rows.length}개: ${max}개까지만 둔다. 나머지는 합치거나 그림을 둘로 나눈다`);
  if (rows.length > 1 && rows.every((r) => r.accent)) ctx.problems.push('모든 행이 강조다: 결과 쪽 행에만 accent를 준다');
  return rows;
}

const rowOpen = (r) => `<tr${r.accent ? ' class="a"' : ''}>`;
const nameCell = (ctx, r, i) =>
  `<td class="k" data-t><b>${word(ctx, r.name, 'name', `${i + 1}행 name`)}</b>${r.note ? ` <span>${word(ctx, r.note, 'note', `${i + 1}행 note`)}</span>` : ''}</td>`;

function close(ctx, body) {
  const text = { lines: ctx.words.length, chars: ctx.words.reduce((n, w) => n + len(w.replace(/\s/g, '')), 0) };
  return { kind: ctx.kind, html: `<figure class="fig ${ctx.kind}">${ctx.caption}${body}</figure>`, problems: ctx.problems, text };
}

// 막대를 곁들인 표. 크기 차이가 요점인 값 2~8개를 한 축척으로 견준다.
// rows: [{ name, note?, value, display?, accent? }]
// value가 막대 길이를 정한다. display는 "7분 40초"처럼 value를 다르게 적을 때만 주고, 같은 값을 가리켜야 한다.
export function barTable({ title, rows }) {
  const ctx = open('bars', title);
  const list = checkRows(ctx, rows, LIMIT.rows, '행');
  if (list.length === 1) ctx.problems.push('행이 하나다: 수치 하나는 그림이 아니라 본문 문장으로 쓴다');
  if (list.length === 2 && list.every((r) => !r.note)) ctx.problems.push('값 두 개뿐이다: "200회에서 15회로"처럼 본문 문장으로 쓴다. 조건이 붙는 비교면 note에 적는다');
  list.forEach((r, i) => {
    if (!(Number.isFinite(r.value) && r.value >= 0)) ctx.problems.push(`${i + 1}행 value가 0 이상의 수가 아니다: ${r.value}`);
  });
  const max = Math.max(0, ...list.map((r) => r.value).filter(Number.isFinite)) || 1;
  const body = list
    .map(
      (r, i) =>
        `${rowOpen(r)}${nameCell(ctx, r, i)}<td class="n" data-t>${word(ctx, r.display ?? num(r.value), 'note', `${i + 1}행 display`)}</td><td class="b"><span class="bar" style="width:${pct((Number.isFinite(r.value) ? Math.max(r.value, 0) : 0) / max)}"></span></td></tr>`,
    )
    .join('');
  return close(ctx, `<table>${body}</table>`);
}

// 건수 점. 점 하나가 한 건이다. 개수 자체가 눈에 보여야 할 때 쓴다.
// rows: [{ name, note?, count, marked?, accent? }]
// accent는 행 전체가 결과 쪽이라는 뜻(파랑). marked는 그 행 안에서 실패처럼 따로 셀 건수(먹색)이고, markName이 그 이름이다.
export function dots({ title, rows, markName }) {
  const ctx = open('dots', title);
  const list = checkRows(ctx, rows, LIMIT.rows, '행');
  let anyMarked = false;
  const body = list
    .map((r, i) => {
      const { count } = r;
      const marked = r.marked ?? 0;
      const okCount = Number.isInteger(count) && count >= 0 && count <= LIMIT.dots;
      if (!(Number.isInteger(count) && count >= 0)) ctx.problems.push(`${i + 1}행 count가 0 이상의 정수가 아니다: ${count}`);
      else if (count > LIMIT.dots) ctx.problems.push(`${i + 1}행 count ${count}: 점은 ${LIMIT.dots}개까지만 센다. 더 크면 barTable을 쓴다`);
      if (!(Number.isInteger(marked) && marked >= 0 && marked <= count)) ctx.problems.push(`${i + 1}행 marked가 0~count 사이 정수가 아니다: ${marked}`);
      if (marked > 0) anyMarked = true;
      const n = okCount ? count : 0;
      let groups = '';
      for (let at = 0; at < n; at += 10) {
        let g = '';
        for (let j = at; j < Math.min(at + 10, n); j += 1) g += j >= n - marked ? '<i class="m"></i>' : '<i></i>';
        groups += `<span>${g}</span>`;
      }
      return `${rowOpen(r)}${nameCell(ctx, r, i)}<td class="n" data-t>${word(ctx, num(count), 'note', `${i + 1}행 count`)}</td><td><div class="dots">${groups}</div></td></tr>`;
    })
    .join('');
  if (anyMarked && !markName) ctx.problems.push('marked를 썼는데 markName이 없다: 표시한 점이 무엇인지 이름을 준다');
  const legend = anyMarked && markName ? `<div class="legend" data-t><i></i>${word(ctx, markName, 'note', 'markName')}</div>` : '';
  return close(ctx, `<table>${body}</table>${legend}`);
}

// 시간선. 순서·길이·시점이 핵심일 때 쓴다. 모든 줄이 같은 축(start~end)을 쓴다.
// rows: [{ name, note?, display?, accent?, spans?: [{ from, to, label? }], marks?: [{ at, label? }] }]
// ticks: [{ at, label }]  축 아래에 적을 눈금. 없으면 눈금 줄을 그리지 않는다.
export function timeline({ title, start = 0, end, ticks = [], rows }) {
  const ctx = open('time', title);
  const list = checkRows(ctx, rows, LIMIT.lanes, '줄');
  const okRange = Number.isFinite(start) && Number.isFinite(end) && end > start;
  if (!okRange) ctx.problems.push(`start~end가 잘못됐다: ${start}~${end}`);
  const at = (v) => (okRange && Number.isFinite(v) ? (v - start) / (end - start) : 0);
  const inside = (v) => Number.isFinite(v) && v >= start && v <= end;
  // 오른쪽 끝에 가까운 글은 기준점의 왼쪽으로 펼쳐 그림 밖으로 나가지 않게 한다.
  const tag = (cls, pos, text, where) => (text ? `<span class="${cls}${pos > 0.75 ? ' r' : ''}" data-t style="left:${pct(pos)}">${word(ctx, text, 'label', where)}</span>` : '');
  const body = list
    .map((r, i) => {
      const spans = r.spans ?? [];
      const marks = r.marks ?? [];
      const count = spans.length + marks.length;
      if (count === 0) ctx.problems.push(`${i + 1}줄에 spans도 marks도 없다`);
      if (count > LIMIT.spans) ctx.problems.push(`${i + 1}줄에 구간·시점이 ${count}개: ${LIMIT.spans}개까지만 둔다`);
      let lane = '';
      [...spans].sort((a, b) => a.from - b.from).forEach((s, j, sorted) => {
        if (j > 0 && s.from < sorted[j - 1].to) ctx.problems.push(`${i + 1}줄의 구간이 서로 겹친다: ${sorted[j - 1].from}~${sorted[j - 1].to} / ${s.from}~${s.to}`);
      });
      spans.forEach((s, j) => {
        if (!(inside(s.from) && inside(s.to) && s.to > s.from)) ctx.problems.push(`${i + 1}줄 ${j + 1}번째 구간이 축 밖이거나 길이가 없다: ${s.from}~${s.to}`);
        lane += `<span class="s" style="left:${pct(at(s.from))};width:${pct(at(s.to) - at(s.from))}"></span>`;
        lane += tag('lb', at(s.from) > 0.75 ? at(s.to) : at(s.from), s.label, `${i + 1}줄 구간 label`);
      });
      marks.forEach((m, j) => {
        if (!inside(m.at)) ctx.problems.push(`${i + 1}줄 ${j + 1}번째 시점이 축 밖이다: ${m.at}`);
        lane += `<span class="p" style="left:clamp(6px,${pct(at(m.at))},calc(100% - 6px))"></span>${tag('lb', at(m.at), m.label, `${i + 1}줄 시점 label`)}`;
      });
      const labelled = [...spans, ...marks].some((x) => x.label);
      const display = r.display ? word(ctx, r.display, 'note', `${i + 1}줄 display`) : '';
      return `${rowOpen(r)}${nameCell(ctx, r, i)}<td class="n"${display ? ' data-t' : ''}>${display}</td><td><div class="lane${labelled ? '' : ' bare'}">${lane}</div></td></tr>`;
    })
    .join('');
  let axis = '';
  if (ticks.length) {
    const marks = ticks
      .map((t, j) => {
        if (!inside(t.at)) ctx.problems.push(`${j + 1}번째 눈금이 축 밖이다: ${t.at}`);
        return tag('tk', at(t.at), t.label, '눈금 label');
      })
      .join('');
    axis = `<tr class="x"><td></td><td></td><td><div class="axis">${marks}</div></td></tr>`;
  }
  return close(ctx, `<table>${body}${axis}</table>`);
}
