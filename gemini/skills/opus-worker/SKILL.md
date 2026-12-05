---
name: opus-worker
description: 로컬 `claude` CLI(`--model opus`) 워커에게 작업을 맡기고 결과를 검증한다. git 워크트리에서 하는 코드 구현·리팩터링(`worker new`)과 읽기 전용 리뷰·분석·페르소나 병렬 실행(`worker run`)을 다룬다. 사용자가 서브에이전트·워커·스웜·페르소나·다른 에이전트 위임, 병렬 구현, 다각도 리뷰를 요청할 때 쓴다. 이런 위임은 원격 쿼터 429로 실패하는 Antigravity 내장 `swarm`·`invoke_subagent` 대신 이 스킬이 맡고, 브라우저 조작은 내장 `browser`가 맡는다.
---

# Opus 워커 위임

위임은 모두 `worker` 스크립트로 한다. 스크립트가 로컬 `claude -p --model opus`를 실행하고 결과를 보고서 파일로 남긴다.

| 맡길 일 | 명령 | 실행 위치 |
|---|---|---|
| 파일을 고치는 구현·리팩터링 | `worker new` | git 저장소 안. 워커마다 새 워크트리와 브랜치 |
| 파일을 읽기만 하는 리뷰·분석·페르소나 검토 | `worker run` | 아무 폴더. 현재 폴더에서 읽기 전용 |

- 명령은 전체 경로(`~/.gemini/skills/opus-worker/scripts/worker`)로 실행한다.
- `worker`는 네트워크(`claude`)와 `~/.orchestra/`를 쓰므로 샌드박스 밖에서 실행한다.
- 워커 여러 개는 각 `worker` 호출을 백그라운드로 띄우고, 완료 알림을 받은 뒤 보고서 파일(`report-*.md`)을 읽는다.
- 워커는 이 대화를 보지 못한다. 브리핑에 필요한 파일 경로와 맥락을 모두 적는다.

## 코드 구현·리팩터링 (`worker new`)

1. 사용자 요청을 PR 하나 크기의 독립 작업으로 나누고, 목록을 보여 준 뒤 승인받는다.
2. 작업마다 브랜치 이름을 그 저장소의 브랜치 규칙(CONTRIBUTING, README)에 맞게 정한다. 이 이름이 워커의 이름이다.
3. 작업을 시작할 체크아웃 안에서 브리핑을 써서 워커를 띄운다. 워커의 워크트리는 그 체크아웃의 HEAD에서 갈라진다. 구현 워커는 동시에 3개까지 띄운다.

   ```bash
   ~/.gemini/skills/opus-worker/scripts/worker new <브랜치> - <<'EOF'
   목표: <한 문장>
   배경: <핵심 파일 경로와 워커가 알아야 할 맥락>
   수정 범위: <고칠 파일·디렉터리>
   유지 범위: <그대로 둘 파일·동작>
   완료 조건: <통과해야 하는 명령>
   EOF
   ```

4. 명령은 `status`, `worktree`, `report` 세 줄만 출력한다. 보고서 파일을 읽는다. `status: finished`는 워커 프로세스가 끝났다는 뜻이고 `failed(N)`은 오류로 끝났다는 뜻이다. 작업 성공 여부는 5단계에서 확인한다.
5. `~/.gemini/skills/opus-worker/scripts/worker path <브랜치>`가 알려 주는 워크트리에서 완료 조건 명령을 직접 실행하고, `~/.gemini/skills/opus-worker/scripts/worker diff <브랜치>`로 변경이 수정 범위 안인지 읽는다.
6. 화면이 바뀌는 작업은 렌더링한 결과(스크린샷)를 직접 열어 정렬·잘림·간격을 확인한다.
7. 검증에 실패하면 `~/.gemini/skills/opus-worker/scripts/worker fix <브랜치> "<실패한 명령과 출력, 고칠 것>"`으로 같은 워커가 이어서 고치게 한다. `fix`는 작업당 두 번까지 하고, 그래도 실패하면 멈추고 실패 출력과 함께 사용자에게 보고한다.
8. 작업별로 바뀐 것, 검증 결과, 사용자가 결정할 것을 보고한다.
9. 머지와 push는 사용자가 승인한 뒤에 한다. 반영이 끝난 작업은 `~/.gemini/skills/opus-worker/scripts/worker rm <브랜치>`로 워크트리를 정리한다.
10. 작업 묶음이 끝나면 결정 사항, 통과한 브랜치, 핵심 파일 경로를 담은 짧은 `~/.orchestra/<저장소>/HANDOFF.md`를 쓰고 새 세션으로 이어가자고 제안한다.

## 리뷰·분석·페르소나 (`worker run`)

파일을 고치지 않는 다각도 리뷰(예: 면접관 페르소나별 검토), 문서 분석, 로컬 자료 조사에 쓴다. git 저장소 밖에서도 동작하고 브랜치나 워크트리를 만들지 않는다.

1. 관점·페르소나마다 이름을 정해 `worker run`을 병렬로 실행한다.

   ```bash
   ~/.gemini/skills/opus-worker/scripts/worker run <이름> - <<'EOF'
   관점: <페르소나와 그가 보는 기준>
   대상: <읽을 파일 경로 또는 원문>
   요청: <검토·분석할 질문과 출력 형식>
   EOF
   ```

2. 각 워커는 `status`, `cwd`, `report` 세 줄만 출력한다. 모든 워커가 끝나면 각 `report-0.md`를 직접 읽고 핵심을 종합해 사용자에게 보고한다.
3. 같은 워커에게 추가로 물을 것이 있으면 `~/.gemini/skills/opus-worker/scripts/worker fix <이름> "<추가 지시>"`로 세션을 잇는다.
4. 작업이 끝나면 `~/.gemini/skills/opus-worker/scripts/worker rm <이름>`으로 기록을 정리한다.

## 그 밖의 명령

- `~/.gemini/skills/opus-worker/scripts/worker status <이름>`: 상태와 가장 최근 보고서 경로. 백그라운드로 띄운 워커를 확인할 때 쓴다. `dead`는 워커가 끝나기 전에 명령이 강제 종료됐다는 뜻이다. 남은 `claude` 프로세스가 없는지 확인한 뒤 재작업을 시킨다.
- 워커의 브리핑, 세션 ID, 회차별 보고서(`report-0.md`, 재작업은 `report-1.md`부터)는 `~/.orchestra/<저장소 또는 폴더>/<이름>/`에 남는다.
