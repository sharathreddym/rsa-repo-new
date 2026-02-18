import sys
from pathlib import Path


# Adjust the Python path to include the app root
path = Path(__file__)
app_path = path.parts[: path.parts.index("ss6-rsa") + 1]  # Get path till ss6-rsa
app_path += ("app/",)
app_root_pth = Path(*app_path)
sys.path.append(str(app_root_pth))
parent_path = app_root_pth.resolve().parent.parent
sys.path.append(str(parent_path))

