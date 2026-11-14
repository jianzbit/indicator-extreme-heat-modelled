"""Checks for source-rule boundaries, missingness and spatial sampling."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

from heat_overlay import hazard_class, point_values, run


class HeatOverlayChecks(unittest.TestCase):
    def test_strict_thresholds_and_precedence(self):
        self.assertEqual(hazard_class([32, 32, 32])[0], "medium")
        self.assertEqual(hazard_class([27, 28, 28])[0], "low")
        self.assertEqual(hazard_class([23, 24, 25])[0], "very_low")
        self.assertEqual(hazard_class([32.001, 33, 34])[0], "high")

    def test_unknowns_and_return_level_order(self):
        self.assertEqual(hazard_class([0, 0, 0]), ("unknown", "zero_value_unverified"))
        self.assertEqual(hazard_class([None, 30, 31])[0], "unknown")
        self.assertEqual(hazard_class([float("nan"), 30, 31])[0], "unknown")
        self.assertEqual(hazard_class([31, 30, 32])[1], "nonmonotonic_return_levels")

    def test_real_grid_mask_and_conservation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            # Top row: high, unverified zero. Bottom row: NoData, low.
            for rp, positive in [(5, 33), (20, 34), (100, 35)]:
                with rasterio.open(root / f"GLB_HS_RP{rp}.tif", "w", driver="GTiff",
                                   height=2, width=2, count=1, dtype="float32",
                                   crs="EPSG:4326", transform=from_origin(0, 2, 1, 1),
                                   nodata=-99999) as dst:
                    dst.write(np.array([[positive, 0], [-99999, 27]], dtype="float32"), 1)
            points = root / "points.csv"
            points.write_text("building_id,longitude,latitude\na,0.5,1.5\na,0.5,1.5\nb,1.5,1.5\nc,0.5,0.5\nd,3,3\ne,1.5,0.5\nf,,\n")
            summary = run(points, root, root / "out", "synthetic")
            self.assertEqual(summary["identified_buildings"], 6)
            self.assertEqual(summary["assessed_buildings"], 2)
            self.assertEqual(summary["medium_or_high_count"], 1)
            self.assertEqual(summary["unknown_buildings"], 4)
            self.assertEqual(summary["identical_id_coordinate_repeats_removed"], 1)
            self.assertEqual(summary["medium_or_high_percent_assessed"], 50)
            self.assertAlmostEqual(summary["identified_frame_missingness_bounds_percent"][0], 100 / 6)

    def test_conflicting_id_aborts(self):
        # Exercise the full path using the retained actual source rasters.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            points = root / "points.csv"
            points.write_text("building_id,longitude,latitude\na,103.85,1.29\na,103.86,1.29\n")
            with self.assertRaisesRegex(ValueError, "Conflicting coordinates"):
                run(points, Path(__file__).resolve().parents[1] / "data/source", root / "out", "synthetic")
            self.assertFalse((root / "out/summary.json").exists())


if __name__ == "__main__":
    unittest.main()
