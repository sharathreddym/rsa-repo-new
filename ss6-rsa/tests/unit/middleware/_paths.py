import sys
from pathlib import Path

# Navigate to the app directory
current_path = Path(__file__).resolve()
parent_path = current_path.parent.parent.parent.parent / "app"

# Add the app directory to the system path
if str(parent_path) not in sys.path:
    sys.path.insert(0, str(parent_path))

