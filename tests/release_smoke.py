#!/usr/bin/env python3
"""Exercise a built release binary from outside the checkout.

Проверяет гарантии релизной сборки:
  * бинарь работает один, без файлов репозитория рядом (копия в пустой папке);
  * конфиг пишется только в каталог настроек ОС, никогда в текущую папку;
  * относительный XDG_CONFIG_HOME игнорируется (по спецификации XDG);
  * на macOS XDG не используется — конфиг всегда в ~/Library/Application Support;
  * без HOME/XDG (Windows) конфиг уходит в системную временную папку, а не в cwd.
"""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile


def run(binary, args, cwd, env):
    subprocess.run([str(binary), *args], cwd=cwd, env=env, check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def run_capture(binary, args, cwd, env):
    return subprocess.run([str(binary), *args], cwd=cwd, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def generate_png_bytes(binary, cwd, env, output, extra_args):
    run(binary, ["--gen", "cellular", "--size", "32", "--seed", "42",
                 "--out", str(output), "--no-preview", *extra_args], cwd, env)
    images = list(output.glob("*.png"))
    if len(images) != 1:
        raise AssertionError(f"expected exactly one PNG in {output}, got {images}")
    return images[0].read_bytes()


def check_cli_regressions(binary, root, work, env):
    """Регрессии, найденные аудитом: --detail, сиды, пустые значения, битый конфиг."""
    # --detail раньше парсился, но игнорировался: 0 и 100 давали одинаковый PNG.
    coarse = generate_png_bytes(binary, work, env, root / "detail0", ["--detail", "0"])
    fine = generate_png_bytes(binary, work, env, root / "detail100", ["--detail", "100"])
    if coarse == fine:
        raise AssertionError("--detail 0 and --detail 100 produced identical PNGs")

    # Сид: справка обещает десятичный вид, но «010» читался как октальный 8,
    # а «08» отклонялся. Теперь оба — обычные десятичные числа.
    run(binary, ["--gen", "random", "--size", "8", "--seed", "8", "--scale", "1",
                 "--out", str(root / "seed8plain"), "--no-preview"], work, env)
    run(binary, ["--gen", "random", "--size", "8", "--seed", "08", "--scale", "1",
                 "--out", str(root / "seed08"), "--no-preview"], work, env)
    run(binary, ["--gen", "random", "--size", "8", "--seed", "010", "--scale", "1",
                 "--out", str(root / "seed010"), "--no-preview"], work, env)
    run(binary, ["--gen", "random", "--size", "8", "--seed", "10", "--scale", "1",
                 "--out", str(root / "seed10"), "--no-preview"], work, env)
    def only_png(folder):
        return next((root / folder).glob("*.png")).read_bytes()
    if only_png("seed08") != only_png("seed8plain"):
        raise AssertionError("--seed 08 should mean decimal 8")
    if only_png("seed010") != only_png("seed10"):
        raise AssertionError("--seed 010 should mean decimal 10, not octal 8")
    rejected = run_capture(binary, ["--gen", "random", "--seed", "-1"], work, env)
    if rejected.returncode == 0:
        raise AssertionError("--seed -1 must be rejected, not wrapped to 2^64-1")

    # Пустое значение после «=» не должно съедать следующий аргумент
    # («--out= --list» раньше уходил в интерактив вместо ошибки).
    for args in (["--out=", "--list"], ["--lang=", "--list"], ["--list=x"]):
        result = run_capture(binary, args, work, env)
        if result.returncode != 2:
            raise AssertionError(f"{args} must exit with code 2, got {result.returncode}")

    # Опечатка в --lang не должна молча переключать язык на английский.
    result = run_capture(binary, ["--lang", "xx", "--list"], work, env)
    if result.returncode != 2:
        raise AssertionError(f"--lang xx must exit with code 2, got {result.returncode}")

    # Один битый ключ в конфиге не сбрасывает все остальные настройки:
    # «lastWidth":"oops» и "outputDirectory":null не должны терять язык.
    config_dir = root / "salvage"
    config_dir.mkdir()
    config_path = config_dir / "config.json"
    config_path.write_text(
        '{"language":"ru","lastWidth":"oops","lastHeight":64,'
        '"lastGenerator":"cellular","lastScale":16,"outputDirectory":null}',
        encoding="utf-8")
    result = run_capture(binary, ["--config", str(config_path), "--list"], work, env)
    if result.returncode != 0 or "Выбор алгоритма" not in result.stdout:
        raise AssertionError(
            "a corrupt config field reset the whole config (language was lost): "
            f"rc={result.returncode}, stdout={result.stdout[:200]!r}")


def base_env(root):
    """Окружение без переменных, влияющих на пути, + временная папка внутри root."""
    env = os.environ.copy()
    for name in ("XDG_CONFIG_HOME", "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
                 "APPDATA", "LOCALAPPDATA", "TMPDIR", "TMP", "TEMP"):
        env.pop(name, None)
    tmp = root / "tmp"
    tmp.mkdir(exist_ok=True)
    env["TMPDIR"] = str(tmp)
    env["TMP"] = str(tmp)
    env["TEMP"] = str(tmp)
    return env


def check_config_and_clean_cwd(binary, work, env, expected_config, label):
    # --lang сохраняет настройки; --list делает запуск полностью неинтерактивным.
    run(binary, ["--lang", "en", "--list"], work, env)
    if not expected_config.is_file():
        raise AssertionError(
            f"[{label}] configuration was not saved in the OS config directory: {expected_config}")
    if list(work.iterdir()):
        raise AssertionError(
            f"[{label}] the app wrote files into its working directory: {list(work.iterdir())}")


def main():
    binary = pathlib.Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="botyarapix-release-smoke-") as temp:
        root = pathlib.Path(temp)

        # --- Сценарий 1: изолированный бинарь (копия без репозитория рядом) ---
        isolated = root / "isolated"
        isolated.mkdir()
        standalone = isolated / binary.name
        shutil.copy2(binary, standalone)
        work = root / "unrelated-working-directory"
        work.mkdir()
        env = base_env(root)
        if os.name == "nt":
            config_base = root / "appdata"
            env["APPDATA"] = str(config_base)
            env["LOCALAPPDATA"] = str(root / "localappdata")
        elif sys.platform == "darwin":
            # macOS ignores XDG_CONFIG_HOME: configs live under
            # ~/Library/Application Support/botyarapix. Redirect HOME instead.
            home = root / "home"
            home.mkdir()
            env["HOME"] = str(home)
            config_base = home / "Library" / "Application Support"
        else:
            config_base = root / "xdg-config"
            env["XDG_CONFIG_HOME"] = str(config_base)
        check_config_and_clean_cwd(
            standalone, work, env, config_base / "botyarapix" / "config.json", "isolated binary")

        # PNG из чужой папки, когда рядом с бинарём нет ничего.
        output = root / "images"
        run(standalone, ["--gen", "random", "--size", "4", "--seed", "1", "--scale", "1",
                         "--out", str(output), "--no-preview"], work, env)
        images = list(output.glob("*.png"))
        if len(images) != 1 or images[0].read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise AssertionError("release binary did not produce a valid PNG from an external cwd")
        if list(work.iterdir()):
            raise AssertionError(f"the app wrote files into its working directory: {list(work.iterdir())}")

        if sys.platform.startswith("linux"):
            home = root / "home"
            home.mkdir()

            # --- Сценарий 2: относительный XDG_CONFIG_HOME игнорируется ---
            env2 = base_env(root)
            env2["HOME"] = str(home)
            env2["XDG_CONFIG_HOME"] = "relative-config"  # не абсолютный — по XDG недопустим
            work2 = root / "work-relative-xdg"
            work2.mkdir()
            check_config_and_clean_cwd(
                binary, work2, env2, home / ".config" / "botyarapix" / "config.json",
                "relative XDG_CONFIG_HOME")

            # --- Сценарий 3: XDG не задан — ~/.config ---
            env3 = base_env(root)
            env3["HOME"] = str(home)
            work3 = root / "work-no-xdg"
            work3.mkdir()
            check_config_and_clean_cwd(
                binary, work3, env3, home / ".config" / "botyarapix" / "config.json",
                "no XDG_CONFIG_HOME")
        elif sys.platform == "darwin":
            # --- Сценарий 2 (macOS): XDG_CONFIG_HOME игнорируется ---
            # Конфиг всегда в ~/Library/Application Support/botyarapix.
            home = root / "home"
            home.mkdir(exist_ok=True)
            env2 = base_env(root)
            env2["HOME"] = str(home)
            env2["XDG_CONFIG_HOME"] = str(root / "xdg-config")
            work2 = root / "work-xdg-on-macos"
            work2.mkdir()
            check_config_and_clean_cwd(
                binary, work2, env2,
                home / "Library" / "Application Support" / "botyarapix" / "config.json",
                "XDG ignored on macOS")
        else:
            # --- Сценарий 2 (Windows): без APPDATA/USERPROFILE — временная папка ---
            env2 = base_env(root)
            work2 = root / "work-no-home"
            work2.mkdir()
            check_config_and_clean_cwd(
                binary, work2, env2, root / "tmp" / "botyarapix" / "config.json",
                "no HOME/APPDATA")


if __name__ == "__main__":
    main()
