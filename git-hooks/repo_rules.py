#!/usr/bin/env python3
"""Commit title, branch name and PR base rules for the repositories listed in RULES.

git calls this through `dispatch` for commit-msg and pre-push, and the Claude hook `check_pr_rules.py` imports it to
check `gh pr create/edit` in repositories whose rules set `pr_base`. Repositories that are not listed are not checked.
"""

import re
import subprocess
import sys

TYPES = "feat|fix|docs|style|refactor|test|build|ci|chore"
SCOPE = r"(?:\([a-z0-9-]+(?:, ?[a-z0-9-]+)*\))?"

# Keys are GitHub `owner/name` in lower case.
RULES = {
    # CONTRIBUTING.md: `<type>(<scope>): <한글 요약> (#이슈번호)`, 요약은 `추가`·`수정`처럼 끝맺음 없이 쓴다.
    "woowacourse-teams/2026-toadzip": {
        "title": rf"(?:{TYPES}){SCOPE}: (?=.*[가-힣]).*[^다\s] \(#\d+\)",
        "title_format": "<type>(<scope>): <한글 요약> (#이슈번호), 요약은 '추가'·'수정'처럼 '~다'로 끝맺지 않는다",
        "branch": rf"(?:{TYPES})/\d+-[a-z0-9]+(?:-[a-z0-9]+)*",
        "branch_format": "<type>/<이슈번호>-<영문-kebab-case> (예: feat/12-kakao-login)",
        "pr_base": "develop",
        # 운영 배포는 develop에서 main으로 PR을 연다. 제목 규칙은 CONTRIBUTING에 없어 검사하지 않는다.
        "release": {"head": "develop", "base": "main"},
    },
    # README.md의 '브랜치와 병합'과 지금까지의 커밋 제목. PR 없이 작업 브랜치를 main에 합쳐 push하므로 PR 규칙이 없다.
    "junhyung1206/nyenyung-skills": {
        "title": rf"(?:{TYPES}){SCOPE}: .*[가-힣].*",
        "title_format": "<type>(<scope>): <한글 요약>",
        "branch": rf"main|(?:{TYPES})/[a-z0-9]+(?:-[a-z0-9]+)*",
        "branch_format": "main 또는 <type>/<영문-kebab-case 주제> (예: feat/repo-rule-hooks)",
    },
}

# Titles git or autosquash writes itself.
GENERATED_TITLES = ("Merge ", "Revert ", "fixup! ", "squash! ", "amend! ")
GITHUB_SLUG = re.compile(r"github\.com[:/]+([^/\s]+/[^/\s]+?)(?:\.git)?/?$", re.IGNORECASE)
ZERO_SHA = re.compile(r"0+")


def rules_for_slug(slug):
    return RULES.get(slug.lower()) if slug else None


def rules_for_url(url):
    match = GITHUB_SLUG.search(url or "")
    return rules_for_slug(match[1]) if match else None


def rules_for_dir(path=None):
    result = subprocess.run(["git", "remote", "get-url", "origin"], cwd=path, capture_output=True, text=True)
    return rules_for_url(result.stdout.strip()) if result.returncode == 0 else None


def title_error(rules, title):
    if title.startswith(GENERATED_TITLES) or re.fullmatch(rules["title"], title):
        return None
    return f"제목 형식이 다릅니다: {title!r}\n  형식: {rules['title_format']}"


def branch_error(rules, branch):
    if re.fullmatch(rules["branch"], branch):
        return None
    return f"브랜치 이름 형식이 다릅니다: {branch!r}\n  형식: {rules['branch_format']}"


def first_line(message):
    for line in message.splitlines():
        if line.strip() and not line.startswith("#"):
            return line.rstrip()
    return ""


def check_commit_msg(path):
    rules = rules_for_dir()
    if not rules:
        return None
    with open(path, encoding="utf-8") as file:
        title = first_line(file.read())
    error = title and title_error(rules, title)
    return error and "커밋 " + error


def check_pre_push(url, lines):
    rules = rules_for_url(url)
    if not rules:
        return None
    errors = []
    for line in lines:
        parts = line.split()
        if len(parts) != 4 or ZERO_SHA.fullmatch(parts[1]) or not parts[2].startswith("refs/heads/"):
            continue  # deleting a branch, pushing a tag, or a malformed line
        error = branch_error(rules, parts[2].removeprefix("refs/heads/"))
        if error:
            errors.append("push 대상 " + error)
    return "\n".join(errors) or None


def main(argv):
    if argv[:1] == ["commit-msg"] and len(argv) >= 2:
        error = check_commit_msg(argv[1])
    elif argv[:1] == ["pre-push"] and len(argv) >= 3:
        error = check_pre_push(argv[2], sys.stdin.read().splitlines())
    else:
        return 0
    if error:
        print(f"agent-harness 저장소 규칙: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
