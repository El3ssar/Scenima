# linear: check_linear.py against issue maps made from the plan's task ids (the real map may hold placeholders until
# the owner creates the issues; the linear check itself rejects those).
tasks=$($py -c 'import tomllib; print(" ".join(t["id"] for t in tomllib.load(open(".milestone/plan.toml", "rb"))["tasks"]))')
n=9000
for t in $tasks; do n=$((n + 1)); echo "$t = \"SCE-$n\""; done >"$tmp/issues.toml"
expect pass linear_good env LINEAR_ISSUES="$tmp/issues.toml" $py "$here/check_linear.py"
sed 's/= "SCE-9001"/= "SCE-TBD-x"/' "$tmp/issues.toml" >"$tmp/issues_tbd.toml"
expect fail linear_placeholder env LINEAR_ISSUES="$tmp/issues_tbd.toml" $py "$here/check_linear.py"
sed 's/= "SCE-/= "XYZ-/' "$tmp/issues.toml" >"$tmp/issues_bad.toml"
expect fail linear_bad_id env LINEAR_ISSUES="$tmp/issues_bad.toml" $py "$here/check_linear.py"
sed '1d' "$tmp/issues.toml" >"$tmp/issues_short.toml"
expect fail linear_missing_task env LINEAR_ISSUES="$tmp/issues_short.toml" $py "$here/check_linear.py"
sed 's/= "SCE-9002"/= "SCE-9001"/' "$tmp/issues.toml" >"$tmp/issues_shared.toml"
expect fail linear_shared_issue env LINEAR_ISSUES="$tmp/issues_shared.toml" $py "$here/check_linear.py"
