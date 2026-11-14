"""Independent DuckDB/Shapely check of browser-worker country-window results."""
import json
from pathlib import Path
import duckdb,numpy as np,shapely
import global_wbgt

ROOT=Path(__file__).resolve().parents[1]
queries=json.loads((ROOT/'data/atlas-live-queries.json').read_text())
manifest=json.loads((ROOT/'data/source/global/building-manifest.json').read_text())
heat,reason,meta=global_wbgt.heat_lookup(ROOT/'data/source');a,b,c,d,e,f=meta[2][:6]
con=duckdb.connect();con.execute('SET extension_directory=?',[str(ROOT/'data/duckdb_extensions')]);con.execute('LOAD httpfs');con.execute('SET enable_geoparquet_conversion=false');con.execute("SET memory_limit='2GB'");con.execute('SET threads=3')
checks=[]
for q in queries:
 w,s,east,n=q['bounds'];pad=.0001
 files=[v for v in manifest['files'] if v['bbox'][0]<=east+pad and v['bbox'][2]>=w-pad and v['bbox'][1]<=n+pad and v['bbox'][3]>=s-pad]
 rows=con.execute('SELECT id,geometry FROM read_parquet(?) WHERE bbox.xmin<=? AND bbox.xmax>=? AND bbox.ymin<=? AND bbox.ymax>=?',[[v['url'] for v in files],east+pad,w-pad,n+pad,s-pad]).fetchall()
 expected={}
 for identity,raw in rows:
  g=shapely.from_wkb(raw)
  if g.is_empty or not g.is_valid or g.geom_type not in ['Polygon','MultiPolygon'] or g.bounds[2]-g.bounds[0]>180:continue
  p=g.representative_point()
  if w<=p.x<east and s<=p.y<n:
   col=int(np.floor((p.x-c)/a));row=int(np.floor((p.y-f)/meta[2][4]));cell=row*meta[1][1]+col
   expected[identity]=(p.x,p.y,cell,int(heat[row,col]))
 actual={p['id']:p for p in q['points']};assert expected.keys()==actual.keys(),q['city']+' ID frame mismatch'
 delta=0
 for identity,(x,y,cell,cls) in expected.items():
  p=actual[identity];delta=max(delta,abs(x-p['x']),abs(y-p['y']));assert cell==p['cell'] and cls==p['class']
 assert delta<=1e-12
 checks.append({'city':q['city'],'country':q['country'],'source_fragments':[v['id'] for v in files],'original_points':len(actual),'all_IDs_match':True,'all_native_cells_and_classes_match':True,'maximum_coordinate_difference_degrees':delta,'browser_worker_receipt':q['receipt']})
 print(q['city'],len(actual),'matched',flush=True)
out={'status':'passed','reference':'Independent DuckDB reads and Shapely/GEOS original representative points; original WBGT grid','queries':checks,'scope':'Complete window frames in three countries, not national reruns or physical validation'}
(ROOT/'results/atlas/live-window-validation.json').write_text(json.dumps(out,indent=2)+'\n')
