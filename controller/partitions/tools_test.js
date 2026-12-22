const fs=require('node:fs'),assert=require('node:assert/strict');
async function run(file,enabled){
  const html=fs.readFileSync(file,'utf8');
  const code=html.split('id="metaActions"')[1].split('<script>')[1].split('</script>')[0];
  const nodes={};
  const by=id=>nodes[id]??={removeAttribute(){},files:[],disabled:id==='makeLinux'};
  const calls=[];
  let promptValue='',nonzero=true;
  let reboot=false;
  let job={boot:'aaaa0001',next:"abc12345",id:"00000000",state:"idle"};
  const api=async(url,options)=>{
    if(options.method==='GET')return {json:async()=>job};
    assert.equal(options.method,'POST');
    const q=url.split('?')[1]; calls.push(q.split('&')[0]);
    if(q.includes('&id=')){
      assert(q.endsWith('&id='+job.next));
      job={boot:reboot?'bbbb0002':job.boot,id:job.next,next:'0000000'+calls.length,state:'verified',msg:'Done'};
      throw Error('simulated lost POST response');
    }
    if(q==='backup'){
      const bytes=Buffer.alloc(580);
      bytes.writeUInt32LE(1,28);
      return {ok:true,blob:async()=>new Blob([bytes])};
    }
    const next=Number(q.split('=')[1])+128;
    return {json:async()=>({ok:true,nonzero,next,edges:[{zero:0,ff:0,other:2,lbas:[10,11],hex:['aa','bb']},{zero:2048,ff:0,other:0,lbas:[],hex:[]}],msg:'ok'})};
  };
  new Function('document','apiFetch','prompt',code)({getElementById:by},api,()=>promptValue);
  assert.equal(by('metaActions').hidden,!enabled);
  await by('metaSave').onclick();
  const blob=await (await fetch(by('metaFile').href)).blob();
  assert.equal(blob.size,580);
  URL.revokeObjectURL(by('metaFile').href);
  by('metaInput').files=[blob];
  await by('metaCheck').onclick();
  assert.deepEqual(calls.slice(2),Array.from({length:32},(_,i)=>'scan='+i*128));
  assert.equal(by('makeLinux').disabled,!enabled);
  by('mbrFile').files=[new Blob([Buffer.alloc(512)])];
  promptValue='CREATE LINUX';
  await by('makeLinux').onclick();
  assert.equal(calls.length,34);
  by('acceptData').checked=true;
  await by('makeLinux').onclick();
  assert.equal(calls.length,enabled?35:34);
  if(enabled)assert.equal(calls.at(-1),'CREATE-WITH-DATA');
  await by('undoLinux').onclick();
  assert.equal(calls.length,enabled?35:34);
  promptValue='RESTORE ORIGINAL';
  await by('undoLinux').onclick();
  assert.equal(calls.length,enabled?36:34);
  if(enabled)assert.equal(calls.at(-1),'RESTORE-ORIGINAL');
  if(enabled)assert.equal(by('metaStatus').textContent,'verified — Done');
  assert(by('edgeDetails').textContent.includes('LBA 10  aa'));
  const before=calls.length;
  await by('repairDos').onclick();
  assert.equal(calls.length,before);
  promptValue='REPAIR DOS';
  await by('repairDos').onclick();
  assert.equal(calls.length,before+Number(enabled));
  if(enabled)assert.equal(calls.at(-1),'REPAIR-DOS');
  if(enabled){
    reboot=true;
    const count=calls.length;
    await by('repairDos').onclick();
    assert.equal(calls.length,count+1);
    assert.match(by('metaStatus').textContent,/Unknown outcome.*restarted/);
    console.log('PASS browser treats changed boot ID after lost reply as unknown without retry');
  }
  console.log('PASS web metadata download, progress, nonzero and confirmation gates. Writer enabled',enabled);
}
(async()=>{await run(process.argv[2],false);await run(process.argv[3],true);})();
