"""Reaggregate audited building/country/native-cell counts for individual RPs.

These are exploratory WBGT intensity bands, not the report's composite hazard
classification. No building geometry is sampled or reread.
"""
import csv
import json
from pathlib import Path

import numpy as np
import pyarrow.csv as arrow_csv
import pyarrow.parquet as pq
import rasterio

import global_wbgt

ROOT = Path(__file__).resolve().parents[1]
RPS = (5, 20, 100)


def intensity_bands(values, reasons):
    result = np.where(values > 32, 0, np.where(values > 28, 1,
                      np.where(values > 25, 2, 3))).astype(np.uint8)
    result[reasons != 0] = 4
    return result


def build(composite=None, reasons=None):
    if composite is None:
        composite, reasons, _ = global_wbgt.heat_lookup(ROOT / 'data/source')
    out = ROOT / 'results/atlas'
    out.mkdir(exist_ok=True)
    source = ROOT / 'results/global/outputs/country-cell-counts.csv'
    table = arrow_csv.read_csv(source)
    iso, owners = np.unique(table['iso3'].to_numpy(), return_inverse=True)
    cells = table['source_cell'].to_numpy()
    weights = table['buildings'].to_numpy().astype(np.int64)
    assessed = table['sample_status'].to_numpy() == 'assessed'
    in_grid = (cells >= 0) & (cells < composite.size)
    lookup_cells = np.clip(cells, 0, composite.size - 1)
    assert np.all(in_grid[assessed])
    original = composite.ravel()[lookup_cells].copy()
    original[~assessed] = 4
    assert np.array_equal(np.array(global_wbgt.CLASSES)[original],
                          table['hazard_class'].to_numpy())
    original_counts = np.zeros((len(iso), 5), dtype=np.int64)
    np.add.at(original_counts, (owners, original), weights)
    roster = list(csv.DictReader((ROOT / 'results/global/outputs/countries.csv').open()))
    originals = {r['iso3']: r for r in roster}
    for i, code in enumerate(iso):
        assert original_counts[i].tolist() == [int(originals[code][c + '_count'])
                                               for c in global_wbgt.CLASSES]
    grids, national, totals, all_counts = {}, {}, {}, {}
    source_hashes = {}
    for rp in RPS:
        path = ROOT / f'data/source/GLB_HS_RP{rp}.tif'
        with rasterio.open(path) as ds:
            values = ds.read(1).astype(np.float64) * ds.scales[0] + ds.offsets[0]
        grid = intensity_bands(values, reasons)
        grids[str(rp)] = grid
        cls = grid.ravel()[lookup_cells].copy()
        cls[~assessed] = 4
        counts = np.zeros((len(iso), 5), dtype=np.int64)
        np.add.at(counts, (owners, cls), weights)
        assert np.array_equal(counts.sum(axis=1), original_counts.sum(axis=1))
        assert np.array_equal(counts[:, 4], original_counts[:, 4])
        all_counts[str(rp)] = {code: dict(zip(global_wbgt.CLASSES, map(int, counts[i])))
                               for i, code in enumerate(iso)}
        # Preserve null PSE and the valid zero-record diagnostic row.
        for r in roster:
            if r['iso3'] not in all_counts[str(rp)]:
                all_counts[str(rp)][r['iso3']] = {
                    c: 0 if r['identified_buildings'] else None for c in global_wbgt.CLASSES}
        totals[str(rp)] = dict(zip(global_wbgt.CLASSES, map(int, counts.sum(axis=0))))
        national[str(rp)] = {r['iso3']: all_counts[str(rp)][r['iso3']]
                            for r in roster if r['reporting_group'] == 'national'}
        source_hashes[str(rp)] = global_wbgt.sha(path)
    for a, b in zip(RPS, RPS[1:]):
        for code in iso:
            aa, bb = all_counts[str(a)][code], all_counts[str(b)][code]
            for band in [('high',), ('high', 'medium'), ('high', 'medium', 'low')]:
                assert sum(aa[c] for c in band) <= sum(bb[c] for c in band)
    # The original sequential composite has these two exact exceedance identities.
    for code in iso:
        old = originals[code]
        assert int(old['high_count']) + int(old['medium_count']) == sum(
            all_counts['20'][code][c] for c in ('high', 'medium'))
        assert int(old['very_low_count']) == all_counts['100'][code]['very_low']
    edge = np.array([25, np.nextafter(25., np.inf), 28, np.nextafter(28., np.inf),
                     32, np.nextafter(32., np.inf), 99])
    assert intensity_bands(edge, np.array([0, 0, 0, 0, 0, 0, 1])).tolist() == [3, 2, 2, 1, 1, 0, 4]
    sgp = pq.read_table(ROOT / 'results/singapore-map/building-points.parquet')
    sgp_cells = sgp['cell'].to_numpy()
    sgp_checks = {}
    for rp in RPS:
        counts = np.bincount(grids[str(rp)].ravel()[sgp_cells], minlength=5)
        assert counts.tolist() == list(national[str(rp)]['SGP'].values())
        sgp_checks[str(rp)] = dict(zip(global_wbgt.CLASSES, map(int, counts)))
    csv_path = out / 'return-period-country-exposure.csv'
    fields = ['iso3', 'country_name', 'reporting_group', 'status', 'return_period_years',
              'annual_exceedance_probability', 'identified_buildings', 'assessed_buildings']
    for c in global_wbgt.CLASSES:
        fields += [c + '_count', c + '_percent_identified', c + '_percent_assessed']
    with csv_path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for rp in RPS:
            for r in roster:
                counts = all_counts[str(rp)][r['iso3']]
                total = int(r['identified_buildings']) if r['identified_buildings'] else None
                known = int(r['assessed_buildings']) if total is not None else None
                row = {k: r[k] for k in fields[:4]}
                row.update(return_period_years=rp, annual_exceedance_probability=1 / rp,
                           identified_buildings=total, assessed_buildings=known)
                for c, n in counts.items():
                    row[c + '_count'] = n
                    row[c + '_percent_identified'] = 100 * n / total if total else None
                    row[c + '_percent_assessed'] = 100 * n / known if known and c != 'unknown' else None
                writer.writerow(row)
    audit = {'status': 'passed', 'method': 'Exact reaggregation of audited country/native-cell counts; no new building run',
             'classification': {'high': '>32°C WBGT', 'medium': '>28 to ≤32°C WBGT',
                                'low': '>25 to ≤28°C WBGT', 'very_low': '≤25°C WBGT',
                                'unknown': 'Original joint source-quality mask / unassessed point retained'},
             'qualification': 'Exploratory single-return-period intensity bands, not the source composite hazard classes',
             'source_data_commit': '9479ad87bf902600f091ce802e74e3b849a068e5',
             'source_country_cell_rows': len(table), 'output_rows': len(roster) * 3,
             'source_country_cell_sha256': global_wbgt.sha(source), 'source_raster_sha256': source_hashes,
             'csv_sha256': global_wbgt.sha(csv_path), 'global_counts': totals,
             'global_total_each_scenario': int(weights.sum()), 'national_rows_each_scenario': 195,
             'null_PSE_retained': True, 'unknown_count_each_scenario': totals['5']['unknown'],
             'checks': ['Exact composite reconstruction for every country/class',
                        'Country and global five-band conservation', 'Unchanged unknown counts for every country',
                        'Monotonic >25, >28 and >32 exceedance counts for every country',
                        'Composite medium+high equals RP20 >28; composite very_low equals RP100 ≤25',
                        'Strict threshold edge cases', 'All 235731 Singapore points agree with every RP aggregate'],
             'singapore_point_reaggregation': sgp_checks}
    (out / 'return-period-audit.json').write_text(json.dumps(audit, indent=2) + '\n')
    return grids, national, totals, audit


if __name__ == '__main__':
    print(json.dumps(build()[3], indent=2))
