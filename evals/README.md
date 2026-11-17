# 행동 평가

지침이나 스킬 설명을 수정했을 때, 또는 모델을 바꿨을 때 Claude Code가 어떤 요청에서 어떤 스킬과 서브에이전트를 시작하는지(라우팅) `evals/`에서 확인한다. 응답의 품질은 판정하지 않는다. 케이스가 한 번에 2~3회만 돌고 테스트 실행이 막혀 있어서, 품질 판정은 근거가 되지 못한다. 그 밖의 지침 수정은 실제 작업에서 관찰한다. [harness-tuning](../skills/harness-tuning/SKILL.md)

## 케이스 작성

라우팅 규칙이 적용돼야 하는 요청과 적용되면 안 되는 요청을 같은 변경에서 확인한다. [`cases.json`](cases.json)의 각 케이스에는 자동 판정할 `skills`·`agents`·`knowledge` 중 하나 이상을 적는다. 통과 기준과 실패 신호는 자동 판정이 실패했을 때 원인을 읽는 데 쓴다. 실행 전에 기대하는 결과를 남겨 실제 결과와 비교한다.

## 실행

평가는 기기에 설치된 Claude 설정을 사용한다. 먼저 `./link.sh --check`로 설치 연결 상태를 확인한 뒤 저장소 루트에서 실행한다. Claude Code 세션 안에서도 실행할 수 있다.

```bash
python3 evals/run.py                         # 모든 케이스를 3번씩 실행
python3 evals/run.py -c routine-implementation -n 1 # 한 케이스를 1번 실행
```

`run.py`는 `cases.json`에 지정한 예제 프로젝트(`fixture`)를 임시 폴더에 복사한 뒤 거기서 `claude -p`를 실행한다. `fixture`를 지정하지 않으면 예약 서비스(`evals/fixture/`)를 사용한다. 글쓰기 케이스에는 문서 초안(`evals/fixtures/shop-backend/`), 화면 케이스에는 관리자 화면(`evals/fixtures/shop-admin/`), 원천 데이터 매칭 케이스에는 제휴사 테마 데이터(`evals/fixtures/partner-sync/`)가 들어 있다.

평가 중 `project-context`가 쓰는 기록은 실행마다 임시 `CODEX_HOME`에 저장한다. 기록 정리 단계에는 경로를 찾는 스크립트 실행과 임시 기록 폴더 접근을 허용한다. 실행 뒤에는 실제로 작성된 `pitfalls.md`와 `decisions.md`를 `<케이스>-<회차>.knowledge.json`에 담아 판정에 사용한다.

## 결과 판정

결과는 `evals/results/<시각>/summary.md`에 모인다. 코드 변경이 있었으면 같은 폴더에 `<케이스>-<회차>.diff`가 생긴다.

- 스킬 호출(`skills`), 서브에이전트 호출(`agents`, Agent 도구의 `subagent_type`), 기록 파일과 필수 문구(`knowledge`), 응답 언어(한국어)는 자동으로 판정한다. 기록이 필수인 케이스는 도구 호출과 함께 실제 저장 내용을 확인한다.
- 판정은 자동 판정 결과로 정한다. 응답 내용은 자동 판정이 실패했을 때 통과 기준과 실패 신호에 대조해 원인을 찾는 데만 읽는다. 평가 세션에서 `gradle test` 같은 Bash 명령은 승인 대기로 거부된다.
- 사용 한도 초과, 시간 초과, 비정상 종료, 최종 응답 누락은 `<케이스>-<회차>.error.txt`에 남는다. 실행 오류 또는 자동 판정 실패가 있으면 `run.py`가 종료 코드 `1`을 반환한다.
