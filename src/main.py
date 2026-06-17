import sys
from src.dialogs import ask_file, ask_save_file, collect_path_pairs_manual, collect_path_pairs_from_project, handle_storage_nas_exceptions
from src.qgis_parser import extract_dirs_from_project
from src.replace_engine import process_project


def main():
    print("=" * 70)
    print("  QGIS Project Path Patcher v4.0")
    print("  Замена путей к данным в проектах .qgz / .qgs")
    print("  Автоматическое извлечение путей из файла проекта")
    print("=" * 70)

    # 1. Выбор входного файла
    print("\n>>> Выберите файл проекта (.qgz или .qgs)...")
    project_file = ask_file("Выберите файл проекта QGIS")
    if not project_file:
        print("[!] Файл не выбран. Выход.")
        sys.exit(1)
    print(f"    Выбран: {project_file}")

    # 2. Определение старых путей
    print("\n  Как определить старые пути?")
    print("    1 - АВТОМАТИЧЕСКИ из файла проекта (рекомендуется)")
    print("    2 - ВРУЧНУЮ (ввести старые и новые пути)")
    path_mode = input("  Выберите [1]: ").strip()

    if path_mode == "2":
        pairs = collect_path_pairs_manual()
    else:
        print("\n[АНАЛИЗ] Извлечение путей из файла проекта...")
        source_dirs = extract_dirs_from_project(project_file)

        if not source_dirs:
            print("[!] В проекте не найдено локальных путей к данным.")
            ans = input("  Переключиться на ручной режим? (д/n) [n]: ").strip().lower()
            if ans in ("д", "да", "y", "yes"):
                pairs = collect_path_pairs_manual()
            else:
                sys.exit(1)
        else:
            print(f"[OK] Найдено {len(source_dirs)} уникальных директорий с данными")
            source_dirs = handle_storage_nas_exceptions(source_dirs)
            if not source_dirs:
                ans = input("  Переключиться на ручной режим? (д/n) [n]: ").strip().lower()
                if ans in ("д", "да", "y", "yes"):
                    pairs = collect_path_pairs_manual()
                else:
                    sys.exit(1)
            else:
                pairs = collect_path_pairs_from_project(source_dirs)

    if not pairs:
        print("[!] Ни одной замены не указано. Выход.")
        sys.exit(1)

    print(f"\n  Итого пар замены: {len(pairs)}")
    for i, (o, n) in enumerate(pairs, 1):
        print(f"    #{i}  {o}  →  {n}")

    # 3. Режим замены
    print("\n  Режимы замены:")
    print("    1 - УМНЫЙ  : сканирует все подпапки, ищет файлы по имени")
    print("    2 - ПРОСТОЙ: заменяет подстроку пути")
    mode_input = input("  Выберите режим [1]: ").strip()
    use_smart = mode_input != "2"

    # 4. Формат выхода
    fmt = input("\n  Формат выходного файла (qgz / qgs) [qgz]: ").strip().lower()
    save_as_qgs = fmt in ("qgs", ".qgs")

    # 5. Куда сохранить
    print("\n>>> Выберите куда сохранить (закройте окно = перезаписать оригинал)...")
    out_ext = ".qgs" if save_as_qgs else ".qgz"
    out_path = ask_save_file(
        "Сохранить результат как...",
        default_ext=out_ext,
        filetypes=[(f"QGIS {out_ext}", f"*{out_ext}"), ("All", "*.*")]
    )
    if not out_path:
        out_path = None
        print("    → Будет перезаписан оригинал")
    else:
        print(f"    → Сохранить в: {out_path}")

    # 6. Запуск
    process_project(
        input_path=project_file,
        pairs=pairs,
        output_path=out_path,
        save_as_qgs=save_as_qgs,
        use_smart_mode=use_smart,
    )

    print("\n[OK] Готово!\n")
    input("Нажмите Enter для выхода...")


if __name__ == "__main__":
    main()