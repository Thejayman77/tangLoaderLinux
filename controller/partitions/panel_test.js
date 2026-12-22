const fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2],'utf8');
const code=html.split('id="sdBackup"')[1].split('<script>')[1].split('</script>')[0];
const nodes={sdBackup:{},sdLayout:{},sdInspect:{}};
let data;
const post=async (path,opts)=>{
  assert.equal(path,'/api/partition');
  assert.equal(opts.method,'POST');
  return {json:async()=>data};
};
const get=id=>nodes[id];
new Function('document','$','apiFetch',code)({getElementById:get},get,post);
(async()=>{
  const bytes=Buffer.from(Array.from({length:512},(_,i)=>i&255));
  data={ok:true,rows:['a','b'],backup:bytes.toString('hex')};
  await nodes.sdInspect.onclick();
  assert.equal(nodes.sdLayout.textContent,'a\nb');
  assert.equal(nodes.sdBackup.hidden,false);
  const url=nodes.sdBackup.href;
  assert.deepEqual(Buffer.from(await (await fetch(url)).arrayBuffer()),bytes);
  data={ok:false,msg:'no card'};
  await nodes.sdInspect.onclick();
  assert.equal(nodes.sdLayout.textContent,'no card');
  assert.equal(nodes.sdBackup.hidden,true);
  await assert.rejects(fetch(url));
  assert.equal(nodes.sdInspect.disabled,false);
  console.log('PASS panel preview, exact download, stale link revoked on failure');
})();
