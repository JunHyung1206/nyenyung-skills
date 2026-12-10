// 실행: node --test frames.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { barTable, dots, timeline, TOKEN } from './frames.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const rows3 = [
  { name: '기존', note: '전부 조회', value: 200 },
  { name: '변경 후', note: '2차 실행', value: 15, accent: true },
  { name: '변경 후', note: '3차 실행', value: 19, accent: true },
];
const has = (fig, part) => fig.problems.some((p) => p.includes(part));

test('문제없는 그림은 problems가 비고 글 수를 센다', () => {
  const fig = barTable({ title: '실행 1회의 API 호출 수', rows: rows3 });
  assert.deepEqual(fig.problems, []);
  assert.equal(fig.text.lines, 10);
});

test('수치 하나, 조건 없는 값 두 개는 문장으로 보낸다', () => {
  assert.ok(has(barTable({ title: '호출 수', rows: [rows3[0]] }), '본문 문장'));
  assert.ok(has(barTable({ title: '호출 수', rows: [{ name: '기존', value: 200 }, { name: '변경 후', value: 15, accent: true }] }), '본문 문장'));
  assert.deepEqual(barTable({ title: '호출 수', rows: rows3.slice(0, 2) }).problems, []);
});

test('모든 행 강조, 9행, 마침표 문장, 긴 이름을 한 번에 모두 잡는다', () => {
  const rows = Array.from({ length: 9 }, (_, i) => ({ name: `행${i}`, value: i, accent: true }));
  rows[0].note = '바뀌지 않은 항목을 다시 조회했다.';
  rows[1].name = '열세 글자가 넘는 긴 이름입니다';
  const fig = barTable({ title: '호출 수', rows });
  for (const part of ['모든 행이 강조', '행 9개', '마침표', '12자를 넘는다']) assert.ok(has(fig, part), part);
});

test('음수·숫자가 아닌 값과 빈 제목을 잡는다', () => {
  const fig = barTable({ rows: [{ name: 'a', note: 'x', value: -1 }, { name: 'b', value: '3' }, { name: 'c', value: 2 }] });
  assert.ok(has(fig, 'title이 없다'));
  assert.equal(fig.problems.filter((p) => p.includes('value가')).length, 2);
});

test('점: 300개 초과, count보다 큰 marked, 이름 없는 표시를 잡는다', () => {
  assert.ok(has(dots({ title: '요청', rows: [{ name: 'a', count: 301 }, { name: 'b', count: 3 }] }), 'barTable'));
  assert.ok(has(dots({ title: '요청', markName: '실패', rows: [{ name: 'a', count: 3, marked: 4 }, { name: 'b', count: 3 }] }), 'marked가'));
  assert.ok(has(dots({ title: '요청', rows: [{ name: 'a', count: 3, marked: 1 }, { name: 'b', count: 3 }] }), 'markName'));
});

test('점: count만큼 그리고 marked만큼만 표시한다', () => {
  const fig = dots({ title: '요청', markName: '실패', rows: [{ name: 'a', count: 23, marked: 3 }, { name: 'b', count: 0, accent: true }] });
  assert.deepEqual(fig.problems, []);
  assert.equal(fig.html.split('class="legend"')[0].match(/<i( class="m")?><\/i>/g).length, 23);
  assert.equal(fig.html.match(/<i class="m"><\/i>/g).length, 3);
});

test('시간선: 축 밖 구간·시점·눈금, 뒤집힌 범위, 빈 줄, 6개 넘는 구간, 겹친 구간을 잡는다', () => {
  const fig = timeline({ title: '소요 시간', end: 10, ticks: [{ at: 11, label: '끝' }], rows: [
    { name: 'a', spans: [{ from: 5, to: 12 }, { from: 4, to: 4 }], marks: [{ at: -1 }] },
    { name: 'b' },
    { name: 'c', marks: Array.from({ length: 7 }, (_, i) => ({ at: i })) },
  ] });
  for (const part of ['1번째 구간', '2번째 구간', '시점이 축 밖', '눈금이 축 밖', 'spans도 marks도 없다', '6개까지만']) assert.ok(has(fig, part), part);
  assert.ok(has(timeline({ title: 't', end: 100, rows: [{ name: 'a', spans: [{ from: 30, to: 60 }, { from: 0, to: 50 }] }] }), '서로 겹친다'));
  assert.ok(has(timeline({ title: 't', start: 5, end: 5, rows: [{ name: 'a', marks: [{ at: 5 }] }] }), 'start~end'));
});

test('글의 꺾쇠는 태그가 되지 않는다', () => {
  assert.ok(barTable({ title: 'a<b>', rows: rows3 }).html.includes('a&lt;b&gt;'));
});

// Chrome으로 실제로 그려서 확인한다.
test('빌드: 걸린 그림만 빼고 만들며, 막대는 값 비율대로 그려진다', (t) => {
  const chrome = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  if (!fs.existsSync(chrome)) return t.skip('Chrome 없음');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'case-visual-'));
  const frames = JSON.stringify(path.join(here, 'frames.mjs'));
  fs.writeFileSync(path.join(dir, 'figures.mjs'), `import { barTable, dots, timeline } from ${frames};
export const figures = {
  good: barTable({ title: '호출 수', rows: ${JSON.stringify(rows3)} }),
  zero: barTable({ title: '실패 수', rows: [{ name: 'a', note: '기존', value: 0 }, { name: 'b', note: '변경 후', value: 0, accent: true }] }),
  single: barTable({ title: '호출 수', rows: [{ name: '기존', value: 200 }] }),
  narrow: barTable({ title: '호출 수', rows: [{ name: '열두글자짜리긴이름입니다', note: '열여섯 글자 꽉 채운 보조 글', value: 1, display: '열여섯 글자 꽉 채운 수치 글' }, { name: 'b', value: 2 }, { name: 'c', value: 3 }] }),
  overlap: timeline({ title: '소요 시간', end: 100, rows: [{ name: 'a', spans: [{ from: 0, to: 2, label: '아주 긴 구간 이름' }, { from: 2, to: 4, label: '또 긴 구간 이름' }] }] }),
  time: timeline({ title: '소요 시간', end: 100, ticks: [{ at: 0, label: '0' }, { at: 100, label: '100초' }], rows: [{ name: 'a', display: '100초', spans: [{ from: 0, to: 60, label: '조회' }, { from: 60, to: 100, label: '저장' }] }] }),
  shifted: timeline({ title: '소요 시간', start: 100, end: 200, rows: [{ name: 'a', spans: [{ from: 120, to: 170 }], marks: [{ at: 100 }, { at: 200 }] }] }),
  outside: timeline({ title: '소요 시간', end: 100, rows: [{ name: '열두글자짜리긴이름입니다', note: '열여섯 글자 꽉 채운 보조 글', display: '열여섯 글자 꽉 채운 수치 글', marks: [{ at: 74, label: '줄 밖으로 나갈 이름표' }] }] }),
  wide: dots({ title: '요청', rows: [{ name: '열두글자짜리긴이름입니다', note: '열여섯 글자 꽉 채운 보조 글', count: 300 }, { name: 'b', count: 3, accent: true }] }),
  dot: dots({ title: '요청', markName: '실패', rows: [{ name: '기존', count: 40, marked: 3 }, { name: '변경 후', count: 40, accent: true }] }),
};`);
  const out = path.join(dir, 'out');
  const run = spawnSync('node', [path.join(here, 'build.mjs'), path.join(dir, 'figures.mjs'), out], { encoding: 'utf-8' });
  assert.equal(run.status, 1, run.stderr);
  const made = (name) => fs.existsSync(path.join(out, `${name}.png`));
  for (const name of ['good', 'zero', 'time', 'dot', 'shifted']) assert.ok(made(name), `${name} 없음: ${run.stderr}`);
  for (const name of ['single', 'narrow', 'overlap', 'outside', 'wide']) assert.ok(!made(name), `${name}이 만들어졌다`);
  assert.match(run.stderr, /single: 만들지 않았다/);
  assert.match(run.stderr, /막대 칸이 \d+px로 좁다/);
  assert.match(run.stderr, /이름표가 겹친다/);
  assert.match(run.stderr, /이름표가 줄 밖으로 나간다/);
  assert.match(run.stderr, /표가 그림 폭을 넘는다/);
  assert.match(run.stdout, /good\.png  680x\d+ @3x  글 10줄 \d+자/);
  assert.ok(fs.existsSync(path.join(out, 'A4-미리보기.png')));

  const rgb = (hex) => `rgb(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(', ')})`;
  const report = JSON.parse(fs.readFileSync(path.join(out, '.report.json'), 'utf-8'));
  const { bars } = report.good;
  assert.ok(Math.abs(bars[0].width - bars[0].column) < 1, '가장 긴 막대가 칸을 다 쓰지 않는다');
  assert.ok(Math.abs(bars[1].width / bars[0].width - 15 / 200) < 0.005);
  assert.deepEqual(bars.map((b) => b.color), [rgb(TOKEN.base), rgb(TOKEN.accent), rgb(TOKEN.accent)]);
  assert.ok(report.zero.bars.every((b) => b.width <= 2.5), '값 0인 막대가 길게 그려졌다');
  const [span] = report.shifted.spans;
  assert.ok(Math.abs(span.left - 0.2) < 0.005 && Math.abs(span.width - 0.5) < 0.005, JSON.stringify(span));

  assert.ok(report.shifted.marks.every((m) => m.left >= 0 && m.right >= 0), `축 끝 시점이 줄 밖으로 나간다: ${JSON.stringify(report.shifted.marks)}`);

  // 통과했던 그림이 고친 뒤 걸리면 예전 PNG가 남지 않는다.
  fs.writeFileSync(path.join(dir, 'again.mjs'), `import { barTable } from ${frames};\nexport const figures = { good: barTable({ title: '호출 수', rows: [{ name: '기존', value: 200 }] }) };`);
  const again = spawnSync('node', [path.join(here, 'build.mjs'), path.join(dir, 'again.mjs'), out], { encoding: 'utf-8' });
  assert.equal(again.status, 1);
  assert.ok(!made('good'), '걸린 그림의 예전 PNG가 남았다');
  assert.ok(!fs.existsSync(path.join(out, 'A4-미리보기.png')), '예전 미리보기가 남았다');
  assert.ok(made('zero'), '이번에 다루지 않은 그림을 지웠다');
  fs.rmSync(dir, { recursive: true, force: true });
});
