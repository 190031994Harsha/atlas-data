from pipelines.safety.common import cut_track, is_shelter, kmh, storm_name, strength


def test_shelter_needs_a_clear_name():
    assert is_shelter({"name": "Multi Purpose Cyclone Shelter", "building": "public"})
    assert is_shelter({"name": "తుఫాను షెల్టర్"})
    for t in ({"name": "Cyclone Warning Centre"}, {"name": "Cyclone Shelter Road", "highway": "residential"}, {"amenity": "shelter", "name": "Bus Shelter"}, {"name": "Cyclone Colony"}):
        assert not is_shelter(t)


def test_track_has_no_gap():
    assert cut_track(list("abcde"), [500, 300, 450, 100, 600], 400) == ["b", "c", "d"]
    assert cut_track(["a"], [900], 400) == []


def test_names_and_wind():
    assert storm_name("UNNAMED") is None and storm_name("GULAB:SHAHEEN-GU") == "Gulab" and storm_name("KHAI-MUK") == "Khai-Muk"
    assert kmh(" ") is None and kmh("0") is None and kmh("100") == 185
    assert strength(["", "35"], ["20"]) == ("cyclone", "imd") and strength([" "], ["30"]) == ("depression", "usa") and strength([""], [""]) == ("unknown", None)
