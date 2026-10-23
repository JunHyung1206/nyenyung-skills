# agent-harness

Codex와 Claude Code가 함께 쓰는 개인 하네스 원본이다. 두 도구의 설정 폴더에는 이 저장소를 가리키는 심볼릭 링크만 둔다.

| 저장소 경로 | 링크 위치 | 비고 |
|---|---|---|
| `AGENTS.md` | `~/.codex/AGENTS.md` | Claude는 `claude/CLAUDE.md`에서 불러온다 |
| `skills/<name>/` | `~/.codex/skills/<name>`, `~/.claude/skills/<name>` | 폴더 이름은 `SKILL.md`의 `name`과 같게 둔다 |
| `codex/rules/` | `~/.codex/rules` | Codex는 링크된 rules 파일을 무시하므로 폴더째 링크한다 |
| `claude/CLAUDE.md` | `~/.claude/CLAUDE.md` | Claude 전용 지침 |
| `git-hooks/` | 전역 git `core.hooksPath` | `commit-msg`에서 Claude·Codex 공동 작성자 줄을 지우고, 저장소의 같은 이름 훅을 이어서 실행한다 |

`CODEX_HOME`이나 `CLAUDE_CONFIG_DIR`이 설정돼 있으면 `~/.codex`·`~/.claude` 대신 그 경로에 링크한다. `claude/CLAUDE.md`는 `@../AGENTS.md`로 저장소의 지침을 불러온다. Claude는 링크가 가리키는 실제 파일 위치를 기준으로 이 경로를 찾고, `@` 경로 안의 환경 변수는 풀지 않는다.

`~/.codex/skills/.system`, Claude의 `impeccable`·`synced` 스킬과 `~/.claude/agents`는 각 도구가 설치·관리하므로 이 저장소에 두지 않는다.

## 로컬 `~/.claude/settings.json`

`~/.claude/settings.json`은 저장소에 두지 않고 기기마다 일반 파일로 둔다. iTerm2 같은 도구가 이 파일을 통째로 다시 쓰면서 기기 전용 훅을 넣기 때문이다. 하네스가 기대하는 값은 각 기기에서 직접 넣는다.

```json
{
  "permissions": { "ask": ["Bash(git push *)"] },
  "attribution": { "commit": "" },
  "pluginConfigs": {
    "cc-plugin-agents-md@builtin": {
      "options": { "instructionFiles": "claude-md-and-agents-md" }
    }
  },
  "deniedMcpServers": [{ "serverName": "claude.ai Google Drive" }]
}
```

- `permissions.ask`: `git push`는 매번 확인을 받는다.
- `attribution.commit`: 커밋에 Claude 공동 작성자 줄을 넣지 않는다.
- `pluginConfigs`: `CLAUDE.md`와 함께 `AGENTS.md`도 지침 파일로 읽는다.
- `deniedMcpServers`: claude.ai Google Drive 커넥터를 막는다.

`~/.claude/settings.json`이 아직 저장소의 `claude/settings.json`을 가리키는 링크인 기기에서는 이 변경을 pull하기 전에 링크를 일반 파일로 바꾼다. 먼저 pull하면 링크가 끊겨 위 설정 없이 Claude가 실행된다.

```bash
cp ~/.claude/settings.json ~/.claude/settings.json.tmp && mv ~/.claude/settings.json.tmp ~/.claude/settings.json
```

## 통합 스킬 사용

| 요청 | 스킬 | 통합한 기존 스킬 |
|---|---|---|
| 문장·말투 검수 또는 구조 편집 | `writing-tone` | `writing-tone`, `simplify-docs` |
| 웹·모바일 UI 목업 이미지 생성 | `imagegen-frontend` | `imagegen-frontend-web`, `imagegen-frontend-mobile` |
| 지정한 시네마틱·미니멀·인더스트리얼 스타일 구현 | `frontend-style` | `gpt-taste`, `minimalist-ui`, `industrial-brutalist-ui` |

웹·모바일의 세부 기준과 개별 디자인 스타일은 각 스킬의 참조 문서에서 필요한 것만 읽는다. `writing-tone`은 말투만 고치는 요청과 구조 편집 요청을 구분한다. 이미지 생성부터 구현까지 요청한 경우에는 기존 `image-to-code`를 사용한다.

제품 의사결정과 공동 판단 기준은 `AGENTS.md`에서 관리하므로 `product-decisions`를 별도로 호출하지 않는다. 사용하지 않는 `deferred-code-inventory`와 `stitch-design-taste`는 등록하지 않는다. `project-context`와 Obsidian 조회·저장 스킬은 유지한다.

## 사용법

- 스킬을 추가하거나 지운 뒤에는 `./link.sh`를 실행한다.
- `./link.sh --check`로 링크가 끊기거나 일반 파일로 바뀐 곳이 있는지 확인한다. 도구가 설정 파일을 새로 쓰면서 링크를 일반 파일로 바꿀 수 있다.
- 기존 파일이 저장소와 다르면 덮어쓰지 않고 건너뛴다. 같은 내용일 때만 `~/.agent-harness-backup/`으로 옮기고 링크로 바꾼다.
- Codex에서 명령을 "항상 허용"하면 `codex/rules/default.rules`에 줄이 추가된다. 커밋 전에 `git diff`로 확인한다.

## 행동 평가

`evals/`는 지침과 스킬이 의도대로 동작하는지 Claude Code로 확인한다. 지침이나 스킬 설명을 고친 뒤, 또는 모델이 바뀐 뒤에 실행한다.

```bash
python3 evals/run.py                            # 모든 케이스를 3번씩
python3 evals/run.py -c hypothesis-review -n 1  # 한 케이스만 한 번
```

- `cases.json`의 요청을 `fixture/` 예약 서비스 복사본에서 `claude -p`로 실행한다. 현재 `~/.claude` 설정을 그대로 쓰므로 `./link.sh --check`가 통과한 상태에서 돌린다.
- 결과는 `evals/results/<시각>/summary.md`에 모인다. 스킬 호출 여부와 응답 언어(한국어)는 자동으로 판정하고, 응답 내용은 케이스의 통과 기준·실패 신호를 보고 직접 판정한다.
- 행동마다 그 규칙이 적용돼야 하는 요청과 적용되면 안 되는 대조군 요청을 함께 둔다. 한쪽만 고치면 다른 쪽이 깨질 수 있다.
- 실행 전에 케이스별 결과를 먼저 예측해 둔다. 예측과 다른 결과가 지침을 아직 이해하지 못한 부분이다.
