// Independent full-grid browser-payload check using the retained Float32 assets.
import {readFile,writeFile} from 'node:fs/promises';
import {gunzipSync} from 'node:zlib';
import assert from 'node:assert/strict';
const data=JSON.parse(await readFile('data/atlas-heat-site/atlas-data.json','utf8'));
const reasons=gunzipSync(Buffer.from(data.reason_payload,'base64'));
const sgp=gunzipSync(Buffer.from(data.sgp_payload,'base64'));
const audit={status:'passed',reference:'Independent JavaScript full-grid comparison against original Float32 WBGT assets',scenarios:{}};
for(const rp of ['5','20','100']){
  const grid=gunzipSync(Buffer.from(data.return_period_payloads[rp],'base64'));
  const raw=gunzipSync(await readFile(`data/atlas-heat-site/dist/assets/wbgt-rp${rp}.bin.gz`));
  assert.equal(grid.length,data.grid.width*data.grid.height);
  let mismatches=0,unknown=0;
  for(let cell=0;cell<grid.length;cell++){
    const v=raw.readFloatLE(cell*4);
    const expected=reasons[cell]!==0?4:v<=25?3:v<=28?2:v<=32?1:0;
    if(expected!==grid[cell])mismatches++;
    if(grid[cell]===4)unknown++;
  }
  assert.equal(mismatches,0);
  const sgpCounts=[0,0,0,0,0];
  for(let i=0;i<data.sgp_count;i++)sgpCounts[grid[sgp.readInt32LE(i*36+32)]]++;
  assert.deepEqual(sgpCounts,data.classes.map(c=>data.return_period_country_counts[rp].SGP[c]));
  for(const c of data.countries){
    const counts=data.return_period_country_counts[rp][c.iso3];
    if(c.total===null)assert.deepEqual(Object.values(counts),[null,null,null,null,null]);
    else{
      assert.equal(Object.values(counts).reduce((s,n)=>s+n,0),c.total);
      assert.equal(counts.unknown,c.counts.unknown);
    }
  }
  assert.equal(Object.values(data.return_period_global_counts[rp]).reduce((s,n)=>s+n,0),data.source_unique_records);
  audit.scenarios[rp]={native_cells:grid.length,classification_mismatches:mismatches,unknown_cells:unknown,singapore_points:data.sgp_count,singapore_counts:sgpCounts,national_rows:data.countries.length};
}
await writeFile('results/atlas/return-period-payload-audit.json',JSON.stringify(audit,null,2)+'\n');
console.log(JSON.stringify(audit));
