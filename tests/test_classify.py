from hillhike.graph import classify

W = {"unpaved": 1.0, "steps": 1.3, "paved": 4.0, "busy_road": 8.0}


def test_public_footpath_without_surface_is_unpaved():
    assert classify({"highway": "footway", "designation": "public_footpath"}, W) == (False, 1.0)


def test_plain_footway_stays_paved():
    assert classify({"highway": "footway"}, W) == (True, 4.0)


def test_surface_tag_wins():
    tags = {"highway": "footway", "designation": "public_footpath", "surface": "asphalt"}
    assert classify(tags, W) == (True, 4.0)
