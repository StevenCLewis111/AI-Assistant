"""Steve: 'make sure she is saving those profiles of what she looks like bc mine got cleared out'.
Two ways they were lost: the phone creator sent its (sometimes empty) list and it replaced yours; and a settings file that
couldn't be read at that moment (two copies of her starting, Windows saying no) was overwritten with blank defaults."""
import json, os
import pytest
import config as C, phone_server
from tests.unit.test_phone import call, phone          # the running phone server and a helper to call it

def test_saving_one_look_keeps_the_others(phone):
    base, key = phone, C.get("phone.token")
    post = lambda body: json.load(call(base + "/api/avatar", body, key))
    C.set("avatar.saved", {"Mine": {"hair": "#b3122e"}, "Work": {"glasses": "round"}})
    r = post({"look": {}, "add_saved": {"Witchy": {"hat": "beanie"}}})
    assert set(r["saved"]) == {"Mine", "Work", "Witchy"} and set(C.get("avatar.saved")) == {"Mine", "Work", "Witchy"}
    post({"look": {}, "saved": {}})                    # an old phone app sending an empty list
    assert set(C.get("avatar.saved")) == {"Mine", "Work", "Witchy"}               # ...takes nothing away
    post({"look": {}, "remove_saved": "Work"})
    assert set(C.get("avatar.saved")) == {"Mine", "Witchy"}
    post({"look": {"hat": "cap"}})                     # changing her look leaves them alone
    assert set(C.get("avatar.saved")) == {"Mine", "Witchy"}

def test_a_damaged_settings_file_is_never_replaced_with_blanks(isolated, tmp_path):
    C.set("avatar.saved", {"Mine": {"hair": "#b3122e"}}); C.set("user_name", "Steve")
    C.set("assistant_name", "The Scarlett Witch")                                 # a second save: the first is now the backup
    with open(C.SETTINGS_FILE, "w") as f: f.write('{"avatar": {"sav')              # half-written / damaged
    C.load()
    assert C.get("avatar.saved") == {"Mine": {"hair": "#b3122e"}} and C.get("user_name") == "Steve"   # from the backup
    assert any(n.startswith("settings.json.broken-") for n in os.listdir(tmp_path))                   # the damaged one is kept aside

def test_a_locked_file_is_read_again_not_taken_as_empty(isolated, monkeypatch):
    C.set("avatar.saved", {"Mine": {"hair": "#b3122e"}})
    real_open, tries = open, [0]
    def flaky(path, *a, **k):
        if str(path) == C.SETTINGS_FILE and tries[0] < 3 and "w" not in (a[0] if a else k.get("mode", "r")):
            tries[0] += 1; raise PermissionError("in use by another copy")
        return real_open(path, *a, **k)
    monkeypatch.setattr("builtins.open", flaky)
    C.load()
    assert C.get("avatar.saved") == {"Mine": {"hair": "#b3122e"}} and tries[0] == 3

def test_with_no_good_copy_anywhere_her_file_is_left_for_you(isolated):
    with open(C.SETTINGS_FILE, "w") as f: f.write("{oops")
    if os.path.exists(C.SETTINGS_FILE + ".bak"): os.remove(C.SETTINGS_FILE + ".bak")
    C.load()
    assert open(C.SETTINGS_FILE).read() == "{oops"                                # not overwritten with blank defaults
