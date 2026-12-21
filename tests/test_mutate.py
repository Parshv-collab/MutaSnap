import ast
import unittest

from mutasnap.mutate import find_sites, make_mutant


class TestMutate(unittest.TestCase):
    def test_all_operators_valid_syntax(self):
        src = (
            "def f(a, b):\n"
            "    if a < b and not (a == 0):\n"
            "        x = a + b\n"
            "        x += 1\n"
            "        print(x)\n"
            "        return True\n"
            "    while a >= b or a != 1:\n"
            "        a = a * b\n"
            "        return a / b\n"
            "    return None\n"
        )
        sites = find_sites(src, None)
        self.assertGreater(len(sites), 10)
        mutated_texts, segs = [], []
        for s in sites:
            res = make_mutant(src, s)
            self.assertIsNotNone(res)
            mut_src, mut_seg = res
            ast.parse(mut_src)
            mutated_texts.append(mut_src)
            segs.append(mut_seg)
        # Check specific mutations appeared
        joined = "\n---\n".join(mutated_texts)
        self.assertIn("<=", joined)
        self.assertIn(" or ", joined)
        self.assertIn("a - b", joined)
        self.assertIn("return False", joined)
        self.assertIn("return None", joined)
        self.assertIn("pass", joined)
        self.assertIn("while not (", joined)
        self.assertTrue(any("not (a == 0)" not in t and "a == 0" in t for t in mutated_texts))
        self.assertIn("a == 0", segs)
        self.assertIn("not (a >= b or a != 1)", segs)
        self.assertIn("a == 1", joined)
        self.assertIn("a != 0", joined)

    def test_extended_operators(self):
        src = (
            "def ext(a, b, items):\n"
            "    assert a is None\n"
            "    x = 1 if a in items else 2\n"
            "    x += 3\n"
            "    return (a // b) + (a % b) + (a ** 2)\n"
        )
        muts = [make_mutant(src, s)[0] for s in find_sites(src, None)]
        joined = "\n---\n".join(muts)
        for expected in ("is not None", "not a is None", "a not in items", "not a in items", "x -= 3", "a / b", "a * b", "a * 2"):
            self.assertIn(expected, joined)

    def test_unparse_value_error_drops_mutant_gracefully(self):
        from unittest.mock import patch
        src = "x = 1\n"
        site = find_sites(src, None)[0]
        with patch("ast.unparse", side_effect=ValueError("unparse error")):
            self.assertIsNone(make_mutant(src, site))

    def test_never_mutate_docstrings_strings_annotations_main(self):
        src = (
            '"""Module docstring 0 + 1."""\n'
            "def f(x: 0 == 1) -> True:\n"
            '    """Func docstring."""\n'
            '    s = "0 == 1"\n'
            "    y: 1 + 0 = 5\n"
            "    return (s, y)\n"
            "\n"
            'if __name__ == "__main__":\n'
            "    z = 1 + 0\n"
        )
        sites = find_sites(src, None)
        # s = ..., y = 5 (value only, not annotation), and return (s, y)
        self.assertEqual(len(sites), 3)
        for s in sites:
            mut_src, _ = make_mutant(src, s)
            self.assertIn('"""Module docstring 0 + 1."""', mut_src)
            self.assertIn('"""Func docstring."""', mut_src)
            self.assertIn("z = 1 + 0", mut_src)
            self.assertIn("-> True:", mut_src)
            self.assertIn("x: 0 == 1", mut_src)
            self.assertIn("y: 1 + 0 = ", mut_src)

    def test_bool_not_mutated_as_int(self):
        src = "x = True\n"
        sites = find_sites(src, None)
        kinds = [s[1] for s in sites]
        self.assertIn("bool", kinds)
        self.assertNotIn("int", kinds)
        bool_site = [s for s in sites if s[1] == "bool"][0]
        mut_src, mut_seg = make_mutant(src, bool_site)
        self.assertEqual(mut_seg, "False")
        self.assertIn("x = False", mut_src)

    def test_line_numbers_preserved_across_comments_and_blanks(self):
        src = (
            "# header comment\n"
            "\n"
            "# another comment\n"
            "def g(n):\n"
            "    # inner comment\n"
            "\n"
            "    return n + 1\n"
        )
        sites = find_sites(src, {7})
        self.assertTrue(all(s[3] == 7 for s in sites))
        self.assertTrue(any("n + 1" in s[4] for s in sites))

    def test_pragma_no_mutate(self):
        src = (
            "def f(x):\n"
            "    print(x)  # pragma: no mutate\n"
            "    return x + 1\n"
        )
        sites = find_sites(src)
        self.assertTrue(sites)
        self.assertTrue(all(s.lineno == 3 for s in sites))

    def test_multiline_span_matching(self):
        # Multiline Boolean condition: changing line 3 must find BoolOp and If.test,
        # while changing the body (line 5) must NOT trigger If.test.
        cond_src = (
            "if (\n"
            "    account.is_valid\n"
            "    and account.is_active\n"
            "):\n"
            "    process()\n"
        )
        cond_sites = find_sites(cond_src, {3})
        self.assertIn("op", [s.kind for s in cond_sites])
        self.assertIn("neg_test", [s.kind for s in cond_sites])
        body_sites = find_sites(cond_src, {5})
        self.assertNotIn("neg_test", [s.kind for s in body_sites])
        self.assertIn("del_stmt", [s.kind for s in body_sites])

        # Multiline arithmetic expression and assignment
        arith_src = "total = (\n    base\n    + fee\n)\n"
        arith_sites = find_sites(arith_src, {3})
        self.assertIn("op", [s.kind for s in arith_sites])
        self.assertIn("del_stmt", [s.kind for s in arith_sites])

        assign_src = "items = [\n    1,\n    2,\n]\n"
        assign_sites = find_sites(assign_src, {3})
        self.assertIn("del_stmt", [s.kind for s in assign_sites])
        self.assertIn("int", [s.kind for s in assign_sites])


if __name__ == "__main__":
    unittest.main()
