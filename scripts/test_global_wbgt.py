"""Meaningful checks of global country/identity accounting and scalar agreement."""
import csv
import json
import os
from pathlib import Path
import tempfile
import unittest
import uuid

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import shapely

import global_wbgt as g


class GlobalChecks(unittest.TestCase):
    def test_country_overlap_is_not_double_counted(self):
        g.NCOUNTRIES = 2
        g.OWNERS = np.array([0, 1])
        g.COMPONENTS = np.array([shapely.box(0, 0, 1, 1), shapely.box(.5, 0, 1.5, 1)])
        shapely.prepare(g.COMPONENTS)
        g.TREE = shapely.STRtree(g.COMPONENTS)
        assigned = g.assign_countries(shapely.points([.25, .75, 2], [.5, .5, .5]))
        self.assertEqual(assigned.tolist(), [0, 3, 2])

    def test_global_id_dedup_and_conflicts(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            a, b, c = [uuid.UUID(int=i).bytes for i in (1, 2, 3)]
            def table(rows):
                return pa.Table.from_pylist([dict(zip(g.SCHEMA.names, row)) for row in rows], schema=g.SCHEMA)
            first = [(a, b'a'*32, 0, 12, 0, 0), (b, b'b'*32, 0, 15, 1, 0)]
            second = [(a, b'a'*32, 0, 12, 0, 0),
                      (b, b'c'*32, 0, 16, 1, 0),
                      (c, b'd'*32, 0, 18, 2, 0), (c, b'd'*32, 1, 18, 2, 0)]
            for name, rows in [('A', first), ('B', second)]:
                dest = work/'shards'/name
                dest.mkdir(parents=True)
                pq.write_table(table(rows), dest/'bucket-00.parquet')
            os.environ['WBGT_DEDUP_MEMORY'] = '512MB'
            result = g.aggregate_bucket(work, 0, 3, 'synthetic')
            self.assertEqual(result['unique_ids'], 3)
            self.assertEqual(result['raw_rows'], 6)
            self.assertEqual(result['conflicting_ids'], 2)
            self.assertEqual(sum(r[4] for r in result['rows'] if r[0] == 3), 1)
            self.assertEqual(sum(r[4] for r in result['rows'] if r[2] == 0), 1)

    def test_195_country_outputs_and_null_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            boundaries = {'countries': [{'iso3':'SGP','name':'Singapore'}]}
            aggregates = [{'unique_ids': 5, 'raw_rows': 6, 'conflicting_ids': 1,
                           'rows': [(0, 100, 1, 0, 3, 3), (0, -1, 4, 7, 1, 2),
                                    (1, -1, 4, 6, 1, 1)]}]
            result = g.publish_tables(work, boundaries, aggregates, 6, 'synthetic')
            self.assertEqual(result['unique_gers_ids'], 5)
            with (work/'outputs/countries.csv').open() as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(sum(r['reporting_group']=='national' for r in rows), 195)
            sg = next(r for r in rows if r['iso3']=='SGP')
            self.assertEqual(sg['medium_count'], '3')
            self.assertEqual(float(sg['medium_percent_identified']), 75)
            self.assertEqual(float(sg['medium_percent_assessed']), 100)
            self.assertEqual(float(sg['unknown_percent_identified']), 25)
            other = next(r for r in rows if r['iso3']=='CAN')
            self.assertEqual(other['status'], 'boundary_missing')
            self.assertEqual(other['identified_buildings'], '')

    def test_compact_aggregation_matches_reference_tables(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            boundaries = {'countries':[{'iso3':'SGP','name':'Singapore'}]}
            # Two raw fragments contain an exact duplicate, an identity conflict,
            # a normal low-hazard record and a geographically unassigned record.
            ids = [uuid.UUID(int=i).bytes for i in (1,2,3,4)]
            data = [[(ids[0],b'a'*32,0,10,1,0),(ids[1],b'b'*32,0,11,2,0)],
                    [(ids[0],b'a'*32,0,10,1,0),(ids[1],b'c'*32,0,12,1,0),
                     (ids[2],b'd'*32,0,13,2,0),(ids[3],b'e'*32,1,14,3,0)]]
            for work in [root/'reference',root/'compact']:
                for i,rows in enumerate(data):
                    p=work/'shards'/str(i);p.mkdir(parents=True)
                    t=pa.Table.from_pylist([dict(zip(g.SCHEMA.names,r))for r in rows],schema=g.SCHEMA)
                    pq.write_table(t,p/'bucket-00.parquet')
            old=g.aggregate_bucket(root/'reference',0,2,'test')
            new=g.aggregate_bucket(root/'compact',0,2,'test',compact=True)
            a=g.publish_tables(root/'reference',boundaries,[old],6,'test')
            b=g.publish_compact_tables(root/'compact',boundaries,[new],6,'test')
            self.assertEqual(a['unique_gers_ids'],b['unique_gers_ids'])
            self.assertEqual(a['global_class_counts_including_unassigned'],b['global_class_counts_including_unassigned'])
            for name in ['countries.csv','country-hazard-classes.csv','country-cell-counts.csv']:
                with (root/'reference/outputs'/name).open() as x,(root/'compact/outputs'/name).open() as y:
                    self.assertEqual(list(csv.DictReader(x)),list(csv.DictReader(y)))

    def test_vector_lookup_agrees_with_retained_pilot(self):
        root = Path(__file__).resolve().parents[1]
        b = json.loads((root/'data/global-preparation/boundaries.json').read_text())
        g.init_worker(b, root/'data/source')
        with (root/'data/pilot/point-on-surface.csv').open() as source:
            rows = list(csv.DictReader(source))
        points = shapely.points([float(r['longitude']) for r in rows],
                               [float(r['latitude']) for r in rows])
        codes = g.assign_countries(points)
        sg = next(i for i,x in enumerate(b['countries']) if x['iso3']=='SGP')
        self.assertTrue(np.all(codes == sg))
        a, _, c, _, e, f = g.TRANSFORM[:6]
        col=np.floor((shapely.get_x(points)-c)/a).astype(int)
        row=np.floor((shapely.get_y(points)-f)/e).astype(int)
        self.assertTrue(np.all(g.HEAT[row,col] == 1))
        self.assertTrue(np.all(g.HREASON[row,col] == 0))

    def test_original_geometry_scanner_matches_scalar_pilot(self):
        root = Path(__file__).resolve().parents[1]
        b = json.loads((root/'data/global-preparation/boundaries.json').read_text())
        g.init_worker(b, root/'data/source')
        source = pq.read_table(root/'data/pilot/original-geometries.parquet')
        raw = source['geometry'].to_numpy()
        points = shapely.point_on_surface(shapely.from_wkb(raw))
        x,y = shapely.get_x(points),shapely.get_y(points)
        selected = (x>=103.84)&(x<103.86)&(y>=1.28)&(y<1.30)
        batch = source.filter(pa.array(selected)).to_batches()[0]
        result = g.classify_batch(batch)
        with (root/'data/pilot/point-on-surface.csv').open() as f:
            expected = [uuid.UUID(r['building_id']).bytes for r in csv.DictReader(f)]
        self.assertEqual(result['id'].to_pylist(), expected)
        self.assertEqual(len(result), 2831)
        self.assertTrue(np.all(result['class'].to_numpy()==1))
        self.assertTrue(np.all(result['reason'].to_numpy()==0))
        empty = pa.record_batch([pa.array([str(uuid.UUID(int=20))]),
                                 pa.array([None],type=pa.binary())],names=['id','geometry'])
        bad = g.classify_batch(empty)
        self.assertEqual(bad['reason'].to_pylist(),[5])
        self.assertEqual(bad['country'].to_pylist(),[g.NCOUNTRIES+2])


if __name__ == '__main__':
    unittest.main()
