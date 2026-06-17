import re
import os
from pathlib import Path
from collections import defaultdict

_NETWORK_PREFIXES = (
    "http://", "https://", "ftp://",
    "wms:", "wfs:", "wcs:", "wmts:",
    "postgis:", "postgresql:", "mysql:",
    "oracle:", "mssql:", "memory",
    "/vsicurl/", "/vsis3/", "/vsigs/",
    "/vsiaz/", "/vsioss/", "/vsiswift/",
)


def _is_network_source(text: str) -> bool:
    low = text.strip().lower()
    return any(low.startswith(p) for p in _NETWORK_PREFIXES)


def _extract_file_path(datasource_text: str) -> str | None:
    text = datasource_text.strip()
    if not text or _is_network_source(text):
        return None

    if "dbname=" in text.lower():
        m = re.search(r"dbname='([^']+)'", text, re.IGNORECASE)
        if m:
            return m.group(1)
        m = re.search(r'dbname="([^"]+)"', text, re.IGNORECASE)
        if m:
            return m.group(1)

    path_part = text.split("|")[0].strip().strip("'\"")
    if path_part and len(path_part) > 1:
        return path_part

    return None


def _extract_filename(datasource_text: str) -> str | None:
    fpath = _extract_file_path(datasource_text)
    if fpath:
        return Path(fpath).name
    return None


def count_percent_signs(text: str) -> int:
    return text.count('%')


def norm(path_str: str) -> str:
    return path_str.replace("\\", "/").rstrip("/")


def find_common_roots(dirs: list[str]) -> list[str]:
    if not dirs:
        return []

    unique = sorted(set(dirs))
    if len(unique) == 1:
        return unique[:]

    groups: dict[str, list[str]] = defaultdict(list)
    for d in unique:
        p = Path(d)
        anchor = p.anchor if p.anchor else (p.parts[0] if p.parts else "")
        groups[anchor].append(d)

    roots: list[str] = []
    for anchor, group in groups.items():
        if len(group) == 1:
            roots.append(group[0])
            continue
        try:
            common = os.path.commonpath(group).replace("\\", "/")
            if len(Path(common).parts) >= 2:
                roots.append(common)
            else:
                roots.extend(group)
        except (ValueError, TypeError):
            roots.extend(group)

    return sorted(set(roots))