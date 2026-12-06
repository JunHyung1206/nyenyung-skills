# 녀녕의 개발 스킬

실제 서비스를 개발하면서 Codex와 Claude Code에 자주 맡기는 일을 스킬로 정리했습니다. 작업을 시작할 때 에이전트와 목표를 맞추고, 구현한 뒤에는 원래 요청을 해결했는지와 테스트가 실제로 실패를 잡는지 확인합니다. 필요한 스킬부터 골라 쓸 수 있습니다.

## 설치

이 GitHub 비공개 저장소를 읽을 수 있도록 터미널에서 Git 인증을 먼저 설정하세요. 같은 에이전트에 여러 방식으로 설치하면 스킬이 중복되므로 아래에서 한 가지를 고르세요.

### Claude Code · 스킬 플러그인

```bash
claude plugin marketplace add JunHyung1206/nyenyung-skills
claude plugin install nyenyung-skills@nyenyung
```

새 세션에서 `/nyenyung-skills:task-framing`으로 첫 스킬을 써 보세요. 자동 업데이트는 `/plugin` → **Marketplaces** → **nyenyung** → **Enable auto-update**에서 켭니다. [Claude Code 업데이트 안내](https://code.claude.com/docs/en/plugins/host-marketplace#keep-users-up-to-date)

### Codex · 스킬 플러그인

```bash
codex plugin marketplace add JunHyung1206/nyenyung-skills
codex plugin add nyenyung-skills@nyenyung
```

새 세션에서 `$`를 입력하고 `nyenyung-skills:task-framing`을 선택하세요. 마켓플레이스와 설치된 스킬을 수동으로 갱신하려면 `codex plugin marketplace upgrade nyenyung`를 실행하세요.

### 프로젝트에 스킬 복사 · skills.sh

프로젝트에서 직접 고쳐 쓰거나 다른 에이전트에 설치할 때는 프로젝트 디렉터리에서 아래 명령을 실행하세요. Node.js가 필요하며, `-a <agent>`로 에이전트를 지정할 수 있습니다. 기존 스킬은 `npx skills@latest update`로 갱신하고, 새로 추가된 스킬은 설치 명령을 다시 실행해 고르세요. [skills.sh 명령 참고](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)

```bash
npx skills@latest add JunHyung1206/nyenyung-skills
```

### 전역 지침·리뷰어·훅까지 설치

플러그인과 skills.sh는 스킬을 설치합니다. 공통 작업 지침, Codex 실행 규칙, Claude 리뷰어와 훅, 전역 Git 훅, [Gemini 오케스트레이터 설정](#gemini가-claude-워커를-지휘하게-하기)을 함께 적용하려면 [전체 하네스 설치](#전체-하네스-설치와-관리)를 사용하세요.

## 이 하네스로 해결하는 문제

### 요청과 다른 구현

`task-framing`은 첫 수정 전에 목표, 현재 문제, 가장 작은 변경을 한 번 맞춥니다. 실행해서 확인할 수 있는 사실은 작은 실험으로 확인합니다. 예를 들어 예약을 취소하는 기능에서는 취소 이력을 보존할지, 취소한 자리를 언제 다시 열지에 따라 데이터와 API가 달라집니다. 이런 규칙은 `domain-model`로 구현 전에 확인합니다. [task-framing](skills/task-framing/SKILL.md) · [domain-model](skills/domain-model/SKILL.md)

### 실제 실패를 놓치는 테스트

전체 하네스의 `work-reviewer`는 원래 요청과 구현을 대조하고 테스트가 실제 동작을 검증하는지 읽습니다. 데이터 무결성, 권한, 결제처럼 잘못됐을 때 영향이 큰 변경은 `code-reviewer`가 별도로 diff를 봅니다. 테스트가 중요한 실패를 잡을지 읽어서 판단하기 어려우면, `fault-injection`으로 동작을 잠깐 깨뜨려 테스트가 실패하는지 확인합니다. [작업·리뷰 절차](AGENTS.md) · [리뷰 기준](review-standards.md) · [fault-injection](skills/fault-injection/SKILL.md)

### 작은 변경에 얽힌 여러 모듈

`complexity-review`는 한 가지 동작을 바꾸려고 여러 호출자가 같은 순서와 규칙을 알아야 하는 곳을 찾습니다. 예를 들어 상태 변경 때마다 호출자가 검증, 저장, 후속 처리를 같은 순서로 호출한다면 그 순서를 한 모듈 안에서 처리할 수 있는지 봅니다. 구조와 테스트가 함께 문제라면 동작을 지켜 줄 테스트부터 보강합니다. [complexity-review](skills/complexity-review/SKILL.md)

### 새 세션에서 누락되는 결정

`project-context`로 프로젝트 기록에 남긴 결정과 다음 할 일을 찾아 이어갑니다. 전체 하네스의 Claude 훅은 세션을 열 때 프로젝트의 결정과 교정을 불러옵니다. 같은 실수가 반복해 작업을 막을 때는 `workflow-improvement`로 지침, 스크립트, 자동 검사 가운데 어느 곳에서 잡을지 검토합니다. [project-context](skills/project-context/SKILL.md) · [workflow-improvement](skills/workflow-improvement/SKILL.md)

## 스킬 목록

| 하고 싶은 일 | 스킬 |
| --- | --- |
| 작업 목표·범위 맞추기, 도메인 규칙 정하기 | [task-framing](skills/task-framing/SKILL.md), [domain-model](skills/domain-model/SKILL.md) |
| 과설계 검토, 테스트의 결함 검출력 확인 | [complexity-review](skills/complexity-review/SKILL.md), [fault-injection](skills/fault-injection/SKILL.md) |
| 화면 구현과 UI·접근성 검토 | [frontend](skills/frontend/SKILL.md) |
| 프로젝트 맥락 복원, 반복 실수 줄이기, 하네스 지침 다듬기 | [project-context](skills/project-context/SKILL.md), [workflow-improvement](skills/workflow-improvement/SKILL.md), [harness-tuning](skills/harness-tuning/SKILL.md) |
| 경험과 결정 쓰기, 초독자 검토, 문장과 구조 퇴고 | [experience-writing](skills/experience-writing/SKILL.md), [fresh-read-review](skills/fresh-read-review/SKILL.md), [writing-tone](skills/writing-tone/SKILL.md) |
| 학습 노트 정리, 강의 노트 다듬기, 교재 함께 공부하기 | [note](skills/note/SKILL.md), [lecture-note-refine](skills/lecture-note-refine/SKILL.md), [study-coach](skills/study-coach/SKILL.md) |
| Obsidian 기록 찾기·저장, 노트용 그림 만들기 | [obsidian-recall](skills/obsidian-recall/SKILL.md), [obsidian-save](skills/obsidian-save/SKILL.md), [vault-diagram](skills/vault-diagram/SKILL.md) |
| 문서에 넣을 사례 그림 만들기 | [case-figure](skills/case-figure/SKILL.md) |
| toadzip 공고 PDF 보정, 브랜치와 PR 규칙 적용 | [toadzip-pdf-correction](skills/toadzip-pdf-correction/SKILL.md), [toadzip-pr-flow](skills/toadzip-pr-flow/SKILL.md) |

## 전체 하네스 설치와 관리

`git`, `bash`, `python3`가 필요합니다. Claude 훅은 `~/source/agent-harness`에서 실행 파일을 찾습니다.

```bash
git clone --branch main https://github.com/JunHyung1206/nyenyung-skills.git ~/source/agent-harness
cd ~/source/agent-harness
./install.sh
./link.sh --check
```

`install.sh`는 공통 Claude 설정을 기기에 병합한 뒤 심볼릭 링크와 전역 Git 훅 경로(`core.hooksPath`)를 설정합니다. 설정 JSON을 읽을 수 없으면 링크를 만들기 전에 중단합니다. 링크 대상에 내용이 다른 일반 파일이 있거나 전역 Git 훅 경로가 이미 다르게 설정돼 있으면, 해당 항목을 보존하고 건너뛴 내용을 출력한 뒤 종료 코드 `1`을 반환합니다. [Claude 설정 병합과 복구](claude/README.md)

- 설치 경로의 `main`에서 `git pull --ff-only && ./install.sh`로 최신 하네스를 적용합니다. 현재 체크아웃을 다시 적용하려면 `./install.sh`를 실행합니다.
- 스킬 문구의 변경은 이미 연결된 파일에 바로 반영됩니다. 스킬이나 Claude 서브에이전트를 추가·삭제했거나 링크가 끊겼다면 `./link.sh`를 실행합니다. 연결 상태만 확인하려면 `./link.sh --check`를 씁니다.
- Codex에서 명령을 항상 허용하면 `codex/rules/default.rules`가 바뀔 수 있습니다. 커밋 전에 `git diff`에서 확인합니다.

## Gemini가 Claude 워커를 지휘하게 하기

사람은 Gemini(Antigravity) 하나와만 대화하고, 코드 구현·다각도 리뷰·페르소나 위임은 Gemini가 로컬 `claude` CLI(`--model opus`) 워커를 띄워 처리합니다. Antigravity 내장 `swarm`·`invoke_subagent`(브라우저 조작용 `browser` 제외) 대신 로컬 `claude`를 쓰도록 `gemini/GEMINI.md`와 스킬에 고정했습니다.

- 전체 하네스 설치가 `~/.gemini/GEMINI.md`와 전역 스킬(`~/.gemini/skills/opus-worker`, Antigravity용 `~/.gemini/config/skills/opus-worker`)을 연결합니다. `~/.gemini/GEMINI.md`에 이미 다른 내용이 있으면 `link.sh`가 건너뛰므로 [`gemini/GEMINI.md`](gemini/GEMINI.md)의 내용을 직접 합칩니다.
- Gemini는 [opus-worker 스킬](gemini/skills/opus-worker/SKILL.md)의 절차대로 [`worker`](gemini/skills/opus-worker/scripts/worker)를 호출합니다. 코드 수정은 `worker new`(git 워크트리 격리), 파일 수정 없는 리뷰·분석·페르소나 병렬 실행은 `worker run`(읽기 전용, git 밖에서도 동작)을 씁니다. Antigravity처럼 샌드박스가 있는 도구에서는 `worker`가 네트워크(`claude`)와 `~/.orchestra/`에 접근하므로 샌드박스 밖에서 실행하거나 허용 목록에 넣습니다.
- 워커는 `claude -p --model opus`로 뜨는 Claude Code 세션입니다. 결과 검증은 오케스트레이터가 맡으므로 `AGENT_HARNESS_WORKER=1`로 Stop 리뷰 훅(`require_review.py`)과 내부 리뷰어 호출을 생략합니다. 워커에게 허용하는 셸 명령은 `worker`의 `ALLOW`·`READ_ALLOW`에 적습니다.
- 워커의 브리핑, 세션 ID, 회차별 보고서, 워크트리는 `~/.orchestra/<저장소 또는 폴더>/<이름>/`에 남습니다.

## 브랜치와 PR

설치 경로의 `main`을 여러 세션이 함께 읽습니다. 변경은 별도 worktree의 작업 브랜치에서 시작하고 `main`을 대상으로 PR을 엽니다. Claude의 [설치 경로 보호 훅](claude/hooks/guard_install_path.py)이 설치 경로에서 직접 고치는 작업을 막습니다. 브랜치 이름은 `feat/<주제>`, `fix/<주제>`, `refactor/<주제>`, `docs/<주제>`처럼 짓습니다.

전역 Git 훅이 [저장소별 규칙](git-hooks/repo_rules.py)으로 커밋 제목(`<type>(<scope>): <한글 요약>`)과 push하는 브랜치 이름을 검사하고, Claude 훅이 PR 대상 브랜치 `main`과 PR 제목을 검사합니다. 다른 저장소의 규칙도 이 파일의 `RULES`에 추가합니다.

PR에는 변경한 계기, 선택한 규칙과 적용 범위, 검증 결과를 적습니다. 작성에 관여하지 않은 리뷰어가 결정과 근거를 검토하고, 병합은 저장소 소유자가 결정합니다. 에이전트가 원격으로 push할 때는 해당 작업에 대한 사용자 승인을 먼저 받습니다. [PR 양식](.github/pull_request_template.md)

## 상세 문서

- [Claude 설정과 훅](claude/README.md)
- [행동 평가 실행과 결과 판정](evals/README.md)
- [작업과 리뷰 절차](AGENTS.md) · [코드 리뷰 기준](review-standards.md) · [글 검수 절차](claude/agents/writing-reviewer.md)
