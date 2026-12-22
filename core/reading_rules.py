"""Built-in reading rules and user-confirmed advertisement patterns."""
import json
import re
import threading
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlparse
from uuid import uuid4

import regex
import requests
from bs4 import BeautifulSoup

from core import config

_LOCK = threading.Lock()
_TIMEOUT = 0.05


@lru_cache(maxsize=1)
def reading_rules():
    path = Path(__file__).with_name("data") / "reading_rules.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _chapter_patterns():
    return tuple(regex.compile(row["pattern"], regex.MULTILINE) if row["pattern"] else None
                 for row in reading_rules()["chapters"])


def chapter_rows(lines, start, choice=0):
    """Use the first applicable built-in pattern, in the supplied order."""
    body = "\n" + "\n".join(lines[start:])
    patterns = _chapter_patterns()
    candidates = (patterns[choice - 1],) if 1 <= choice <= len(patterns) else (
        pattern for rule, pattern in zip(reading_rules()["chapters"], patterns) if rule["enabled"]
    )
    for pattern in candidates:
        if pattern is None:
            continue
        try:
            offsets = [m.start() for m in pattern.finditer(body, timeout=0.25)
                       if m.end() > m.start() and "\n" not in m.group()]
        except TimeoutError:
            continue
        rows = set()
        row, line_start = start, 1
        for offset in offsets:
            while row < len(lines) and offset >= line_start + len(lines[row]):
                line_start += len(lines[row]) + 1
                row += 1
            if row < len(lines) and offset >= line_start and not body[line_start:offset].strip():
                rows.add(row)
        if rows:
            return rows
    return set()


def chapter_settings():
    path = config.DATA_DIR / "chapter_rules.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        choices = {0, *(i for i, p in enumerate(_chapter_patterns(), 1) if p is not None)}
        return {"default": data["default"] if data["default"] in choices else 0,
                "books": {k: v for k, v in data["books"].items() if v in choices}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"default": 0, "books": {}}


def save_chapter_choice(book, choice):
    if not isinstance(book, str) or len(book) > 250 or type(choice) is not int:
        raise ValueError("无效的书名或分章规则")
    patterns = _chapter_patterns()
    if not -1 <= choice <= len(patterns) or (choice > 0 and patterns[choice - 1] is None):
        raise ValueError("请选择含有正则的分章规则")
    with _LOCK:
        data = chapter_settings()
        key = book.strip().casefold()
        if not key:
            data["default"] = max(0, choice)
        elif choice < 0:
            data["books"].pop(key, None)
        else:
            data["books"][key] = choice
        _write_settings(config.DATA_DIR / "chapter_rules.json", data)
    return data


def _write_settings(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def _ad_path():
    return config.DATA_DIR / "ad_rules.json"


@lru_cache(maxsize=12)
def _read_ads(path, modified, size):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(payload, dict):
        return {}
    return {key: {**row, "id": key} for key, row in payload.items()
            if isinstance(row, dict) and row.get("scope") in ("line", "inline")
            and isinstance(row.get("pattern"), str)}


def _saved_ads():
    path = _ad_path()
    try:
        stat = path.stat()
    except FileNotFoundError:
        return {}
    return _read_ads(path, stat.st_mtime_ns, stat.st_size)


def ad_rows(defaults):
    saved = _saved_ads()
    return [saved.get(key) or row for key, row in defaults.items()] + [
        row for key, row in saved.items() if key not in defaults
    ]


class AdPattern:
    """Apply a time limit to user-supplied regular expressions."""

    def __init__(self, pattern):
        self.compiled = regex.compile(pattern)

    def finditer(self, text):
        try:
            yield from self.compiled.finditer(text, timeout=_TIMEOUT)
        except TimeoutError:
            return

    def search(self, text):
        return next((m for m in self.finditer(text) if m.end() > m.start()), None)

    def fullmatch(self, text):
        try:
            return self.compiled.fullmatch(text, timeout=_TIMEOUT)
        except TimeoutError:
            return None

    def sub(self, replacement, text):
        try:
            return self.compiled.sub(
                lambda m: replacement if m.end() > m.start() else m.group(),
                text, timeout=_TIMEOUT)
        except TimeoutError:
            return text


@lru_cache(maxsize=256)
def compile_ad(pattern):
    if not isinstance(pattern, str) or not pattern.strip() or len(pattern) > 1500:
        raise ValueError("请输入长度在 1 到 1500 字符之间的正则")
    compiled = AdPattern(pattern)
    if compiled.compiled.search("", timeout=_TIMEOUT):
        raise ValueError("正则不能匹配空文本")
    return compiled


def save_ad(rule_id, scope, pattern):
    with _LOCK:
        path = _ad_path()
        rules = dict(_saved_ads())
        key = rule_id or uuid4().hex
        rules[key] = {"id": key, "scope": scope, "pattern": pattern}
        _write_settings(path, rules)
        _read_ads.cache_clear()


def lookup(term):
    results = []
    for rule in reading_rules()["dictionaries"]:
        url = rule["url"].replace("{{key}}", quote(term, safe=""))
        host = urlparse(url).hostname
        try:
            with requests.get(url, timeout=(5, 8), stream=True) as response:
                response.raise_for_status()
                data = bytearray()
                for chunk in response.iter_content(8192):
                    data.extend(chunk)
                    if len(data) > 1_000_000:
                        break
                soup = BeautifulSoup(bytes(data), "lxml")
            show = rule["extract"]
            if show == "tag.body@all":
                panel = soup.body
                for tag in soup.select("script,style"):
                    tag.decompose()
            else:
                selectors = re.findall(r'jsoup\.select\("([^"]+)"\)', show)
                if len(selectors) != 2:
                    raise ValueError("内置提取规则不受支持")
                for tag in reversed(soup.select(selectors[0])):
                    tag.decompose()
                panel = soup.select_one(selectors[1])
            results.append({"host": host, "text": panel.get_text("\n", strip=True)[:5000]
                            if panel else "没有找到释义"})
        except (requests.RequestException, ValueError) as exc:
            results.append({"host": host, "text": str(exc)})
    return results
