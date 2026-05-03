import subprocess
import sys

print("Installing sqlmodel...")
subprocess.run([sys.executable, "-m", "pip", "install", "sqlmodel==0.0.22"], check=True)
print("Done!")
