from pipelines.scenery.scenery import height_of, kind_of


def test_kinds():
    assert kind_of({"power": "tower"}) == "tower"
    assert kind_of({"power": "generator", "generator:source": "wind"}) == "turbine"
    assert kind_of({"power": "substation"}) is None
    assert kind_of({"man_made": "tower", "tower:type": "radar"}) is None
    assert kind_of({"highway": "primary"}) is None


def test_height():
    assert height_of({"height": "32"}) == 320
    assert height_of({"height": "12.5 m"}) == 125
    assert height_of({"height": "about ten"}) is None
