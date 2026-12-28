import ast
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _absolute_imports(path):
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'), filename=str(path))):
        if isinstance(node, ast.Import):
            names.update(alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split('.')[0])
    return names


class StdlibOnlyTest(unittest.TestCase):
    def test_source_modules_import_only_the_standard_library_or_the_package(self):
        sources = sorted((ROOT / 'src').rglob('*.py'))
        self.assertTrue(sources)
        for path in sources:
            outside = _absolute_imports(path) - {'acrostic_decipher'} - set(sys.stdlib_module_names)
            self.assertFalse(outside, f'{path} imports {sorted(outside)}: this project is stdlib-only')

    def test_pyproject_declares_no_dependencies(self):
        project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']
        self.assertEqual(project.get('dependencies', []), [])
        self.assertNotIn('optional-dependencies', project)


if __name__ == '__main__':
    unittest.main()
