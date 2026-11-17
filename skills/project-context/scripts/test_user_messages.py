import json
import os
import subprocess
import sys
import tempfile
import unittest

from user_messages import human_messages, render, tag

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "user_messages.py")


def user(content, **extra):
    return {"type": "user", "message": {"role": "user", "content": content}, **extra}


def assistant(text, **extra):
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}, **extra}


def lines(*records):
    return [json.dumps(r, ensure_ascii=False) for r in records]


class HumanMessagesTest(unittest.TestCase):
    def test_keeps_only_what_the_person_typed_with_the_answer_it_replies_to(self):
        transcript = lines(
            user("첫 요청", timestamp="2026-11-01T00:00:00Z"),
            assistant("A안과 B안 중 A안을 추천합니다."),
            user([{"type": "tool_result", "tool_use_id": "t", "content": "도구 출력"}]),
            user("<system-reminder>주입된 글</system-reminder>"),
            user([{"type": "text", "text": "Base directory for this skill: ..."}], isMeta=True),
            assistant("서브에이전트 글", isSidechain=True),
            user("서브에이전트에게 간 지시", isSidechain=True),
            user("아니 B안으로 가자"),
            {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "작업 중에 보낸 말"}},
            {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "<agent-message from=\"x\">보고</agent-message>"}},
            {"type": "attachment", "attachment": {"type": "hook_additional_context", "content": ["훅 글"]}},
            user("[Request interrupted by user]"),
            user("<command-message>note</command-message>\n<command-name>/note</command-name>\n<command-args>이걸로 정리</command-args>"),
            user("<command-name>/clear</command-name>"),
            user("<pasted_content id=\"a\">붙여 넣은 글</pasted_content>\n이거 봐줘"),
            user([{"type": "text", "text": "<system-reminder>\nworktree 안내\n</system-reminder>\n"},
                  {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AAAA"}},
                  {"type": "text", "text": "병합 수집이랑 주택형은 다르다고"}]),
            user([{"type": "tool_result", "tool_use_id": "q", "content": "answered"}],
                 toolUseResult={"questions": [{"question": "어느 쪽으로 할까요?", "options": [
                                    {"label": "A안", "description": "목록을 오래된 순으로 보여 준다"},
                                    {"label": "B안", "description": "최신 순"}]}],
                                "answers": {"어느 쪽으로 할까요?": "A안"},
                                "annotations": {"어느 쪽으로 할까요?": {"notes": "B는 나중에"}}}),
            user("<artifact-view-context artifact=\"x\">\n{\"mode\":\"canvas\"}\n</artifact-view-context>\n\n이거 아래에 고정되게 해",
                 origin={"kind": "human"}),
            user("<bash-input>ls</bash-input>", origin={"kind": "human"}),
            user("작업 완료 알림", origin={"kind": "task-notification"}),
            {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "다른 세션이 보낸 글", "origin": {"kind": "peer"}}},
            "깨진 줄",
            user("요약된 대화", isCompactSummary=True),
        )
        messages = human_messages(transcript)
        self.assertEqual([m["text"] for m in messages], [
            "첫 요청", "아니 B안으로 가자", "작업 중에 보낸 말", "이걸로 정리",
            "<pasted_content id=\"a\">붙여 넣은 글</pasted_content>\n이거 봐줘",
            "병합 수집이랑 주택형은 다르다고",
            "어느 쪽으로 할까요? → A안 (목록을 오래된 순으로 보여 준다) (메모: B는 나중에)",
            "이거 아래에 고정되게 해"])
        self.assertEqual([m["n"] for m in messages], [1, 2, 3, 4, 5, 6, 7, 8])
        self.assertEqual(messages[0]["before"], "")
        # 교정·결정은 바로 앞 답과 함께 읽어야 뜻이 선다. 사이드체인 글이 끼어들면 안 된다.
        self.assertEqual(messages[1]["before"], "A안과 B안 중 A안을 추천합니다.")

    def test_until_stops_before_messages_after_the_distiller_call(self):
        transcript = lines(
            user("이전 요청", timestamp="2026-11-01T00:00:00Z"),
            user("이후 요청", timestamp="2026-11-02T00:00:00Z"),
        )
        self.assertEqual([m["text"] for m in human_messages(transcript, until="2026-11-01T12:00:00Z")], ["이전 요청"])


class TagTest(unittest.TestCase):
    def test_failed_call_is_shown_as_failure_not_as_no(self):
        def post(body, key):
            state = json.loads(body)["state"]["user_message"]
            if state == "실패할 메시지":
                raise OSError("403 Forbidden")
            return {"answers": {"correction": {"noul": 0.91}, "decision": {"noul": 0.12}}}

        sent = []
        def post(body, key, post=post):
            sent.append(json.loads(body)["state"]["user_message"])
            return post(body, key)

        long_paste = "<pasted_content id=\"a\">" + "이전 세션 기록 " * 1000 + "</pasted_content id=\"a\">\n아니 난 jev를 쓰고 싶다고"
        tag([{"n": 1, "text": long_paste, "before": ""}], "key", post)
        # 붙여 넣은 글이 길어도 사용자가 그 뒤에 쓴 말은 Jev에 가야 한다
        self.assertTrue(sent[-1].endswith("아니 난 jev를 쓰고 싶다고"))

        messages = tag([{"n": 1, "text": "아니 그게 아니라", "before": "답"},
                        {"n": 2, "text": "실패할 메시지", "before": "답"}], "key", post)
        self.assertEqual(messages[0]["jev"], {"correction": 0.91, "decision": 0.12})
        self.assertNotIn("jev", messages[1])
        output = render(messages)
        self.assertIn("[1] 교정 0.91 · 결정 0.12", output)
        self.assertIn("[2] Jev 실패(OSError: 403 Forbidden)", output)


class CommandLineTest(unittest.TestCase):
    def run_script(self, *args, transcript=None):
        records = transcript or [assistant("이 방식을 제안합니다: 목록을 오래된 순으로."), user("응 그걸로")]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
            f.write("\n".join(lines(*records)))
        self.addCleanup(os.unlink, f.name)
        env = {k: v for k, v in os.environ.items() if k != "TYPESAFE_API_KEY"}
        return subprocess.run([sys.executable, SCRIPT, f.name, *args], capture_output=True, text=True, env=env)

    def test_show_prints_the_proposal_the_user_answered(self):
        result = self.run_script("--show", "1")
        self.assertEqual(result.returncode, 0)
        self.assertIn("이 방식을 제안합니다: 목록을 오래된 순으로.", result.stdout)
        self.assertIn("응 그걸로", result.stdout)

    def test_list_clips_long_message_that_show_prints_in_full(self):
        long_text = "가" * 1500 + "끝에 있는 인용"
        listed = self.run_script(transcript=[user(long_text)])
        self.assertNotIn("끝에 있는 인용", listed.stdout)
        self.assertIn("…", listed.stdout)
        self.assertIn("끝에 있는 인용", self.run_script("--show", "1", transcript=[user(long_text)]).stdout)

    def test_show_rejects_a_number_out_of_range(self):
        result = self.run_script("--show", "2")
        self.assertNotEqual(result.returncode, 0)

    def test_jev_without_key_fails_instead_of_printing_untagged_list(self):
        result = self.run_script("--jev")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TYPESAFE_API_KEY", result.stderr)


if __name__ == "__main__":
    unittest.main()
