// 실행: node --test figure_kit.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { Figure, lintLine, MIN_FONT, W } from './figure_kit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));

// 그림 아래에 넣었다가 본문으로 옮기라는 지적을 받은 설명 문장과 같은 길이·형태의 두 문장.
const pastCaptions = [
  '나눠 보낸 호출은 두 응답이 모두 도착해야 끝나, 느린 쪽이 전체 시간을 정해 목표 시간도 채우지 못했다.',
  '결제 트랜잭션은 재고 행을 잠금으로 읽어 자신의 주문 번호와 대조하고, 커밋할 때까지 그 잠금을 유지한다.',
];

test('그림 아래에 덧붙인 설명 문장을 잡는다', () => {
  for (const caption of pastCaptions) {
    const f = new Figure(100);
    f.t(0, 80, caption, { c: '#666c74' });
    assert.equal(f.lint().length, 1, caption);
  }
});

// 빌드가 막았을 때 마침표만 지워 통과시키는 길을 막는다.
test('마침표를 지운 설명 문장도 잡는다', () => {
  for (const caption of pastCaptions) assert.match(lintLine(caption.slice(0, -1)), /서술 문장/, caption);
});

// 받아들여진 그림의 '~다' 이름표와 같은 형태. 그 가운데 가장 긴 것이 31자였다.
test('짧은 서술형 이름표는 통과한다', () => {
  assert.equal(lintLine('이전    주문 수만큼 요청과 쿼리가 늘어난다 (N+1)'), null);
  assert.equal(lintLine('화면 안 매장의 상품만 인덱스로 읽는다'), null);
});

test('마침표가 없어도 60자를 넘는 한 줄은 잡는다', () => {
  assert.match(lintLine('가'.repeat(61)), /60자를 넘는 글/);
  assert.equal(lintLine('가'.repeat(60)), null);
});

// 받아들여진 그림의 가장 긴 범례 줄과 같은 길이·형태. 설명 문장 검사가 이것까지 막으면 안 된다.
test('받아들여진 긴 범례 줄은 통과한다', () => {
  assert.equal(lintLine('서버 설정 12곳에 값을 하나씩 바꿔 넣고, 그때마다 통합 테스트 1,200개를 전부 다시 실행'), null);
});

test('이름표·수치·범례는 통과한다', () => {
  const f = new Figure(100);
  f.t(0, 20, '버전 2 일치 · 쓰기');
  f.t(0, 44, '주문 수만큼 요청과 쿼리가 늘어난다 (N+1)');
  f.t(0, 68, '회원 14\n비회원 56');
  f.tt(0, 92, [['37', { s: 38, w: 700 }], [' / 40건', { s: 18 }]]);
  assert.deepEqual(f.lint(), []);
});

test('여러 줄 글은 줄마다 본다', () => {
  const f = new Figure(100);
  f.t(0, 20, '직전 값은 그대로 유지\n실패 이력만 기록한다.');
  assert.equal(f.lint().length, 1);
});

test('A4에서 읽기 어려운 글자 크기는 받지 않는다', () => {
  const f = new Figure(100);
  assert.throws(() => f.t(0, 20, '작은 글자', { s: MIN_FONT - 1 }), /글자 크기/);
  assert.throws(() => f.tt(0, 20, [['큰 글자', { s: 20 }], ['작은 글자', { s: 12 }]]), /글자 크기/);
  f.t(0, 20, '가장 작은 글자', { s: MIN_FONT });
});

// 시험 실행에서 막대 끝에 붙인 값이 오른쪽으로 잘렸는데 빌드가 그대로 만들었던 경우.
test('오른쪽 밖으로 나가는 글을 잡는다', () => {
  const f = new Figure();
  f.rect(250, 20, 645, 32, { fill: '#b7bcc4' });
  f.t(905, 36, '7분 10초', { s: 18, w: 700 });
  assert.match(f.lint()[0], /옆으로 약 \d+px 잘린다/);
});

test('오른쪽 끝에 맞춘 글과 왼쪽 끝에서 시작한 글은 통과한다', () => {
  const f = new Figure();
  f.t(W, 20, '채택', { s: 18, w: 700, a: 'end' });
  f.t(0, 20, '단일 호출', { s: 19, w: 700 });
  f.t(840, 50, '주문 내역 일괄 조회', { a: 'middle' });
  assert.deepEqual(f.lint(), []);
});

test('왼쪽 밖으로 나가는 글을 잡는다', () => {
  const f = new Figure();
  f.t(60, 20, '주문마다 따로 보내던 요청과 쿼리', { a: 'end' });
  assert.equal(f.lint().length, 1);
});

test('높이를 비우면 가장 아래 요소에 맞춘다', () => {
  const f = new Figure();
  f.rect(0, 10, 100, 30);
  f.t(0, 60, '둘째 줄까지\n센다', { s: 16, lh: 22 });
  assert.equal(f.h, 90);
});

test('정한 높이보다 아래에 그리면 잡는다', () => {
  const f = new Figure(50);
  f.rect(0, 10, 100, 80);
  assert.match(f.lint()[0], /잘린다/);
});

// build.mjs를 실제로 돌린다. Chrome 자리에 아무 일도 하지 않는 실행 파일을 두고 SVG가 생겼는지만 본다.
test('build는 설명 문장이 든 그림만 빼고 만들고 종료 코드 1로 끝난다', (t) => {
  const noop = ['/usr/bin/true', '/bin/true'].find((p) => fs.existsSync(p));
  if (!noop) return t.skip('true 실행 파일이 없다');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'case-figure-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const mod = path.join(dir, 'figures.mjs');
  const kit = pathToFileURL(path.join(here, 'figure_kit.mjs')).href;
  fs.writeFileSync(
    mod,
    `import { Figure } from ${JSON.stringify(kit)};
export const figures = {
  '캡션': () => new Figure().t(0, 20, ${JSON.stringify(pastCaptions[0])}),
  '정상': () => new Figure().t(0, 20, '단일 호출'),
};`,
  );
  const out = path.join(dir, 'out');
  const build = (...only) => spawnSync(process.execPath, [path.join(here, 'build.mjs'), mod, out, ...only], { env: { ...process.env, CHROME: noop }, encoding: 'utf-8' });

  const all = build();
  assert.equal(all.status, 1, all.stderr);
  assert.match(all.stderr, /캡션: 만들지 않았다/);
  assert.equal(fs.existsSync(path.join(out, '캡션.svg')), false);
  assert.equal(fs.existsSync(path.join(out, '정상.svg')), true);
  assert.equal(build('정상').status, 0);
});
