from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).parent
subprocess.run([sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"], cwd=ROOT, check=True)
