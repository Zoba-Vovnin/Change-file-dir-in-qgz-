import tkinter as tk
from tkinter import filedialog
from collections import defaultdict
from pathlib import Path
import os
from src.path_utils import count_percent_signs, find_common_roots


def ask_file(title: str, filetypes: list[tuple] = None) -> str:
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(
            title=title,
            filetypes=filetypes or [("QGIS Projects", "*.qgz *.qgs"), ("All", "*.*")]
        )
        root.destroy()
        return path
    except Exception:
        return ""


def ask_directory(title: str) -> str:
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askdirectory(title=title)
        root.destroy()
        return path
    except Exception:
        return ""


def ask_save_file(title: str, default_ext: str, filetypes: list[tuple] = None) -> str:
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.asksaveasfilename(
            title=title,
            defaultextension=default_ext,
            filetypes=filetypes or [("QGIS Projects", "*.qgz *.qgs"), ("All", "*.*")]
        )
        root.destroy()
        return path
    except Exception:
        return ""


def handle_storage_nas_exceptions(dirs: list[str]) -> list[str]:
    nas_dirs = [d for d in dirs if "storage-nas-" in d.lower()]
    if not nas_dirs:
        return dirs

    print(f"\n{'─'*70}")
    print(f"  Обнаружены пути, содержащие 'storage-nas-' (возможно, данные на NAS):")
    print(f"  Всего: {len(nas_dirs)}")
    for d in nas_dirs[:10]:
        print(f"    • {d}")
    if len(nas_dirs) > 10:
        print(f"    ... и ещё {len(nas_dirs) - 10}")

    print()
    ans = input("  Считать их исключениями (пропустить при замене)? (д/н) [д]: ").strip().lower()
    if ans in ("д", "да", "y", "yes", ""):
        print(f"  → Пути с 'storage-nas-' будут исключены из обработки.")
        return [d for d in dirs if d not in nas_dirs]
    else:
        print(f"  → Пути с 'storage-nas-' будут обработаны как обычные.")
        return dirs


def collect_path_pairs_from_project(source_dirs: list[str]) -> list[tuple[str, str]]:
    roots = find_common_roots(source_dirs)

    print(f"\n{'═'*60}")
    print(f"  Корневые директории данных в проекте:")
    print(f"{'═'*60}")

    for i, r in enumerate(roots, 1):
        sub_count = sum(1 for d in source_dirs if d == r or d.startswith(r + "/"))
        if sub_count > 1:
            print(f"  {i}. {r}  ({sub_count} поддиректорий)")
        else:
            print(f"  {i}. {r}")

    if len(source_dirs) > len(roots):
        ans = input(f"\n  Показать все {len(source_dirs)} директорий? (д/n) [n]: ").strip().lower()
        if ans in ("д", "да", "y", "yes"):
            print()
            for d in source_dirs:
                print(f"    • {d}")

    pairs: list[tuple[str, str]] = []
    print(f"\n{'─'*60}")
    print(f"  Укажите НОВЫЕ пути для замены каждого корневого каталога.")
    print(f"  Оставьте пустым, чтобы пропустить.")
    print(f"{'─'*60}")

    for i, old_dir in enumerate(roots, 1):
        print(f"\n  [{i}/{len(roots)}] Старый путь: {old_dir}")

        percent_count = count_percent_signs(old_dir)
        if percent_count > 3:
            print(f"  [ВНИМАНИЕ] Путь содержит {percent_count} символов '%' – возможно, переменные окружения.")
            print("  Рекомендуется выбрать файл на сервере, чтобы автоматически определить новую папку.")
            choice = input("  Выбрать файл на сервере? (д/н) [д]: ").strip().lower()
            if choice in ("д", "да", "y", "yes", ""):
                selected_file = ask_file(
                    "Выберите любой файл из нужной серверной папки",
                    filetypes=[("Все файлы", "*.*")]
                )
                if selected_file:
                    new_dir = str(Path(selected_file).parent).replace("\\", "/")
                    print(f"    → Используем папку: {new_dir}")
                    pairs.append((old_dir, new_dir))
                    continue

        print(f"  >>> Выберите НОВУЮ папку...")
        new_dir = ask_directory(f"Замена для: {old_dir}")
        if not new_dir:
            new_dir = input("  Введите новый путь вручную (пусто = пропустить): ").strip().strip('"').strip("'")

        if new_dir:
            new_dir = new_dir.replace("\\", "/").rstrip("/")
            pairs.append((old_dir, new_dir))
            print(f"    ✓ {old_dir}")
            print(f"    → {new_dir}")
        else:
            print(f"    — Пропущено")

    return pairs


def collect_path_pairs_manual() -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    pair_num = 1

    while True:
        print(f"\n{'─'*50}")
        print(f"  Пара #{pair_num}")
        print(f"{'─'*50}")

        print(f">>> Выберите СТАРУЮ папку #{pair_num} (что заменить)...")
        old_dir = ask_directory(f"Пара #{pair_num}: СТАРАЯ папка с данными")
        if not old_dir:
            old_dir = input("  Или введите старый путь вручную (пусто = закончить): ").strip().strip('"').strip("'")
        if not old_dir:
            if not pairs:
                print("[!] Нужна хотя бы одна пара. Попробуйте снова.")
                continue
            break
        print(f"    Старый: {old_dir}")

        print(f">>> Выберите НОВУЮ папку #{pair_num} (на что заменить)...")
        new_dir = ask_directory(f"Пара #{pair_num}: НОВАЯ папка с данными")
        if not new_dir:
            new_dir = input("  Или введите новый путь вручную: ").strip().strip('"').strip("'")
        if not new_dir:
            print("[!] Новый путь не указан. Пара пропущена.")
            continue

        print(f"    Новый:  {new_dir}")

        pairs.append((old_dir, new_dir))
        pair_num += 1

        more = input("\n  Добавить ещё одну пару? (д/n) [n]: ").strip().lower()
        if more not in ("д", "да", "y", "yes", "1"):
            break

    return pairs