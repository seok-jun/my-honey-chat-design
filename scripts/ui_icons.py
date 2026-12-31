#!/usr/bin/env python3
"""UI 아이콘 SVG를 검사하고 Android 벡터와 미리보기를 만든다. 기준은 foundation/icon/ui/README.md다."""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "foundation" / "icon" / "ui"
SVG = "{http://www.w3.org/2000/svg}"
ROOT = {"viewBox": "0 0 24 24", "fill": "none", "stroke": "currentColor", "stroke-width": "1.75",
        "stroke-linecap": "round", "stroke-linejoin": "round"}
DOT = {"fill": "currentColor", "stroke": "none"}
ARGS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
MAX_PATHS = 6


def names() -> dict[str, bool]:
    """README 목록의 이름과 좌우 반전 여부."""
    rows = re.findall(r"^\| `([a-z_]+)` \| ([^|]+) \|", (UI / "README.md").read_text("utf-8"), re.M)
    return {name: "반전" in use for name, use in rows}


def points(d: str) -> list[tuple[float, float]]:
    """path의 끝점과 조절점. 호는 끝점과 반지름만큼의 상자로 어림한다."""
    tokens = re.findall(r"[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)", d)
    if re.sub(r"[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)|[\s,]", "", d):
        raise ValueError("해석할 수 없는 문자")
    out, x, y, sx, sy, i, cmd = [], 0.0, 0.0, 0.0, 0.0, 0, ""
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]; i += 1
        elif cmd.upper() == "Z" or not cmd:
            raise ValueError("명령 없는 좌표")
        up, rel = cmd.upper(), cmd.islower()
        if up not in ARGS:
            raise ValueError(f"지원하지 않는 명령 {cmd}")
        a = [float(t) for t in tokens[i:i + ARGS[up]]]
        if len(a) != ARGS[up]:
            raise ValueError("좌표 부족")
        i += ARGS[up]
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if up == "Z":
            x, y = sx, sy
        elif up == "H":
            x = a[0] + ox
        elif up == "V":
            y = a[0] + oy
        elif up == "A":
            x, y = a[5] + ox, a[6] + oy
        else:
            pairs = [(a[k] + ox, a[k + 1] + oy) for k in range(0, len(a), 2)]
            out += pairs; x, y = pairs[-1]
        if up == "M":
            sx, sy, cmd = x, y, "l" if rel else "L"
        out.append((x, y))
    return out


def load(path: Path) -> list[tuple[str, bool]]:
    root = ET.fromstring(path.read_text("utf-8"))
    bad = {k: v for k, v in root.attrib.items() if ROOT.get(k) != v} or {k: "없음" for k in ROOT if k not in root.attrib}
    if root.tag != f"{SVG}svg" or bad:
        raise ValueError(f"루트 속성 {bad}")
    shapes = []
    for node in root.iter():
        if node is root:
            continue
        extra = {k: v for k, v in node.attrib.items() if k != "d"}
        if node.tag != f"{SVG}path" or extra not in ({}, DOT):
            raise ValueError(f"허용하지 않는 요소·속성 {node.tag.split('}')[-1]} {extra}")
        d = " ".join(node.attrib["d"].split())
        pad = 0 if extra else 0.875
        for px, py in points(d):
            if not (2 <= px - pad + 1e-6 and px + pad <= 22 + 1e-6 and 2 <= py - pad + 1e-6 and py + pad <= 22 + 1e-6):
                raise ValueError(f"안전 영역 밖 ({px:g}, {py:g})")
        shapes.append((d, bool(extra)))
    if not 1 <= len(shapes) <= MAX_PATHS:
        raise ValueError(f"path {len(shapes)}개")
    return shapes


def vector(shapes: list[tuple[str, bool]], mirrored: bool) -> str:
    head = ['<?xml version="1.0" encoding="utf-8"?>',
            '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
            '    android:width="24dp"', '    android:height="24dp"']
    if mirrored:
        head.append('    android:autoMirrored="true"')
    lines = [*head, '    android:viewportWidth="24"', '    android:viewportHeight="24">']
    for d, dot in shapes:
        lines += ["    <path", f'        android:pathData="{d}"']
        lines += ['        android:fillColor="#FF000000" />'] if dot else [
            '        android:strokeColor="#FF000000"', '        android:strokeWidth="1.75"',
            '        android:strokeLineCap="round"', '        android:strokeLineJoin="round" />']
    return "\n".join([*lines, "</vector>", ""])


def preview(icons: dict[str, str]) -> str:
    def panel(css: str) -> str:
        cells = "".join(
            f'<figure><div>{"".join(f"<i style=width:{s}px;height:{s}px>{svg}</i>" for s in (16, 20, 24, 48))}</div>'
            f"<figcaption>{name}</figcaption></figure>" for name, svg in icons.items())
        return f'<section style="{css}">{cells}</section>'
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>some:You UI 아이콘</title><style>'
            "body{margin:0;font:12px/1.4 sans-serif}section{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:18px 8px;padding:24px}"
            "figure{margin:0}figure div{display:flex;gap:10px;align-items:center}i{display:block}svg{width:100%;height:100%;display:block}figcaption{opacity:.75;margin-top:6px}"
            "</style></head><body>" + panel("background:#F5F3FC;color:#4F3FC4") + panel("background:#0E0B1F;color:#ECE8FF") + "</body></html>\n")


def main() -> int:
    expected, errors, icons = names(), [], {}
    found = {p.stem: p for p in (UI / "source").glob("*.svg")}
    errors += [f"{n}: 파일 없음" for n in expected if n not in found] + [f"{n}: 목록에 없음" for n in found if n not in expected]
    out = UI / "export" / "res" / "drawable"
    out.mkdir(parents=True, exist_ok=True)
    for name, mirrored in expected.items():
        if name not in found:
            continue
        try:
            shapes = load(found[name])
        except (ValueError, ET.ParseError) as error:
            errors.append(f"{name}: {error}"); continue
        (out / f"ic_{name}.xml").write_text(vector(shapes, mirrored), "utf-8", newline="\n")
        icons[name] = found[name].read_text("utf-8").strip()
    (UI / "preview.html").write_text(preview(icons), "utf-8", newline="\n")
    print(f"아이콘 {len(icons)}/{len(expected)}")
    for error in errors:
        print("오류", error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
