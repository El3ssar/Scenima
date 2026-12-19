# notice: check_notice.py against fakes/fake_app.py and fakes/fake_export.py. Flaws: trustgate (a deck made elsewhere
# opens view-only, and the export refuses it), nonotice, noticeagain (the notice on every open), noticetext (other
# words), noticemade (the notice for a deck made in the app), blocking (nothing renders until Dismiss).
export SH_RUNTIME="$py $here/fakes/fake_runtime.py" SH_RENDER="$py $here/fakes/fake_render.py" \
       SH_APP="$py $here/fakes/fake_app.py" SH_EXPORT="$py $here/fakes/fake_export.py"
expect pass "notice good" env FAKE_MODE=good $py "$here/check_notice.py"
for flaw in trustgate nonotice noticeagain noticetext noticemade blocking; do
    expect fail "notice $flaw" env FAKE_MODE=$flaw $py "$here/check_notice.py"
done
unset SH_RUNTIME SH_RENDER SH_APP SH_EXPORT
