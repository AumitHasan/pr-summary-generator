from prsum.diff import FileDiff, split_by_file, total_changed_lines

TWO_FILE_DIFF = """\
diff --git a/src/auth/service.py b/src/auth/service.py
index 3a1b2c3..9d8e7f6 100644
--- a/src/auth/service.py
+++ b/src/auth/service.py
@@ -1,5 +1,7 @@
 from datetime import datetime
+import re

-def auth():
+def authenticate():
     pass
+    # comment
diff --git a/src/api/routes.py b/src/api/routes.py
index 1122334..5566778 100644
--- a/src/api/routes.py
+++ b/src/api/routes.py
@@ -1,3 +1,3 @@
-from auth.service import auth
+from auth.service import authenticate

 pass
"""

NON_GIT_PATCH = """\
--- a/old.py
+++ b/new.py
@@ -1 +1 @@
-hello
+world
"""


# --- split_by_file ---

def test_empty_string_returns_empty_list():
    assert split_by_file("") == []


def test_whitespace_only_returns_empty_list():
    assert split_by_file("   \n  ") == []


def test_two_file_diff_produces_two_chunks():
    files = split_by_file(TWO_FILE_DIFF)
    assert len(files) == 2


def test_paths_prefer_b_side():
    files = split_by_file(TWO_FILE_DIFF)
    assert files[0].path == "src/auth/service.py"
    assert files[1].path == "src/api/routes.py"


def test_each_chunk_starts_with_diff_git_header():
    files = split_by_file(TWO_FILE_DIFF)
    for f in files:
        assert f.body.startswith("diff --git ")


def test_line_counts_exclude_hunk_markers():
    # service.py chunk: +import re, +def authenticate():, +    # comment = 3 added
    #                   -def auth(): = 1 removed
    files = split_by_file(TWO_FILE_DIFF)
    f0 = files[0]
    assert f0.added_lines == 3
    assert f0.removed_lines == 1
    assert f0.changed_lines == 4


def test_non_git_patch_returns_one_chunk_with_unknown_path():
    files = split_by_file(NON_GIT_PATCH)
    assert len(files) == 1
    assert files[0].path == "(unknown)"


def test_non_git_patch_body_is_full_text():
    files = split_by_file(NON_GIT_PATCH)
    assert files[0].body == NON_GIT_PATCH


def test_non_git_patch_line_counts():
    files = split_by_file(NON_GIT_PATCH)
    assert files[0].added_lines == 1
    assert files[0].removed_lines == 1


# --- total_changed_lines ---

def test_total_changed_lines_sums_across_files():
    files = split_by_file(TWO_FILE_DIFF)
    # f0: 4, f1: 2  => 6
    assert total_changed_lines(files) == 6


def test_total_changed_lines_empty_list():
    assert total_changed_lines([]) == 0
