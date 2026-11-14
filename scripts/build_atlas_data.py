"""Create auditable atlas assets from retained scientific outputs, no new run."""
import base64
import csv
import gzip
import hashlib
import json
import uuid
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pycountry
import rasterio
import shapely

import global_wbgt
import return_period_exposure

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/'data/atlas-heat-site'
ASSETS=SITE/'dist/assets'
OUT=ROOT/'results/atlas'


def main():
    ASSETS.mkdir(parents=True,exist_ok=True);OUT.mkdir(exist_ok=True)
    boundaries=json.loads((ROOT/'results/global/boundaries.json').read_text())
    shapes={c['iso3']:shapely.from_wkb(bytes.fromhex(c['wkb_hex'])) for c in boundaries['countries']}
    countries=[]
    with (ROOT/'results/global/outputs/countries.csv').open() as f:
        for r in csv.DictReader(f):
            if r['reporting_group']!='national':continue
            pc=pycountry.countries.get(alpha_3=r['iso3']);g=shapes.get(r['iso3'])
            b=p=None
            if g is not None:
                parts=list(shapely.get_parts(g));main=max(parts,key=lambda a:a.area)
                b=list(main.bounds);point=main.representative_point();p=[point.x,point.y]
            total=int(r['identified_buildings']) if r['identified_buildings'] else None
            countries.append({'iso3':r['iso3'],'alpha2':pc.alpha_2,'name':r['country_name'],'total':total,
                'assessed':int(r['assessed_buildings']) if total is not None else None,
                'counts':{c:int(r[c+'_count']) if total is not None else None for c in global_wbgt.CLASSES},'bounds':b,'locator':p})
    heat,reason,meta=global_wbgt.heat_lookup(ROOT/'data/source')
    rp_grids,rp_countries,rp_global,rp_audit=return_period_exposure.build(heat,reason)
    point_file=ROOT/'results/singapore-map/building-points.parquet';table=pq.read_table(point_file)
    n=len(table);dtype=np.dtype([('id','V16'),('x','<f8'),('y','<f8'),('cell','<i4')])
    assert dtype.itemsize==36
    points=np.empty(n,dtype=dtype);points['id']=[np.void(uuid.UUID(s).bytes) for s in table['building_id'].to_pylist()]
    points['x']=table['longitude'].to_numpy();points['y']=table['latitude'].to_numpy();points['cell']=table['cell'].to_numpy()
    point_bytes=gzip.compress(points.tobytes(),compresslevel=6,mtime=0)
    (ASSETS/'singapore-points.bin.gz').write_bytes(point_bytes)
    classes=gzip.compress(heat.tobytes(),mtime=0);reasons=gzip.compress(reason.tobytes(),mtime=0)
    a,b,c,d,e,f=meta[2][:6]
    city_source=json.loads((ROOT/'atlas/vendor/navigation-cities.geojson').read_text())
    aliases={'SDS':'SSD','PSX':'PSE'}
    city_rows=[]
    for feature in city_source['features']:
        p=feature['properties'];iso=aliases.get(p.get('ADM0_A3'),p.get('ADM0_A3'))
        if iso not in {r['iso3'] for r in countries}:continue
        city_rows.append({'name':p.get('NAME_ZH') or p['NAME'],'english':p.get('NAME_EN') or p['NAME'],'country':iso,'point':feature['geometry']['coordinates']})
    basemap_style=json.loads((ROOT/'atlas/vendor/basemap-positron.json').read_text())
    for layer in basemap_style['layers']:
        layer['id']='street-'+layer['id']
        text=layer.get('layout',{}).get('text-field')
        if layer['type']=='symbol' and 'name' in json.dumps(text):
            layer['layout']['text-field']=['coalesce',['get','name:en'],['get','name_en'],['get','name:latin'],['get','name']]
    metadata={'release':'2026-10-21.0','data_commit':'9479ad87bf902600f091ce802e74e3b849a068e5',
        'source_point_commit':'66f015bfb7f11a1f669374b2aaa6427c6c24538e',
        'countries':countries,'cities':city_rows,'basemap_style':basemap_style,'basemap_layer_ids':[l['id'] for l in basemap_style['layers']],
        'world':json.loads((ROOT/'results/map/countries-110m.json').read_text()),
        'display_id_aliases':{'SDS':'SSD','PSX':'PSE'},
        'grid':{'width':meta[1][1],'height':meta[1][0],'x':c,'y':f,'dx':a,'dy':e},
        'heat_payload':base64.b64encode(classes).decode(),'reason_payload':base64.b64encode(reasons).decode(),
        'return_period_payloads':{rp:base64.b64encode(gzip.compress(grid.tobytes(),mtime=0)).decode() for rp,grid in rp_grids.items()},
        'return_period_country_counts':rp_countries,'return_period_global_counts':rp_global,
        'sgp_payload':base64.b64encode(point_bytes).decode(),'sgp_count':n,
        'sgp_cells':json.loads((ROOT/'results/singapore-map/native-heat-cells.json').read_text()),
        'sgp_basemap':json.loads((ROOT/'results/singapore-map/display-basemap.geojson').read_text()),
        'fragments':json.loads((ROOT/'data/source/global/building-manifest.json').read_text())['files'],
        'classes':global_wbgt.CLASSES,'reasons':global_wbgt.REASONS,
        'global_class_counts':json.loads((ROOT/'results/global/outputs/validation.json').read_text())['global_class_counts_including_unassigned'],
        'source_unique_records':2533842612,
        'tile_url':'https://overturemaps-extras-us-west-2.s3.us-west-2.amazonaws.com/tiles/2026-10-21.0/buildings.pmtiles'}
    (SITE/'atlas-data.json').write_text(json.dumps(metadata,ensure_ascii=False,separators=(',',':')))
    source_hashes={}
    for rp in [5,20,100]:
        p=ROOT/f'data/source/GLB_HS_RP{rp}.tif'
        with rasterio.open(p) as ds:arr=ds.read(1)*ds.scales[0]+ds.offsets[0]
        content=gzip.compress(arr.astype('<f4').tobytes(),compresslevel=6,mtime=0)
        dest=ASSETS/f'wbgt-rp{rp}.bin.gz';dest.write_bytes(content)
        source_hashes[str(rp)]={'source_sha256':global_wbgt.sha(p),'asset_sha256':global_wbgt.sha(dest),'bytes':len(content)}
    # Round-trip all point identities, coordinates and original cell membership.
    restored=np.frombuffer(gzip.decompress(point_bytes),dtype=dtype)
    assert np.array_equal(points,restored)
    assert len(countries)==195 and sum(c['total'] is not None for c in countries)==194
    audit={'status':'passed','data_commit':metadata['data_commit'],'national_rows':195,'processed_national_frames':194,
        'global_unique_building_records':2533842612,'global_heat_grid_shape':list(meta[1]),
        'national_csv_sha256':global_wbgt.sha(ROOT/'results/global/outputs/countries.csv'),
        'source_singapore_parquet_sha256':global_wbgt.sha(point_file),'singapore_points':n,
        'singapore_exact_ID_coordinate_cell_roundtrip':True,'singapore_compressed_bytes':len(point_bytes),
        'heat_class_sha256':hashlib.sha256(heat.tobytes()).hexdigest(),'reason_sha256':hashlib.sha256(reason.tobytes()).hexdigest(),
        'navigation_cities':len(city_rows),'navigation_city_source_sha256':global_wbgt.sha(ROOT/'atlas/vendor/navigation-cities.geojson'),
        'interface_language':'en','basemap_names':'English first, then Latin, then native fallback',
        'basemap_style_source_sha256':global_wbgt.sha(ROOT/'atlas/vendor/basemap-positron.json'),
        'native_return_level_assets':source_hashes,'return_period_audit_sha256':global_wbgt.sha(OUT/'return-period-audit.json'),
        'scope':'All countries via source-native viewport queries; national return-period counts reaggregate audited native-cell counts. Official MVT is preview only, not counted. No global rerun.'}
    (OUT/'data-audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps(audit,indent=2))


if __name__=='__main__':main()
