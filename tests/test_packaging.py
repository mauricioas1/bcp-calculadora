"""Garante que a imagem Docker inclui todo módulo local que o app importa (o Dockerfile copia arquivos explicitamente)."""
import ast
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DockerfileTest(unittest.TestCase):
    def test_every_local_module_is_copied(self):
        tree = ast.parse(open(os.path.join(ROOT, "app.py"), encoding="utf-8").read())
        names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
        local = {name for name in names if os.path.isfile(os.path.join(ROOT, f"{name}.py")) or os.path.isdir(os.path.join(ROOT, name))}
        dockerfile = open(os.path.join(ROOT, "Dockerfile"), encoding="utf-8").read()
        copied = set()
        for line in dockerfile.splitlines():
            if line.startswith("COPY "):
                copied |= {re.sub(r"\.py$", "", item.rstrip("/")) for item in line.split()[1:-1]}
        self.assertEqual(sorted(local - copied), [], "módulos importados pelo app.py e ausentes do Dockerfile")


if __name__ == "__main__":
    unittest.main()
