"""分层依赖静态检查门禁（T5 框架第 6 份产出物）。

设计依据：09 §4.4「签名一致性自检表」前三项：
1. Controller 无具体类 import：controllers/*.py 不出现 app.dao / services.*Impl；
2. Service 无具体 DAO import：services/*.py 不出现 app.dao；
3. 同级 Service 不互调：services/ 内跨模块 import 为 0（graphs/ 内部除外，仅允许依赖抽象）。

用法：python backend/scripts/dep_check.py [backend/app 路径]
退出码：0=无违规，1=发现违规，2=扫描失败。
纯标准库（ast / pathlib / sys），零新增依赖；只读源码，不修改任何文件。

边界说明：双 Gateway 签名一致、DTO 同源、L1 权限字段泄漏三项属于运行时/类型检查
（M13-08 契约测试 / 类型检查器 / L1 校验器），不在本静态脚本职责内。
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

DEFAULT_APP = Path(__file__).resolve().parents[1] / "app"


def _imports(tree: ast.Module) -> list[tuple[int, str, list[str]]]:
    """提取 (行号, 模块名, 导入的符号名列表)。"""
    found: list[tuple[int, str, list[str]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            found.append((node.lineno, node.module or "", [a.name for a in node.names]))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                found.append((node.lineno, alias.name, []))
    return found


def _check_file(path: Path, layer: str, app_root: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError) as exc:
        return [f"{path}: 解析失败: {exc}"]
    violations: list[str] = []
    in_graphs = "graphs" in path.relative_to(app_root).parts

    for lineno, module, names in _imports(tree):
        if layer == "controllers":
            if module.startswith("app.dao") or module == "app.dao":
                violations.append(
                    f"{path}:{lineno} Controller 不得依赖 DAO 层（{module}）"
                )
            if module.startswith("app.services") and any(
                name.endswith("Impl") for name in names
            ):
                violations.append(
                    f"{path}:{lineno} Controller 不得 import 具体 Service 实现（{module}: {names}）"
                )
        elif layer == "services":
            if module.startswith("app.dao") or module == "app.dao":
                violations.append(
                    f"{path}:{lineno} Service 不得 import DAO 实现层（{module}）"
                )
            if module.startswith("app.services."):
                # graphs/ 子包内部相互调用允许；跨业务模块调用一律禁止（X-16 同级不互调）
                if not (in_graphs and module.startswith("app.services.graphs")):
                    violations.append(
                        f"{path}:{lineno} 同级 Service 不得互调（{module}）"
                    )
    return violations


def run(app_root: Path) -> tuple[int, list[str], int]:
    if not app_root.is_dir():
        return 2, [f"目录不存在: {app_root}"], 0
    violations: list[str] = []
    scanned = 0
    for layer in ("controllers", "services"):
        base = app_root / layer
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.py")):
            scanned += 1
            violations.extend(_check_file(path, layer, app_root))
    return (1 if violations else 0), violations, scanned


def main() -> int:
    app_root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_APP.resolve()
    code, violations, scanned = run(app_root)
    print(f"[dep_check] 扫描 {scanned} 个文件，目录={app_root}")
    if code == 2:
        for line in violations:
            print(f"  ERROR {line}")
        return 2
    if violations:
        print(f"[dep_check] FAIL：{len(violations)} 处违规")
        for line in violations:
            print(f"  - {line}")
        return 1
    print("[dep_check] PASS：Controller/Service 分层依赖零违规")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
