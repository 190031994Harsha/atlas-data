"""Invented tiles only."""
import pytest
pb = pytest.importorskip("mapbox_vector_tile.Mapbox.vector_tile_pb2")
pytest.importorskip("deflate")
from pipelines.common.thin import outside, thin


def tile():
    t = pb.tile(); l = t.layers.add(); l.name = "b"; l.version = 2; l.extent = 4096; l.keys.extend(["h", "x"])
    for n in (33, 2, 90): l.values.add().uint_value = n
    z = lambda n: (n << 1) ^ (n >> 31)
    for x, v in ((10, 0), (-50, 1), (-5, 2)):       # inside, completely outside, across the line
        f = l.features.add(); f.type = 3; f.id = 7; f.geometry.extend([9, z(x), z(10), 26, z(20), 0, 0, z(20), z(-20), 0, 15]); f.tags.extend([0, v, 1, 2])
    o = t.layers.add(); o.name = "pois"; o.version = 2; o.features.add().type = 1
    return t


def test_thin():
    raw, count = thin(tile().SerializeToString(), {"b"}, {"x"}, {"b"}, {"h": 5})
    t = pb.tile(); t.ParseFromString(raw); l, = t.layers
    assert len(l.features) == 2 and list(l.keys) == ["h"] and [l.values[f.tags[1]].uint_value for f in l.features] == [35, 90]
    assert l.features[0].id == 7 and list(l.features[1].geometry) == list(tile().layers[0].features[2].geometry)
    assert count["b: outside the tile"] == 1 and count["layer pois left out"] == 1


def test_outside():
    assert not outside([9, 0, 0], 4096) and outside([9, 1, 0], 4096)       # a point on the line, one unit left of it
