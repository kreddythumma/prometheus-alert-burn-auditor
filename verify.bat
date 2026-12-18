@echo off
setlocal enabledelayedexpansion
set PYTHONPATH=src
python tools\check_repo_hygiene.py || exit /b 1
python tools\check_lint.py || exit /b 1
python tools\run_tests.py || exit /b 1
python tools\check_numbers.py || exit /b 1
echo All verification checks passed.
