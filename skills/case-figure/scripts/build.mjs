// 실행: node build.mjs <figures.mjs> <출력 폴더> [이름 일부...]
// figures 모듈(export const figures = { 이름: () => Figure })의 그림을 <이름>.svg 와 <이름>.png(2배율)로 만든다.
// 문장형 설명이 들었거나 글이 그림 밖으로 나간 그림은 만들지 않고 종료 코드 1로 끝낸다.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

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

let failed = false;
for (const [name, make] of Object.entries(figures)) {
  if (only.length && !only.some((o) => name.includes(o))) continue;
  const fig = make();
  const problems = fig.lint();
  if (problems.length) {
    failed = true;
    console.error(`${name}: 만들지 않았다. 그리지 않은 사실을 말하는 문장은 마침표나 어미만 고치지 말고 본문으로 옮긴다. 도형의 이름이면 이름표 길이로 줄이고, 잘리는 글은 자리를 옮긴다`);
    problems.forEach((p) => console.error(`  - ${p}`));
    continue;
  }
  const svg = fig.svg();
  const w = fig.w + fig.pad * 2;
  const h = fig.h + fig.pad * 2;
  const htmlPath = path.join(out, `.${name}.html`);
  const pngPath = path.join(out, `${name}.png`);
  fs.writeFileSync(path.join(out, `${name}.svg`), svg);
  fs.writeFileSync(htmlPath, `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#fff}svg{display:block}</style>${svg}`);
  execFileSync(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=2', `--window-size=${w},${h}`, `--screenshot=${pngPath}`, 'file://' + encodeURI(htmlPath)], { stdio: 'ignore' });
  fs.unlinkSync(htmlPath);
  console.log(`${name}.png  ${w}x${h} @2x`);
}
process.exit(failed ? 1 : 0);
