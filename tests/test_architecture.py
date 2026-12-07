import ast
import os
import sys
import tomllib
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SRC = os.path.join(ROOT, 'src')


def _absolute_imports(path):
    with open(path, encoding='utf-8') as f:
        tree = ast.parse(f.read(), filename=path)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split('.')[0])
    return names


class StdlibOnlyTest(unittest.TestCase):
    def test_source_modules_import_only_the_standard_library_or_each_other(self):
        sources = sorted(f for f in os.listdir(SRC) if f.endswith('.py'))
        siblings = {os.path.splitext(f)[0] for f in sources}
        for name in sources:
            outside = _absolute_imports(os.path.join(SRC, name)) - siblings - set(sys.stdlib_module_names)
            self.assertFalse(outside, f'src/{name} imports {sorted(outside)}: this project is stdlib-only')

    def test_pyproject_declares_no_dependencies(self):
        with open(os.path.join(ROOT, 'pyproject.toml'), 'rb') as f:
            project = tomllib.load(f)['project']
        self.assertEqual(project.get('dependencies', []), [])
        self.assertNotIn('optional-dependencies', project)


if __name__ == '__main__':
    unittest.main()
