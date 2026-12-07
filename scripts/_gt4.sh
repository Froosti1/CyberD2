set +e
cat > /root/p3/t.js <<'JS'
const fs=require('fs');
const B=fs.readFileSync('/root/p3/cyberstrike.new');
const s=B.indexOf('H.endpoint=H.endpoint||(');
const e=B.indexOf(',metadata:{}};', s);
const seg=B.slice(s-90, e+13).toString('utf8');
console.log('segment bytes:', seg.length);
// reconstruct callable: drop the leading desc/ask wrapper up to execute body
const bodyStart=seg.indexOf('let $=Je');
if(bodyStart<0){ console.log('STRUCT FAIL', seg.slice(0,120)); process.exit(1); }
const body=seg.slice(bodyStart);
const fn=new Function('H','$', body+'\nreturn null;');
const cap=(m,p,st)=>({method:m,normalized_path:p,response_status:st});
let fail=0;
function run(name,H,caps,expect){
  const h=JSON.parse(JSON.stringify(H));
  const r=fn(h,caps);
  const got=!!r;
  const ok=got===expect;
  if(!ok) fail++;
  console.log((ok?'PASS':'FAIL'), name.padEnd(26), 'blocked='+got, r?('| '+String(r.output)):'');
}
globalThis.__v={};
run('text evidence allowed', {evidence_request_ids:[],endpoint:'GET /x'}, [], false);
run('200 match allowed',     {evidence_request_ids:['a'],endpoint:'GET /robots.txt'}, [cap('GET','/robots.txt',200)], false);
run('404 refused 1',         {evidence_request_ids:['a'],endpoint:'GET /configuration.php-dist'}, [cap('GET','/configuration.php-dist',404)], true);
run('404 refused 2',         {evidence_request_ids:['a'],endpoint:'GET /configuration.php-dist'}, [cap('GET','/configuration.php-dist',404)], true);
run('3rd attempt blocked',   {evidence_request_ids:['a'],endpoint:'GET /configuration.php-dist'}, [cap('GET','/configuration.php-dist',404)], true);
run('empty after block ok',  {evidence_request_ids:[],endpoint:'GET /configuration.php-dist'}, [], false);
run('root capture refused',  {evidence_request_ids:['a'],endpoint:'GET /administrator/manifests/files/joomla.xml'}, [cap('GET','/',200)], true);
run('method mismatch',       {evidence_request_ids:['a'],endpoint:'POST /registration'}, [cap('GET','/registration',200)], true);
run('502 refused',           {evidence_request_ids:['a'],endpoint:'GET /joomla.xml'}, [cap('GET','/joomla.xml',502)], true);
console.log('failures', fail);
process.exit(fail?1:0);
JS
node /root/p3/t.js 2>&1 | tail -16
echo "--- boot test ---"
cd /root/p3 || exit 1
set -a; . /etc/cyberstrike.env 2>/dev/null; set +a
HOME=/root timeout 45 ./cyberstrike.new web --port 4097 --hostname 127.0.0.1 --no-open > /root/p3/boot.log 2>&1 &
sleep 13
echo "health=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4097/session)"
echo "config=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4097/config)"
pkill -f 'cyberstrike.new web --port 4097'
sleep 1
tail -3 /root/p3/boot.log
