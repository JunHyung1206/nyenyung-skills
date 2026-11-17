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

`install.sh`는 현재 브랜치에서 `git pull --ff-only`를 실행한 뒤 링크를 만들고, 전역 Git 훅 경로(`core.hooksPath`)를 설정하고, 기기의 Claude `settings.json`에 공통 설정을 합친다. 기존 파일의 내용이나 전역 훅 경로가 다르면 해당 항목을 보존하고, 무엇을 건너뛰었는지 출력한 뒤 종료 코드 `1`을 반환한다.

## 설치 후 수정과 업데이트

- 이미 연결된 스킬의 문구는 `skills/<name>/SKILL.md`에서 수정한다. 설치된 링크가 그 파일을 가리킨다.
- 스킬이나 Claude 서브에이전트를 추가·삭제했거나 링크가 끊겼다면 설치 경로에서 `./link.sh`를 실행한다. 연결 상태만 확인하려면 `./link.sh --check`를 실행한다.
- 다른 기기에 최신 하네스를 적용하거나 공통 Claude 설정을 반영하려면 설치 경로의 `main`에서 `./install.sh`를 실행한다. 설정을 바꿨다면 기기의 `settings.json`도 확인한다. [Claude 설정 병합과 복구](claude/README.md)

Codex에서 명령을 항상 허용하면 `codex/rules/default.rules`가 바뀔 수 있다. 커밋 전에 `git diff`에서 확인한다.

## 브랜치와 PR

설치 경로는 `main`에 둔다. 지침·스킬의 판단 기준이나 훅·설치 동작을 바꿀 때는 별도 worktree의 작업 브랜치에서 수정한 뒤 `main`으로 PR을 연다. 브랜치 이름은 `feat/<주제>`, `fix/<주제>`, `refactor/<주제>`, `docs/<주제>`처럼 짓는다. 오탈자나 링크 수정은 `main`에 직접 커밋해도 된다.

PR에는 변경한 계기, 선택한 규칙과 적용 범위, 검증 결과를 적는다. 작성에 관여하지 않은 리뷰어가 결정과 근거를 검토하고, 병합은 저장소 소유자가 결정한다. 에이전트의 원격 push는 해당 작업에 대한 사용자 승인을 먼저 받는다. [PR 양식](.github/pull_request_template.md)

## 상세 문서

- [Claude 설정과 훅](claude/README.md)
- [행동 평가 실행과 결과 판정](evals/README.md)
- [작업과 리뷰 절차](AGENTS.md) · [코드 리뷰 기준](review-standards.md) · [글 검수 절차](claude/agents/writing-reviewer.md)
