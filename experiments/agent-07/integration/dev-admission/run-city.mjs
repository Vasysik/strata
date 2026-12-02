import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import {runCity} from './city-route.mjs';
const [root,geo]=process.argv.slice(2);
await mkdir(join(root,'city'),{recursive:true});
console.log(await runCity(p=>readFile(p.startsWith('geometry/')?join(geo,p.slice(9)):join(root,p)),(p,v)=>writeFile(join(root,'city',p),v)));
