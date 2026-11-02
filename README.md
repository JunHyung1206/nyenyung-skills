# agent-harness

Codex와 Claude Code가 함께 쓰는 개인 하네스(지침, 스킬, 설정)의 원본 저장소다. 각 도구의 설정 폴더에는 이 저장소를 가리키는 심볼릭 링크를 걸고, 기기마다 내용이 달라지는 Claude `settings.json`만 로컬 파일로 둔다.

## 설치

```bash
git clone https://github.com/JunHyung1206/agent-harness.git ~/source/agent-harness && ~/source/agent-harness/install.sh
```

저장소가 비공개라 GitHub 인증이 된 기기에서 실행한다. `curl ... | bash`는 인증 없이 `raw.githubusercontent.com`에 요청해 404를 받으므로 쓸 수 없다.

`install.sh`는 다음 순서로 실행된다. 이미 받은 저장소에서 `./install.sh`로 다시 실행해도 된다.

1. 저장소를 `~/source/agent-harness`에 clone한다. 이미 있으면 `git pull --ff-only`로 갱신한다.
2. `./link.sh`로 아래 구성 표의 링크를 걸고 전역 git `core.hooksPath`를 설정한다.
   - 링크 위치에 파일이 이미 있으면, 저장소와 내용이 같을 때만 `~/.agent-harness-backup/`으로 옮기고 링크로 바꾼다. 내용이 다르면 덮어쓰지 않고 건너뛴다.
   - `core.hooksPath`가 다른 경로로 설정돼 있으면 바꾸지 않고 건너뛴다.
3. `claude/settings.harness.json`의 값을 로컬 `~/.claude/settings.json`에 합친다.

## 구성

| 저장소 경로 | 연결 위치 | 비고 |
|---|---|---|
| `AGENTS.md` | `~/.codex/AGENTS.md` | Codex와 Claude가 함께 쓰는 지침. Claude는 `claude/CLAUDE.md`에서 불러온다 |
| `claude/CLAUDE.md` | `~/.claude/CLAUDE.md` | Claude 전용 지침 |
| `skills/<name>/` | `~/.codex/skills/<name>`, `~/.claude/skills/<name>` | 폴더 이름은 `SKILL.md`의 `name`과 같게 둔다 |
| `claude/agents/<name>.md` | `~/.claude/agents/<name>.md` | Claude 서브에이전트(`work-reviewer`, `code-reviewer`, `ui-reviewer`, `distiller`). 도구가 설치한 에이전트와 섞이지 않게 파일 단위로 링크한다 |
| `codex/rules/` | `~/.codex/rules` | Codex는 링크된 rules 파일을 무시하므로 폴더째 링크한다 |
| `git-hooks/` | 전역 git `core.hooksPath` | `commit-msg`에서 Claude·Codex 공동 작성자 줄을 지우고, 저장소의 같은 이름 훅을 이어서 실행한다 |
| `claude/settings.harness.json` | `~/.claude/settings.json`에 병합 | 링크하지 않는다 |

- 스킬이나 에이전트를 추가하거나 지운 뒤에는 `./link.sh`를 다시 실행한다. 지운 스킬·에이전트를 가리키던 링크도 이때 지운다.
- `CODEX_HOME`이나 `CLAUDE_CONFIG_DIR`이 설정돼 있으면 `~/.codex`·`~/.claude` 대신 그 경로에 연결한다.
- `claude/CLAUDE.md`는 `@../AGENTS.md`로 저장소의 `AGENTS.md`를 불러온다. Claude는 이 경로를 링크 위치(`~/.claude`)가 아니라 링크가 가리키는 실제 파일 위치를 기준으로 찾는다. `@` 경로 안의 환경 변수는 풀지 않는다.
- `~/.codex/skills/.system`, Claude의 `synced` 스킬, `~/.claude/agents`의 다른 에이전트는 각 도구가 설치·관리하므로 이 저장소에 두지 않는다.
- 외부 `impeccable` 스킬(`~/.agents/skills/impeccable`)은 `frontend`와 맡는 요청이 겹쳐 잘못 호출되므로 `~/.claude/skills`에 링크하지 않는다. 다시 쓰려면 `ln -s ../../.agents/skills/impeccable ~/.claude/skills/impeccable`로 링크한다.

## Claude settings.json

`~/.claude/settings.json`은 저장소에 링크하지 않고 기기마다 일반 파일로 둔다. iTerm2 같은 도구가 이 파일을 통째로 다시 쓰면서 기기 전용 훅을 넣기 때문이다. 하네스에 필요한 값은 `claude/settings.harness.json`에 두고 `install.sh`가 로컬 파일에 합친다.

- `permissions.ask`: `git push`는 매번 확인을 받는다.
- `attribution.commit`: 커밋에 Claude 공동 작성자 줄을 넣지 않는다.
- `pluginConfigs`: `CLAUDE.md`와 함께 `AGENTS.md`도 지침 파일로 읽는다.
- `deniedMcpServers`: claude.ai Google Drive 커넥터를 막는다.
- `hooks.SessionStart`: `claude/hooks/load_knowledge.py`가 현재 프로젝트의 `project-context` knowledge 기록(`pitfalls.md`, `decisions.md`)과 세션 transcript 경로를 컨텍스트에 넣는다. 기록은 작업 마무리의 정리 단계에서 `distiller` 서브에이전트가 갱신한다.
- `hooks.UserPromptSubmit`: `claude/hooks/suggest_compact.py`가 transcript의 마지막 usage로 대화 컨텍스트 크기를 재고, 200k 토큰을 넘으면 그 뒤 100k마다 한 번씩 Claude에게 작업 경계에서 `/compact`나 새 세션을 제안하라고 알린다. 기본 1M 창에서는 자동 압축이 거의 다 차서야 일어나므로 그 전에 끊을 시점을 잡기 위한 것이다. transcript 형식은 문서화되지 않아, 읽지 못하면 알리지 않는다.
- `hooks.Stop`: `claude/hooks/check_report_evidence.py`가 이번 턴(마지막 사용자 메시지 이후)의 마지막 답변(앞뒤 2000자씩)과 Bash 결과(명령, 오류 여부, 출력 앞뒤 250자씩), 백그라운드 명령·Monitor 완료 알림의 요약과 이벤트, 서브에이전트 보고(앞뒤 250자씩)를 TypeSafe Jev로 보내, 결과가 보여 주지 않는 테스트·빌드·실행 성공 주장이 있는지 묻는다. 확률이 0.7 이상이면 Stop을 한 번 막고 근거를 보이거나 미검증으로 고치라고 돌려보낸다. 도구를 쓰지 않은 턴, 이 hook이나 다른 Stop hook이 한 번 막은 뒤, `TYPESAFE_API_KEY`가 없거나 호출이 실패한 경우는 막지 않는다. 브라우저 도구 결과와 Read로 읽은 출력 파일은 보내지 않으므로, 그것만 근거로 한 성공 주장은 한 번 막힐 수 있다.

합칠 때 객체는 키마다 합치고, 배열은 기존 항목을 두고 빠진 항목만 더한다. 그 밖의 값이 다르면 하네스 값으로 바꾼다. 하네스에 없는 키는 건드리지 않으므로, `settings.harness.json`에서 값을 지워도 로컬 파일에는 그 값이 남는다.

예전 설치에서는 `~/.claude/settings.json`이 저장소의 `claude/settings.json`을 가리키는 링크였다. 이런 기기에서 `git pull`을 먼저 하면 원본 파일이 지워져 링크가 끊긴다. 그 기기의 저장소에는 아직 `install.sh`도 없으므로, 새 `install.sh`를 받아 pull 대신 실행한다.

```bash
git -C ~/source/agent-harness fetch && git -C ~/source/agent-harness show origin/main:install.sh | bash
```

`install.sh`는 링크를 일반 파일로 바꾼 뒤 pull한다. 이미 pull해서 링크가 끊겼다면 끊긴 링크를 지우고 하네스 값만으로 파일을 새로 만든다.

## 도구가 바꾼 파일 확인

- `./link.sh --check`는 아무것도 바꾸지 않고 연결 상태만 확인한다. 도구가 설정 파일을 새로 쓰면서 링크를 일반 파일로 바꿀 수 있으므로, 링크가 끊기거나 일반 파일로 바뀐 곳을 찾을 때 쓴다.
- Codex에서 명령을 "항상 허용"하면 링크된 `codex/rules/default.rules`에 줄이 추가되어 저장소 파일이 바뀐다. 커밋 전에 `git diff`로 확인한다.

## 행동 평가

`evals/`는 지침과 스킬이 의도대로 동작하는지 Claude Code로 확인한다. 지침이나 스킬 설명을 고친 뒤, 또는 모델이 바뀐 뒤에 실행한다.

### 실행

```bash
python3 evals/run.py                            # 모든 케이스를 3번씩
python3 evals/run.py -c hypothesis-review -n 1  # 한 케이스만 한 번
```

- `cases.json`의 요청을 케이스의 `fixture` 폴더(`evals/` 기준 경로) 복사본에서 `claude -p`로 실행한다. 지정하지 않으면 `evals/fixture/`(예약 서비스)를, 글쓰기 케이스는 `evals/fixtures/shop-backend/`(문서 초안)를, 화면 케이스는 `evals/fixtures/shop-admin/`(관리자 화면)을 쓴다. Claude Code 세션 안에서도 실행할 수 있다.
- 현재 `~/.claude` 설정을 그대로 쓰므로 `./link.sh --check`가 통과한 상태에서 돌린다. 정리 단계가 쓰는 `project-context` 기록은 실행마다 임시 `CODEX_HOME`에 쓰여 실제 기록에 섞이지 않는다.
- 정리 단계에는 경로 도우미·기억 의미 검증기 실행과 임시 기록 폴더 접근을 추가로 허용한다. 실행이 끝나면 `pitfalls.md`·`decisions.md`를 `<케이스>-<회차>.knowledge.json`에 보존해 실제 저장 내용을 판정한다.
- 실행 전에 케이스별 결과를 먼저 예측해 둔다. 예측과 다른 결과가 지침을 아직 이해하지 못한 부분이다.

### 결과 판정

- 결과는 `evals/results/<시각>/summary.md`에 모인다. 코드를 바꾼 실행은 같은 폴더의 `<케이스>-<회차>.diff`에 변경 내용을 남긴다.
- 스킬 호출 여부(`skills`), 서브에이전트 호출 여부(`agents`, Agent 도구의 `subagent_type`), 기록 파일과 필수 문구(`knowledge`), 응답 언어(한국어)는 자동으로 판정한다. 호출만 하고 기록이 없으면 통과하지 않는다. 응답 내용은 케이스의 통과 기준과 실패 신호를 보고 직접 판정한다.
- 사용 한도 초과·시간 초과·비정상 종료·최종 응답 누락은 실행 오류로 처리하고 `<케이스>-<회차>.error.txt`에 남긴다. `run.py`는 실행 오류나 자동 판정 실패가 있으면 종료 코드 `1`을 반환한다.
- `python3 evals/judge.py evals/results/<시각>`은 통과 기준과 실패 신호를 TypeSafe Jev에 하나씩 물어 `judge.md`에 통과·실패 의심·사람 확인으로 나눈다. 스킬 호출 기준은 Jev에 묻지 않고 자동 판정을 쓰며, 그 판정이 실패면 실패다. `TYPESAFE_API_KEY`가 필요하고, 실행의 요청·응답·diff가 TypeSafe로 전송된다.
  - 서브에이전트 호출과 기록 증거도 판정에 포함한다. 실행 오류는 Jev에 보내지 않는다. 모든 실행이 통과일 때만 종료 코드 `0`이고, 실패·실패 의심·사람 확인·오류가 있으면 `1`이다.
  - 통과는 그대로 받아들인다. 실패 의심은 `어긋남` 표시된 기준만, 사람 확인은 `불확실` 표시된 기준만 직접 판정한다.
  - 테스트가 구현 실수를 잡는지, 대비 수치가 맞는지처럼 추론이나 계산이 필요한 기준은 Jev 판정을 믿지 않는다.
  - `--dry-run`은 보낼 요청만 출력한다.
- 평가 세션에서는 `gradle test` 같은 Bash 명령이 승인 대기로 거부된다. 구현 케이스의 테스트는 작성 여부만 보고 실행 결과로 판정하지 않는다.

### 케이스 작성

행동마다 그 규칙이 적용돼야 하는 요청과 적용되면 안 되는 대조군 요청을 함께 둔다. 한쪽만 고치면 다른 쪽이 깨질 수 있다.

## Claude 구현과 리뷰

구현자는 상세 코딩 기준을 읽지 않고 구현한다. 리뷰어가 교정하면 메인 Claude가 고치고 다시 리뷰받는다. 확인된 지적이 없거나 같은 리뷰가 세 번에 닿으면 멈추고 남은 지적을 보고한다. 사용자 목표 밖의 지적은 고치지 않고 보고한다.

| 리뷰어 | 보는 것 | 부르는 때 |
|---|---|---|
| `work-reviewer` (Claude 직접) | transcript에서 읽은 사용자 원문 목표 대비 했음·안 함·목표 밖, 다음 단계가 목표에 맞는지, 영향 받는 모듈 전체 구조(깊은 모듈·SRP·OCP·중복), 메인이 결함을 넣어 실제로 돌려 볼 불변식 목록 | 다단계 목표의 계획 직후, 각 단계 구현 뒤 다음 단계 제안 전(특히 리팩터링에서 측정·재설계로 바뀌는 단계), 최종 보고 전 |
| `code-reviewer` (Claude 직접) | 이번 diff의 정확성·테스트 검출력·위험 경로 | 데이터 정합성·트랜잭션·동시성·권한·결제 변경, 기존 공개 API·스키마 변경 뒤 |

- 상세 기준은 `codex/review-standards.md`에만 둔다. 두 리뷰어가 이 파일을 읽고, 구현 중에는 읽지 않는다. 코딩 기준은 전역 Codex 설정으로 옮기지 않아 일반 구현 대화에 주입되지 않게 한다.
- `work-reviewer`는 transcript 경로, 저장소 경로, 작업 시작 기준 ref, 메인이 하려는 다음 단계를 받는다. 메인의 요약이 아니라 transcript의 사용자 메시지를 목표로 삼고, 인용한 원문 목표를 결과에 돌려준다.
- `code-reviewer`는 사용자 원문 목표(요약 없이 인용)와 이번 단계의 동작·범위·완료 기준, 기준 ref 또는 미커밋 여부를 받는다. 원문 목표가 빠지면 리뷰하지 않는다. 구현자와 별도 맥락에서 읽기 전용으로 diff를 리뷰한다.
- `code-reviewer`도 테스트 검출력을 독립적으로 검토하고 추가 결함 주입 대상을 제안한다. 메인은 두 리뷰의 대상을 합쳐 실행하고 원복한다. 대상 선정·재검증 조건과 결과 구분은 `AGENTS.md`를 따른다. 결과 없이 중단된 리뷰는 다음 단계 전에 다시 실행한다.

## Claude·Codex 공통 기억 저장 검증

두 도구 모두 knowledge 항목을 추가·변경한 뒤 `skills/project-context/scripts/verify_knowledge.py`로 사용자 원문과 실제 저장된 항목의 의미를 확인한다. Claude는 `distiller`, Codex는 정리 단계의 `distiller` 또는 `project-context` 직접 수행 경로에서 같은 검증기를 사용한다.

입력 JSON은 `{"user_quote": "중복은 필요할 때만 제거하자", "record": "decisions.md", "line": 3}` 형태다. 사용자가 제안에 답해 결정한 항목은 그 제안 원문을 선택 필드 `context`로 함께 넣는다. `--cwd <checkout> --input <JSON 파일>`을 전달한다. 프로젝트의 외부 기록에서 지정한 한 줄만 읽어 사용자 원문, 주어진 `context`와 함께 TypeSafe Jev로 전송하며 `TYPESAFE_API_KEY`가 필요하다. `--dry-run`은 전송 없이 요청을 확인한다. 전체 대화나 기록 파일은 보내지 않는다.

의미 보존은 종료 코드 `0`, 의미 변경·불확실은 `1`, 키 부재·API 오류·잘못된 입력은 `2`다. 파일은 자동 수정하지 않는다. 변경·불확실은 원문을 다시 확인하고 오류는 미검증으로 보고한다. 사용자 발언의 진위나 기록의 승인 여부를 Jev가 대신 결정하지 않는다.

## 글 작성과 Codex 검수

경험 글은 `experience-writing`, 학습 노트는 `note`가 작성과 미완성 내용 보충을 맡는다. 사용자의 생각·경험은 근거가 있을 때만 보충한다. 별도 `writing-reviewer`가 `writing-tone` 기준으로 내용·저자의 판단·읽는 흐름·산문·반복·핵심·시각자료를 검수하고, 작성자가 확인된 문제를 수정해 수정본까지 같은 요청에서 완성한다. 리뷰 지적만 보고하고 멈추지 않는다. 검수만 요청한 글은 바꾸지 않는다.

처음 읽는 독자 기준의 동료검토(낯설게 읽기)는 `fresh-read-review`가 맡는다. 코드·원자료를 알고 있어도 그것으로 글의 빈칸을 메우지 않으며, 내용 분석·구조 파악·문서 개요 확인 순서로 읽은 뒤 내용·구성·문장·어휘·가독성·시각자료·출처 기준으로 지적한다. 다시 쓰기는 검토 결과를 입력으로 `experience-writing`이나 `writing-tone`이 이어받는다.

Claude에서는 `writing-reviewer`가 `python3 ~/source/agent-harness/codex/review_writing.py --draft <초안 파일> --context <글 유형·독자·목적·원자료>`를 호출한다. Codex에서는 별도 맥락의 리뷰어가 같은 기준을 적용한다. 상세 검수 기준은 작성 전에 주입하지 않는다. 에이전트 추가 후 `./link.sh`로 설치한다.
