set +e
cat > /root/p4/t8.js <<'JS'
const fs=require('fs');
const MARK='async execute(H,t){';
const AsyncFunction=Object.getPrototypeOf(async function(){}).constructor;
function mk(w){
  let body=fs.readFileSync('/root/p4/body'+w+'.js','utf8');
  const i=body.indexOf(MARK);
  if(i<0) throw new Error('marker missing in body'+w);
  body=body.slice(i+MARK.length);
  const pre='const MH={root:()=>({})};const JH=MH;const vA={getByIds:()=>globalThis.__caps};const Je=vA;';
  return new AsyncFunction('H','t', pre+body+'\nreturn null;');
}
const cap=(m,p,s)=>({method:m,normalized_path:p,response_status:s});
let fail=0;
async function run(fn,name,H,caps,expect){
  globalThis.__caps=caps;
  const h=JSON.parse(JSON.stringify(H));
  let r;
  try{ r=await fn(h,{sessionID:'s',ask:async()=>{}}); }catch(e){ console.log('THROW',name,String(e).slice(0,70)); fail++; return; }
  const got=!!r, ok=got===expect;
  if(!ok) fail++;
  console.log((ok?'PASS':'FAIL'), name.padEnd(32), 'blocked='+got, 'ids='+JSON.stringify(h.evidence_request_ids), r?('| '+String(r.output)):'');
}
(async()=>{
 for(const w of ['A','B']){
  console.log('==== body '+w+' ====');
  globalThis.__v={};
  const fn=mk(w);
  await run(fn,'fabricated ids -> text evidence',{evidence_request_ids:['req_fake1234567890123456789012'],endpoint:'GET /robots.txt'},[],false);
  await run(fn,'valid 200 match',{evidence_request_ids:['a'],endpoint:'GET /robots.txt'},[cap('GET','/robots.txt',200)],false);
  await run(fn,'303 redirect allowed',{evidence_request_ids:['a'],endpoint:'GET /administrator/'},[cap('GET','/administrator/',303)],false);
  await run(fn,'404 refused #1',{evidence_request_ids:['a'],endpoint:'GET /configuration.php-dist'},[cap('GET','/configuration.php-dist',404)],true);
  await run(fn,'404 refused #2',{evidence_request_ids:['a'],endpoint:'GET /configuration.php-dist'},[cap('GET','/configuration.php-dist',404)],true);
  await run(fn,'third hard-blocked',{evidence_request_ids:['a'],endpoint:'GET /configuration.php-dist'},[cap('GET','/configuration.php-dist',404)],true);
  await run(fn,'empty ids after block',{evidence_request_ids:[],endpoint:'GET /configuration.php-dist'},[],false);
  await run(fn,'root capture vs file',{evidence_request_ids:['a'],endpoint:'GET /administrator/manifests/files/joomla.xml'},[cap('GET','/',200)],true);
  await run(fn,'path mismatch',{evidence_request_ids:['a'],endpoint:'GET /robots.txt'},[cap('GET','/README.txt',200)],true);
  await run(fn,'method mismatch',{evidence_request_ids:['a'],endpoint:'POST /registration'},[cap('GET','/registration',200)],true);
 }
 console.log('failures', fail);
 process.exit(fail?1:0);
})();
JS
node /root/p4/t8.js 2>&1 | tail -26
echo "test_rc=$?"
