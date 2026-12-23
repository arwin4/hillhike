from hillhike.surface import kind, runs_for

W = {"paved": 1.0, "unpaved": 1.0, "busy_road": 1.0, "steps": 1.0}


def test_kind_recorded_and_guessed():
    assert kind({"highway": "path", "surface": "gravel"}, W) == ("gravel", "tag")
    assert kind({"highway": "track", "tracktype": "grade1"}, W) == ("paved", "tag")
    assert kind({"highway": "path"}, W) == ("earth", "guess")
    assert kind({"highway": "residential"}, W) == ("paved", "guess")
    assert kind({"highway": "path", "foot": "no"}, W) is None


def test_runs_follow_ways_and_drop_junction_noise():
    import numpy as np
    lat0, lon0 = 51.0, 0.0
    d = 1 / 111000  # about a metre of latitude
    # a 600 m straight loop leg: 300 m of earth path, then 300 m of road
    path = [[lat0 + i * 10 * d, lon0] for i in range(61)]
    a = np.array([lat0 + i * d for i in range(0, 301)])
    b = np.array([lat0 + i * d for i in range(300, 601)])
    ways = [(a, np.full(len(a), lon0), "earth", "guess"), (b, np.full(len(b), lon0), "paved", "tag"),
            # a 20 m stub crossing the leg: too short to become its own run
            (np.array([lat0 + 150 * d] * 2), np.array([lon0 - 0.0001, lon0 + 0.0001]), "gravel", "tag")]
    runs = runs_for(path, ways, lat0)
    assert [r[1:] for r in runs] == [["earth", "guess"], ["paved", "tag"]]
    assert abs(runs[1][0] - 300) <= 20   # one path point either side of the junction
