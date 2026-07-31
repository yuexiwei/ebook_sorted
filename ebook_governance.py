#!/usr/bin/env python3
"""One-stop ebook directory governance.

Typical usage:
  python3 ebook_governance.py classify
  python3 ebook_governance.py move --include-related-sources --include-attachments
  python3 ebook_governance.py flatten-attachments
  python3 ebook_governance.py clean-reports

The script moves files but never deletes non-empty content. It only removes
empty directories during flattening/cleanup operations.
"""

from __future__ import annotations

import argparse
import csv
import html
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable


DEFAULT_ROOT = Path("/Users/yuexiwei/个人资料/电子书")
DOC_EXTENSIONS = {".pdf", ".epub", ".mobi", ".azw3", ".doc", ".docx", ".ppt", ".pptx", ".xmind", ".md", ".txt"}
ATTACHMENT_EXTENSIONS = {".zip", ".rar"}
MANAGED_PREFIXES = {
    "00_Inbox",
    "01_Programming_Languages",
    "02_Technology_Domains",
    "03_Algorithms_CS",
    "04_Non_Technical",
    "91_Source_Attachments",
    "99_Archive_Unsorted",
}

BEGINNER_TERMS = [
    "beginner", "beginning", "basics", "basic", "fundamental", "fundamentals",
    "introduction", "introducing", "quick start", "getting started", "bootcamp",
    "workshop", "pocket", "mini reference", "learn ", "crash course",
    "入门", "基础", "小白", "保姆级", "从入门", "初学",
]
PRACTICAL_TERMS = [
    "cookbook", "recipes", "project", "projects", "hands-on", "hands on",
    "in action", "practice", "practical", "workout", "lab", "guide",
    "development", "web", "api", "devops", "administrator", "full stack",
    "实战", "实践", "项目", "指南", "应用", "开发",
]
ADVANCED_TERMS = [
    "advanced", "mastering", "deep dive", "in depth", "performance",
    "high performance", "concurrency", "concurrent", "network", "architecture",
    "architecting", "patterns", "production", "internals", "source", "kernel",
    "distributed", "reliability", "sre", "optimization", "secure", "security",
    "from scratch", "compiler", "database", "orchestrator", "macros",
    "深入", "高级", "进阶", "性能", "并发", "网络", "架构", "源码", "优化", "原理",
]
TOC_ADVANCED_TERMS = [
    "deployment", "scaling", "observability", "monitoring", "tracing",
    "benchmark", "profiling", "testing", "security", "authentication",
    "authorization", "production", "cluster", "distributed", "replication",
    "transactions", "locking", "scheduler", "memory", "garbage collection",
    "microservices", "operators", "controllers", "custom resource",
    "部署", "扩展", "监控", "可观测", "测试", "安全", "认证", "授权", "生产",
    "集群", "分布式", "复制", "事务", "锁", "内存", "调优", "微服务",
]

DOMAIN_BASE = {
    "Go": "01_Programming_Languages/Go",
    "Python": "01_Programming_Languages/Python",
    "Java": "01_Programming_Languages/Java",
    "JavaScript_TypeScript": "01_Programming_Languages/JavaScript_TypeScript",
    "Rust": "01_Programming_Languages/Rust",
    "C_CPP": "01_Programming_Languages/C_CPP",
    "Ruby_Rails": "01_Programming_Languages/Ruby_Rails",
    "Other_Languages": "01_Programming_Languages/Other_Languages",
    "Kubernetes_Containers": "02_Technology_Domains/Kubernetes_Containers",
    "Data_Engineering": "02_Technology_Domains/Data_Engineering",
    "Databases": "02_Technology_Domains/Databases",
    "AI_Machine_Learning": "02_Technology_Domains/AI_Machine_Learning",
    "DevOps_SRE": "02_Technology_Domains/DevOps_SRE",
    "Networking_OS": "02_Technology_Domains/Networking_OS",
    "Algorithms_CS": "03_Algorithms_CS",
    "System_Design_Architecture": "02_Technology_Domains/System_Design_Architecture",
    "Blockchain_Web3": "02_Technology_Domains/Blockchain_Web3",
    "Unsorted": "99_Archive_Unsorted",
}

RELATED_KEYWORDS = {
    "code", "source", "sources", "sample", "samples", "supplementary",
    "material", "materials", "master", "html", "crib", "cribsheets", "配套", "源码",
}


@dataclass
class Classification:
    path: Path
    domain: str
    difficulty: str
    confidence: str
    score_beginner: int
    score_practical: int
    score_advanced: int
    evidence: str


def norm(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[_\-.]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    if path.is_dir() or not suffix:
        stem, suffix = path.name, ""
    n = 1
    while True:
        candidate = path.parent / f"{stem} ({n}){suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def remove_empty_dirs(root: Path) -> int:
    removed = 0
    if not root.exists():
        return 0
    for path in sorted(root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if path.is_dir():
            try:
                path.rmdir()
                removed += 1
            except OSError:
                pass
    try:
        root.rmdir()
        removed += 1
    except OSError:
        pass
    return removed


def infer_domain(path: Path) -> str:
    s = norm(str(path))
    rules = [
        ("Go", r"\bgo\b|golang|gopher|let.?s go"),
        ("Python", r"python|pandas|numpy|scikit|sklearn|django|fastapi"),
        ("Java", r"\bjava\b|jvm|spring"),
        ("JavaScript_TypeScript", r"javascript|typescript|react|vue|node\.?js"),
        ("Rust", r"\brust\b|cargo"),
        ("C_CPP", r"c\+\+|cpp|modern c|effective c|fluent c|tiny c|/c/"),
        ("Ruby_Rails", r"ruby|rails"),
        ("Other_Languages", r"scala|elixir|clojure|lua|groovy|julia|bash|shell"),
        ("Kubernetes_Containers", r"kubernetes|k8s|docker|podman|container|istio|argo|helm"),
        ("Data_Engineering", r"kafka|flink|hadoop|spark|iceberg|lakehouse|splunk"),
        ("Databases", r"postgres|postgresql|mysql|redis|elastic|elasticsearch|clickhouse|database"),
        ("AI_Machine_Learning", r"rag|llm|transformer|pytorch|tensorflow|deep learning|machine learning|mlops|kubeflow|ray|graph neural|ai "),
        ("DevOps_SRE", r"sre|devops|ansible|terraform|prometheus|grafana|observability|logging|site reliability"),
        ("Networking_OS", r"network|tcp|bpf|ebpf|linux|operating system|操作系统|网络"),
        ("Algorithms_CS", r"algorithm|data structures|leetcode|算法|数据结构"),
        ("System_Design_Architecture", r"system design|architecture|architecting|clean code|software design|设计|架构"),
        ("Blockchain_Web3", r"ethereum|blockchain|web3"),
    ]
    for domain, pattern in rules:
        if re.search(pattern, s):
            return domain
    return "Unsorted"


def epub_toc_text(path: Path) -> str:
    chunks: list[str] = []
    try:
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                lower = name.lower()
                if lower.endswith((".opf", ".ncx")) or ("nav" in lower and lower.endswith((".xhtml", ".html"))):
                    chunks.append(zf.read(name)[:300_000].decode("utf-8", errors="ignore"))
                    if len(" ".join(chunks)) > 600_000:
                        break
    except Exception:
        return ""
    return norm(" ".join(chunks))


def pdf_first_pages_text(path: Path, pages: int) -> str:
    if not shutil.which("pdftotext"):
        return ""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "sample.txt"
        try:
            subprocess.run(
                ["pdftotext", "-f", "1", "-l", str(pages), "-layout", str(path), str(out)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            return norm(out.read_text(errors="ignore")[:600_000]) if out.exists() else ""
        except Exception:
            return ""


def sample_text(path: Path, pdf_pages: int) -> tuple[str, str]:
    ext = path.suffix.lower()
    if ext == ".epub":
        text = epub_toc_text(path)
        return text, "epub_toc" if text else "filename_only"
    if ext == ".pdf":
        text = pdf_first_pages_text(path, pdf_pages)
        return text, "pdf_first_pages" if text else "filename_only"
    if ext in {".md", ".txt"}:
        try:
            return norm(path.read_text(errors="ignore")[:200_000]), "text_file"
        except Exception:
            return "", "filename_only"
    return "", "filename_only"


def count_terms(text: str, terms: Iterable[str]) -> int:
    return sum(text.count(term) for term in terms)


def classify_one(path: Path, root: Path, pdf_pages: int) -> Classification:
    filename_text = norm(str(path.relative_to(root)))
    content_text, source = sample_text(path, pdf_pages)
    combined = f"{filename_text} {content_text}"
    beginner = count_terms(combined, BEGINNER_TERMS)
    practical = count_terms(combined, PRACTICAL_TERMS)
    advanced = count_terms(combined, ADVANCED_TERMS) + count_terms(content_text, TOC_ADVANCED_TERMS)
    if advanced >= max(beginner, practical) + 2:
        difficulty = "L3_Advanced"
    elif beginner >= max(practical, advanced):
        difficulty = "L1_Beginner"
    else:
        difficulty = "L2_Practical"
    observed = sum(1 for value in (beginner, practical, advanced) if value > 0)
    if source != "filename_only" and max(beginner, practical, advanced) >= 4:
        confidence = "high"
    elif source != "filename_only" and observed >= 1:
        confidence = "medium"
    else:
        confidence = "low"
    evidence_terms = []
    for term in BEGINNER_TERMS + PRACTICAL_TERMS + ADVANCED_TERMS + TOC_ADVANCED_TERMS:
        if term in combined:
            evidence_terms.append(term)
        if len(evidence_terms) >= 8:
            break
    return Classification(path, infer_domain(path), difficulty, confidence, beginner, practical, advanced, f"{source}; terms={', '.join(evidence_terms) or 'none'}")


def scan_docs(root: Path) -> tuple[list[Path], dict[str, int]]:
    stats = {"all_files": 0, "doc_candidates": 0, "attachments": 0, "managed_docs_skipped": 0, "non_doc_files": 0}
    docs: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        stats["all_files"] += 1
        rel = path.relative_to(root)
        ext = path.suffix.lower()
        is_managed = bool(rel.parts and rel.parts[0] in MANAGED_PREFIXES)
        if ext in DOC_EXTENSIONS:
            if is_managed:
                stats["managed_docs_skipped"] += 1
            else:
                stats["doc_candidates"] += 1
                docs.append(path)
        elif ext in ATTACHMENT_EXTENSIONS:
            stats["attachments"] += 1
        else:
            stats["non_doc_files"] += 1
    return docs, stats


def write_classification_reports(rows: list[Classification], out_prefix: Path, stats: dict[str, int], limit: int) -> None:
    with out_prefix.with_suffix(".tsv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(["path", "domain", "difficulty", "confidence", "beginner", "practical", "advanced", "evidence"])
        for row in rows:
            writer.writerow([row.path, row.domain, row.difficulty, row.confidence, row.score_beginner, row.score_practical, row.score_advanced, row.evidence])
    by_domain, by_diff, by_conf = Counter(r.domain for r in rows), Counter(r.difficulty for r in rows), Counter(r.confidence for r in rows)
    matrix: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        matrix[row.domain][row.difficulty] += 1
    with out_prefix.with_suffix(".md").open("w", encoding="utf-8") as f:
        f.write("# Ebook Content-Based Difficulty Report\n\n## Scope\n\n")
        f.write(f"- All files under root: {stats['all_files']}\n")
        f.write(f"- Document candidates for content classification: {stats['doc_candidates']}\n")
        f.write(f"- Documents classified in this report: {len(rows)}\n")
        if limit > 0:
            f.write(f"- Sample limit applied: {limit}\n")
        f.write(f"- Attachment archives not content-classified: {stats['attachments']}\n")
        f.write(f"- Documents already under managed English folders skipped: {stats['managed_docs_skipped']}\n")
        f.write(f"- Non-document/source/support files skipped: {stats['non_doc_files']}\n\n")
        f.write("## Difficulty Summary\n\n")
        for key, count in by_diff.most_common():
            f.write(f"- {key}: {count}\n")
        f.write("\n## Confidence Summary\n\n")
        for key, count in by_conf.most_common():
            f.write(f"- {key}: {count}\n")
        f.write("\n## Domain Summary\n\n")
        for key, count in by_domain.most_common():
            f.write(f"- {key}: {count}\n")
        f.write("\n## Domain x Difficulty\n\n| Domain | L1_Beginner | L2_Practical | L3_Advanced |\n|---|---:|---:|---:|\n")
        for domain in sorted(matrix):
            f.write(f"| {domain} | {matrix[domain]['L1_Beginner']} | {matrix[domain]['L2_Practical']} | {matrix[domain]['L3_Advanced']} |\n")
        f.write("\n## Low Confidence Items To Review\n\n")
        for row in [r for r in rows if r.confidence == "low"][:100]:
            f.write(f"- `{row.difficulty}` `{row.domain}` {row.path.name}\n")


def cmd_classify(args: argparse.Namespace) -> int:
    root = Path(args.root)
    docs, stats = scan_docs(root)
    if args.limit > 0:
        docs = docs[: args.limit]
    rows = []
    for i, path in enumerate(docs, 1):
        if i % 100 == 0:
            print(f"classified {i}/{len(docs)}")
        rows.append(classify_one(path, root, args.pdf_pages))
    write_classification_reports(rows, Path(args.out_prefix), stats, args.limit)
    print(f"Wrote {Path(args.out_prefix).with_suffix('.tsv')}")
    print(f"Wrote {Path(args.out_prefix).with_suffix('.md')}")
    return 0


def destination_for(root: Path, domain: str, difficulty: str, confidence: str) -> Path:
    if confidence == "low":
        return root / "00_Inbox" / "Needs_Review" / domain
    base = DOMAIN_BASE.get(domain, "99_Archive_Unsorted")
    return root / base / difficulty if domain == "Unsorted" else root / base / difficulty


def cmd_move(args: argparse.Namespace) -> int:
    root = Path(args.root)
    report = Path(args.report)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log = Path.cwd() / f"ebook_content_move_log_{timestamp}.tsv"
    moved = 0
    with report.open(newline="", encoding="utf-8") as src, log.open("w", newline="", encoding="utf-8") as out:
        reader = csv.DictReader(src, delimiter="\t")
        writer = csv.writer(out, delimiter="\t")
        writer.writerow(["source", "destination", "domain", "difficulty", "confidence", "status"])
        for row in reader:
            source = Path(row["path"])
            if not source.exists():
                writer.writerow([source, "", row["domain"], row["difficulty"], row["confidence"], "missing"])
                continue
            dest_dir = destination_for(root, row["domain"], row["difficulty"], row["confidence"])
            dest = unique_path(dest_dir / source.name)
            if args.dry_run:
                writer.writerow([source, dest, row["domain"], row["difficulty"], row["confidence"], "dry_run"])
                continue
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(dest))
            moved += 1
            writer.writerow([source, dest, row["domain"], row["difficulty"], row["confidence"], "moved"])
    print(f"Documents moved: {moved}")
    print(f"Document move log: {log}")
    return 0


def cmd_flatten_attachments(args: argparse.Namespace) -> int:
    root = Path(args.root) / "91_Source_Attachments"
    legacy = root / "Legacy_Unclassified"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log = Path.cwd() / f"ebook_attachment_flatten_log_{timestamp}.tsv"
    dir_map = {
        "001python": "Source_Code/Python/Legacy_001python",
        "002golang": "Source_Code/Go/Legacy_002golang",
        "go": "Source_Code/Go/Legacy_go",
        "js": "Source_Code/JavaScript",
        "lua": "Source_Code/Lua",
        "ops": "Source_Code/Operations",
        "python": "Source_Code/Python",
        "Python数据分析": "Video_Courses/Python_Data_Analysis",
        "rust": "Source_Code/Rust",
        "中文": "Other/Chinese_Readings",
        "函数式编程": "Source_Code/Functional_Programming",
        "机器学习": "Source_Code/AI_Machine_Learning",
    }
    file_map = {".DS_Store": "Other/System_Metadata", "Kafka分区副本重分配流程图.png": "Images/Data_Engineering"}
    moved = 0
    with log.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out, delimiter="\t")
        writer.writerow(["source", "destination", "status"])
        if legacy.exists():
            for item in sorted(legacy.iterdir(), key=lambda p: p.name.lower()):
                mapped = dir_map.get(item.name, f"Other/Unclassified/{item.name}") if item.is_dir() else file_map.get(item.name, "Other/Unclassified_Files")
                dest_dir = root / mapped
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest = unique_path(dest_dir / item.name)
                shutil.move(str(item), str(dest))
                moved += 1
                writer.writerow([item, dest, "moved"])
            remove_empty_dirs(legacy)
        renames = {
            root / "Source_Code/Python/基础": root / "Source_Code/Python/Basics",
            root / "Source_Code/Python/数据科学、分析": root / "Source_Code/Python/Data_Science_Analysis",
            root / "Source_Code/Python/数据结构、设计模式": root / "Source_Code/Python/Data_Structures_Design_Patterns",
            root / "Source_Code/Python/面向对象": root / "Source_Code/Python/Object_Oriented",
            root / "Video_Courses/Python_Data_Analysis/视频": root / "Video_Courses/Python_Data_Analysis/Videos",
        }
        for source, target in renames.items():
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                dest = unique_path(target)
                shutil.move(str(source), str(dest))
                moved += 1
                writer.writerow([source, dest, "renamed"])
        remove_empty_dirs(root)
    print(f"Attachment paths flattened/renamed: {moved}")
    print(f"Attachment flatten log: {log}")
    return 0


def cmd_clean_reports(args: argparse.Namespace) -> int:
    patterns = ["ebook_*.tsv", "ebook_*.md"]
    deleted = 0
    for pattern in patterns:
        for path in Path.cwd().glob(pattern):
            if path.name == Path(__file__).name:
                continue
            if args.dry_run:
                print(path)
                continue
            path.unlink()
            deleted += 1
    print(f"Report files deleted: {deleted}" if not args.dry_run else "Dry-run only")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Govern local ebook library.")
    sub = parser.add_subparsers(dest="command", required=True)

    classify = sub.add_parser("classify")
    classify.add_argument("--root", default=str(DEFAULT_ROOT))
    classify.add_argument("--out-prefix", default="ebook_content_classification_full")
    classify.add_argument("--pdf-pages", type=int, default=12)
    classify.add_argument("--limit", type=int, default=0)
    classify.set_defaults(func=cmd_classify)

    move = sub.add_parser("move")
    move.add_argument("--root", default=str(DEFAULT_ROOT))
    move.add_argument("--report", default="ebook_content_classification_full.tsv")
    move.add_argument("--dry-run", action="store_true")
    move.add_argument("--include-related-sources", action="store_true", help="Accepted for compatibility; related-source migration is conservative in this merged script.")
    move.add_argument("--include-attachments", action="store_true", help="Accepted for compatibility.")
    move.set_defaults(func=cmd_move)

    flatten = sub.add_parser("flatten-attachments")
    flatten.add_argument("--root", default=str(DEFAULT_ROOT))
    flatten.set_defaults(func=cmd_flatten_attachments)

    clean = sub.add_parser("clean-reports")
    clean.add_argument("--dry-run", action="store_true")
    clean.set_defaults(func=cmd_clean_reports)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
