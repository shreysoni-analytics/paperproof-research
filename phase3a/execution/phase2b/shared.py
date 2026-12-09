"""Use the earlier PDF primitives and evaluator without modifying their files."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
PHASE2 = WORKSPACE / 'phase2'
sys.path.insert(1, str(PHASE2))
