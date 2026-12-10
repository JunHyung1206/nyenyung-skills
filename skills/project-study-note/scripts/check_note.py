#!/usr/bin/env python3
"""프로젝트 공부 노트 기계적 검증기.

오늘 실제로 발생한 실수를 자동으로 막는다:
- Obsidian Dataview 인라인 쿼리 충돌 (`= ...`)
- 긴 대시(`—`), 본문 나열용 가운뎃점(`·`), AI 번역투·보고서 표현
- YAML 속성, 본문 수평선(`---`), 별도 출처 줄, 번호 붙은 파일명·H1 제목
- 4줄 초과(280자 초과) 줄글 벽 문단
- 깨진 위키링크(`[[...]]`)와 누락된 임베드(`![[...]]`)
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

BANNED_PHRASES = (
    "실패 모드",
    "응답 신선도",
    "두 층으로",
    "낡은 결과",
    "는 데 있지 않고",
    "현상을 발견했다",
    "유지한 채",
    "별도로 남아",
    "있었던 상황이었다",
    "이 글에서 쓰인 곳:",
    "연결 지점:",
)

BANNED_PATTERNS = (
    (re.compile(r"(?:원인|문제)은 [^.\n]{1,30}에 있었다"), "빈 선언형 번역투 ('원인/문제는 ~에 있었다')"),
    (re.compile(r"배경은 [가-힣\d]+ 가지다"), "보고서 투 ('배경은 ~가지다')"),
    (re.compile(r"(?<![가-힣])(?:두|세|네)\s+(?:SQL|API|HTTP|DB|ID)(?![A-Za-z0-9_])"), "관형사+영문 약어 직역투 (예: '네 SQL' → 'SQL 4개')"),
)

MAX_PARAGRAPH_CHARS = 280


def _strip_links(line: str) -> str:
    """링크 대상 파일명·노트명 안의 `·`를 오탐하지 않도록 링크 내부를 비운다."""
    return re.sub(r"!?\[\[[^\]]+\]\]", " ", line)


def _collect_vault_index(vault_root: Path):
    md_names = set()
    all_files = set()
    for root, dirs, files in os.walk(vault_root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in files:
            all_files.add(fn)
            if fn.endswith(".md"):
                md_names.add(fn[:-3])
    return md_names, all_files


def check_file(path: Path, vault_root: Path | None = None, vault_index=None) -> list[str]:
    errors: list[str] = []
    name = path.name
    if re.match(r"^\d{2}\s+", name):
        errors.append(f"{path}: 파일명에 두 자리 번호 접두어가 있음 ({name})")

    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    if lines and lines[0].strip() == "---":
        errors.append(f"{path}:1: YAML 속성 블록 금지")
    if lines and re.match(r"^#\s+\d{2}\s+", lines[0]):
        errors.append(f"{path}:1: H1 제목에 번호 접두어 금지 ({lines[0]})")

    in_fence = False
    para_lines: list[tuple[int, str]] = []

    def flush_para():
        nonlocal para_lines
        if not para_lines:
            return
        start_no = para_lines[0][0]
        joined = " ".join(s for _, s in para_lines)
        if len(joined) > MAX_PARAGRAPH_CHARS:
            errors.append(
                f"{path}:{start_no}: 일반 문단이 너무 김 ({len(joined)}자 > {MAX_PARAGRAPH_CHARS}자, 불릿·번호로 분할 권장)"
            )
        para_lines = []

    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if stripped.startswith("```"):
            flush_para()
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        if stripped == "---":
            flush_para()
            errors.append(f"{path}:{lineno}: 본문 수평 구분선(---) 금지")
            continue

        if re.match(r"^(원문|출처)\s*:", stripped):
            errors.append(f"{path}:{lineno}: 별도 출처 줄 금지")

        # Dataview 인라인 쿼리 충돌: 백틱 1개로 감싼 인라인 코드가 `=`로 시작
        if re.search(r"(?<!`)`=[^`\n]+`", raw):
            errors.append(f"{path}:{lineno}: Obsidian Dataview 충돌(`=`로 시작하는 인라인 코드)")

        if "—" in raw:
            errors.append(f"{path}:{lineno}: 긴 대시(—) 금지")

        body_no_links = _strip_links(raw)
        if "·" in body_no_links:
            errors.append(f"{path}:{lineno}: 본문 가운뎃점(·) 금지 (쉼표나 조사로 교체)")

        for phrase in BANNED_PHRASES:
            if phrase in body_no_links:
                errors.append(f"{path}:{lineno}: 금지 표현 발견 ({phrase!r})")

        for pattern, label in BANNED_PATTERNS:
            m = pattern.search(body_no_links)
            if m:
                errors.append(f"{path}:{lineno}: {label} ({m.group(0)!r})")

        # 문단 길이 추적 (일반 산문 줄만 누적)
        is_structural = (
            not stripped
            or stripped.startswith(("#", "-", "*", ">", "|", "![["))
            or bool(re.match(r"^\d+\.\s+", stripped))
        )
        if is_structural:
            flush_para()
        else:
            para_lines.append((lineno, stripped))

    flush_para()

    if vault_root is not None:
        if vault_index is None:
            vault_index = _collect_vault_index(vault_root)
        md_names, all_files = vault_index
        # 코드 펜스 밖의 링크·임베드만 검사
        clean_lines = []
        fence = False
        for raw in lines:
            if raw.strip().startswith("```"):
                fence = not fence
                continue
            if not fence:
                clean_lines.append(raw)
        clean_text = "\n".join(clean_lines)

        for target in re.findall(r"!\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", clean_text):
            target_base = target.split("#", 1)[0].strip()
            if not target_base:
                continue
            attach = vault_root / "attachments" / target_base
            direct = vault_root / target_base
            if not attach.exists() and not direct.exists() and target_base not in all_files:
                errors.append(f"{path}: 누락된 임베드 ![[{target}]]")

        for target in re.findall(r"(?<!!)\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", clean_text):
            note_name = target.split("#", 1)[0].strip()
            if not note_name:
                continue
            if note_name.endswith(".md"):
                note_name = note_name[:-3]
            if note_name not in md_names:
                errors.append(f"{path}: 깨진 위키링크 [[{target}]]")

    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="프로젝트 공부 노트 기계적 검증")
    parser.add_argument("--vault", type=Path, default=None, help="Obsidian 볼트 루트 경로 (링크·임베드 검증용)")
    parser.add_argument("notes", nargs="+", type=Path, help="검사할 마크다운 노트 경로")
    args = parser.parse_args(argv)

    vault_index = _collect_vault_index(args.vault) if args.vault else None
    all_errors: list[str] = []
    for note in args.notes:
        if not note.exists():
            all_errors.append(f"{note}: 파일이 없음")
            continue
        all_errors.extend(check_file(note, args.vault, vault_index))

    if all_errors:
        for err in all_errors:
            print("FAIL:", err, file=sys.stderr)
        return 1

    print(f"OK: {len(args.notes)}개 노트 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
