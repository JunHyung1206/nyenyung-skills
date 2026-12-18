#!/usr/bin/env python3
"""스크린샷에서 무채색과 색상별 면적 비율을 잰다.

    python3 color_share.py home.png detail.png

픽셀을 셋으로 나눈다.
- 무채색: 채도가 거의 없거나 아주 어두운 픽셀
- 옅은 색: 회색에 색 기운이 섞인 픽셀 (베이지, 푸른 회색). 색상 구간별로 묶는다
- 색: 그 밖의 픽셀. 색상 구간별로 묶는다

이름은 색상(hue) 구간이지 주색·보조색 같은 역할이 아니다.
"""
import colorsys
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow가 필요합니다: python3 -m pip install pillow")

# (구간 시작 각도, 이름). 345도 이상은 다시 빨강이다.
HUES = [(0, "빨강"), (15, "주황"), (45, "노랑"), (70, "녹색"), (165, "청록"),
        (195, "파랑"), (255, "보라"), (290, "분홍"), (345, "빨강")]
GRAY_SATURATION = 0.03   # 이보다 채도가 낮으면 무채색
TINT_SATURATION = 0.15   # 이보다 채도가 낮으면 옅은 색
BLACK_VALUE = 0.10       # 이보다 어두우면 무채색(검정)


def hue_name(degrees):
    name = HUES[0][1]
    for start, label in HUES:
        if degrees >= start:
            name = label
    return name


def classify(r, g, b):
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if s < GRAY_SATURATION or v < BLACK_VALUE:
        return ("무채색", "")
    return ("옅은 색" if s < TINT_SATURATION else "색", hue_name(h * 360))


def share(path):
    image = Image.open(path).convert("RGB")
    image.thumbnail((400, 400))
    data = image.tobytes()
    counts = {}
    for i in range(0, len(data), 3):
        key = classify(data[i], data[i + 1], data[i + 2])
        counts[key] = counts.get(key, 0) + 1
    total = len(data) // 3
    return {key: count * 100 / total for key, count in counts.items()}


def listing(result, group):
    items = sorted(((name, value) for (kind, name), value in result.items() if kind == group),
                   key=lambda item: -item[1])
    return ", ".join(f"{name} {value:.1f}%" for name, value in items if value >= 0.3) or "없음"


def main(paths):
    if not paths:
        sys.exit(__doc__)
    for path in paths:
        result = share(path)
        gray = result.get(("무채색", ""), 0.0)
        print(f"{path}: 무채색 {gray:.1f}% | 색: {listing(result, '색')} | 옅은 색: {listing(result, '옅은 색')}")


if __name__ == "__main__":
    main(sys.argv[1:])
