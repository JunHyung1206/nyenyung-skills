#!/usr/bin/env python3
"""글자색과 배경색의 명암비(WCAG 2.1)를 잰다.

    python3 contrast.py 767676 FFFFFF
    python3 contrast.py 767676 F7F7F7 111111 FFDC2E

색은 6자리 hex로, 글자색과 배경색을 한 쌍씩 준다.
보통 크기 글자는 4.5:1 이상, 큰 글자(24px 이상, 굵으면 18.66px 이상)는 3:1 이상이 통과다.
"""
import sys


def luminance(hex_color):
    value = hex_color.lstrip("#")
    try:
        if len(value) != 6:
            raise ValueError
        channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        sys.exit(f"6자리 hex가 아닙니다: {hex_color}")
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ratio(first, second):
    lighter, darker = sorted([luminance(first), luminance(second)], reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def verdict(value):
    if value >= 4.5:
        return "통과"
    if value >= 3:
        return "큰 글자만 통과"
    return "실패"


def main(colors):
    if not colors or len(colors) % 2:
        sys.exit(__doc__)
    for text, background in zip(colors[::2], colors[1::2]):
        value = ratio(text, background)
        # 올림으로 통과처럼 보이지 않게 소수 둘째 자리에서 버린다.
        print(f"{text} / {background}: {int(value * 100) / 100:.2f}:1 {verdict(value)}")


if __name__ == "__main__":
    main(sys.argv[1:])
