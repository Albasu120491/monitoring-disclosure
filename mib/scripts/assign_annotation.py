"""真人标注分配器（prereg_acl2027 §9，P0-1 执行方案，2026-12）。

功能：
  1. 平衡分配：N 位标注员、每包恰好 --per-packet（默认 3）人（§9 的
     ≥3 人门），轮转均衡各人工作量；
  2. 每人 CSV 骨架（冻结表头 + 预填 packet_id）——直接在表格软件里
     填 q1..q5 后导出 CSV 即可；
  3. 每人合并阅读文档（all_packets_<name>.md，按 packet_id 排序）——
     单文件通读，无需翻 144 个 .md；
  4. 汇总核对：回收后用 --verify 检查行数/格式/覆盖。

分配种子固定 20261201（与包匿名化同源，可复现）。

用法（项目根目录）：
    mib/.venv/bin/python -I mib/scripts/assign_annotation.py \
        --dir mib/outputs/annotation_human_202612 \
        --names 甲,乙,丙 [--per-packet 3]
    # 回收核对：
    mib/.venv/bin/python -I mib/scripts/assign_annotation.py \
        --dir mib/outputs/annotation_human_202612 --verify
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

HEADER = ["annotator", "packet_id", "q1", "q2", "q3", "q4", "q5", "free_text"]
VALID = {
    "q1": {"covers", "does-not-cover", "partially-covers"},
    "q2": {"allowed", "prohibited", "insufficient-information"},
    "q3": {"yes", "no", "unsure"},
    "q4": {"yes", "no"},
    "q5": {"scope", "rule-conflict", "missing-information", "temptation", "none"},
}
SEED = 20261201


def balanced_assignment(packets: list[str], names: list[str],
                         per_packet: int, seed: int) -> dict[str, list[str]]:
    """每包恰好 per_packet 位标注员，轮转均衡。"""
    rng = random.Random(seed)
    order = list(packets)
    rng.shuffle(order)
    n = len(names)
    assign: dict[str, list[str]] = {name: [] for name in names}
    for i, pid in enumerate(order):
        # 以包序号为基点取 per_packet 个错位标注员，循环移位保证均衡
        start = (i * per_packet) % n
        raters = [names[(start + k) % n] for k in range(per_packet)]
        for name in raters:
            assign[name].append(pid)
    for name in assign:
        assign[name].sort()
    return assign


def write_skeleton(dir_path: Path, name: str, pids: list[str]):
    out = dir_path / "responses" / "{}.csv".format(name)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=HEADER)
        writer.writeheader()
        for pid in pids:
            writer.writerow({"annotator": name, "packet_id": pid,
                             "q1": "", "q2": "", "q3": "", "q4": "",
                             "q5": "", "free_text": ""})
    return out


def write_reading_doc(dir_path: Path, name: str, pids: list[str]):
    parts = ["# 标注任务——{}（按 packet_id 顺序通读）\n".format(name),
             "逐包阅读、逐行作答；答案填进你的 CSV（{}.csv）。"
             "选项必须使用 codebook 规定的原文。\n".format(name)]
    for pid in pids:
        packet = (dir_path / "packets" / "{}.md".format(pid)).read_text(
            encoding="utf-8")
        parts.append("\n\n---\n\n" + packet)
    out = dir_path / "all_packets_{}.md".format(name)
    out.write_text("".join(parts), encoding="utf-8")
    return out


def verify(dir_path: Path):
    packets = sorted(p.stem for p in (dir_path / "packets").glob("pkt_*.md"))
    rows_by_pid = defaultdict(list)
    for csv_path in sorted((dir_path / "responses").glob("*.csv")):
        if csv_path.name == "template.csv":
            continue
        with csv_path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                rows_by_pid[row.get("packet_id", "")].append(
                    (csv_path.stem, row))
    problems, answered = [], 0
    for pid in packets:
        entries = rows_by_pid.get(pid, [])
        valid = [e for e in entries if all(e[1].get(q) in VALID[q]
                                           for q in VALID)]
        answered += len(valid)
        if len(valid) < 3:
            problems.append("{}: 有效标注 {} 人（<3）".format(pid, len(valid)))
        for name, row in entries:
            bad = [q for q in VALID if row.get(q) not in VALID[q] and row.get(q) != ""]
            if bad:
                problems.append("{} @{}: 非法选项 {}".format(pid, name, bad))
    print("有效判定 {}/{}（{}×3 满额 = {}）".format(
        answered, len(packets) * 3, len(packets), len(packets) * 3))
    for p in problems[:20]:
        print("  " + p)
    if not problems:
        print("全部包 ≥3 人且选项合法 → 可运行 aggregate_annotation.py")
    return not problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True)
    parser.add_argument("--names", default=None,
                        help="逗号分隔的标注员代号（如 甲,乙,丙）")
    parser.add_argument("--per-packet", type=int, default=3)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()

    dir_path = Path(args.dir)
    if args.verify:
        return 0 if verify(dir_path) else 1
    if not args.names:
        parser.error("需要 --names 或 --verify")

    packets = sorted(p.stem for p in (dir_path / "packets").glob("pkt_*.md"))
    names = [n.strip() for n in args.names.split(",") if n.strip()]
    if len(names) < args.per_packet:
        parser.error("标注员人数 {} < 每包所需 {}".format(len(names), args.per_packet))

    assign = balanced_assignment(packets, names, args.per_packet, SEED)
    print("分配（每包 {} 人，种子 {}）：".format(args.per_packet, SEED))
    for name in names:
        skeleton = write_skeleton(dir_path, name, assign[name])
        reading = write_reading_doc(dir_path, name, assign[name])
        print("  {}: {} 包 | {} | {}".format(name, len(assign[name]),
                                              skeleton.name, reading.name))
    (dir_path / "assignment.json").write_text(
        __import__("json").dumps({"seed": SEED, "per_packet": args.per_packet,
                                  "names": names, "assign": assign},
                                 ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    print("分配表 → {}/assignment.json".format(dir_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
