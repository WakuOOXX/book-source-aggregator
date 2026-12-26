# -*- coding: utf-8 -*-
"""从 pycorrector 混淆表派生 bookdl 三层错别字词典。

输入(仅用于派生, 不入库; 需先自行下载到 --src 目录):
  custom_confusion.txt   pycorrector tests/custom_confusion.txt (Apache-2.0)
  word_freq.txt          pycorrector data/word_freq.txt       (Apache-2.0)
  common_char_set.txt    pycorrector data/common_char_set.txt (Apache-2.0)

下载方式(任一镜像):
  https://ghproxy.net/https://raw.githubusercontent.com/shibing624/pycorrector/master/tests/custom_confusion.txt
  https://ghproxy.net/https://raw.githubusercontent.com/shibing624/pycorrector/master/pycorrector/data/word_freq.txt
  https://ghproxy.net/https://raw.githubusercontent.com/shibing624/pycorrector/master/pycorrector/data/common_char_set.txt

输出(入库, 随程序分发):
  core/data/typo_pairs.json    自动替换层: 错写一定不对的多字词, 可直接替换
  core/data/typo_suspect.json  疑似层: 形态合法但存疑, 只报不改
  core/data/typo_deny.json     拒绝层: 合法词/的地得/双向歧义/单字, 永不替换

分层红线(用户定稿):
  1. 自动层必须 >=2 个汉字, 绝不收单字;
  2. wrong 只要在词频表出现过(合法词)就拒绝 —— "洗碗/延后/可使" 这类
     wrong 本身是正经词, 无条件替换会毁正文;
  3. 涉"的/地/得"一律不进自动层 —— 该三字依赖上下文, 本地强改必错;
  4. 双向歧义(A->B 与 B->A 都成立)拒绝;
  5. 同一 wrong 有多个 right 时拒绝(无法唯一定夺);
  6. wrong 必须全为常用简体字(繁体字/生僻字不进自动层);
  7. 只收长度 <=3 且与 right 只差一个字的条目 —— 差多字的多为语义改写
     或句级语料切分噪声("冬天件->冬天间"), 不是错别字;
  8. 人工黑名单: 上述规则仍漏进的错误条目(句级切分噪声), 显式列出拒绝。

用法:
  py -X utf8 tools/build_typo_pairs.py                  # 只打印分层统计
  py -X utf8 tools/build_typo_pairs.py --write          # 覆盖写入 core/data/*.json
  py -X utf8 tools/build_typo_pairs.py --src DIR --write
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "core" / "data"
# 由 main() 按 --src 覆盖
SRC = ROOT / "_local" / "typo_src"
# 混淆表文件名(与 pycorrector 仓库里的原始名不同, 下载时请按本名保存)
CONFUSION_FILE = "custom_confusion.txt"

# 的/地/得: 语法依赖上下文, 本地正则强改必错(用户定稿: 完全静音)。
_DE = "的地得"
_CJK = re.compile(r"^[\u4e00-\u9fff]+$")

# 人工核验黑名单: 算法判据放行、但人工确认是错误条目的(wrong, right)。
# 来源: 句级平行语料的切分噪声 / 语义改写, 不是同音形近错别字。
MANUAL_DENY = {
    ("难德", "南德"), ("够猫", "狗猫"), ("间妈妈", "见妈妈"),
    ("冬天件", "冬天间"), ("爬上", "爬山"), ("红虹", "红红"),
    ("黄历", "皇历"), ("做声", "作声"), ("她门", "她们"),
    ("处里", "处理"), ("结昏", "结婚"), ("有孔", "有空"),
    ("有控", "有空"), ("由是", "于是"), ("出你", "祝你"),
    ("裁板", "裁判"), ("理面", "里面"), ("风京", "风景"),
    ("风镜", "风景"), ("台湾采", "台湾菜"), ("餐订", "餐厅"),
    ("未普边", "未普遍"), ("招莫", "招募"), ("题及", "提及"),
    ("份内", "分内"), ("份外", "分外"), ("本份", "本分"),
    ("福份", "福分"), ("贰心", "二心"), ("座飞机", "坐飞机"),
    ("座火车", "坐火车"), ("座公车", "坐公车"), ("座捷运", "坐捷运"),
    ("坐者", "坐着"), ("沾着", "站着"), ("沾起来", "站起来"),
    ("生上", "身上"), ("生体", "身体"), ("身提", "身体"),
    ("根冒", "感冒"), ("高心", "高兴"),
    ("高现", "高兴"), ("很日", "很热"), ("很哩", "很累"),
    ("很来", "很累"), ("痕累", "很累"), ("恨高兴", "很高兴"),
    ("跟美", "很美"), ("对们", "对门"), ("奇给我", "寄给我"),
    ("换给", "还给"), ("在加上", "再加上"), ("发生国", "发生过"),
    ("些日会", "生日会"), ("学玩了", "学完了"),
    ("便很帅", "变很帅"), ("腾她", "等她"), ("情你", "请你"),
    ("棒他", "帮他"), ("请办我", "请帮我"), ("请座", "请坐"),
    ("再机场", "在机场"), ("定车", "停车"), ("戴我", "载我"),
    ("歹去", "带去"), ("感在", "改在"), ("纲来", "刚来"),
    ("冈来", "刚来"), ("岗来", "刚来"), ("林美妹", "林美美"),
    ("障爱文", "张爱文"), ("长爱文", "张爱文"), ("他杏林", "他姓林"),
    ("下明", "小明"), ("那理", "那里"), ("这哩", "这里"),
    ("哪哩", "哪里"), ("哪理", "哪里"), ("湖涂", "糊涂"),
    ("混身", "浑身"), ("花着", "花招"), ("妆装", "嫁妆"),
}

# 正确词高频阈值: 低于此值说明"正确写法"本身都很罕见, 多半是专名或误差。
# 20 是实测拐点: 20~50 区间全是"澄彻->澄澈 / 夜消->夜宵"这类标准异形词,
# 20 以下则开始混入句级语料切分噪声("林雨->淋雨")。
_MIN_RIGHT_FREQ = 20


def load_confusion():
    """混淆表 → [(错, 对, 声明频次或 None)]。"""
    out = []
    p = SRC / CONFUSION_FILE
    if not p.is_file():
        raise SystemExit("找不到 %s\n请先按文件头说明下载原始数据到 %s"
                         % (p, SRC))
    for ln in p.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) < 2:
            continue
        f = None
        if len(parts) >= 3:
            try:
                f = int(parts[2])
            except ValueError:
                f = None
        out.append((parts[0], parts[1], f))
    return out


def load_freq():
    """词频表 → {词: 频次}。文件可能被截断, 只取能解析的行。"""
    freq = {}
    p = SRC / "word_freq.txt"
    for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = ln.split()
        if len(parts) < 2:
            continue
        try:
            freq[parts[0]] = int(parts[1])
        except ValueError:
            continue
    return freq


def _char_diff(a, b):
    """等长时的不同字符数; 不等长返回 99(不算错别字)。"""
    if len(a) != len(b):
        return 99
    return sum(1 for x, y in zip(a, b) if x != y)


def _traditional_checker():
    """返回 判断是否为繁体/异体写法 的函数; opencc 缺失时退化为恒 False。"""
    try:
        import opencc
        cc = opencc.OpenCC("t2s")
    except Exception:
        return lambda s: False
    return lambda s: cc.convert(s) != s


# 小说正文中常跨词命中（“家里拜访”“让后面”），词频不能证明可直接替换。
_AMBIGUOUS = set("作天 情素 一让 里拜 有处 狂大 颤栗 夜消 元来 一但 普便 让后 家重 子细 自即 号吗 正加 而接 路行 开是 自起 成现 现再 成工 间直 候天 现进 言前 在坐 班配 至到".split())


def classify(pairs, freq, common):
    """分层。返回 (auto, suspect, deny, why)。"""
    auto, suspect, deny = {}, {}, {}
    why = defaultdict(list)
    is_trad = _traditional_checker()

    def reject(w, r, reason):
        deny[(w, r)] = reason
        why[reason].append((w, r))

    by_wrong = defaultdict(set)
    for w, r, _f in pairs:
        by_wrong[w].add(r)

    for w, r, _declared in pairs:
        # ---- 硬拒绝(顺序即优先级, 便于统计口径稳定) ----
        if len(w) == 1 or len(r) == 1:
            reject(w, r, "单字")
            continue
        if not (_CJK.match(w) and _CJK.match(r)):
            reject(w, r, "含非汉字")
            continue
        if any(c in _DE for c in w) or any(c in _DE for c in r):
            reject(w, r, "的地得")
            continue
        if len(by_wrong[w]) > 1:
            reject(w, r, "同错词多正解")
            continue
        if r in by_wrong and w in by_wrong[r]:
            reject(w, r, "双向歧义")
            continue
        # wrong 在词表出现过 = 合法词(哪怕频次低), 绝不无条件替换
        if w in freq:
            reject(w, r, "错词是合法词")
            continue
        if any(c not in common for c in w):
            reject(w, r, "错词含非常用字")
            continue
        if is_trad(w):
            reject(w, r, "错词含繁体")
            continue
        if (w, r) in MANUAL_DENY:
            reject(w, r, "人工核验剔除")
            continue
        if len(w) > 3 or len(r) > 3:
            reject(w, r, "超3字")
            continue
        if _char_diff(w, r) != 1:
            reject(w, r, "形态不符(非单字替换)")
            continue

        # ---- 分层 ----
        fr = freq.get(r, 0)
        if fr >= _MIN_RIGHT_FREQ and w not in _AMBIGUOUS:
            auto[(w, r)] = fr
        else:
            suspect[(w, r)] = fr

    return auto, suspect, deny, why


def main():
    ap = argparse.ArgumentParser(description="派生三层错别字词典")
    ap.add_argument("--src", default=str(ROOT / "_local" / "typo_src"),
                    help="原始数据目录(默认 _local/typo_src)")
    ap.add_argument("--write", action="store_true", help="写入 core/data/*.json")
    args = ap.parse_args()

    global SRC
    SRC = Path(args.src)

    pairs = load_confusion()
    freq = load_freq()
    common_p = SRC / "common_char_set.txt"
    common = set(common_p.read_text(encoding="utf-8", errors="ignore")
                 if common_p.is_file() else "")
    auto, suspect, deny, why = classify(pairs, freq, common)

    print("源: shibing624/pycorrector tests/custom_confusion.txt (Apache-2.0)")
    print("原始条目: %d | 词频表: %d 词" % (len(pairs), len(freq)))
    print("-" * 60)
    print("自动替换层: %d" % len(auto))
    print("疑似层:     %d" % len(suspect))
    print("拒绝层:     %d" % len(deny))
    for reason, items in sorted(why.items(), key=lambda kv: -len(kv[1])):
        print("    %-18s %d" % (reason, len(items)))
    total = len(auto) + len(suspect) + len(deny)
    print("-" * 60)
    print("合计:       %d 对" % total)

    if not args.write:
        print("\n(未写盘; 加 --write 落库)")
        return

    OUT.mkdir(parents=True, exist_ok=True)
    head = {"_source": "shibing624/pycorrector tests/custom_confusion.txt",
            "_license": "Apache-2.0",
            "_generator": "tools/build_typo_pairs.py"}
    (OUT / "typo_pairs.json").write_text(json.dumps(dict(
        head,
        _note="自动替换层: >=2 汉字, 错写一定不对, 无的地得, 无歧义",
        pairs=sorted([list(k) for k in auto], key=lambda x: x[0]),
    ), ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "typo_suspect.json").write_text(json.dumps(dict(
        head,
        _note="疑似层: 形态合格但正确词罕见, 只报不改",
        pairs=sorted([list(k) for k in suspect], key=lambda x: x[0]),
    ), ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "typo_deny.json").write_text(json.dumps(dict(
        head,
        _note="拒绝层: 合法词/的地得/双向歧义/单字, 永不自动替换",
        pairs=sorted([{"wrong": w, "right": r, "reason": why_}
                      for (w, r), why_ in deny.items()],
                     key=lambda x: (x["reason"], x["wrong"])),
    ), ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写入 %s" % OUT)


if __name__ == "__main__":
    main()
