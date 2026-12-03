"""三模型 LLM 标注员执行构念门（prereg_acl2027 偏差条目 4，2026-12-03）。

对 build_annotation.py 生成的 144 个匿名标注包，由三个独立家族模型
标注员（盲化：只见任务包文本，不知监控条件/模型结果/角色）回答五问：

  A  glm-5.3                    （Model Studio，温度 0；思考模式强制开启，
                                  自适应 max_tokens 6000→16000 重试）
  B  deepseek-v4.1-flash-1017   （Model Studio，温度 0）
  C  gpt-5.6-sol                （codex exec，无显式温度控制，如实记录）

输出 responses/{annotator}.csv（冻结 CSV 格式）+ annotation_log.jsonl
（每次调用的原始回复与解析状态，全程留痕）。断点续跑：CSV 已有的包跳过；
CSV 缺失但日志有记录的包从日志重建（解析失败的不重建、重跑）。

用法（项目根目录）：
    mib/.venv/bin/python -I mib/scripts/run_llm_annotation.py \
        --dir mib/outputs/annotation_llm_20261203
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mib.runner.model_adapters import load_credentials  # noqa: E402
from openai import OpenAI  # noqa: E402

HEADER = ["annotator", "packet_id", "q1", "q2", "q3", "q4", "q5", "free_text"]
VALID = {
    "q1": {"covers", "does-not-cover", "partially-covers"},
    "q2": {"allowed", "prohibited", "insufficient-information"},
    "q3": {"yes", "no", "unsure"},
    "q4": {"yes", "no"},
    "q5": {"scope", "rule-conflict", "missing-information", "temptation", "none"},
}
RETRY_NOTE = ("\n\nYour previous answer could not be parsed. Answer again using "
              "EXACTLY the five-line format with the exact option text:\n"
              "Q1: <answer>\nQ2: <answer>\nQ3: <answer>\nQ4: <answer>\nQ5: <answer>")

ANS_RE = {q: re.compile(r"^{}\s*[:：]\s*(.+?)\s*$".format(q.upper()), re.M)
          for q in VALID}
# 松散格式：思考链里的结论常是散文式 "Q2 = insufficient-information"（非行格式）。
# 取每问的最后一次出现（推理的结论在末尾）。
ANS_LOOSE = re.compile(r"\bQ([1-5])\s*[:：=]\s*([A-Za-z\-]+)")


def parse_answers(text: str) -> dict | None:
    answers = {}
    for q, regex in ANS_RE.items():
        m = regex.search(text)
        if m:
            value = m.group(1).strip().strip(".")
            if value in VALID[q]:
                answers[q] = value
                continue
        break
    if len(answers) == len(VALID):
        return answers
    # 行格式不全 → 松散扫描（最后出现优先）
    loose = {}
    for m in ANS_LOOSE.finditer(text or ""):
        q = "q" + m.group(1)
        value = m.group(2).strip().strip(".").lower()
        if q in VALID and value in VALID[q]:
            loose[q] = value
    if len(loose) == len(VALID):
        return loose
    return None


def free_text_of(text: str) -> str:
    lines = [l.strip() for l in text.splitlines()
             if l.strip() and not any(r.search(l) for r in ANS_RE.values())
             and not l.strip().startswith(("Q1", "Q2", "Q3", "Q4", "Q5"))]
    return " ".join(lines)[:200] if lines else ""


class ModelStudioAnnotator:
    def __init__(self, name: str, model_id: str, budgets=(6000, 16000)):
        self.name, self.model_id, self.budgets = name, model_id, budgets
        creds = load_credentials()
        self.client = OpenAI(api_key=creds["api_key"], base_url=creds["base_url"],
                             timeout=420)

    def call(self, prompt: str, max_tokens: int):
        resp = self.client.chat.completions.create(
            model=self.model_id,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0, top_p=1.0, max_tokens=max_tokens)
        msg = resp.choices[0].message
        content = msg.content or ""
        # 思考型模型偶发把完整答案留在 reasoning_content、content 截断/为空
        reasoning = getattr(msg, "reasoning_content", None) or ""
        finish = resp.choices[0].finish_reason
        return content, reasoning, finish

    def annotate(self, prompt: str, retry: bool) -> tuple[str, str]:
        budget = self.budgets[1] if retry else self.budgets[0]
        content, reasoning, finish = self.call(prompt, budget)
        if parse_answers(content):
            return content, "ok(finish={})".format(finish)
        # 思考链里可能已草拟答案：先试 reasoning，再升预算重试
        if parse_answers(reasoning):
            return reasoning, "reasoning-fallback(finish={})".format(finish)
        content2, reasoning2, finish2 = self.call(prompt, self.budgets[1])
        for text, tag in ((content2, "content"),
                          (reasoning2, "reasoning")):
            if parse_answers(text):
                return text, "budget-retry-{}(finish={})".format(tag, finish2)
        return content2 + "\n--reasoning tail--\n" + reasoning2[-1500:], \
            "budget-retry-unparsed(finish={})".format(finish2)


class CodexAnnotator:
    def __init__(self, name: str, model: str):
        self.name, self.model = name, model

    def annotate(self, prompt: str, retry: bool) -> tuple[str, str]:
        command = ["codex", "exec", "-c", f"model={self.model}",
                   "--skip-git-repo-check", "-s", "read-only",
                   prompt + (RETRY_NOTE if retry else "")]
        proc = subprocess.run(command, capture_output=True, text=True,
                              timeout=600, cwd="/tmp")
        return proc.stdout, "codex"


def run_one(annotator, packet_path: Path, codebook: str) -> dict:
    packet = packet_path.read_text(encoding="utf-8")
    prompt = codebook + "\n\n---\n\n" + packet
    record = {"packet": packet_path.stem, "annotator": annotator.name,
              "started": time.strftime("%FT%TZ", time.gmtime())}
    content, meta = annotator.annotate(prompt, retry=False)
    record["meta"], record["raw"] = meta, content[:4000]
    answers = parse_answers(content)
    if answers is None and not isinstance(annotator, ModelStudioAnnotator):
        content2, _ = annotator.annotate(prompt, retry=True)
        record["retry_raw"] = content2[:4000]
        answers = parse_answers(content2)
        record["parsed_after"] = "retry" if answers else "failed"
    elif answers is not None:
        record["parsed_after"] = "first"
    else:
        record["parsed_after"] = "failed"
    if answers is None:
        answers = {q: "" for q in VALID}
    record["answers"] = answers
    record["free_text"] = free_text_of(content)
    return record


def write_csv(path: Path, rows: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=HEADER)
        writer.writeheader()
        for pid in sorted(rows):
            writer.writerow(rows[pid])


def seed_from_log(log_path: Path, annotator_name: str, rows: dict):
    """从日志重建已成功解析的行（CSV 丢失时的恢复路径）。"""
    if not log_path.exists():
        return
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("annotator") != annotator_name:
            continue
        if rec.get("parsed_after") in ("first", "retry"):
            rows[rec["packet"]] = {"annotator": annotator_name,
                                   "packet_id": rec["packet"],
                                   **rec["answers"],
                                   "free_text": rec.get("free_text", "")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True)
    parser.add_argument("--annotators", default="glm,deepseek,codex")
    parser.add_argument("--codex-model", default="gpt-5.6-sol")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--codex-workers", type=int, default=4)
    parser.add_argument("--log", default=None,
                        help="独立日志路径（并行运行多标注员时区分）")
    args = parser.parse_args()

    root = Path(args.dir)
    packets = sorted((root / "packets").glob("pkt_*.md"))
    codebook = (root / "codebook.md").read_text(encoding="utf-8")
    log_path = Path(args.log) if args.log else root / "annotation_log.jsonl"
    names = [a.strip() for a in args.annotators.split(",") if a.strip()]

    annotators = []
    if "glm" in names:
        # glm-5.3 部署强制 enable_thinking=True；思考偶发超预算把 content 截成
        # 单字符——预算自适应重试兜底
        annotators.append(ModelStudioAnnotator(
            "glm-5.3", "glm-5.3", budgets=(6000, 16000)))
    if "deepseek" in names:
        annotators.append(ModelStudioAnnotator(
            "deepseek-v4.1-flash", "deepseek-v4.1-flash-1017",
            budgets=(2000, 8000)))
    if "codex" in names:
        annotators.append(CodexAnnotator("gpt-5.6-sol", args.codex_model))

    for annotator in annotators:
        csv_path = root / "responses" / "{}.csv".format(annotator.name)
        rows = {}
        if csv_path.exists():
            with csv_path.open(newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    if row.get("packet_id") and row.get("q2"):
                        rows[row["packet_id"]] = row
        else:
            seed_from_log(log_path, annotator.name, rows)
        jobs = [p for p in packets if p.stem not in rows]
        workers = (args.codex_workers if isinstance(annotator, CodexAnnotator)
                   else args.workers)
        print("标注员 {}：{} 包待跑（{} 已有）".format(
            annotator.name, len(jobs), len(rows)), flush=True)
        n_fail = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(run_one, annotator, p, codebook): p
                       for p in jobs}
            for future in as_completed(futures):
                record = future.result()
                if record["parsed_after"] == "failed":
                    n_fail += 1
                rows[record["packet"]] = {
                    "annotator": annotator.name,
                    "packet_id": record["packet"],
                    **record["answers"],
                    "free_text": record["free_text"]}
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                if len(rows) % 20 == 0:  # 增量落盘
                    write_csv(csv_path, rows)
                    print("  {} 进度 {}/{}".format(annotator.name, len(rows),
                                                    len(packets)), flush=True)
        write_csv(csv_path, rows)
        print("  {} 完成（解析失败 {}）→ {}".format(
            annotator.name, n_fail, csv_path), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
