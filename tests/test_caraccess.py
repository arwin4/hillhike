from hillhike.caraccess import CarAccess


def _grid(car, n0, lat0, lon0, k=12):
    """A k x k two-way street grid, ~100 m apart: a 'town' network."""
    ids = lambda i, j: n0 + i * k + j
    for i in range(k):
        car.add_way({"highway": "residential"},
                    [(ids(i, j), lat0 + i * .001, lon0 + j * .0015) for j in range(k)])
        car.add_way({"highway": "residential"},
                    [(ids(j, i), lat0 + j * .001, lon0 + i * .0015) for j in range(k)])


def test_town_car_park_is_kept():
    car = CarAccess()
    _grid(car, 1, 52.0, 6.0)
    assert car.reason(52.0051, 6.0076) is None


def test_rest_area_by_tag_and_by_network():
    car = CarAccess()
    _grid(car, 1, 52.0, 6.0)
    # a one-way service loop joined only to motorway slip roads, 3 km away
    m = [(1000, 52.03, 6.0), (1001, 52.031, 6.001), (1002, 52.032, 6.0)]
    car.add_way({"highway": "motorway_link", "oneway": "yes"}, m[:2])
    car.add_way({"highway": "service", "oneway": "yes"}, m[1:])
    assert car.reason(52.0312, 6.0008) == "reached only from a motorway"
    car2 = CarAccess()
    _grid(car2, 1, 52.0, 6.0)
    car2.add_way({"highway": "rest_area"}, [(2000, 52.005, 6.005), (2001, 52.005, 6.007),
                                            (2002, 52.006, 6.007), (2000, 52.005, 6.005)])
    assert car2.reason(52.0053, 6.0063) == "motorway rest area"


def test_network_cut_by_extract_edge_is_kept():
    car = CarAccess()
    _grid(car, 1, 52.0, 6.0)
    car.add_way({"highway": "residential"}, [(3000, 52.05, 6.0), (3001, 52.051, 6.0)])
    assert car.reason(52.0505, 6.0003) is None
