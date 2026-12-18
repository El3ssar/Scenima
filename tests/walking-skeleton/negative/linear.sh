# Linear map
expect pass linear_good $py "$here/check_linear.py"
sed 's/= "SCE-/= "XYZ-/' "$here/linear_issues.toml" > "$tmp/issues.toml"
expect fail linear_bad_id env LINEAR_ISSUES="$tmp/issues.toml" $py "$here/check_linear.py"
grep -v '^cleanup' "$here/linear_issues.toml" > "$tmp/issues_short.toml"
expect fail linear_missing_task env LINEAR_ISSUES="$tmp/issues_short.toml" $py "$here/check_linear.py"
sed 's/^runtime = "SCE-108"/runtime = "SCE-107"/' "$here/linear_issues.toml" > "$tmp/issues_shared.toml"
expect fail linear_shared_issue env LINEAR_ISSUES="$tmp/issues_shared.toml" $py "$here/check_linear.py"
