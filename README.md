# agent-harness

Codex와 Claude Code에서 쓰는 개인 하네스다. 공통 지침은 `AGENTS.md`, 스킬은 `skills/`에서 수정한다. 설치하면 두 도구가 심볼릭 링크를 통해 이 저장소의 파일을 읽는다.

## 설치

GitHub에서 이 비공개 저장소를 읽을 수 있도록 인증하고 `git`, `bash`, `python3`를 준비한다. Claude 훅이 실행 파일을 찾는 경로는 `~/source/agent-harness`다.

```bash
git clone --branch main https://github.com/JunHyung1206/agent-harness.git ~/source/agent-harness
cd ~/source/agent-harness
./install.sh
./link.sh --check
```

`install.sh`는 현재 체크아웃의 공통 Claude 설정을 기기에 적용한 뒤 링크와 전역 Git 훅 경로(`core.hooksPath`)를 설정한다. 설정 JSON을 읽을 수 없으면 링크를 만들기 전에 중단한다. 기존 파일의 내용이나 전역 훅 경로가 다르면 해당 항목을 보존하고, 무엇을 건너뛰었는지 출력한 뒤 종료 코드 `1`을 반환한다.

## 설치 후 수정과 업데이트

- 이미 연결된 스킬의 문구는 worktree의 `skills/<name>/SKILL.md`에서 고친다. 병합 뒤 설치 경로에서 `git pull --ff-only`를 실행하면 설치된 링크가 가리키는 파일에 반영된다.
- 스킬이나 Claude 서브에이전트를 추가·삭제했거나 링크가 끊겼다면 설치 경로에서 `./link.sh`를 실행한다. 연결 상태만 확인하려면 `./link.sh --check`를 실행한다.
- 최신 하네스를 적용하려면 설치 경로의 `main`에서 `git pull --ff-only && ./install.sh`를 실행한다. 현재 체크아웃을 다시 적용하려면 `./install.sh`를 실행한다. [Claude 설정 병합과 복구](claude/README.md)

Codex에서 명령을 항상 허용하면 `codex/rules/default.rules`가 바뀔 수 있다. 커밋 전에 `git diff`에서 확인한다.

## 브랜치와 PR

설치 경로는 `main`에 두고 그 안에서 고치지 않는다. 모든 세션이 설치 경로의 훅과 스킬을 쓰므로, 설치 경로에서 브랜치를 바꾸거나 파일을 고치면 실행 중인 다른 세션의 하네스가 함께 바뀌고 서로의 미커밋 편집을 덮어쓸 수 있다. 오탈자 수정을 포함해 모든 변경은 별도 worktree의 작업 브랜치에서 고친 뒤 `main`으로 PR을 연다. Claude에서는 [`guard_install_path.py`](claude/hooks/guard_install_path.py) 훅이 이를 막는다. 브랜치 이름은 `feat/<주제>`, `fix/<주제>`, `refactor/<주제>`, `docs/<주제>`처럼 짓는다.

PR에는 변경한 계기, 선택한 규칙과 적용 범위, 검증 결과를 적는다. 작성에 관여하지 않은 리뷰어가 결정과 근거를 검토하고, 병합은 저장소 소유자가 결정한다. 에이전트의 원격 push는 해당 작업에 대한 사용자 승인을 먼저 받는다. [PR 양식](.github/pull_request_template.md)

## 상세 문서

- [Claude 설정과 훅](claude/README.md)
- [행동 평가 실행과 결과 판정](evals/README.md)
- [작업과 리뷰 절차](AGENTS.md) · [코드 리뷰 기준](review-standards.md) · [글 검수 절차](claude/agents/writing-reviewer.md)
