// 실행: node a4.mjs <출력 폴더> <이름> [이름...]
// build.mjs가 만든 <이름>.svg 를 A4 본문 폭(여백 15mm, 본문 10pt)에 놓은 미리보기 <출력 폴더>/A4-미리보기.png 를 만든다.
// 한 쪽에 들어가는 만큼만 보이므로 글자가 가장 빽빽한 그림 두세 장을 고른다.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const [outDir, ...names] = process.argv.slice(2);
if (!outDir || !names.length) {
  console.error('사용법: node a4.mjs <출력 폴더> <이름> [이름...]');
  process.exit(2);
}
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
if (!fs.existsSync(CHROME)) {
  console.error(`Chrome을 찾지 못했다: ${CHROME} (CHROME 환경 변수로 실행 파일 경로를 준다)`);
  process.exit(2);
}
const out = path.resolve(outDir);
const missing = names.filter((name) => !fs.existsSync(path.join(out, `${name}.svg`)));
if (missing.length) {
  console.error(`${out}에 없는 그림: ${missing.join(', ')} (build.mjs로 먼저 만든다)`);
  process.exit(2);
}
const svg = (name) => fs.readFileSync(path.join(out, `${name}.svg`), 'utf-8').replace(/ width="\d+" height="\d+"/, ' width="100%"');
const body = '본문 10pt 글자입니다. 그림 속 가장 작은 글자가 이 문장보다 조금 작은 정도로 읽히면 됩니다.';
const html = `<!doctype html><meta charset="utf-8"><style>
html,body{margin:0;background:#fff}
.page{width:794px;height:1123px;box-sizing:border-box;padding:57px;font-family:'Apple SD Gothic Neo',sans-serif;color:#1b1d21;overflow:hidden}
p{font-size:10pt;line-height:1.6;margin:0 0 8px}
svg{display:block;margin:6px 0 14px}
</style><div class="page">${names.map((name) => `<p>${body}</p>${svg(name)}`).join('')}</div>`;
const htmlPath = path.join(out, '.a4.html');
const pngPath = path.join(out, 'A4-미리보기.png');
fs.writeFileSync(htmlPath, html);
execFileSync(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=2', '--window-size=794,1123', `--screenshot=${pngPath}`, 'file://' + encodeURI(htmlPath)], { stdio: 'ignore' });
fs.unlinkSync(htmlPath);
console.log(pngPath);
