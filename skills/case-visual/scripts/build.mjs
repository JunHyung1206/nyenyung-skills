// 실행: node build.mjs <figures.mjs> <출력 폴더> [이름 일부...]
// figures 모듈(export const figures = { 이름: barTable({...}) })의 그림을 <이름>.png(3배율)로 만들고,
// 만든 그림을 A4 본문 사이에 놓은 A4-미리보기.png 를 함께 만든다.
// 실측값(높이, 막대·구간의 폭)은 <출력 폴더>/.report.json 에 모은다.
// 데이터 검사에 걸렸거나, Chrome에서 재 보니 글이 넘치거나 이름표가 겹치는 그림은 만들지 않고 종료 코드 1로 끝낸다.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import { CSS, WIDTH } from './frames.mjs';

const SCALE = 3;
const MIN_BAR_COLUMN = 240;

const [mod, outDir, ...only] = process.argv.slice(2);
if (!mod || !outDir) {
  console.error('사용법: node build.mjs <figures.mjs> <출력 폴더> [이름 일부...]');
  process.exit(2);
}
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
if (!fs.existsSync(CHROME)) {
  console.error(`Chrome을 찾지 못했다: ${CHROME} (CHROME 환경 변수로 실행 파일 경로를 준다)`);
  process.exit(2);
}
const out = path.resolve(outDir);
fs.mkdirSync(out, { recursive: true });
const { figures } = await import(pathToFileURL(path.resolve(mod)).href);
const picked = Object.entries(figures).filter(([name]) => !only.length || only.some((o) => name.includes(o)));

const chrome = (args) => execFileSync(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', ...args], { encoding: 'utf-8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 64 * 1024 * 1024 });
const page = (body, extra = '') => `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#fff}${CSS}${extra}</style>${body}`;
const tmp = path.join(out, '.page.html');
const previewPath = path.join(out, 'A4-미리보기.png');
const reportPath = path.join(out, '.report.json');
// 이번에 만들 그림의 예전 결과를 먼저 지워, 걸린 그림의 낡은 PNG가 남지 않게 한다.
for (const file of [previewPath, reportPath, ...picked.map(([name]) => path.join(out, `${name}.png`))]) fs.rmSync(file, { force: true });
const url = 'file://' + encodeURI(tmp);

// 브라우저 안에서 도는 실측. 그림마다 높이, 넘친 글, 겹친 이름표, 그려진 막대를 모은다.
function measure(width, minBarColumn) {
  const text = (el) => el.textContent.trim();
  const report = [...document.querySelectorAll('.fig')].map((fig) => {
    const box = fig.getBoundingClientRect();
    const problems = [];
    const table = fig.querySelector('table');
    if (table && table.getBoundingClientRect().width > width + 0.5) problems.push('글이 길어 표가 그림 폭을 넘는다: name·note·display를 줄인다');
    const barCell = fig.querySelector('td.b');
    if (barCell && barCell.getBoundingClientRect().width < minBarColumn) problems.push(`막대 칸이 ${Math.round(barCell.getBoundingClientRect().width)}px로 좁다: name·note를 줄인다`);
    for (const row of fig.querySelectorAll('.lane, .axis')) {
      const lane = row.getBoundingClientRect();
      const tags = [...row.querySelectorAll('[data-t]')].map((el) => ({ el, r: el.getBoundingClientRect() })).sort((a, b) => a.r.left - b.r.left);
      tags.forEach(({ el, r }, i) => {
        if (r.left < lane.left - 0.5 || r.right > lane.right + 0.5) problems.push(`이름표가 줄 밖으로 나간다: "${text(el)}"`);
        const next = tags[i + 1];
        if (next && next.r.left < r.right + 4) problems.push(`이름표가 겹친다: "${text(el)}" / "${text(next.el)}". 이름을 줄이거나 구간을 합친다`);
      });
    }
    const bars = [...fig.querySelectorAll('.bar')].map((b) => ({ width: b.getBoundingClientRect().width, column: b.parentElement.clientWidth, color: getComputedStyle(b).backgroundColor }));
    const spans = [...fig.querySelectorAll('.lane .s')].map((s) => {
      const lane = s.parentElement.getBoundingClientRect();
      const r = s.getBoundingClientRect();
      return { left: (r.left - lane.left) / lane.width, width: r.width / lane.width };
    });
    const marks = [...fig.querySelectorAll('.lane .p')].map((p) => {
      const lane = p.parentElement.getBoundingClientRect();
      const r = p.getBoundingClientRect();
      return { left: r.left - lane.left, right: lane.right - r.right };
    });
    return { height: Math.ceil(box.height), problems, bars, spans, marks };
  });
  const pre = document.createElement('pre');
  pre.id = 'report';
  pre.textContent = encodeURIComponent(JSON.stringify(report));
  document.body.append(pre);
}

let failed = false;
const fail = (name, problems) => {
  failed = true;
  console.error(`${name}: 만들지 않았다. 문장은 본문으로 옮기고, 긴 글은 이름표 길이로 줄인다`);
  problems.forEach((p) => console.error(`  - ${p}`));
};

const ready = [];
for (const [name, fig] of picked) {
  if (fig.problems.length) fail(name, fig.problems);
  else ready.push([name, fig]);
}

const built = [];
const measured = {};
if (ready.length) {
  fs.writeFileSync(tmp, page(ready.map(([, fig]) => fig.html).join('')) + `<script>(${measure})(${WIDTH},${MIN_BAR_COLUMN})</script>`);
  const dom = chrome([`--window-size=${WIDTH},2000`, '--dump-dom', url]);
  const found = dom.match(/<pre id="report">([^<]*)<\/pre>/);
  if (!found) {
    console.error('Chrome에서 배치를 재지 못했다');
    process.exit(2);
  }
  const report = JSON.parse(decodeURIComponent(found[1]));
  ready.forEach(([name, fig], i) => {
    const m = report[i];
    if (m.problems.length) return fail(name, m.problems);
    const pngPath = path.join(out, `${name}.png`);
    fs.writeFileSync(tmp, page(fig.html));
    chrome([`--force-device-scale-factor=${SCALE}`, `--window-size=${WIDTH},${m.height}`, `--screenshot=${pngPath}`, url]);
    measured[name] = { height: m.height, bars: m.bars, spans: m.spans, marks: m.marks, text: fig.text };
    built.push(fig);
    console.log(`${name}.png  ${WIDTH}x${m.height} @${SCALE}x  글 ${fig.text.lines}줄 ${fig.text.chars}자`);
  });
}

if (built.length) {
  const body = '<p>본문 10pt 글자입니다. 그림 속 글자가 이 문장과 비슷한 크기로 읽히면 됩니다.</p>';
  const a4 = `.page{width:794px;height:1123px;box-sizing:border-box;padding:57px;font-family:'Apple SD Gothic Neo',sans-serif;color:#1b1d21;overflow:hidden}p{font-size:10pt;line-height:1.6;margin:0 0 10px}.fig{margin:0 0 18px}`;
  fs.writeFileSync(tmp, page(`<div class="page">${built.map((fig) => body + fig.html).join('')}</div>`, a4));
  chrome(['--force-device-scale-factor=2', '--window-size=794,1123', `--screenshot=${previewPath}`, url]);
  fs.writeFileSync(reportPath, JSON.stringify(measured));
  console.log('A4-미리보기.png');
}
fs.rmSync(tmp, { force: true });
process.exit(failed ? 1 : 0);
