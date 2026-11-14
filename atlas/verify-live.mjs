import {readFile,writeFile} from 'node:fs/promises';
import {gunzipSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
const data=JSON.parse(await readFile('data/atlas-heat-site/atlas-data.json','utf8'));
const heat=gunzipSync(Buffer.from(data.heat_payload,'base64'));
let onResult;
globalThis.self={postMessage(message){if(message.type==='error')onResult.reject(new Error(message.message));if(message.type==='complete')onResult.resolve(message);}};
await import(pathToFileURL(process.cwd()+'/data/atlas-heat-site/point-worker-test.js').href);
const queries=[];
for(const cityName of ['Mexico City','Toronto','Mumbai']){
 const city=data.cities.find(c=>c.english===cityName),[x,y]=city.point,bounds=[x-.004,y-.004,x+.004,y+.004];
 const result=await new Promise((resolve,reject)=>{onResult={resolve,reject};self.onmessage({data:{id:cityName,bounds,files:data.fragments}});});
 for(const p of result.points){const col=Math.floor((p.x-data.grid.x)/data.grid.dx),row=Math.floor((p.y-data.grid.y)/data.grid.dy);p.cell=row*data.grid.width+col;p.class=heat[p.cell];}
 queries.push({city:cityName,country:city.country,bounds,points:result.points,receipt:result.receipt});console.log(JSON.stringify({city:cityName,points:result.points.length,seconds:result.receipt.seconds,MB:result.receipt.transferred/1048576}));
}
await writeFile('data/atlas-live-queries.json',JSON.stringify(queries));
