import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "project-context" / "scripts"))
import load_knowledge  # noqa: E402
import select_knowledge  # noqa: E402
from resolve_project import resolve_project  # noqa: E402
from select_knowledge import context  # noqa: E402
ITEMS = ["- 지도는 GL 모드를 유지한다 · 이유: 화질 (사용자 결정)",
         "- 상황: PR 올리기 → 할 일: develop으로 올린다 (교정: \"main 아니야\")",
         "- 예약 시간은 UTC로 저장한다",
         "- 커밋 제목은 한국어로 쓴다",
         "- 테스트는 통합 테스트부터 쓴다"]


def jev(scores, sent=None):
    """항목 글에 든 낱말로 확률을 정하는 가짜 호출. 실제 요청 본문을 읽어 답한다."""
    def post(body, key):
        request = json.loads(body)
        if sent is not None:
            sent.append(request)
        return {"answers": {name: {"type": "noul", "noul": next((p for word, p in scores.items() if word in q["instructions"]), 0.05)}
                            for name, q in request["questions"].items()}}
    return post


class ContextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / "shown"

    def test_puts_full_text_of_records_over_the_threshold_most_relevant_first(self):
        sent = []
        text = context("지도를 래스터로 바꾸고 PR 올려줘", ITEMS, self.state, "key",
                       jev({"지도": 0.81, "PR 올리기": 0.93, "UTC": 0.69}, sent))
        lines = text.splitlines()
        self.assertEqual(lines[1:], ["- (0.93) 상황: PR 올리기 → 할 일: develop으로 올린다 (교정: \"main 아니야\")",
                                     "- (0.81) 지도는 GL 모드를 유지한다 · 이유: 화질 (사용자 결정)"])
        self.assertEqual(sent[0]["state"], {"user_request": "지도를 래스터로 바꾸고 PR 올려줘"})

    def test_vague_request_gets_only_the_top_three(self):
        text = context("무엇부터 고칠지 같이 정하자 지금까지 나온 것 전부", ITEMS, self.state, "key",
                       jev({"지도": 0.75, "PR": 0.9, "UTC": 0.8, "커밋": 0.85, "테스트": 0.71}))
        self.assertEqual([line[3:7] for line in text.splitlines()[1:]], ["0.90", "0.85", "0.80"])

    def test_record_already_put_in_this_session_is_not_asked_or_put_again(self):
        post = jev({"지도": 0.9})
        self.assertIn("GL 모드", context("지도 배경색이 사라지는 문제를 찾아서 고쳐줘", ITEMS, self.state, "key", post))
        sent = []
        self.assertIsNone(context("지도 줌 단계도 같이 조정해줘 부탁해", ITEMS, self.state, "key", jev({"지도": 0.9}, sent)))
        self.assertEqual(len(sent[0]["questions"]), len(ITEMS) - 1)

    def test_nothing_relevant_puts_nothing(self):
        self.assertIsNone(context("오늘 날씨에 맞는 점심 메뉴 추천해줘", ITEMS, self.state, "key", jev({})))

    def test_failed_call_is_reported_as_failure_not_as_nothing_relevant(self):
        def post(body, key):
            raise OSError("timed out")
        text = context("지도를 래스터로 바꾸고 PR 올려줘", ITEMS, self.state, "key", post)
        self.assertIn("고르지 못했다(OSError: timed out)", text)
        self.assertFalse(self.state.exists())

    def test_answer_missing_a_record_is_reported_as_failure(self):
        text = context("지도를 래스터로 바꾸고 PR 올려줘", ITEMS, self.state, "key", lambda body, key: {"answers": {}})
        self.assertIn("고르지 못했다(KeyError", text)


class HookTest(unittest.TestCase):
    """main()을 실제 기록 대신 임시 저장소·임시 CODEX_HOME으로 돌리고, 네트워크는 urlopen을 바꿔 막는다."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        codex_home = root / "codex"
        knowledge = Path(resolve_project(self.repo, codex_home / "project-context")["memory_dir"]) / "knowledge"
        knowledge.mkdir(parents=True)
        (knowledge / "decisions.md").write_text("# Decisions\n" + ITEMS[0] + "\n" + ITEMS[2] + "\n", encoding="utf-8")
        self.requests = []
        for patcher in (mock.patch.dict(os.environ, {"CODEX_HOME": str(codex_home), "TYPESAFE_API_KEY": "secret"}),
                        mock.patch("tempfile.gettempdir", return_value=str(root)),
                        mock.patch("urllib.request.urlopen", self.urlopen)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def urlopen(self, request, timeout=None):
        self.requests.append(request)
        asked = json.loads(request.data)["questions"]
        body = {"answers": {name: {"type": "noul", "noul": 0.9 if "지도" in q["instructions"] else 0.1} for name, q in asked.items()}}
        return io.BytesIO(json.dumps(body).encode())

    def run_hook(self, **event):
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(json.dumps({"cwd": str(self.repo), **event}))), mock.patch("sys.stdout", out):
            select_knowledge.main()
        return out.getvalue()

    def test_relevant_record_reaches_the_prompt_context_once_per_session(self):
        output = json.loads(self.run_hook(prompt="지도 배경색이 사라지는 문제를 찾아서 고쳐줘", session_id="s1"))["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "UserPromptSubmit")
        self.assertIn("- (0.90) 지도는 GL 모드를 유지한다 · 이유: 화질 (사용자 결정)", output["additionalContext"])
        self.assertNotIn("UTC", output["additionalContext"])
        request = self.requests[0]
        self.assertEqual(request.full_url, "https://api.typesafe.ai/v1/systemone")
        self.assertEqual(request.get_header("Authorization"), "Bearer secret")
        self.assertEqual(json.loads(request.data)["state"], {"user_request": "지도 배경색이 사라지는 문제를 찾아서 고쳐줘"})
        self.assertEqual(self.run_hook(prompt="지도 줌 단계도 같이 조정해줘 부탁해", session_id="s1"), "")
        self.assertIn("GL 모드", self.run_hook(prompt="지도 줌 단계도 같이 조정해줘 부탁해", session_id="s2"))

    def test_record_is_put_again_after_compact_drops_it_from_context(self):
        self.assertIn("GL 모드", self.run_hook(prompt="지도 배경색이 사라지는 문제를 찾아서 고쳐줘", session_id="s1"))
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(json.dumps({"cwd": str(self.repo), "session_id": "s1", "source": "compact"}))), \
                mock.patch("sys.stdout", out):
            load_knowledge.main()
        self.assertIn("GL 모드", self.run_hook(prompt="지도 줌 단계도 같이 조정해줘 부탁해", session_id="s1"))

    def test_short_reply_slash_command_or_missing_key_sends_nothing(self):
        for event, key in (({"prompt": "응 그걸로"}, "secret"),
                           ({"prompt": "/compact 지도 작업에서 살릴 것을 길게 적은 명령"}, "secret"),
                           ({"prompt": "지도 배경색이 사라지는 문제를 찾아서 고쳐줘"}, ""),
                           ({"prompt": "지도 배경색이 사라지는 문제를 찾아서 고쳐줘", "cwd": self.tmp.name}, "secret")):  # Git 저장소가 아닌 곳
            with self.subTest(event=event, key=key), mock.patch.dict(os.environ, {"TYPESAFE_API_KEY": key}):
                self.assertEqual(self.run_hook(**event), "")
                self.assertEqual(self.requests, [])

    def test_long_paste_keeps_what_the_user_typed_at_either_end(self):
        self.run_hook(prompt="지도 관련 글이야\n" + "댓글 본문 " * 3000 + "\n이 내용에 대해서도 검토해봐", session_id="s1")
        sent = json.loads(self.requests[0].data)["state"]["user_request"]
        self.assertTrue(sent.startswith("지도 관련 글이야"))
        self.assertTrue(sent.endswith("이 내용에 대해서도 검토해봐"))
        self.assertLessEqual(len(sent), 3001)


if __name__ == "__main__":
    unittest.main()
