import os
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from src.path_utils import _is_network_source, _extract_filename, norm
from src.file_index import scan_multiple_directories, _find_best_match, _rebuild_datasource
from src.qgis_parser import extract_qgz, pack_qgz, find_qgs_in_folder


def backup_file(filepath: str) -> str:
    src = Path(filepath)
    backup_path = src.with_suffix(src.suffix + ".bak")
    counter = 1
    while backup_path.exists():
        backup_path = src.with_suffix(f"{src.suffix}.bak{counter}")
        counter += 1
    shutil.copy2(src, backup_path)
    print(f"[OK] Резервная копия: {backup_path}")
    return str(backup_path)


def replace_path_simple_multi(text: str, pairs: list[tuple[str, str]]) -> tuple[str, bool]:
    if not text or _is_network_source(text):
        return text, False

    text_n = norm(text)

    for old_dir, new_dir in pairs:
        old_n = norm(old_dir)
        new_n = norm(new_dir)

        if old_n in text_n:
            return text_n.replace(old_n, new_n), True

        if old_dir in text:
            return text.replace(old_dir, new_dir), True

    return text, False


def replace_path_smart(
    text: str,
    file_index: dict[str, list[str]],
    pairs: list[tuple[str, str]]
) -> tuple[str, bool]:
    if not text or _is_network_source(text):
        return text, False

    filename = _extract_filename(text)
    if not filename:
        return text, False

    key = filename.lower()
    candidates = file_index.get(key)

    if not candidates:
        return text, False

    new_base = pairs[0][1] if pairs else ""
    best = _find_best_match(text, filename, candidates, new_base)
    new_text = _rebuild_datasource(text, best)

    if new_text != text:
        return new_text, True

    return text, False


def patch_qgs_xml(
    qgs_path: str,
    pairs: list[tuple[str, str]],
    file_index: dict[str, list[str]] | None = None,
    use_smart_mode: bool = True
) -> int:
    tree = ET.parse(qgs_path)
    root = tree.getroot()
    changes = 0
    not_found = []

    def do_replace(text: str) -> tuple[str, bool]:
        if use_smart_mode and file_index:
            result, ok = replace_path_smart(text, file_index, pairs)
            if ok:
                return result, True
        return replace_path_simple_multi(text, pairs)

    # <datasource>
    for elem in root.iter("datasource"):
        if not elem.text:
            continue
        new_text, ok = do_replace(elem.text)
        if ok:
            _log_change("datasource", elem.text, new_text)
            elem.text = new_text
            changes += 1
        elif elem.text and not _is_network_source(elem.text):
            fname = _extract_filename(elem.text)
            if fname:
                not_found.append(fname)

    # <layer-tree-layer source="...">
    for elem in root.iter("layer-tree-layer"):
        src = elem.get("source", "")
        if not src:
            continue
        new_src, ok = do_replace(src)
        if ok:
            _log_change("layer-tree source", src, new_src)
            elem.set("source", new_src)
            changes += 1

    # <homePath path="...">
    for elem in root.iter("homePath"):
        hp = elem.get("path", "")
        if not hp:
            continue
        new_hp, ok = replace_path_simple_multi(hp, pairs)
        if ok:
            _log_change("homePath", hp, new_hp)
            elem.set("path", new_hp)
            changes += 1

    # <Option value="...">
    for elem in root.iter("Option"):
        val = elem.get("value", "")
        if not val:
            continue
        new_val, ok = do_replace(val)
        if ok:
            name = elem.get("name", "?")
            _log_change(f"Option[{name}]", val, new_val)
            elem.set("value", new_val)
            changes += 1

    if not_found:
        unique_nf = list(dict.fromkeys(not_found))
        print(f"\n[!] Не найдены в новых папках ({len(unique_nf)} файлов):")
        for nf in unique_nf[:20]:
            print(f"    - {nf}")
        if len(unique_nf) > 20:
            print(f"    ... и ещё {len(unique_nf) - 20}")

    tree.write(qgs_path, encoding="utf-8", xml_declaration=True)
    return changes


def _log_change(tag: str, old: str, new: str):
    print(f"  [{tag}]")
    print(f"    OLD: {old}")
    print(f"    NEW: {new}")


def process_project(
    input_path: str,
    pairs: list[tuple[str, str]],
    output_path: str | None = None,
    save_as_qgs: bool = False,
    use_smart_mode: bool = True,
):
    input_path = os.path.abspath(input_path)
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"Файл не найден: {input_path}")

    ext = Path(input_path).suffix.lower()

    print(f"\n{'='*70}")
    print(f"  Входной файл: {input_path}")
    print(f"  Пар замены:   {len(pairs)}")
    for i, (o, n) in enumerate(pairs, 1):
        print(f"    #{i}  {o}")
        print(f"     →  {n}")
    mode_str = "УМНЫЙ (поиск по подпапкам)" if use_smart_mode else "ПРОСТОЙ (замена подстроки)"
    print(f"  Режим: {mode_str}")
    print(f"{'='*70}")

    file_index = None
    if use_smart_mode:
        new_dirs = [n for _, n in pairs]
        valid_dirs = [d for d in new_dirs if os.path.isdir(d)]

        if valid_dirs:
            print(f"\n[СКАН] Сканирование {len(valid_dirs)} новых папок...\n")
            file_index = scan_multiple_directories(valid_dirs)
        else:
            print("[!] Ни одна новая папка не найдена на диске.")
            print("[!] Переключение на простой режим.")
            use_smart_mode = False

    if ext == ".qgs":
        backup_file(input_path)
        target = output_path or input_path
        if target != input_path:
            shutil.copy2(input_path, target)
        count = patch_qgs_xml(
            target, pairs,
            file_index=file_index,
            use_smart_mode=use_smart_mode
        )
        print(f"\n[OK] Изменено: {count}  |  Сохранен: {target}")
        return

    if ext != ".qgz":
        raise ValueError(f"Неподдерживаемый формат: {ext}")

    backup_file(input_path)
    temp_dir = tempfile.mkdtemp(prefix="qgz_patch_")

    try:
        print("\n[1/4] Распаковка .qgz ...")
        extract_qgz(input_path, temp_dir)

        qgs_file = find_qgs_in_folder(temp_dir)
        if not qgs_file:
            raise RuntimeError("Файл .qgs не найден внутри архива .qgz!")
        print(f"[2/4] Найден: {os.path.basename(qgs_file)}")

        print("[3/4] Замена путей ...\n")
        count = patch_qgs_xml(
            qgs_file, pairs,
            file_index=file_index,
            use_smart_mode=use_smart_mode
        )
        print(f"\n[OK] Изменено источников: {count}")

        if output_path is None:
            output_path = input_path

        if save_as_qgs:
            out_qgs = str(Path(output_path).with_suffix(".qgs"))
            shutil.copy2(qgs_file, out_qgs)
            print(f"[4/4] Сохранен .qgs → {out_qgs}")
        else:
            pack_qgz(temp_dir, output_path)
            print(f"[4/4] Сохранен .qgz → {output_path}")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)