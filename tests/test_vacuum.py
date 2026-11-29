"""'Støvsug køkkenet' - rooms found by name, each to the robot Home Assistant has it mapped to."""

from custom_components.hus_chat import vacuum

A = [{"id": i, "names": n, "floor": f} for i, n, f in [
    ("badevaerelse_kolder", ["Badeværelse kælder"], "kaelder"), ("gang_kaelder", ["Gang"], "kaelder"),
    ("gang_stueetagen", ["Gang stueetagen"], "stueetage"), ("krea", ["Krea"], "kaelder"), ("vskerum", ["Vaskerum"], "kaelder"),
    ("badevaerelse_stueetagen", ["Badeværelse"], "stueetage"), ("sovevaerelse", ["Holly & Lilly"], "stueetage"),
    ("kokken", ["Køkken"], "stueetage"), ("stue", ["Stue"], "stueetage"), ("kirstine_vaerelse", ["Dennis værelse"], "kaelder")]]
F = [{"id": "kaelder", "names": ["kælder"]}, {"id": "stueetage", "names": ["stueetage"]}]
BOTS = {"vacuum.qrevo": {"kokken", "stue", "gang_stueetagen", "badevaerelse_stueetagen", "sovevaerelse"},
        "vacuum.s7": {"krea", "vskerum", "gang_kaelder", "badevaerelse_kolder", "kirstine_vaerelse"}}


def test_rooms_found_in_plain_words():
    assert vacuum.wanted("hvad er klokken", A, F) is None  # not a vacuum sentence
    assert vacuum.wanted("Støvsug køkkenet", A, F) == {"kokken"}
    assert vacuum.wanted("støvsug stuen og køkkenet", A, F) == {"stue", "kokken"}
    assert vacuum.wanted("støvsug krea og vaskerummet", A, F) == {"krea", "vskerum"}
    assert vacuum.wanted("støvsug Holly og Lillys værelse", A, F) == {"sovevaerelse"}
    assert vacuum.wanted("støvsug badeværelset", A, F) == {"badevaerelse_stueetagen"}
    assert vacuum.wanted("støvsug badeværelset i kælderen", A, F) == {"badevaerelse_kolder"}  # not the whole floor
    assert vacuum.wanted("støvsug gangen i stueetagen", A, F) == {"gang_stueetagen"}  # not also Gang
    assert vacuum.wanted("støvsug kælderen", A, F) == {a["id"] for a in A if a["floor"] == "kaelder"}
    assert vacuum.wanted("støvsug hele huset", A, F) == {a["id"] for a in A}
    assert vacuum.wanted("støvsug kreaa", A, F) == {"krea"}  # a slip of the pen
    assert vacuum.wanted("vacuum the kitchen", A, F) == set()  # (an English name would be an alias in Home Assistant)


def test_each_room_to_its_robot():
    go, unknown = vacuum.plan({"kokken", "krea", "stue"}, BOTS)
    assert go == {"vacuum.qrevo": ["kokken", "stue"], "vacuum.s7": ["krea"]} and unknown == []
    go, unknown = vacuum.plan({"udestue"}, BOTS)
    assert go == {} and unknown == ["udestue"]
