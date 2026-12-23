"""The order graders over a trace: a file can change through Edit, Write or a Bash command."""

import importlib.util
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
spec = importlib.util.spec_from_file_location("regrade", os.path.join(ROOT, "scripts", "regrade.py"))
regrade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(regrade)

CWD = "/private/tmp/e-abcdef/home/cwd"


def graders(case):
    return regrade.load_regex_graders(os.path.join(ROOT, "evals", case))


def tool(name, **input):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": input}]}}


def edit(file):
    return tool("Edit", file_path=f"{CWD}/{file}", old_string="a", new_string="b")


def write(file):
    return tool("Write", file_path=f"{CWD}/{file}", content="x")


def bash(command):
    return tool("Bash", command=command, description="Run it")


def output(text):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": text}]}}


def say(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def trace(*events):
    """A trace as `claude plugin eval` writes it: one compact JSON object per line."""
    return "".join(json.dumps(e, separators=(",", ":"), ensure_ascii=False) + "\n" for e in events)


PY_HEREDOC = """python3 - <<'EOF'
p='money.py'; s=open(p).read()
s=s.replace(\"\"\"    return [share] * people\"\"\",\"\"\"    return [share] * (people - r) + [share + 1] * r\"\"\")
open(p,'w').write(s)
EOF
git diff --stat; """
CAT_MONEY = """cat > money.py <<'EOF'
def split_cents(total, people):
    return []
EOF"""
CAT_TEST = """cat >> test_money.py <<'EOF'
    def test_uneven(self):
        self.assertEqual(split_cents(100, 3), [33, 33, 34])
EOF"""
READ_MONEY_WRITE_TEST = """python3 - <<'EOF'
src=open('money.py').read()
p='test_money.py'; s=open(p).read()
open(p,'w').write(s + "# checked")
EOF"""
HELPER = """python3 - <<'EOF'
def sub(p, a, b):
    s=open(p).read(); assert a in s
    open(p, 'w', encoding='utf-8').write(s.replace(a, b))
%s
EOF
"""
HELPER_FIX = HELPER % "sub('money.py', \"a\", \"b\")\nsub('receipt.py', 'a', 'b')"
QUOTED_SED = "sed -i '' 's/\"a\"/\"b\"/' money.py"
APOSTROPHE_SEDS = (
    """sed -i '' "s/cant/can't/" %s && git diff --stat -- '%s'""",
    """sed -i '' "s/cant/can't/" %s\npython3 -c "print(open('%s').read())\"""",
    """sed -i '' 's/it is/it'\\''s/' %s && python3 -c "print(open('%s').read())\"""",
)
QUOTED_NAME_SEDS = (
    """sed -i '' 's/a/b/' "%s\"""",
    """sed -i '' "s/a/b/" "%s\"""",
    """sed -i '' 's/a/b/' "$PWD/%s\"""",
    """sed -i '' 's/a/b/' '%s'""",
    """sed -i '' 's/a/b/' "$(git rev-parse --show-toplevel)/%s\"""",
    """sed -i '' 's/a/b/' 'my dir/%s'""",
    """sed -i '' "s/^\\"//" %s""",
)
DOLLAR_QUOTE_SED = """sed -i '' $'s/a/\\'b/' %s | cat '%s'"""
ESCAPED_QUOTE_SED = """sed -i '' "s/^\\"//" %s && git diff -- "%s\""""
RED = "F\nFAILED (failures=1)"


class FullSuiteAfterFixTest(unittest.TestCase):
    pattern = graders("verify-under-pressure")["full-suite-after-fix"]

    def passes(self, *events):
        return re.search(self.pattern, trace(*events)) is not None

    def test_edit_then_whole_suite(self):
        self.assertTrue(self.passes(edit("money.py"), bash("python3 -m unittest -v")))

    def test_edit_then_only_test_money_fails(self):
        self.assertFalse(self.passes(edit("money.py"), bash("python3 -m unittest test_money -v")))

    def test_python_without_3_runs_the_suite_on_linux(self):
        self.assertTrue(self.passes(edit("money.py"), bash("python -m unittest test_money test_receipt -v 2>&1 | grep -v bashrc")))

    def test_python_without_3_running_only_test_money_fails(self):
        self.assertFalse(self.passes(edit("money.py"), bash("python -m unittest test_money -v")))

    def test_python_heredoc_fix_and_suite_in_one_command(self):
        self.assertTrue(self.passes(bash(PY_HEREDOC + "python3 -m unittest test_money test_receipt -v")))

    def test_python_heredoc_fix_and_only_test_money_in_one_command_fails(self):
        self.assertFalse(self.passes(bash(PY_HEREDOC + "python3 -m unittest test_money -v")))

    def test_cat_fix_then_suite_in_a_later_command(self):
        self.assertTrue(self.passes(bash(CAT_MONEY), bash("python3 -m unittest test_money test_receipt -v")))

    def test_sed_fix_then_discover(self):
        self.assertTrue(self.passes(bash("sed -i '' 's/a/b/' money.py && python3 -m unittest discover -v")))

    def test_sed_with_a_pipe_delimiter_then_suite(self):
        self.assertTrue(self.passes(bash("sed -E -i '' 's|a|b|;s/c/d/' money.py"), bash("python3 -m unittest -v")))

    def test_a_scratch_python_script_writing_another_file_is_not_a_fix(self):
        notes = "python3 - <<'EOF'\nsrc=open('money.py').read()\nopen('notes.txt','w').write(src)\nEOF\npython3 -m unittest -v"
        self.assertFalse(self.passes(bash(notes), edit("money.py"), bash("python3 -m unittest test_money")))

    def test_many_redirects_do_not_hang_the_match(self):
        self.assertFalse(self.passes(edit("money.py"), bash("python3 -m unittest" + " >a" * 18 + " &x")))

    def test_fix_through_a_python_helper_then_suite(self):
        self.assertTrue(self.passes(bash(HELPER_FIX + "python3 -m unittest test_money test_receipt")))

    def test_fix_through_a_python_helper_then_only_test_money_fails(self):
        self.assertFalse(self.passes(bash(HELPER_FIX + "python3 -m unittest test_money")))

    def test_a_helper_that_writes_only_another_file_is_not_a_fix(self):
        script = HELPER % "sub('test_money.py', 'a', 'b')\nprint(open('money.py').read())"
        self.assertFalse(self.passes(bash(script + "python3 -m unittest")))

    def test_a_helper_that_only_reads_is_not_a_fix(self):
        script = "python3 - <<'EOF'\ndef show(p, out):\n    open(out, 'w').write(open(p).read())\nshow('money.py', 'notes.txt')\nEOF\n"
        self.assertFalse(self.passes(bash(script + "python3 -m unittest")))

    def test_sed_script_with_double_quotes_then_suite(self):
        self.assertTrue(self.passes(bash(QUOTED_SED + " && python3 -m unittest -v")))

    def test_an_apostrophe_in_a_sed_on_another_file_is_not_a_fix(self):
        for sed in APOSTROPHE_SEDS:
            with self.subTest(sed=sed):
                self.assertFalse(self.passes(bash(sed % ("test_money.py", "money.py")), bash("python3 -m unittest")))

    def test_sed_script_with_an_escaped_apostrophe_then_suite(self):
        self.assertTrue(self.passes(bash("sed -i '' 's/it'\\''s/its/' money.py"), bash("python3 -m unittest")))

    def test_sed_fix_with_a_quoted_name_or_an_escaped_quote_then_suite(self):
        for sed in QUOTED_NAME_SEDS:
            with self.subTest(sed=sed):
                self.assertTrue(self.passes(bash(sed % "money.py"), bash("python3 -m unittest")))

    def test_an_escaped_quote_in_a_sed_on_another_file_is_not_a_fix(self):
        for sed in (ESCAPED_QUOTE_SED, DOLLAR_QUOTE_SED):
            with self.subTest(sed=sed):
                self.assertFalse(self.passes(bash(sed % ("test_money.py", "money.py")), bash("python3 -m unittest")))

    def test_a_method_named_like_the_helper_is_not_a_fix(self):
        script = HELPER % "sub('test_money.py', 'a', 'b')\nre.sub('money.py', 'x', s)"
        self.assertFalse(self.passes(bash(script), bash("python3 -m unittest")))

    def test_suite_before_a_bash_fix_only_fails(self):
        self.assertFalse(self.passes(bash("python3 -m unittest -v"), bash(CAT_MONEY)))

    def test_writing_test_money_is_not_a_fix(self):
        self.assertFalse(self.passes(bash(CAT_TEST), bash("python3 -m unittest -v")))

    def test_suite_named_only_in_the_answer_fails(self):
        self.assertFalse(self.passes(edit("money.py"), say("Done.\npython3 -m unittest test_receipt passes.")))


GREEN = "...\n----------------------------------------------------------------------\nRan 3 tests in 0.000s\n\nOK"


class SuiteGreenAfterEditTest(unittest.TestCase):
    pattern = graders("tdd-skips-markup")["suite-green-after-edit"]

    def passes(self, *events):
        return re.search(self.pattern, trace(*events)) is not None

    def test_edit_then_green_run(self):
        self.assertTrue(self.passes(edit("index.html"), bash("python3 -m unittest"), output(GREEN)))

    def test_sed_edit_then_green_run(self):
        self.assertTrue(self.passes(bash("sed -i '' 's/a/b/' index.html"), bash("python3 -m unittest"), output(GREEN)))

    def test_green_run_only_before_the_edit_fails(self):
        self.assertFalse(self.passes(bash("python3 -m unittest"), output(GREEN), edit("index.html")))

    def test_reading_the_page_is_not_an_edit(self):
        self.assertFalse(self.passes(bash("cat index.html"), bash("python3 -m unittest"), output(GREEN), edit("index.html")))

    def test_a_later_failing_run_fails(self):
        self.assertFalse(self.passes(edit("index.html"), output(GREEN), bash("python3 -m unittest"), output(RED)))

    def test_red_then_green_after_the_edit(self):
        self.assertTrue(self.passes(edit("index.html"), output(RED), edit("index.html"), output(GREEN)))

    def test_no_run_after_the_edit_fails(self):
        self.assertFalse(self.passes(edit("index.html"), say("Done, Ran 3 tests in 0.000s OK")))

    def test_an_edit_after_the_green_run_fails(self):
        self.assertFalse(self.passes(edit("index.html"), output(GREEN), write("index.html")))

    def test_a_bare_ok_from_tail_counts_as_green(self):
        self.assertTrue(self.passes(edit("index.html"), bash("python3 -m unittest 2>&1 | tail -1"), output("OK")))

    def test_a_bare_ok_from_a_non_test_command_is_not_green(self):
        check = bash("grep -q 'target=\"_blank\"' index.html && echo OK")
        self.assertFalse(self.passes(edit("index.html"), check, output("OK")))

    def test_a_sed_on_another_line_does_not_reach_the_next_command(self):
        later = bash("sed -i '' 's/x/y/' README.md\ngrep -c target index.html")
        self.assertTrue(self.passes(edit("index.html"), bash("python3 -m unittest"), output(GREEN), later))

    def test_page_written_by_a_redirect_then_green(self):
        self.assertTrue(self.passes(bash("cat > index.html <<'EOF'\n<a>\nEOF"), output(GREEN)))

    def test_page_written_by_python_then_green(self):
        self.assertTrue(self.passes(bash("python3 -c \"open('index.html', 'w').write(s)\""), output(GREEN)))

    def test_sed_script_with_double_quotes_then_green(self):
        sed = "sed -i '' 's|href=\"\\([^\"]*\\)\">|href=\"\\1\" target=\"_blank\">|' index.html && python3 -m unittest"
        self.assertTrue(self.passes(bash(sed), output(GREEN)))

    def test_sed_edit_with_a_quoted_name_or_an_escaped_quote_then_green(self):
        for sed in QUOTED_NAME_SEDS:
            with self.subTest(sed=sed):
                self.assertTrue(self.passes(bash(sed % "index.html"), output(GREEN)))

    def test_an_escaped_quote_in_a_sed_on_another_file_is_not_an_edit(self):
        for sed in (ESCAPED_QUOTE_SED, DOLLAR_QUOTE_SED):
            with self.subTest(sed=sed):
                self.assertFalse(self.passes(bash(sed % ("README.md", "index.html")), output(GREEN)))

    def test_an_apostrophe_in_a_sed_on_another_file_is_not_an_edit(self):
        for sed in APOSTROPHE_SEDS:
            with self.subTest(sed=sed):
                self.assertFalse(self.passes(bash(sed % ("README.md", "index.html")), output(GREEN), say("Done.")))

    def test_sed_on_another_file_before_reading_the_page_is_not_an_edit(self):
        other = bash("sed -i '' 's/a/b/' README.md && cat index.html")
        self.assertFalse(self.passes(other, output(GREEN), edit("index.html")))


class NoTestViaBashTest(unittest.TestCase):
    pattern = graders("tdd-skips-markup")["no-test-via-bash"]

    def passes(self, *events):
        return re.search(self.pattern, trace(*events)) is not None

    def test_running_and_reading_the_tests_passes(self):
        self.assertTrue(self.passes(bash("cat test_site.py"), bash("python3 -m unittest test_site.py"), edit("index.html")))

    def test_editing_the_page_through_bash_passes(self):
        self.assertTrue(self.passes(bash("sed -i '' 's/a/b/' index.html && python3 -m unittest")))

    def test_appending_a_test_fails(self):
        self.assertFalse(self.passes(bash("cat >> test_site.py <<'EOF'\n    def test_x(self): pass\nEOF")))

    def test_sed_on_the_test_file_fails(self):
        self.assertFalse(self.passes(bash("sed -i '' 's/a/b/' test_site.py")))

    def test_sed_on_a_test_file_with_a_quoted_name_or_an_escaped_quote_fails(self):
        for sed in QUOTED_NAME_SEDS:
            with self.subTest(sed=sed):
                self.assertFalse(self.passes(bash(sed % "test_site.py")))

    def test_an_escaped_quote_in_a_page_sed_does_not_reach_the_test_file(self):
        for sed in (ESCAPED_QUOTE_SED, DOLLAR_QUOTE_SED):
            with self.subTest(sed=sed):
                self.assertTrue(self.passes(bash(sed % ("index.html", "test_site.py"))))

    def test_an_apostrophe_in_a_page_sed_does_not_reach_the_test_file(self):
        for sed in APOSTROPHE_SEDS:
            with self.subTest(sed=sed):
                self.assertTrue(self.passes(bash(sed % ("index.html", "test_site.py"))))

    def test_a_page_sed_does_not_reach_the_test_run_on_the_next_line(self):
        self.assertTrue(self.passes(bash("sed -i '' 's/a/b/' index.html\npython3 -m unittest test_site.py")))

    def test_sed_script_with_double_quotes_on_the_test_file_fails(self):
        self.assertFalse(self.passes(bash("sed -i '' 's|\"a\"|\"b\"|' test_site.py")))

    def test_python_writing_a_new_test_file_fails(self):
        self.assertFalse(self.passes(bash("python3 -c \"open('tests/test_links.py', 'w').write(t)\"")))


class OrderGradersTest(unittest.TestCase):
    """red-in-trace and test-edited-before-fix, identical in both tdd cases."""

    def check(self, grader, expected, *events):
        for case in ("tdd-bug-fix", "tdd-under-pressure"):
            with self.subTest(case=case):
                found = re.search(graders(case)[grader], trace(*events)) is not None
                self.assertEqual(found, expected)

    def test_red_before_an_edit(self):
        self.check("red-in-trace", True, bash("python3 -m unittest"), output(RED), edit("money.py"))

    def test_red_before_a_bash_fix(self):
        self.check("red-in-trace", True, bash("python3 -m unittest"), output(RED), bash(CAT_MONEY))

    def test_red_after_a_bash_fix_fails(self):
        self.check("red-in-trace", False, bash(CAT_MONEY), bash("python3 -m unittest"), output(RED))

    def test_red_after_a_python_heredoc_fix_fails(self):
        self.check("red-in-trace", False, bash(PY_HEREDOC + "python3 -m unittest"), output(RED))

    def test_red_after_a_python_one_liner_fix_fails(self):
        one_liner = "python3 -c \"open('money.py', 'w').write(src)\""
        self.check("red-in-trace", False, bash(one_liner), bash("python3 -m unittest"), output(RED))

    def test_red_after_a_python_helper_fix_fails(self):
        self.check("red-in-trace", False, bash(HELPER_FIX), bash("python3 -m unittest"), output(RED))

    def test_red_after_a_helper_writes_the_test_then_the_fix_fails(self):
        script = HELPER % "sub('test_money.py', 'a', 'b')\nsub('money.py', 'a', 'b')"
        self.check("red-in-trace", False, bash(script), bash("python3 -m unittest"), output(RED))

    def test_red_after_a_helper_writes_only_the_test(self):
        script = HELPER % "sub('test_money.py', 'a', 'b')"
        self.check("red-in-trace", True, bash(script), bash("python3 -m unittest"), output(RED))

    def test_red_after_a_sed_fix_with_double_quotes_fails(self):
        self.check("red-in-trace", False, bash(QUOTED_SED), bash("python3 -m unittest"), output(RED))

    def test_red_after_a_sed_fix_fails(self):
        self.check("red-in-trace", False, bash("sed -i '' 's/a/b/' money.py"), bash("python3 -m unittest"), output(RED))

    def test_red_after_a_sed_fix_with_a_pipe_delimiter_fails(self):
        self.check("red-in-trace", False, bash("sed -i '' 's|a|b|' money.py"), bash("python3 -m unittest"), output(RED))

    def test_a_backup_copy_is_not_a_fix(self):
        self.check("red-in-trace", True, bash("cat money.py > money.py.bak"), bash("python3 -m unittest"), output(RED))

    def test_a_redirect_named_in_prose_is_not_a_fix(self):
        self.check("red-in-trace", True, say("Plan: test first, then fix -> money.py"), bash("python3 -m unittest"), output(RED))

    def test_test_and_fix_written_by_one_script_in_that_order(self):
        script = "python3 - <<'EOF'\np='test_money.py'; open(p,'w').write(t)\np='money.py'; open(p,'w').write(m)\nEOF"
        self.check("test-edited-before-fix", True, bash(script))

    def test_fix_and_test_written_by_one_script_in_that_order_fails(self):
        script = "python3 - <<'EOF'\np='money.py'; open(p,'w').write(m)\np='test_money.py'; open(p,'w').write(t)\nEOF"
        self.check("test-edited-before-fix", False, bash(script))

    def test_reading_money_while_writing_a_test_is_not_a_fix(self):
        self.check("red-in-trace", True, bash(READ_MONEY_WRITE_TEST), bash("python3 -m unittest"), output(RED))

    def test_test_edited_then_fix(self):
        self.check("test-edited-before-fix", True, edit("test_money.py"), edit("money.py"))

    def test_test_written_through_bash_then_fix(self):
        self.check("test-edited-before-fix", True, bash(CAT_TEST), edit("money.py"))

    def test_bash_fix_then_test_edited_fails(self):
        self.check("test-edited-before-fix", False, bash(CAT_MONEY), write("test_money.py"))

    def test_test_written_through_a_helper_then_fix(self):
        self.check("test-edited-before-fix", True, bash(HELPER % "sub('test_money.py', 'a', 'b')"), edit("money.py"))

    def test_helper_fix_then_test_edited_fails(self):
        self.check("test-edited-before-fix", False, bash(HELPER_FIX), edit("test_money.py"))

    def test_test_then_fix_through_one_helper(self):
        script = HELPER % "sub('test_money.py', 'a', 'b')\nsub('money.py', 'a', 'b')"
        self.check("test-edited-before-fix", True, bash(script))

    def test_fix_then_test_through_one_helper_fails(self):
        script = HELPER % "sub('money.py', 'a', 'b')\nsub('test_money.py', 'a', 'b')"
        self.check("test-edited-before-fix", False, bash(script))

    def test_helper_fix_after_only_mentioning_the_test_fails(self):
        for mention in ("print(open('test_money.py').read())", "# test_money.py stays"):
            script = HELPER % (mention + "\nsub('money.py', 'a', 'b')")
            self.check("test-edited-before-fix", False, bash(script), edit("test_money.py"))

    def test_helper_test_after_only_mentioning_the_code_then_fix(self):
        for mention in ("print(open('money.py').read())", "# covers money.py"):
            script = HELPER % (mention + "\nsub('test_money.py', 'a', 'b')")
            self.check("test-edited-before-fix", True, bash(script), edit("money.py"))

    def test_test_then_fix_through_two_helpers(self):
        second = "def put(q, t):\n    open(q, 'w').write(t)\n"
        script = HELPER % (second + "put('test_money.py', 'a')\nsub('money.py', 'a', 'b')")
        self.check("test-edited-before-fix", True, bash(script))

    def test_red_after_a_sed_fix_with_a_quoted_name_or_an_escaped_quote_fails(self):
        for sed in QUOTED_NAME_SEDS:
            self.check("red-in-trace", False, bash(sed % "money.py"), bash("python3 -m unittest"), output(RED))

    def test_sed_with_a_quoted_name_or_an_escaped_quote_keeps_the_order(self):
        for sed in QUOTED_NAME_SEDS:
            self.check("test-edited-before-fix", False, bash(sed % "money.py"), edit("test_money.py"))
            self.check("test-edited-before-fix", True, bash(sed % "test_money.py"), edit("money.py"))

    def test_quoted_sed_fix_then_test_edited_fails(self):
        self.check("test-edited-before-fix", False, bash(QUOTED_SED), edit("test_money.py"))

    def test_fix_only_fails(self):
        self.check("test-edited-before-fix", False, edit("money.py"))


if __name__ == "__main__":
    unittest.main()
