# format (sourced by negative_controls.sh; SH_SCN_TOOL is the fake scn_tool)
expect pass format_good env FAKE_MODE=good $py "$here/check_format.py"
for flaw in order dates stored accept exechash extract newid editnewid trust json v0write nov0 renderdeflate \
        droprenders renderaccept slowrenders; do
    expect fail "format_$flaw" env FAKE_MODE=$flaw $py "$here/check_format.py"
done
