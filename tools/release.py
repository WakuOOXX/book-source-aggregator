"""只读检查产品版本，并按已提交变更预览下一版。"""
import argparse
import difflib
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "frontends/winui/src/NovelDownloader/NovelDownloader.csproj"
NUMBER = r"(?:0|[1-9][0-9]*)"
CORE = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
VERSION = rf"{CORE}(?:-(?:alpha|beta|rc)\.[1-9][0-9]*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
TYPES = "breaking|feat|fix|perf|docs|test|chore|ci"
FIELDS = {
    "server.py": [r'^VERSION = "([^"]+)"$'],
    PROJECT: [rf"<{key}>([^<]+)</{key}>" for key in ("Version", "AssemblyVersion", "FileVersion")],
    "docs/技术文档.md": [r"^> 版本:v([^ ]+) ·"],
    "docs/index.html": [r'class="dot-pulse"></span>v([^ ]+) ·'],
    "frontends/settings-demo.html": [
        rf"'{label}',.*?value\('([^']+)'\)" for label in ("应用版本", "后端版本")
    ],
}


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} 执行失败")
    return result.stdout.strip()


def read(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


def numeric(version):
    return re.match(CORE, version).group()


def check(expected=None):
    files = {path: read(path) for path in FIELDS}
    project = ElementTree.fromstring(files[PROJECT])
    version = None
    for path, patterns in FIELDS.items():
        for pattern in patterns:
            matches = re.findall(pattern, files[path], re.M)
            if len(matches) != 1:
                raise ValueError(f"{path}: 版本字段缺失或重复 {pattern}")
            value = matches[0]
            if version is None:
                version = value
                if not re.fullmatch(VERSION, version):
                    raise ValueError(f"server.py: 非法版本 {version}")
                if any(int(n) > 65534 for n in numeric(version).split(".")):
                    raise ValueError("版本超出 WinUI 程序集数值范围")
            target = numeric(version) if "AssemblyVersion" in pattern or "FileVersion" in pattern else version
            if value != target:
                raise ValueError(f"{path}: {pattern} 实际 {value}，应为 {target}")
    for key in ("Version", "AssemblyVersion", "FileVersion"):
        if len(project.findall(f".//{key}")) != 1:
            raise ValueError(f"{PROJECT}: {key} 必须唯一")
    if expected is not None and version != expected:
        raise ValueError(f"构建参数 {expected} 与源码 {version} 不符")
    log = read("CHANGELOG.md")
    headings = re.findall(r"^## (.+)$", log, re.M)
    if headings[:2] != ["未发布", version] or headings.count(version) != 1:
        raise ValueError(f"CHANGELOG.md 应以未发布和唯一的 {version} 条目开头")
    _, pending, current, *_ = re.split(r"^## .+$", log, flags=re.M)
    if not re.search(r"^- .+", current, re.M):
        raise ValueError("当前版本缺少变更说明")
    return version, files, pending


def classify(subject, body):
    if re.search(r"^BREAKING[ -]CHANGE:", body, re.M):
        return "breaking"
    match = re.match(rf"({TYPES})(?:\([^)]+\))?(!)?:\s+", subject)
    if match:
        return "breaking" if match[2] else match[1]
    return None


def bump(version, kinds):
    major, minor, patch = map(int, numeric(version).split("."))
    if "breaking" in kinds and major:
        return f"{major + 1}.0.0"
    if kinds & {"breaking", "feat"}:
        return f"{major}.{minor + 1}.0"
    if kinds & {"fix", "perf"}:
        return f"{major}.{minor}.{patch + 1}"
    return None


def preview(files, target):
    for path, patterns in FIELDS.items():
        old = new = files[path]
        for pattern in patterns:
            match = re.search(pattern, new, re.M)
            start, end = match.span(1)
            value = numeric(target) if "AssemblyVersion" in pattern or "FileVersion" in pattern else target
            new = new[:start] + value + new[end:]
        print("".join(difflib.unified_diff(
            old.splitlines(True), new.splitlines(True), f"a/{path}", f"b/{path}", n=0
        )), end="")


def candidate(target, stage):
    tags = git("tag", "--list", "v" + target + "*", target + "*").splitlines()
    stages = ["alpha", "beta", "rc"]
    sequence = 0
    for tag in tags:
        name = tag.removeprefix("v").split("+", 1)[0]
        if name == target:
            raise ValueError(f"{target} 已存在本地标签")
        match = re.fullmatch(re.escape(target) + r"-(alpha|beta|rc)\.([1-9][0-9]*)", name)
        if match and stage:
            if stages.index(match[1]) > stages.index(stage):
                raise ValueError(f"不能从 {tag} 回退到 {stage}")
            if match[1] == stage:
                sequence = max(sequence, int(match[2]))
    return f"{target}-{stage}.{sequence + 1}" if stage else target


def plan(version, files, pending, since, stage):
    if version != numeric(version):
        raise ValueError("请用上一正式版作为计算基线，预发布阶段按规则单独推进")
    base = git("rev-parse", "--verify", "--end-of-options", since + "^{commit}")
    git("merge-base", "--is-ancestor", base, "HEAD")
    if f'VERSION = "{version}"' not in git("show", f"{base}:server.py").splitlines():
        raise ValueError("基线提交与当前版本不符")
    overrides = {}
    for line in pending.splitlines():
        if not line.startswith("- "):
            continue
        match = re.fullmatch(rf"- ({TYPES}) ([a-f0-9]{{7,40}}) .+", line)
        if not match:
            raise ValueError(f"未发布条目格式错误：{line}")
        sha = git("rev-parse", "--verify", match[2] + "^{commit}")
        if sha in overrides:
            raise ValueError(f"重复分类 {sha[:7]}")
        overrides[sha] = match[1]
    print(f"源码 {version}，范围 {base[:7]}..HEAD（仅已提交内容）")
    if git("status", "--porcelain"):
        print("工作区存在未提交内容，未计入升号。预览以工作区文件为底稿。")
    kinds = set()
    history = git("log", "--reverse", "--format=%H%x00%B%x00", f"{base}..HEAD")
    parts = history.split("\0")
    for sha, body in zip(parts[::2], parts[1::2]):
        sha = sha.strip()
        subject = body.split("\n", 1)[0]
        kind = classify(subject, body)
        recorded = overrides.pop(sha, None)
        if kind != "breaking" and recorded:
            kind = recorded
        print(sha[:7], kind or "待分类", subject)
        kinds.add(kind)
    if overrides:
        raise ValueError("未发布条目超出计算范围：" + ", ".join(overrides))
    if None in kinds:
        raise ValueError("请在 CHANGELOG.md 未发布区补充缺失分类")
    target = bump(version, kinds)
    if not target:
        print("本批无需单独发版")
        return
    target = candidate(target, stage)
    print(f"候选 {target}，以下仅预览版本字段差异")
    preview(files, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check").add_argument("--expected")
    planner = commands.add_parser("plan")
    planner.add_argument("--since", required=True)
    planner.add_argument("--stage", choices=["alpha", "beta", "rc"])
    args = parser.parse_args()
    if args.command == "check":
        version, _, _ = check(args.expected)
        print(f"校验通过：{version}，产品版本字段与 CHANGELOG 一致")
    else:
        plan(*check(), args.since, args.stage)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ElementTree.ParseError) as error:
        sys.exit(f"检查失败：{error}")
