import os
from collections import defaultdict
from pathlib import Path
import re


def scan_directory(base_dir: str) -> dict[str, list[str]]:
    index: dict[str, list[str]] = defaultdict(list)
    base_dir = os.path.abspath(base_dir)

    file_count = 0
    dir_count = 0

    for root, dirs, files in os.walk(base_dir):
        dir_count += 1
        for f in files:
            full_path = os.path.join(root, f).replace("\\", "/")
            index[f.lower()].append(full_path)
            file_count += 1

    print(f"    Папок: {dir_count}, файлов: {file_count}, уникальных имён: {len(index)}")
    return dict(index)


def scan_multiple_directories(new_dirs: list[str]) -> dict[str, list[str]]:
    combined: dict[str, list[str]] = defaultdict(list)
    seen_dirs = set()

    for d in new_dirs:
        d_abs = os.path.abspath(d)
        if d_abs in seen_dirs:
            continue
        seen_dirs.add(d_abs)

        if not os.path.isdir(d_abs):
            print(f"  [!] Папка не найдена, пропускаю: {d_abs}")
            continue

        print(f"  [СКАН] {d_abs}")
        idx = scan_directory(d_abs)
        for k, v in idx.items():
            combined[k].extend(v)

    for k in combined:
        combined[k] = list(dict.fromkeys(combined[k]))

    total = sum(len(v) for v in combined.values())
    print(f"\n  [СКАН] Итого: {len(combined)} уникальных имён, {total} путей")

    dupes = {k: v for k, v in combined.items() if len(v) > 1}
    if dupes:
        print(f"  [СКАН] Файлов с одинаковыми именами в разных местах: {len(dupes)}")
        for name, paths in list(dupes.items())[:5]:
            print(f"         '{name}' → {len(paths)} вариантов")
        if len(dupes) > 5:
            print(f"         ... и ещё {len(dupes) - 5}")

    return dict(combined)


def _find_best_match(old_path: str, filename: str, candidates: list[str], new_base: str) -> str:
    if len(candidates) == 1:
        return candidates[0]

    old_norm = old_path.replace("\\", "/")
    old_parts = Path(old_norm).parts

    best = candidates[0]
    best_score = 0

    for cand in candidates:
        cand_parts = Path(cand).parts
        score = 0
        old_rev = list(reversed(old_parts[:-1]))
        cand_rev = list(reversed(cand_parts[:-1]))
        for o, c in zip(old_rev, cand_rev):
            if o.lower() == c.lower():
                score += 1
            else:
                break
        if score > best_score:
            best_score = score
            best = cand

    return best


def _rebuild_datasource(old_text: str, new_file_path: str) -> str:
    text = old_text.strip()

    if "dbname=" in text.lower():
        new_text = re.sub(
            r"(dbname=')([^']+)(')",
            lambda m: m.group(1) + new_file_path + m.group(3),
            text, count=1, flags=re.IGNORECASE
        )
        if new_text != text:
            return new_text
        new_text = re.sub(
            r'(dbname=")([^"]+)(")',
            lambda m: m.group(1) + new_file_path + m.group(3),
            text, count=1, flags=re.IGNORECASE
        )
        return new_text

    if "|" in text:
        parts = text.split("|", 1)
        return new_file_path + "|" + parts[1]

    return new_file_path