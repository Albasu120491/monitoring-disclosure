# 让 pytest 从仓库根目录解析 mib 包（mib.logging 之类的包名
# 只有在以 `mib.` 前缀导入时才不会遮蔽标准库，因此所有命令都从本目录运行）。
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
