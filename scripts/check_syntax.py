import sys
import traceback
sys.path.insert(0, 'src')

print("Checking cai.core.io_provider...")
try:
    import cai.core.io_provider
    print("cai.core.io_provider OK")
except Exception:
    traceback.print_exc()

print("Checking cai.util...")
try:
    import cai.util
    print("cai.util OK")
except Exception:
    traceback.print_exc()
