#!/usr/bin/env python3
"""Exercise a built release binary from outside the checkout."""

import os
import pathlib
import subprocess
import sys
import tempfile


def run(binary, args, cwd, env):
    subprocess.run([str(binary), *args], cwd=cwd, env=env, check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def main():
    binary = pathlib.Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="botyarapix-release-smoke-") as temp:
        root = pathlib.Path(temp)
        work = root / "unrelated-working-directory"
        work.mkdir()
        env = os.environ.copy()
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

        # --lang saves settings; --list makes this an entirely noninteractive run.
        run(binary, ["--lang", "en", "--list"], work, env)
        config = config_base / "botyarapix" / "config.json"
        if not config.is_file():
            raise AssertionError(f"configuration was not saved in the OS config directory: {config}")
        if list(work.iterdir()):
            raise AssertionError(f"the app wrote files into its working directory: {list(work.iterdir())}")

        output = root / "images"
        run(binary, ["--gen", "random", "--size", "4", "--seed", "1", "--scale", "1",
                     "--out", str(output), "--no-preview"], work, env)
        images = list(output.glob("*.png"))
        if len(images) != 1 or images[0].read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise AssertionError("release binary did not produce a valid PNG from an external cwd")


if __name__ == "__main__":
    main()
