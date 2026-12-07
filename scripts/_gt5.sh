set +e
cat > /root/p3/t.js <<'JS'
const fs=require('fs');
function load(which){
  const body=fs.readFileSync('/root/p3/body'+which+'.js','utf8');
  const pre='const MH={root:()=>({})};const JH=MH;const vA={getByIds:()=>globalThis.__caps};const Je=vA;';
  const fn=new Function('H','t', pre+body+'\nreturn null;');
  return (H,caps)=>{globalThis.__caps=caps;return fn(H,{sessionID:'ses_test',ask:async()=>{}});};
}
const cap=(m,p,st)=>({method:m,normalized_path:p,response_status:st});
let fail=0;
function run(fn,name,H,caps,expect){
  const h=JSON.parse(JSON.stringify(H));
  let r;
  try { r=fn(h,caps); } catch(e){ console.log('THROW',name,String(e).slice(0,90)); fail++; return; }
  const got=!!r, ok=got===expect;
  if(!ok) fail++;
  console.log((ok?'PASS':'FAIL'), name.padEnd(28), 'blocked='+got, r?('| '+String(r.output)):'');
}
for (const which of ['A','B']){
  console.log('==== body', which, '====');
  const fn=load(which);
  globalThis.__v={};
  run(fn,'text evidence allowed',{evidence_request_ids:[],endpoint:'GET /x'},[],false);
  run(fn,'200 match allowed',{evidence_request_ids:['a'],endpoint:'GET /robots.txt'},[cap('GET','/robots.txt',200)],false);
  run(fn,'404 refused #1',{evidence_request_ids:['a'],endpoint:'GET /cfg-dist'},[cap('GET','/cfg-dist',404)],true);
  run(fn,'404 refused #2',{evidence_request_ids:['a'],endpoint:'GET /cfg-dist'},[cap('GET','/cfg-dist',404)],true);
  run(fn,'3rd blocked',{evidence_request_ids:['a'],endpoint:'GET /cfg-dist'},[cap('GET','/cfg-dist',404)],true);
  run(fn,'empty after block',{evidence_request_ids:[],endpoint:'GET /cfg-dist'},[],false);
  run(fn,'root capture refused',{evidence_request_ids:['a'],endpoint:'GET /administrator/manifests/files/joomla.xml'},[cap('GET','/',200)],true);
  run(fn,'method mismatch',{evidence_request_ids:['a'],endpoint:'POST /registration'},[cap('GET','/registration',200)],true);
  run(fn,'502 refused',{evidence_request_ids:['a'],endpoint:'GET /joomla.xml'},[cap('GET','/joomla.xml',502)],true);
  run(fn,'303 allowed',{evidence_request_ids:['a'],endpoint:'GET /administrator/'},[cap('GET','/administrator/',303)],false);
}
console.log('failures', fail);
process.exit(fail?1:0);
JS
node /root/p3/t.js 2>&1 | tail -26
echo "--- boot ---"
cd /root/p3 || exit 1
set -a; . /etc/cyberstrike.env 2>/dev/null; set +a
HOME=/root timeout 45 ./cyberstrike.new web --port 4097 --hostname 127.0.0.1 --no-open > /root/p3/boot.log 2>&1 &
sleep 13
echo "health=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4097/session)"
echo "config=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4097/config)"
pkill -f 'cyberstrike.new web --port 4097'
sleep 1
grep -iE 'error|fail' /root/p3/boot.log | head -3
echo "boot_tail:"; tail -2 /root/p3/boot.log
