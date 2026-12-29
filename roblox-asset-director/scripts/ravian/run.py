"""Run a measurement with the current interpreter or this machine's previously tested environment."""
import sys,os,subprocess,importlib.util
from pathlib import Path
root=Path(__file__).resolve().parent
args=sys.argv[1:];py=Path(sys.executable)
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
if not all(importlib.util.find_spec(i) for i in ('cv2','numpy')):
    sys.exit('Install NumPy and OpenCV using the provided requirements.txt in your own environment.')
tool='test_ravian.py' if args==['test'] else 'measure.py'
sys.exit(subprocess.call([str(py),str(root/tool),*([] if tool.startswith('test') else args)],env=env))
