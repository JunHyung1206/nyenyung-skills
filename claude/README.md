# Claude 설정과 훅

## 설정 병합

iTerm2 같은 도구는 로컬 `settings.json`을 다시 쓰면서 기기별 훅을 추가한다. 그래서 이 파일을 기기마다 일반 파일로 두고, `install.sh`로 [`settings.harness.json`](settings.harness.json)의 공통 설정을 합친다.

객체는 키별로 합치고, 배열은 로컬 항목을 그대로 둔 채 빠진 하네스 항목을 추가한다. 그 밖의 값이 다르면 하네스 값을 쓴다. 하네스에서 키를 지우거나 훅의 실행 명령을 바꿔도 예전 항목은 기기에 남을 수 있다. 훅을 수정한 뒤에는 기기의 `settings.json`을 열어 이전 하네스 항목이 남았는지 확인하고, 남아 있다면 그 항목을 정리한다.

## 공통 설정과 훅

- `permissions.ask`로 `git push` 실행 전 확인을 받는다. `attribution.commit` 값은 빈 문자열로 두어 Claude 공동 작성자 표기를 생략한다. `pluginConfigs`는 `CLAUDE.md`와 `AGENTS.md`를 지침으로 읽도록 설정하고, `deniedMcpServers`는 claude.ai의 Google Drive 커넥터 연결을 차단한다.
- `autoCompactWindow`는 자동 압축 기준을 300k 토큰으로 설정한다. 1M 컨텍스트 창의 기본값은 약 967k 토큰이어서 압축 전까지 긴 대화를 반복해서 읽게 된다. 데스크톱 앱에도 300k 기준이 적용되는지는 [`measure_procedures.py`](../skills/harness-tuning/scripts/measure_procedures.py)가 보여 주는 자동 압축 직전 크기로 확인한다.
- `hooks.PreCompact`는 [`hooks/compact_instructions.md`](hooks/compact_instructions.md)를 요약 지시로 넘긴다. 압축한 뒤에도 사용자 요청·교정·결정 원문, 진행 단계, 검증 여부, 수정한 파일 경로가 남도록 한다.
- `hooks.SessionStart`는 [`hooks/load_knowledge.py`](hooks/load_knowledge.py)로 프로젝트 기록과 세션 transcript 경로를 불러온다. `pitfalls.md`의 교정은 상황과 할 일을 한 줄로 줄이고, `decisions.md`의 결정은 앞부분을 요약으로 쓴다. 항목당 약 110자, 전체 4,500자 안에서 교정을 2,500자까지 먼저 싣고 남은 자리에 최근 결정부터 싣는다. 빠진 항목 수와 원본 경로도 알려 주므로 해당 작업을 할 때 전문을 읽을 수 있다. 작업을 마치면 `distiller`가 기록을 갱신한다.
- `hooks.PreToolUse`는 Bash 명령 실행 전 [`hooks/block_pr_attribution.py`](hooks/block_pr_attribution.py)를 호출한다. `gh pr create/edit`의 본문에 “Generated with Claude Code”가 있으면 종료 코드 `2`로 막는다. 명령에 적은 본문과 `--body-file`로 읽는 파일을 검사한다. Claude는 문구를 빼고 다시 실행한다.
- `hooks.UserPromptSubmit`은 [`hooks/suggest_compact.py`](hooks/suggest_compact.py)로 transcript의 마지막 `usage`를 읽는다. 200k 토큰을 넘으면 이후 100k 간격으로 Claude가 다음 작업 경계에서 `/compact`나 새 세션을 제안하도록 알린다. transcript 형식은 문서화돼 있지 않아 읽을 수 없는 경우에는 알림을 생략한다.

## 예전 Claude 설정 링크 복구

예전 설치에서 `~/.claude/settings.json`은 저장소의 `claude/settings.json`에 연결돼 있었다. 그 상태에서 먼저 `git pull`을 실행하면 원본이 삭제돼 링크가 끊긴다. 그 버전에는 `install.sh`도 없으므로 새 설치 스크립트를 받아 실행한다.

```bash
git -C ~/source/agent-harness fetch && git -C ~/source/agent-harness show origin/main:install.sh | bash
```

스크립트는 링크를 일반 파일로 바꾼 뒤에 저장소를 갱신한다. 이미 pull해서 링크가 끊겼다면, 스크립트는 끊긴 링크를 지우고 하네스 설정만 담은 새 파일을 만든다.

## 설치 경로와 심볼릭 링크

기본 설정 폴더는 Codex의 `~/.codex`와 Claude의 `~/.claude`다. `CODEX_HOME`이나 `CLAUDE_CONFIG_DIR`이 설정돼 있으면 해당 경로를 쓴다. 설치 스크립트가 만드는 링크는 [`link.sh`](../link.sh)에서 확인할 수 있다.

- [`CLAUDE.md`](CLAUDE.md)는 `@../AGENTS.md`로 공통 지침을 가져온다. Claude는 링크가 가리키는 실제 파일의 위치를 기준으로 상대 경로를 해석한다. `@` 경로 안의 환경 변수는 해석하지 않는다.
- `skills/`의 스킬은 Codex와 Claude의 각 설정 폴더에 링크한다. 폴더 이름은 `SKILL.md`의 `name`과 맞춘다. Claude 서브에이전트는 같은 폴더에 별도로 설치한 에이전트와 함께 쓰도록 파일마다 연결한다.
- Codex의 `~/.codex/skills/.system`과 Claude의 `synced` 스킬은 각 도구가 관리한다. 외부 `impeccable`은 `frontend`와 맡는 요청이 겹쳐 기본 설치에서 빼 두었다. Claude에서 다시 쓸 때는 `ln -s ../../.agents/skills/impeccable ~/.claude/skills/impeccable`로 연결한다.
- 연결 위치에 저장소 원본과 내용이 같은 일반 파일이나 디렉터리가 있으면 `~/.agent-harness-backup/`에 옮기고 링크를 만든다.
