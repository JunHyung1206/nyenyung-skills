"""볼트 노트용 SVG 다이어그램 생성기.

사용 예 (스펙 스크립트에서):

    import sys; sys.path.insert(0, "<이 파일이 있는 폴더>")
    from svg_diagram import Diagram

    d = Diagram(height=380)
    d.label(28, 28, "이전 · 5단계")
    d.box(28, 40, 156, 64, ["피그마에서", "디자인 확인"])
    d.arrow(188, 72, 210, 72)
    d.save("/path/to/attachments/주제 - 내용.svg")

미리보기:  python3 svg_diagram.py preview <svg> <출력 폴더>
"""
import os
import re
import subprocess
import sys
import tempfile

FONT = "'Pretendard','Apple SD Gothic Neo','Noto Sans KR',sans-serif"
WIDTH = 960
CONTENT_TOP = 28  # 첫 요소(label)를 둘 수 있는 y. 다이어그램에는 제목이 없다
INK, MUTED, GRAY = "#1f2328", "#57606a", "#8c959f"
TONES = {  # fill, stroke
    "plain": ("#ffffff", GRAY),
    "panel": ("#f6f8fa", GRAY),
    "accent": ("#e3f4f2", "#0b7a75"),
    "problem": ("#ffebe9", "#cf222e"),
}
LINE = {"muted": GRAY, "accent": "#0b7a75", "problem": "#cf222e"}
LABEL = {"muted": MUTED, "accent": "#0b7a75", "problem": "#cf222e", "ink": INK}


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text_width(s, size):
    """대략적인 글자 폭. 한글·기호는 size, 영문·숫자·공백은 0.6*size로 본다."""
    return sum(size * (0.6 if ord(c) < 0x2E80 else 1.0) for c in s)


class Diagram:
    def __init__(self, height):
        """제목·부제는 넣지 않는다. 설명은 노트 본문이 맡는다."""
        self.height = height
        self.parts = []

    def _text(self, x, y, s, size, weight, fill, anchor="start"):
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" xml:space="preserve">{_esc(s)}</text>')

    def label(self, x, y, s, tone="muted", size=15, anchor="start"):
        """구역 이름(예: '이전', '지금'). 설명 문장이 아니라 짧은 이름만 쓴다."""
        if text_width(s, size) > 300:
            raise ValueError(f"label은 짧은 이름만: {s}")
        self._text(x, y, s, size, 700, LABEL[tone], anchor)

    def box(self, x, y, w, h, lines, tone="plain", dashed=False, size=15):
        """첫 줄은 굵게, 둘째 줄부터는 회색. 줄은 최대 4개."""
        if not 1 <= len(lines) <= 4:
            raise ValueError("box 줄 수는 1~4개")
        if x < 0 or y < 0 or x + w > WIDTH or y + h > self.height:
            raise ValueError(f"box가 캔버스({WIDTH}x{self.height}) 밖으로 나감: {lines}")
        fill, stroke = TONES[tone]
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" '
                          f'stroke="{stroke}" stroke-width="1.6"{dash}/>')
        lh = size * 1.45
        if len(lines) * lh > h - 8:
            raise ValueError(f"box 높이 부족: {lines}")
        top = y + h / 2 - (len(lines) - 1) * lh / 2 + size * 0.35
        for i, s in enumerate(lines):
            sz = size if i == 0 else size - 1
            if text_width(s, sz) > w - 24:
                raise ValueError(f"box 폭 부족({w}px): {s}")
            self._text(round(x + w / 2, 2), round(top + i * lh, 2), s, sz, 700 if i == 0 else 400,
                       INK if i == 0 else MUTED, "middle")

    def arrow(self, x1, y1, x2, y2, tone="muted"):
        c = LINE[tone]
        self.parts.append(f'<path d="M{x1},{y1} L{x2},{y2}" fill="none" stroke="{c}" stroke-width="1.8" '
                          f'marker-end="url(#m-{tone})"/>')

    def curve(self, d, tone="problem", dashed=True):
        """SVG path d 문자열로 그리는 연결선(화살표 없음)."""
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.parts.append(f'<path d="{d}" fill="none" stroke="{LINE[tone]}" stroke-width="1.6"{dash}/>')

    def line(self, x1, y1, x2, y2, tone="muted", width=2):
        self.parts.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{LINE[tone]}" stroke-width="{width}"/>')

    def dot(self, cx, cy, r=6, tone="muted"):
        self.parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{LINE[tone]}"/>')

    def value(self, x, y, s, tone="ink", size=15, anchor="middle"):
        """축 눈금·연산 기호처럼 짧은 값 표기(예: '1초', '×'). 문장은 쓰지 않는다."""
        if len(s) > 14:
            raise ValueError(f"value는 짧은 값만: {s}")
        self._text(x, y, s, size, 700, LABEL[tone], anchor)

    def svg(self):
        defs = "".join(
            f'<marker id="m-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for k, c in LINE.items())
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{self.height}" '
                f'viewBox="0 0 {WIDTH} {self.height}"><defs>{defs}</defs>'
                f'<rect width="100%" height="100%" fill="#ffffff"/>' + "".join(self.parts) + "</svg>")

    def save(self, path, overwrite=False):
        if os.path.exists(path) and not overwrite:
            raise FileExistsError(f"이미 있는 파일: {path} (갱신이면 overwrite=True)")
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.svg())
        return path


def preview(svg_path, out_dir):
    """Quick Look 썸네일은 정사각형으로 잘리므로, 정사각형 viewBox로 감싼 사본을 렌더링한다."""
    src = open(svg_path, encoding="utf-8").read()
    m = re.search(r'width="(\d+)" height="(\d+)" viewBox="([-\d.]+) ([-\d.]+) [\d.]+ [\d.]+"', src)
    w, h, minx, miny = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)
    side = max(w, h)
    squared = re.sub(r'width="\d+" height="\d+" viewBox="[^"]*"',
                     f'width="{side}" height="{side}" viewBox="{minx} {miny} {side} {side}"', src, count=1)
    os.makedirs(out_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_svg = os.path.join(tmp, os.path.basename(svg_path))
        with open(tmp_svg, "w", encoding="utf-8") as f:
            f.write(squared)
        subprocess.run(["qlmanage", "-t", "-s", str(side), "-o", out_dir, tmp_svg],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    png = os.path.join(out_dir, os.path.basename(svg_path) + ".png")
    if not os.path.exists(png):
        raise RuntimeError("미리보기 PNG가 만들어지지 않았습니다")
    return png


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "preview":
        print(preview(sys.argv[2], sys.argv[3]))
    else:
        print("usage: python3 svg_diagram.py preview <svg> <out_dir>", file=sys.stderr)
        sys.exit(2)
