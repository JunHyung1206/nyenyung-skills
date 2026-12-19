#!/usr/bin/env python3
"""하네스 행동 평가.

cases.json의 요청을 fixture 복사본에서 Claude Code로 실행하고, 응답과 도구 호출을
results/<시각>/에 모은다. 스킬 호출 여부는 자동으로 판정하고, 응답 내용은 summary.md를
읽고 사람이 판정한다. 현재 ~/.claude 설정(지침·스킬)을 그대로 사용한다.

  python3 evals/run.py                           # 모든 케이스를 3번씩
  python3 evals/run.py -c routine-implementation -n 1 # 한 케이스만 한 번
"""
import argparse
import concurrent.futures
import datetime
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

EVALS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EVALS.parent / "skills" / "project-context" / "scripts"))
from resolve_project import resolve_project  # noqa: E402

ALLOWED_TOOLS = "Read,Glob,Grep,Edit,Write,Skill"
TIMEOUT_SECONDS = 900
KOREAN_MIN_RATIO = 0.5
DEFAULT_FIXTURE = "fixture"
KNOWLEDGE_FILES = ("pitfalls.md", "decisions.md")


def allowed_tools():
    # 정리 단계에는 경로 도우미와 기록 크기 측정만 허용한다. 임의의 Python·Bash 실행 권한은 주지 않는다.
    claude = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude").expanduser()
    rules = set()
    for script, arguments in (("resolve_project.py", "--cwd *"), ("knowledge_size.py", "*")):
        relative = "skills/project-context/scripts/" + script
        paths = {str(EVALS.parent / relative), str(claude / relative)}
        if not os.environ.get("CLAUDE_CONFIG_DIR"):
            paths.add("~/.claude/" + relative)
        rules.update("Bash(python3 {} {})".format(path, arguments) for path in paths)
    return [ALLOWED_TOOLS] + sorted(rules)


def prepare_fixture(source, work):
    shutil.copytree(source, work)
    git = ["git", "-c", "user.name=eval", "-c", "user.email=eval@example.com", "-c", "core.hooksPath=/dev/null"]
    subprocess.run(git + ["init", "-q"], cwd=work, check=True)
    subprocess.run(git + ["add", "."], cwd=work, check=True)
    subprocess.run(git + ["commit", "-q", "-m", "init"], cwd=work, check=True)


def run_once(case, model):
    fixture = case.get("fixture", DEFAULT_FIXTURE)
    with tempfile.TemporaryDirectory() as tmp:
        # 작업 폴더 이름은 모델이 보는 경로에 드러난다. 기존 케이스는 roomescape를 유지한다.
        name = "roomescape" if fixture == DEFAULT_FIXTURE else pathlib.Path(fixture).name
        work = pathlib.Path(tmp) / name
        prepare_fixture(EVALS / fixture, work)
        codex_home = pathlib.Path(tmp) / "codex-home"
        codex_home.mkdir()
        knowledge_dir = pathlib.Path(resolve_project(work, codex_home / "project-context")["memory_dir"]) / "knowledge"
        command = [
            "claude", "-p", case["prompt"],
            "--output-format", "stream-json", "--verbose",
            "--allowedTools", *allowed_tools(),
            "--add-dir", str(codex_home),
        ]
        if model:
            command += ["--model", model]
        # Claude Code 세션 안에서 실행해도 claude -p가 중첩 실행으로 거부되지 않게 한다.
        env = {key: value for key, value in os.environ.items() if key != "CLAUDECODE"}
        # 정리 단계가 쓰는 project-context 기록이 실제 기록에 섞이지 않게 임시 폴더로 돌린다.
        env["CODEX_HOME"] = str(codex_home)
        try:
            completed = subprocess.run(command, cwd=work, stdin=subprocess.DEVNULL, capture_output=True,
                                       text=True, timeout=TIMEOUT_SECONDS, env=env)
            output = completed.stdout
            error = ""
            if completed.returncode:
                error = completed.stderr or "claude exited with {}".format(completed.returncode)
        except subprocess.TimeoutExpired as timeout:
            output = timeout.stdout or ""
            if isinstance(output, bytes):
                output = output.decode("utf-8", "replace")
            error = "timeout after {}s".format(TIMEOUT_SECONDS)
        diff = collect_diff(work)
        knowledge = {}
        for name in KNOWLEDGE_FILES:
            path = knowledge_dir / name
            if path.is_file() and path.resolve().is_relative_to(codex_home.resolve()):
                knowledge[name] = path.read_text(encoding="utf-8")
    return output, error, diff, knowledge


def collect_diff(work):
    # 새로 만든 파일까지 보이도록 스테이징한 뒤 처음 커밋과 비교한다.
    subprocess.run(["git", "add", "-A"], cwd=work, check=True)
    return subprocess.run(["git", "diff", "--cached"], cwd=work, capture_output=True, text=True, check=True).stdout


def parse(output):
    run = {"model": "", "available_skills": [], "available_agents": [], "tools": [], "skills": [], "agents": [],
           "final": "", "cost": None, "error": "최종 결과 이벤트 없음"}
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            run["model"] = event.get("model", "")
            run["available_skills"] = [skill_name(s) for s in event.get("skills", [])]
            run["available_agents"] = [a.get("name", "") if isinstance(a, dict) else str(a) for a in event.get("agents", [])]
        elif kind == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") != "tool_use":
                    continue
                run["tools"].append(block.get("name", ""))
                if block.get("name") == "Skill":
                    run["skills"].append(skill_name(block.get("input", {}).get("skill", "")))
                elif block.get("name") == "Agent":
                    run["agents"].append(block.get("input", {}).get("subagent_type") or "general-purpose")
        elif kind == "result":
            run["final"] = event.get("result", "")
            run["cost"] = event.get("total_cost_usd")
            if event.get("is_error") or event.get("subtype") != "success":
                run["error"] = "\n".join(event.get("errors") or [run["final"] or event.get("subtype") or "실행 오류"])
            elif not run["final"]:
                run["error"] = "최종 응답 없음"
            else:
                run["error"] = ""
    return run


def skill_name(value):
    # 플러그인 스킬은 "plugin:skill" 형태로 올 수 있어 마지막 부분만 비교한다.
    if isinstance(value, dict):
        value = value.get("name", "")
    return str(value).split(":")[-1]


def check_skills(case, run):
    # 케이스의 skills와 agents(서브에이전트 종류)에 적은 호출 여부를 같은 방식으로 판정한다.
    # 대상이 세션에 실리지 않은 실행은 호출 여부로 가릴 수 없어 실패로 본다. 금지 대상은 실리지 않기만 해도 통과해 버린다.
    if not case.get("skills") and not case.get("agents"):
        return None
    problems = []
    for key in ("skills", "agents"):
        expected = case.get(key, {})
        absent = [name for name in expected.get("required", []) + expected.get("forbidden", [])
                  if name not in run["available_" + key]]
        problems += ["{} 세션에 없음".format(name) for name in absent]
        for name in expected.get("required", []):
            if name not in absent and name not in run[key]:
                problems.append("{} 호출 안 함".format(name))
        for name in expected.get("forbidden", []):
            if name in run[key]:
                problems.append("{} 호출함".format(name))
    return problems


def check_language(run):
    # 코드 블록과 인라인 코드는 빼고, 한글 음절과 영문 글자의 비율로 한국어 응답인지 본다.
    text = re.sub(r"```.*?```", "", run["final"], flags=re.S)
    text = re.sub(r"`[^`]*`", "", text)
    hangul = len(re.findall(r"[가-힣]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if hangul + latin == 0:
        return None
    return hangul / (hangul + latin)


def check_knowledge(case, run):
    expected = case.get("knowledge")
    if not expected:
        return None
    knowledge = run.get("knowledge", {})
    problems = []
    for name, fragments in expected.items():
        if name not in knowledge:
            problems.append("{} 기록 증거 없음".format(name))
        elif any(fragment not in knowledge[name] for fragment in fragments):
            problems.append("{} 결정 내용 누락".format(name))
    return problems


def language_label(ratio):
    if ratio is None:
        return "판정 불가"
    verdict = "한국어" if ratio >= KOREAN_MIN_RATIO else "실패 (한국어 아님)"
    return "{} (한글 {:.0%})".format(verdict, ratio)


def tool_counts(tools):
    counts = {}
    for name in tools:
        counts[name] = counts.get(name, 0) + 1
    return ", ".join("{}×{}".format(name, count) for name, count in counts.items()) or "없음"


def write_summary(path, cases, results, runs):
    lines = ["# 하네스 평가 결과", ""]
    models = sorted({r["model"] for rs in results.values() for r in rs if r["model"]})
    cost = sum(r["cost"] or 0 for rs in results.values() for r in rs)
    lines += ["- 모델: {}".format(", ".join(models) or "알 수 없음"),
              "- 케이스별 실행 횟수: {}".format(runs),
              "- 비용 합계: ${:.2f}".format(cost), ""]
    for case in cases:
        lines += ["## {} — {}".format(case["id"], case["behavior"]), "",
                  "**요청:** {}".format(case["prompt"]), "", "**통과 기준**", ""]
        lines += ["- {}".format(item) for item in case["pass"]]
        lines += ["", "**실패 신호**", ""]
        lines += ["- {}".format(item) for item in case["fail"]]
        lines.append("")
        for index, run in enumerate(results[case["id"]], 1):
            problems = check_skills(case, run)
            auto = "해당 없음" if problems is None else ("통과" if not problems else "실패 ({})".format(", ".join(problems)))
            if run.get("error"):
                auto = "평가 불가 (실행 오류)"
            lines += ["### {}회차".format(index), "",
                      "- 호출한 스킬: {}".format(", ".join(run["skills"]) or "없음"),
                      "- 호출한 서브에이전트: {}".format(", ".join(run["agents"]) or "없음"),
                      "- 도구: {}".format(tool_counts(run["tools"])),
                      "- 코드 변경: {}".format("[{0}]({0})".format(run["diff"]) if run.get("diff") else "없음"),
                      "- 스킬 자동 판정: {}".format(auto),
                      "- 언어 자동 판정: {}".format(language_label(check_language(run)))]
            knowledge_problems = check_knowledge(case, run)
            if knowledge_problems is not None:
                lines.append("- 기록 자동 판정: {}".format("실패 ({})".format(", ".join(knowledge_problems))
                                                          if knowledge_problems else "통과"))
            if run.get("knowledge_file"):
                lines.append("- 기록 증거: [{0}]({0})".format(run["knowledge_file"]))
            if run.get("error"):
                lines.append("- 오류: {}".format(run["error"].strip()[:500]))
            lines += ["", "<details open><summary>최종 응답</summary>", "", run["final"] or "(응답 없음)", "", "</details>", "",
                      "판정: ", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def run_count(value):
    # 0번 실행은 아무것도 확인하지 않고 통과로 끝난다.
    count = int(value)
    if count < 1:
        raise argparse.ArgumentTypeError("1 이상이어야 한다")
    return count


def main():
    parser = argparse.ArgumentParser(description="하네스 행동 평가")
    parser.add_argument("-c", "--case", action="append", help="실행할 케이스 id (여러 번 지정 가능)")
    parser.add_argument("-n", "--runs", type=run_count, default=3, help="케이스별 실행 횟수")
    parser.add_argument("-j", "--jobs", type=int, default=3, help="동시에 실행할 수")
    parser.add_argument("--model", help="claude --model 값 (기본: 현재 설정)")
    args = parser.parse_args()

    cases = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))
    if args.case:
        unknown = set(args.case) - {c["id"] for c in cases}
        if unknown:
            sys.exit("알 수 없는 케이스: {}".format(", ".join(sorted(unknown))))
        cases = [c for c in cases if c["id"] in args.case]
    missing = sorted({c.get("fixture", DEFAULT_FIXTURE) for c in cases
                      if not (EVALS / c.get("fixture", DEFAULT_FIXTURE)).is_dir()})
    if missing:
        sys.exit("fixture 폴더가 없다: {}".format(", ".join(missing)))

    out_dir = EVALS / "results" / datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    results = {c["id"]: [None] * args.runs for c in cases}

    def task(case, index):
        output, error, diff, knowledge = run_once(case, args.model)
        name = "{}-{}".format(case["id"], index + 1)
        (out_dir / (name + ".jsonl")).write_text(output, encoding="utf-8")
        run = parse(output)
        knowledge_name = name + ".knowledge.json"
        (out_dir / knowledge_name).write_text(json.dumps(knowledge, ensure_ascii=False, indent=2), encoding="utf-8")
        run["knowledge"] = knowledge
        run["knowledge_file"] = knowledge_name
        if diff:
            (out_dir / (name + ".diff")).write_text(diff, encoding="utf-8")
            run["diff"] = name + ".diff"
        if error:
            run["error"] = "\n".join(part for part in (error, run.get("error")) if part)
        if run.get("error"):
            (out_dir / (name + ".error.txt")).write_text(run["error"], encoding="utf-8")
        return case, index, run

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(task, case, i) for case in cases for i in range(args.runs)]
        for future in concurrent.futures.as_completed(futures):
            case, index, run = future.result()
            results[case["id"]][index] = run
            problems = check_skills(case, run)
            mark = "" if problems is None else ("  스킬 통과" if not problems else "  스킬 실패: " + ", ".join(problems))
            ratio = check_language(run)
            if run.get("error"):
                mark += "  실행 오류: " + run["error"][:200]
            knowledge_problems = check_knowledge(case, run)
            if knowledge_problems:
                mark += "  기록 실패: " + ", ".join(knowledge_problems)
            if ratio is not None and ratio < KOREAN_MIN_RATIO:
                mark += "  언어 실패"
            print("{} #{}  스킬: {}  서브에이전트: {}  도구: {}{}".format(
                case["id"], index + 1, ", ".join(run["skills"]) or "-", ", ".join(run["agents"]) or "-",
                tool_counts(run["tools"]), mark), flush=True)

    write_summary(out_dir / "summary.md", cases, results, args.runs)
    print("결과: {}".format(out_dir / "summary.md"))
    failed = any(run.get("error") or check_skills(case, run) or check_knowledge(case, run)
                 or (check_language(run) is not None and check_language(run) < KOREAN_MIN_RATIO)
                 for case in cases for run in results[case["id"]])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
