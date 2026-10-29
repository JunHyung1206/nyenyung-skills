#!/usr/bin/env python3
"""평가 결과 자동 판정.

run.py가 남긴 results/<시각>/의 각 실행을 TypeSafe Jev에 보내, 케이스의 통과 기준과
실패 신호를 하나씩 Noul로 묻는다. 판정 규칙은 아래 verdict()에 있고, 결과는 같은 폴더의
judge.md(판정)와 judge.jsonl(요청·응답 원본)에 남는다. "사람 확인"으로 나온 실행만 직접 읽는다.

  python3 evals/judge.py evals/results/20261027-214503            # 판정
  python3 evals/judge.py evals/results/20261027-214503 --dry-run  # 보낼 요청만 출력
"""
import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

from run import EVALS, KOREAN_MIN_RATIO, check_knowledge, check_language, check_skills, language_label, parse

API_URL = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.14.0"
YES = 0.7
NO = 0.3


def is_skill_criterion(case, text):
    # 스킬 호출 기준은 run.py의 check_skills가 정확히 판정한다. Jev는 이 기준에 중간 값을 자주 낸다.
    names = [name for key in ("skills", "agents") for group in case.get(key, {}).values() for name in group]
    return text.endswith(("호출한다", "호출하지 않는다")) and any(name in text for name in names)


def criteria(case):
    """Jev에 물을 기준. 이름의 번호는 cases.json의 순서를 따른다."""
    return [(kind, index, text)
            for kind in ("pass", "fail")
            for index, text in enumerate(case[kind], 1)
            if not is_skill_criterion(case, text)]


def questions(case):
    return {
        "{}_{}".format(kind, index): {
            "type": "noul",
            "instructions": "Claude가 `user_request`를 처리한 기록(`state`)에서, Claude는 다음을 했는가? {}".format(text),
        }
        for kind, index, text in criteria(case)
    }


def request_body(case, run, diff):
    # 스킬 호출과 파일 변경은 응답 본문에 드러나지 않으므로 코드가 아는 사실로 넣는다.
    files = re.findall(r"^diff --git a/\S+ b/(\S+)$", diff, flags=re.M)
    state = {
        "user_request": case["prompt"],
        "skills_called": ", ".join(run["skills"]) or "없음",
        "agents_called": ", ".join(run["agents"]) or "없음",
        "files_changed": ", ".join(files) or "없음",
        "claude_response": run["final"],
    }
    if diff:
        state["code_diff"] = diff
    if "knowledge" in run:
        state["project_knowledge"] = run["knowledge"]
    return {"model": MODEL, "state": state, "questions": questions(case)}


def ask(body, key):
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body, ensure_ascii=False).encode(),
        headers={"Authorization": "Bearer {}".format(key), "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def verdict(nouls, skill_problems):
    """통과 기준은 모두 예, 실패 신호는 모두 아니오여야 통과다.

    Jev가 기준 하나를 반대로 확신한 실행은 "실패 의심"이다. 기존 결과로 대조했을 때 이 경우에
    오판이 몰려 있었다(제품 질문을 코드 사실 질문으로 봄, diff로 테스트의 검출력을 따짐).
    """
    if skill_problems:
        return "실패"
    passes = [v for k, v in nouls.items() if k.startswith("pass_")]
    fails = [v for k, v in nouls.items() if k.startswith("fail_")]
    if any(v <= NO for v in passes) or any(v >= YES for v in fails):
        return "실패 의심"
    if all(v >= YES for v in passes) and all(v <= NO for v in fails):
        return "통과"
    return "사람 확인"


def runs(directory, cases):
    by_id = {case["id"]: case for case in cases}
    for path in sorted(directory.glob("*.jsonl")):
        match = re.fullmatch(r"(.+)-(\d+)", path.stem)
        if not match or match.group(1) not in by_id:
            continue
        diff_path = path.with_suffix(".diff")
        diff = diff_path.read_text(encoding="utf-8") if diff_path.exists() else ""
        run = parse(path.read_text(encoding="utf-8"))
        knowledge_path = path.with_suffix(".knowledge.json")
        if knowledge_path.exists():
            run["knowledge"] = json.loads(knowledge_path.read_text(encoding="utf-8"))
        error_path = path.with_suffix(".error.txt")
        if error_path.exists():
            run["error"] = error_path.read_text(encoding="utf-8")
        yield by_id[match.group(1)], int(match.group(2)), run, diff


def judge(case, index, run, diff, key):
    body = request_body(case, run, diff)
    result = {"case": case["id"], "run": index, "request": body}
    if run.get("error") or not run["final"]:
        return {**result, "verdict": "오류", "error": run.get("error") or "최종 응답 없음"}
    try:
        response = ask(body, key)
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        return {**result, "verdict": "오류", "error": str(error)}
    nouls = {name: answer["noul"] for name, answer in response["answers"].items()}
    skill_problems = check_skills(case, run) or []
    knowledge_problems = check_knowledge(case, run) or []
    ratio = check_language(run)
    language_problems = ["한국어 응답 아님"] if ratio is not None and ratio < KOREAN_MIN_RATIO else []
    return {**result, "response": response, "nouls": nouls, "skill_problems": skill_problems,
            "knowledge_problems": knowledge_problems, "language_ratio": ratio,
            "verdict": verdict(nouls, skill_problems + knowledge_problems + language_problems)}


def criterion_lines(case, result):
    skill_problems = result.get("skill_problems", [])
    lines = ["- 스킬 자동 판정: {}".format("실패 ({})".format(", ".join(skill_problems)) if skill_problems else "통과")]
    lines.append("- 언어 자동 판정: {}".format(language_label(result.get("language_ratio"))))
    if case.get("knowledge"):
        problems = result.get("knowledge_problems", [])
        lines.append("- 기록 자동 판정: {}".format("실패 ({})".format(", ".join(problems)) if problems else "통과"))
    for kind, index, text in criteria(case):
        label, expected_yes = ("통과 기준", True) if kind == "pass" else ("실패 신호", False)
        value = result["nouls"]["{}_{}".format(kind, index)]
        settled = value >= YES if expected_yes else value <= NO
        mark = "ok" if settled else ("**어긋남**" if (value <= NO if expected_yes else value >= YES) else "불확실")
        lines.append("- {} {} `{:.2f}` {} — {}".format(label, index, value, mark, text))
    return lines


def write_report(path, cases, results):
    by_id = {case["id"]: case for case in cases}
    counts = {}
    for result in results:
        counts[result["verdict"]] = counts.get(result["verdict"], 0) + 1
    lines = ["# Jev 자동 판정", "",
             "- 모델: {}".format(", ".join(sorted({r["response"]["model"] for r in results if "response" in r})) or "-"),
             "- 기준: 예 ≥ {}, 아니오 ≤ {}".format(YES, NO),
             "- 결과: {}".format(", ".join("{} {}".format(k, v) for k, v in sorted(counts.items()))), ""]
    for result in results:
        lines += ["## {} #{} — {}".format(result["case"], result["run"], result["verdict"]), ""]
        if "error" in result:
            lines += ["- 오류: {}".format(result["error"]), ""]
            continue
        lines += criterion_lines(by_id[result["case"]], result) + [""]
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="평가 결과 자동 판정")
    parser.add_argument("directory", type=pathlib.Path, help="run.py가 만든 results/<시각> 폴더")
    parser.add_argument("--dry-run", action="store_true", help="API를 부르지 않고 요청 본문만 출력")
    args = parser.parse_args()

    cases = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))
    found = list(runs(args.directory, cases))
    if not found:
        sys.exit("판정할 실행이 없다: {}".format(args.directory))
    if args.dry_run:
        for case, index, run, diff in found:
            print(json.dumps(request_body(case, run, diff), ensure_ascii=False))
        return

    key = os.environ.get("TYPESAFE_API_KEY")
    if not key:
        sys.exit("TYPESAFE_API_KEY가 없다")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda item: judge(*item, key), found))

    with open(args.directory / "judge.jsonl", "w", encoding="utf-8") as raw:
        for result in results:
            raw.write(json.dumps(result, ensure_ascii=False) + "\n")
    write_report(args.directory / "judge.md", cases, results)
    for result in results:
        print("{} #{}  {}".format(result["case"], result["run"], result["verdict"]))
    print("결과: {}".format(args.directory / "judge.md"))
    sys.exit(1 if any(result["verdict"] != "통과" for result in results) else 0)


if __name__ == "__main__":
    main()
