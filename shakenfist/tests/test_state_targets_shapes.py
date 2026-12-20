# Copyright 2026 Michael Still and contributors
#
# state_targets is read by transition_permitted(), which normalises a bare
# string to a one element tuple and None to an empty tuple before the
# membership test. That normalisation is what keeps a single target entry
# from degrading into a substring test -- 'reate' in 'created' is true --
# and what keeps a terminal state's None from raising TypeError.
#
# The normalisation is a safety net at one reader, not a licence for the
# tables to hold the wrong shape. A second reader which tests membership
# against the raw value gets the substring behaviour silently, and nothing
# was catching new entries written as a parenthesised string with no
# trailing comma (shakenfist#5303). #3804 fixed exactly that for one entry
# in Instance.state_targets and left the rest, because there was no guard.
#
# AST parsed rather than imported: the tables are class attributes and this
# has to see every module without importing each one, which in the unit
# test environment means resolving the whole dependency tree first.

import ast
import os

import shakenfist
from shakenfist.tests import base


def _state_targets_assignments(path):
    """Yield (class name, dict node) for every state_targets assignment."""
    with open(path) as f:
        tree = ast.parse(f.read())

    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for statement in node.body:
            if not isinstance(statement, ast.Assign):
                continue
            for target in statement.targets:
                if isinstance(target, ast.Name) and target.id == 'state_targets':
                    if isinstance(statement.value, ast.Dict):
                        yield node.name, statement.value


def _python_sources():
    root = os.path.dirname(shakenfist.__file__)
    for dirpath, dirnames, filenames in os.walk(root):
        if 'tests' in dirnames:
            dirnames.remove('tests')
        for filename in sorted(filenames):
            if filename.endswith('.py'):
                yield os.path.join(dirpath, filename)


class StateTargetsShapesTestCase(base.ShakenFistTestCase):
    def test_every_entry_is_a_collection(self):
        bad = []
        for path in _python_sources():
            for class_name, table in _state_targets_assignments(path):
                for key, value in zip(table.keys, table.values):
                    if isinstance(value, (ast.Tuple, ast.List, ast.Set)):
                        continue
                    bad.append(
                        '%s: %s[%s] = %s'
                        % (os.path.relpath(path, os.path.dirname(
                            os.path.dirname(path))),
                           class_name,
                           ast.unparse(key) if key is not None else 'None',
                           ast.unparse(value)))

        self.assertEqual(
            [], bad,
            'these state_targets entries are not a tuple, list or set, so a '
            'reader which tests membership against the raw value gets a '
            'substring test for a bare string and a TypeError for None: '
            + '; '.join(bad))
