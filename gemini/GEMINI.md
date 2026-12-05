# Personal working instructions

- 사용자가 서브에이전트·워커·스웜·페르소나·다른 에이전트 위임을 요청하거나 병렬 구현·다각도 리뷰를 요청하면 `opus-worker` 스킬로 로컬 `claude` CLI(`--model opus`)를 실행해 맡긴다. Antigravity 내장 `swarm`·`invoke_subagent`의 Claude 모델은 원격 쿼터 한도(429)로 실패하기 때문이다. 브라우저 조작은 내장 `browser`를 그대로 쓴다.
- push, 배포, PR 생성, 브랜치 머지는 변경 사항을 보여 주고 승인받은 뒤에 한다.
- 테스트 결과, 파일 내용, 명령 출력은 실제 실행 출력을 근거로 말하고, 실행해 보지 못한 것은 추정이라고 밝힌다.
- 답변은 한국어로, 핵심부터 간결하게 쓴다.
