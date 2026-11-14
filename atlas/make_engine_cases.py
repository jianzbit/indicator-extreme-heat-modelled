import base64,json,sys
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
import shapely
from shapely.geometry import Polygon,MultiPolygon,Point

root=Path(__file__).resolve().parents[1]
table=pq.read_table(root/'results/singapore-map/building-points.parquet')
indices=np.unique(np.r_[np.linspace(0,len(table)-1,5000,dtype=int),np.unique(table['cell'].to_numpy(),return_index=True)[1]])
selected={table['building_id'][int(i)].as_py() for i in indices}
candidates=pq.read_table(root/'data/singapore-map/building-candidates.parquet')
data=json.loads((root/'data/atlas-heat-site/atlas-data.json').read_text());grid=data['grid'];cases=[]
def add(raw):
 g=shapely.from_wkb(raw);valid=g.is_valid and not g.is_empty and g.geom_type in ['Polygon','MultiPolygon'] and g.bounds[2]-g.bounds[0]<=180
 p=g.representative_point() if valid else None
 cell=int(np.floor((p.y-grid['y'])/grid['dy']))*grid['width']+int(np.floor((p.x-grid['x'])/grid['dx'])) if p else None
 cases.append({'wkb':base64.b64encode(raw).decode(),'point':[p.x,p.y] if p else None,'cell':cell})
for ident,raw in zip(candidates['id'].to_pylist(),candidates['geometry'].to_pylist()):
 if ident in selected:add(raw)
for g in [Polygon([(0,0),(1,0),(1,1),(0,1),(0,0)]),Polygon([(0,0),(3,0),(3,1),(1,1),(1,2),(3,2),(3,3),(0,3),(0,0)]),Polygon([(0,0),(4,0),(4,4),(0,4),(0,0)],holes=[[(1,1),(1,3),(3,3),(3,1),(1,1)]]),MultiPolygon([Polygon([(0,0),(2,0),(2,1),(0,1),(0,0)]),Polygon([(5,0),(6,0),(6,10),(5,10),(5,0)])]),Polygon([(0,0),(1,1),(0,1),(1,0),(0,0)]),Point(1,2)]:add(g.wkb)
(root/'data/atlas-engine-cases.json').write_text(json.dumps({'grid':grid,'cases':cases}))
print('Reference cases:',len(cases))
