import {build} from '../data/atlas-deps/node_modules/esbuild/lib/main.js';
import {readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
await build({entryPoints:[path.join(root,'atlas/src/point-engine.js')],bundle:true,platform:'node',format:'esm',nodePaths:[path.join(root,'data/atlas-deps/node_modules')],outfile:path.join(root,'data/atlas-engine.mjs')});
const {originalPoint,nativeCell}=await import(pathToFileURL(path.join(root,'data/atlas-engine.mjs')).href);
const input=JSON.parse(await readFile(path.join(root,'data/atlas-engine-cases.json'),'utf8'));
let max=0,coordinateMismatch=0,cellMismatch=0,invalidMismatch=0;
for(const c of input.cases){const p=originalPoint(new Uint8Array(Buffer.from(c.wkb,'base64')));if(c.point===null){if(p!==null)invalidMismatch++;continue;}if(!p){invalidMismatch++;continue;}const delta=Math.max(Math.abs(p[0]-c.point[0]),Math.abs(p[1]-c.point[1]));max=Math.max(max,delta);if(delta>1e-12)coordinateMismatch++;if(nativeCell(p[0],p[1],input.grid)!==c.cell)cellMismatch++;}
const result={status:coordinateMismatch||cellMismatch||invalidMismatch?'failed':'passed',cases:input.cases.length,coordinate_mismatches_at_1e12:coordinateMismatch,native_cell_mismatches:cellMismatch,invalid_type_mismatches:invalidMismatch,maximum_coordinate_difference_degrees:max,reference:'Shapely / GEOS original point-on-surface, independent of JSTS',scope:'5000 spatially distributed original Singapore records plus every native cell and geometry edge cases; live multi-country queries checked separately'};
await writeFile(path.join(root,'results/atlas/point-engine-parity.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));if(result.status!=='passed')process.exit(1);
