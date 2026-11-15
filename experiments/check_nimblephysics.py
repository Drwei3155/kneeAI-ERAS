"""
check_nimblephysics.py — 检测 nimblephysics 是否可用
"""
import sys
import os

print("Python:", sys.version)
print("Executable:", sys.executable)

# Try 1: direct import
try:
    import nimblephysics
    print("[OK] import nimblephysics")
    print("      version:", getattr(nimblephysics, '__version__', 'unknown'))
    print("      path:", nimblephysics.__file__ if hasattr(nimblephysics, '__file__') else 'built-in')
except ImportError as e:
    print(f"[FAIL] import nimblephysics: {e}")

# Try 2: import the C++ libs directly
try:
    import nimblephysics_libs
    print("[OK] import nimblephysics_libs")
    print("      path:", nimblephysics_libs.__file__ if hasattr(nimblephysics_libs, '__file__') else '?')
except ImportError as e:
    print(f"[FAIL] import nimblephysics_libs: {e}")

# Try 3: check if nimblephysics source is importable via sys.path
project_root = os.path.dirname(os.path.abspath(__file__))
nimble_src = os.path.join(project_root, "nimblephysics-master", "python")
if os.path.exists(nimble_src):
    sys.path.insert(0, nimble_src)
    try:
        import nimblephysics
        print(f"[OK] import nimblephysics from source: {nimble_src}")
    except ImportError as e:
        print(f"[FAIL] import from source: {e}")

# Check WSL
print("\n[INFO] Checking WSL...")
wsl_check = os.popen("wsl python3 -c \"import nimblephysics; print('OK:', nimblephysics.__file__)\" 2>&1").read()
print(f"      WSL: {wsl_check.strip() or '(empty)'}")

# Check pip list
print("\n[INFO] pip list grep nimble:")
pip_output = os.popen(f'"{sys.executable}" -m pip list 2>nul | findstr nimble').read()
print(f"      {pip_output.strip() or '(not found)'}")
