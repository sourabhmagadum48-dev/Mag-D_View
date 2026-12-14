# Building and releasing

1. Bump `__version__` in `magd_view/__init__.py` and add an entry to `docs/CHANGELOG.md`.
2. Run the tests: `run_tests.bat` (or `.venv\Scripts\python -m pytest -q tests`).
3. Run `build_exe.bat`. It makes `dist\MagD-View-v<version>.exe`, one file with no console.
4. Commit, tag the release (for example `v0.4.5`) and push. Attach the .exe to a GitHub
   release rather than committing it; `dist/` is in `.gitignore`.
