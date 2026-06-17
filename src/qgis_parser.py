import os
import tempfile
import shutil
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from src.path_utils import _extract_file_path


def extract_source_dirs_from_qgs(qgs_path: str, resolve_base: str = None) -> list[str]:
    tree = ET.parse(qgs_path)
    xml_root = tree.getroot()

    if resolve_base is None:
        resolve_base = str(Path(os.path.abspath(qgs_path)).parent)

    dirs: set[str] = set()

    def add_path(fpath: str):
        if not fpath:
            return
        fpath = fpath.replace("\\", "/")
        if not os.path.isabs(fpath):
            fpath = os.path.normpath(os.path.join(resolve_base, fpath)).replace("\\", "/")
        parent = str(Path(fpath).parent).replace("\\", "/")
        if parent and parent not in (".", "/") and len(parent) > 1:
            dirs.add(parent)

    for elem in xml_root.iter("datasource"):
        if elem.text:
            fpath = _extract_file_path(elem.text)
            if fpath:
                add_path(fpath)

    for elem in xml_root.iter("layer-tree-layer"):
        src = elem.get("source", "")
        if src:
            fpath = _extract_file_path(src)
            if fpath:
                add_path(fpath)

    for elem in xml_root.iter("homePath"):
        hp = elem.get("path", "")
        if hp and len(hp) > 1:
            hp = hp.replace("\\", "/")
            if not os.path.isabs(hp):
                hp = os.path.normpath(os.path.join(resolve_base, hp)).replace("\\", "/")
            dirs.add(hp)

    _PATH_OPTION_NAMES = {
        "path", "source", "uri", "datasource", "filename",
        "templatefile", "svgfile", "stylefile",
    }
    for elem in xml_root.iter("Option"):
        name = elem.get("name", "").lower()
        val = elem.get("value", "")
        if val and name in _PATH_OPTION_NAMES:
            fpath = _extract_file_path(val)
            if fpath:
                add_path(fpath)

    return sorted(dirs)


def extract_dirs_from_project(project_path: str) -> list[str]:
    project_path = os.path.abspath(project_path)
    ext = Path(project_path).suffix.lower()
    original_dir = str(Path(project_path).parent)

    if ext == ".qgs":
        return extract_source_dirs_from_qgs(project_path)

    if ext == ".qgz":
        temp_dir = tempfile.mkdtemp(prefix="qgz_scan_")
        try:
            extract_qgz(project_path, temp_dir)
            qgs_file = find_qgs_in_folder(temp_dir)
            if not qgs_file:
                print("[!] Файл .qgs не найден внутри архива .qgz!")
                return []
            return extract_source_dirs_from_qgs(qgs_file, resolve_base=original_dir)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    print(f"[!] Неподдерживаемый формат: {ext}")
    return []


def find_qgs_in_folder(folder: str) -> str | None:
    for root, _, files in os.walk(folder):
        for f in files:
            if f.lower().endswith(".qgs"):
                return os.path.join(root, f)
    return None


def extract_qgz(qgz_path: str, dest_dir: str):
    with zipfile.ZipFile(qgz_path, "r") as zf:
        zf.extractall(dest_dir)


def pack_qgz(source_dir: str, qgz_path: str):
    with zipfile.ZipFile(qgz_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(source_dir):
            for f in files:
                full = os.path.join(root, f)
                zf.write(full, os.path.relpath(full, source_dir))