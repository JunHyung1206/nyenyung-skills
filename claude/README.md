# Claude 설정과 훅

## 설정 병합

iTerm2 같은 도구는 로컬 `settings.json`을 다시 쓰면서 기기별 훅을 추가한다. 그래서 이 파일을 기기마다 일반 파일로 두고, `install.sh`로 [`settings.harness.json`](settings.harness.json)의 공통 설정을 합친다.

훅 외의 설정은 객체를 키별로 합치고, 배열에는 빠진 하네스 항목을 추가한다. 그 밖의 값이 다르면 하네스 값을 쓴다. 하네스에서 훅 외의 키를 지우면 기기의 기존 값은 남는다.

설치 스크립트는 적용한 하네스 훅을 Claude 설정 폴더의 `.agent-harness-hooks.json`에 기록한다. 다음 적용 시 이전 기록과 정확히 일치하면서 새 설정에서 사라진 훅만 제거한다. 같은 이벤트와 matcher에 기기가 추가한 훅도 보존한다. 관리 기록이 없는 첫 적용에서는 출처가 확인되지 않는 기존 훅을 보존하므로, 그 이전에 설치한 훅이 남아 있다면 기기의 `settings.json`에서 확인한다.

## 공통 설정과 훅

- `permissions.ask`로 `git push` 실행 전 확인을 받고, `permissions.deny`로 `git reset --hard`와 모든 위치의 `.env` 파일 읽기(`Read(**/.env)`)를 막는다. Bash의 `cat .env` 같은 읽기는 막지 않는다. `attribution.commit` 값은 빈 문자열로 두어 Claude 공동 작성자 표기를 생략한다. `pluginConfigs`는 `CLAUDE.md`와 `AGENTS.md`를 지침으로 읽도록 설정하고, `deniedMcpServers`는 claude.ai의 Google Drive 커넥터 연결을 차단한다.
- `hooks.PreCompact`는 [`hooks/compact_instructions.md`](hooks/compact_instructions.md)를 요약 지시로 넘긴다. 압축한 뒤에도 사용자 요청·교정·결정 원문, 진행 단계, 검증 여부, 수정한 파일 경로가 남도록 한다.
- `hooks.SessionStart`는 [`hooks/load_knowledge.py`](hooks/load_knowledge.py)로 프로젝트 기록과 세션 transcript 경로를 불러온다. `pitfalls.md`의 교정은 상황과 할 일을 한 줄로 줄이고, `decisions.md`의 결정은 앞부분을 요약으로 쓴다. 항목당 약 110자, 전체 6,000자 안에서 교정을 2,800자까지 먼저 싣고 남은 자리에 최근 결정부터 싣는다. 빠진 항목 수와 원본 경로도 알려 주므로 해당 작업을 할 때 전문을 읽을 수 있다. 작업을 마치면 `distiller`가 기록을 갱신한다. 그때마다 `knowledge_size.py`로 크기를 재서 기준(교정 20개·항목당 400자, 결정 25개·항목당 300자)을 넘으면 먼저 압축하고, 지운 항목은 세션에 싣지 않는 `archive.md`로 옮긴다.
- `hooks.PreToolUse`는 Bash 명령 실행 전 [`hooks/block_pr_attribution.py`](hooks/block_pr_attribution.py)를 호출한다. `gh pr create/edit` 또는 `gh api`로 PR을 만들거나 수정할 때 본문에 “Generated with Claude Code”가 있으면 종료 코드 `2`로 막는다. 직접 지정한 본문, `--body-file`, `-F body=@파일`, `--input`의 PR 본문을 확인한다.
- `hooks.PreToolUse`는 Bash 명령 실행 전 [`hooks/check_pr_rules.py`](hooks/check_pr_rules.py)도 호출한다. [`git-hooks/repo_rules.py`](../git-hooks/repo_rules.py)에 PR 규칙(`pr_base`)을 적은 저장소(toadzip)에서 `gh pr create`에 규칙의 `--base`가 없거나 다르면, `gh pr edit`의 `--base`가 다르면, 직접 적은 `--title`이 커밋 제목 형식과 다르면 종료 코드 `2`로 막는다. toadzip의 운영 배포 PR(`--head develop --base main`)은 허용하고 제목을 검사하지 않는다. `$(...)`나 변수로 만든 제목은 검사하지 않는다. 저장소는 `--repo`·`-R`, 같은 명령 안의 `cd`(서브셸 범위 포함), 세션 `cwd`의 `origin`으로 정한다. 명령 해석은 [`hooks/shell_commands.py`](hooks/shell_commands.py)를 설치 경로 보호 훅과 함께 쓴다. `repo_rules.py`에 적은 모든 저장소(이 저장소 포함)에서 git 훅을 건너뛰는 `git commit`·`git push`의 `--no-verify`(커밋의 `-n`)도 막는다. `gh api`로 PR을 만드는 경우는 보지 않는다.
- `hooks.PreToolUse`는 Edit·Write·MultiEdit·NotebookEdit·Bash 실행 전 [`hooks/guard_install_path.py`](hooks/guard_install_path.py)도 호출한다. 설치 경로 `~/source/agent-harness` 안의 파일 수정(`~/.claude/skills` 같은 심볼릭 링크를 거친 경로 포함)과, 그 체크아웃에서 `main`으로 돌아가는 것 외의 `git checkout`·`git switch`를 종료 코드 `2`로 막고 worktree에서 고치라고 안내한다. `cd`·`git -C`·`$HOME`으로 옮긴 위치와 서브셸 `( )` 범위를 따라가고, 설치 경로 아래 `.claude/worktrees/`는 허용한다. Bash의 리디렉션이나 `sed -i`로 고친 파일은 보지 않는다.
- `hooks.UserPromptSubmit`은 [`hooks/suggest_compact.py`](hooks/suggest_compact.py)로 transcript의 마지막 `usage`를 읽는다. 200k 토큰을 넘으면 이후 100k 간격으로 Claude가 다음 작업 경계에서 `/compact`나 새 세션을 제안하도록 알린다. Claude는 `/compact`를 직접 실행할 수 없어서, 이 작업에서 요약에 살릴 것(재현 조건, 시도한 방법, 남은 단계 등)을 적은 `/compact <살릴 것>` 한 줄을 사용자가 붙여 넣게 준다. 공통으로 남길 것은 `PreCompact` 지침이 맡으므로 `CLAUDE.md`에 `# Compact instructions`를 따로 두지 않는다. transcript 형식은 문서화돼 있지 않아 읽을 수 없는 경우에는 알림을 생략한다.
- `hooks.UserPromptSubmit`은 [`hooks/select_knowledge.py`](hooks/select_knowledge.py)도 실행한다. 기록 항목마다 "이 요청이 이 기록에 달려 있는가"를 TypeSafe Jev에 묻고, 확률이 0.7 이상인 항목을 높은 순으로 3개까지 전문과 확률을 함께 컨텍스트에 넣는다. 한 세션에서 이미 넣은 항목은 다시 넣지 않고, 압축 뒤에는 `load_knowledge.py`가 그 목록을 지워 다시 넣게 한다. 20자보다 짧은 요청과 슬래시 명령은 건너뛴다. 요청마다 사용자 메시지와 기록 항목이 TypeSafe로 나간다. `TYPESAFE_API_KEY`가 없으면 아무것도 하지 않고, 호출이 실패하면 고르지 못했다고 알린다(hook 제한 시간 10초를 넘겨 끊긴 경우는 알리지 못한다).
- `hooks.SubagentStop`·`hooks.UserPromptSubmit`·`hooks.PostToolUse`(Agent)는 [`hooks/judge_review.py`](hooks/judge_review.py)로 `work-reviewer`·`code-reviewer`가 끝나려 할 때 보고의 `### 지적 N`마다 "맡은 작업 범위 안인가"와 "정확성 결함인가"를 TypeSafe Jev에 묻는다. 범위 안 확률이 0.5 미만이면 고치지 않고 남은 지적으로 보고하고, 범위 안이면서 정확성 확률이 0.8 이상인 지적을 고치면 같은 리뷰를 다시 받는다는 판정 블록을 만든다. 리뷰어는 막지 않고 블록을 `agent_id` 이름의 임시 파일에 둔다. 리뷰어가 끝나 메인에 완료 알림(`<task-id>`가 `agent_id`)이 들어올 때 UserPromptSubmit이, 결과를 바로 돌려준 동기 호출이면 PostToolUse가 그 블록을 메인 컨텍스트에 넣고 파일을 지운다. 끝내기를 막으면 리뷰어가 보고 전체를 다시 적어야 해서 리뷰마다 시간이 더 든다. 메인 세션의 사람 메시지, 리뷰 요청문, 지적 내용이 TypeSafe로 나간다. `TYPESAFE_API_KEY`가 없거나 지적 제목이 없으면 아무것도 하지 않고, 호출이 실패하면 판정하지 못했다는 블록을 넣는다. 키는 hook이 앱 프로세스 환경을 물려받으므로 셸 설정이 아니라 `~/.claude/settings.json`의 `env`에 둔다.
- `hooks.Stop`은 [`hooks/require_review.py`](hooks/require_review.py)로 transcript를 읽는다. 사람이 보낸 마지막 메시지 뒤로 프로젝트(`cwd`) 안의 코드 파일을 Edit·Write·MultiEdit·NotebookEdit으로 고쳤거나 `implementer` 서브에이전트에 구현을 맡겼는데 그 첫 수정이나 위임 뒤에 부른 `work-reviewer`나 `code-reviewer` 가운데 결과가 돌아왔거나 아직 돌고 있는 것이 없고, 그 뒤에 `review-standards.md`를 Read하지도 않았으면 Stop을 한 번 막는다. 오류로 끝난 호출, 결과 레코드가 없는 호출, 백그라운드로 돌다 failed·killed·stopped로 끝난 호출은 리뷰로 치지 않는다. Claude는 다단계 목표의 최종 보고·위험 변경·사용자가 리뷰를 요청한 작업이면 리뷰어를 부르고, 한 단계짜리 일반 변경이면 `review-standards.md`를 읽고 diff를 직접 점검하며, 작업 중간이면 그 이유를 한 줄 밝히고 마친다. `stop_hook_active`이면 다시 막지 않고, Bash로 고친 파일은 보지 않는다.

## 예전 Claude 설정 링크 복구

예전 설치에서 `~/.claude/settings.json`은 저장소의 `claude/settings.json`을 가리켰다. 그 링크가 아직 유효하다면 저장소를 갱신하기 전에 기기 설정을 일반 파일로 옮겨야 원래 내용을 보존할 수 있다. Claude 설정 경로를 바꿨다면 그 경로의 파일에 같은 절차를 적용한다.

```bash
settings="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
if [[ -L "$settings" && "$(readlink "$settings")" == "$HOME/source/agent-harness/claude/settings.json" && -f "$settings" ]]; then
  saved_settings="$(mktemp "${settings}.XXXXXX")"
  cp -pL "$settings" "$saved_settings" && mv "$saved_settings" "$settings"
fi
```

복사한 기기 설정을 확인한다. 저장소의 `claude/settings.json`에도 수정이 남아 있다면, 설치 경로에서 `git stash push -m "legacy Claude settings" -- claude/settings.json`으로 그 파일의 변경을 보관한다. 이후 설치 경로의 `main`에서 `git pull --ff-only && ./install.sh`를 실행한다.

이미 갱신해 예전 링크가 끊겼다면 `install.sh`가 하네스 설정을 담은 일반 파일로 교체한다. 다른 원본을 가리키는 링크가 있으면 설치를 중단한다.

## 설치 경로와 심볼릭 링크

기본 설정 폴더는 Codex의 `~/.codex`와 Claude의 `~/.claude`다. `CODEX_HOME`이나 `CLAUDE_CONFIG_DIR`이 설정돼 있으면 해당 경로를 쓴다. 설치 스크립트가 만드는 링크는 [`link.sh`](../link.sh)에서 확인할 수 있다.

- [`CLAUDE.md`](CLAUDE.md)는 `@../AGENTS.md`로 공통 지침을 가져온다. Claude는 링크가 가리키는 실제 파일의 위치를 기준으로 상대 경로를 해석한다. `@` 경로 안의 환경 변수는 해석하지 않는다.
- `skills/`의 스킬은 Codex와 Claude의 각 설정 폴더에 링크한다. 폴더 이름은 `SKILL.md`의 `name`과 맞춘다. Claude 서브에이전트는 같은 폴더에 별도로 설치한 에이전트와 함께 쓰도록 파일마다 연결한다.
- Codex의 `~/.codex/skills/.system`과 Claude의 `synced` 스킬은 각 도구가 관리한다. 외부 `impeccable`은 `frontend`와 맡는 요청이 겹쳐 기본 설치에서 빼 두었다. Claude에서 다시 쓸 때는 `ln -s ../../.agents/skills/impeccable ~/.claude/skills/impeccable`로 연결한다.
- 연결 위치에 저장소 원본과 내용이 같은 일반 파일이나 디렉터리가 있으면 `~/.agent-harness-backup/`에 옮기고 링크를 만든다.
