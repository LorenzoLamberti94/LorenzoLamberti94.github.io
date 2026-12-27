#!/usr/bin/env python3
"""Fill the website's education and experience from the LaTeX CV.

Reads the \\cventry items of the "Education" and "Experience" sections in
cv/template.tex and rewrites only the `education:` and `experience:` blocks of
data/authors/lorenzo-lamberti.yaml. Everything else in that file is kept.
LaTeX comments are ignored, so commented-out details are never published.

  python3 scripts/sync_cv.py           update the file
  python3 scripts/sync_cv.py --check   only report whether it is out of date
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "cv" / "template.tex"
PROFILE = ROOT / "data" / "authors" / "lorenzo-lamberti.yaml"

ACCENTS = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302",
           "~": "\u0303", "v": "\u030c", "c": "\u0327"}
STYLE = {"textbf": "**", "emph": "*", "textit": "*"}


def strip_comments(tex):
    # Like TeX, a comment also swallows its line break and the next indentation.
    return re.sub(r"(?<!\\)%.*(?:\n[ \t]*)?", "", tex)


def read_group(s, i):
    """Return (content, index after it) of the {...} group starting at s[i]."""
    depth, j = 0, i
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        depth += {"{": 1, "}": -1}.get(s[j], 0)
        j += 1
        if depth == 0:
            return s[i + 1:j - 1], j
    raise ValueError(f"unbalanced braces near: {s[i:i + 60]!r}")


def read_args(s, i, count):
    args = []
    for _ in range(count):
        while i < len(s) and s[i].isspace():
            i += 1
        if i >= len(s) or s[i] != "{":
            raise ValueError(f"expected {count} arguments near: {s[max(0, i - 60):i + 20]!r}")
        arg, i = read_group(s, i)
        args.append(arg)
    return args, i


def convert(s, markdown):
    """LaTeX to Markdown, or to plain text when markdown is False."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.compile(r"\\([A-Za-z]+)\s*|\\(.)", re.S).match(s, i)
            if not m:
                raise ValueError("stray backslash at the end of a field")
            name, i = m.group(1) or m.group(2), m.end()
            if name in ("href", "cvlink"):
                (url, label), i = read_args(s, i, 2)
                label = convert(label, markdown)
                url = re.sub(r"\\([%#&_~])", r"\1", url).strip()
                out.append(f"[{label}]({url})" if markdown else label)
            elif name in STYLE:
                (arg,), i = read_args(s, i, 1)
                mark = STYLE[name] if markdown else ""
                out.append(mark + convert(arg, markdown) + mark)
            elif name == "textsuperscript":
                (arg,), i = read_args(s, i, 1)
                out.append(convert(arg, markdown))
            elif name in ("newline", "\\"):
                out.append("\0")
            elif name in ACCENTS:
                if s[i:i + 1] == "{":
                    letter, i = read_group(s, i)
                else:
                    letter, i = s[i:i + 1], i + 1
                out.append(unicodedata.normalize("NFC", letter + ACCENTS[name]))
            elif name in "%&#_${}":
                out.append(name)
            elif name in (" ", "\n", ","):
                out.append(" ")
            else:
                raise ValueError(f"unknown LaTeX command \\{name}: add it to scripts/sync_cv.py")
        else:
            out.append({"{": "", "}": "", "~": " "}.get(c, c))
            i += 1
    text = "".join(out)
    for a, b in (("---", "—"), ("--", "–"), ("``", "“"), ("''", "”")):
        # leave URLs inside links alone
        text = re.sub(r"(\]\([^)]*\))|" + re.escape(a), lambda m: m.group(1) or b, text)
    text = re.sub(r"\s+", " ", text)
    return re.sub(r" ?\0 ?", "  \n" if markdown else " ", text).strip()


def entries(tex, section):
    m = re.search(r"\\section\*?\{" + section + r"\}(.*?)(?=\\section|\\end\{document\})", tex, re.S)
    if not m:
        raise ValueError(f'section "{section}" not found')
    found = [read_args(m.group(1), e.end(), 6)[0]
             for e in re.finditer(r"\\cventry(?![A-Za-z])", m.group(1))]
    if not found:
        raise ValueError(f'no \\cventry in section "{section}"')
    return found


def dates(raw):
    parts = [p.strip() for p in re.split(r"-{2,3}|–", raw)]
    if len(parts) == 1:
        return "", parts[0]  # a single year, shown on its own
    end = "" if parts[1].lower() in ("present", "today", "") else parts[1]
    return parts[0], end  # the theme shows an empty end as "Present"


def first_url(*fields):
    for f in fields:
        m = re.search(r"\\href\s*\{([^}]*)\}", f)
        if m:
            return m.group(1).strip()
    return ""


def plain(s):
    return convert(s, markdown=False)


def build(tex):
    tex = strip_comments(tex)
    education, experience = [], []
    for years, degree, school, *rest in entries(tex, "Education"):
        start, end = dates(years)
        education.append({
            "degree": plain(degree), "institution": plain(school), "start": start, "end": end,
            "summary": "  \n".join(filter(None, (convert(r, True) for r in rest)))})
    for years, role, org, where, place, text in entries(tex, "Experience"):
        start, end = dates(years)
        item = {
            "role": plain(role), "org": ", ".join(filter(None, (plain(org), plain(where)))),
            "start": start, "end": end,
            "summary": "\n\n".join(filter(None, (convert(place, True), convert(text, True))))}
        url = first_url(org, where)
        if url:
            item["button"] = {"text": "Website", "url": url, "icon": "hero/link"}
        experience.append(item)
    return {"education": education, "experience": experience}


def to_yaml(key, items):
    q = lambda v: json.dumps(v, ensure_ascii=False)  # JSON strings are valid YAML
    lines = [f"{key}:  # generated from cv/template.tex by scripts/sync_cv.py"]
    for item in items:
        for n, (k, v) in enumerate(item.items()):
            lead = "  - " if n == 0 else "    "
            if isinstance(v, dict):
                lines.append(f"{lead}{k}:")
                lines += [f"      {a}: {q(b)}" for a, b in v.items()]
            else:
                lines.append(f"{lead}{k}: {q(v)}")
    return "\n".join(lines) + "\n"


def main():
    if not TEX.exists():
        sys.exit("cv/template.tex is missing: run  git submodule update --init cv")
    old = new = PROFILE.read_text(encoding="utf-8")
    try:
        data = build(TEX.read_text(encoding="utf-8"))
    except ValueError as e:
        sys.exit(f"Could not read the CV, nothing changed: {e}")
    for key, items in data.items():
        new, n = re.subn(rf"^{key}:.*\n(?:[ \t-].*\n|\n)*", lambda _: to_yaml(key, items), new, flags=re.M)
        if n != 1:
            sys.exit(f"Expected one '{key}:' block in {PROFILE.name}, found {n}; nothing changed")
    counts = ", ".join(f"{len(v)} {k}" for k, v in data.items())
    if new == old:
        print(f"CV already in sync ({counts})")
    elif "--check" in sys.argv[1:]:
        sys.exit("Out of date: run  python3 scripts/sync_cv.py")
    else:
        PROFILE.write_text(new, encoding="utf-8")
        print(f"Updated {PROFILE.relative_to(ROOT)} ({counts})")


if __name__ == "__main__":
    main()
