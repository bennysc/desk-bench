"""Whether a map of contours shows where the water goes."""

from deskbench.masts import Land
from deskbench.runoff import readable


def test_water_that_crosses_no_contour_for_long_cannot_be_followed():
    farm, lake = (5000.0, 2000.0), (500.0, 2000.0)
    assert readable(Land([], tilt=0.1), farm, lake)  # a contour every 200 m
    assert not readable(Land([], tilt=0.02), farm, lake)  # one every 1000 m
