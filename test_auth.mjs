import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync,sign} from 'node:crypto';
import {identity,callback,collect,session,main} from './assistant.mjs';
import fs from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

test('callback lié au navigateur et au client',()=>{
  const url=new URL('http://127.0.0.1/auth/callback?code=c&state=s&client_id=a');
  assert.equal(callback(url,'s').client_id,'a');
  assert.throws(()=>callback(url,'x'));
  assert.throws(()=>callback(url,'s','b'));
  url.searchParams.append('error','access_denied');
  assert.throws(()=>callback(url,'s'));
});
test('signature, nonce, audience et expiration',()=>{
  const {publicKey,privateKey}=generateKeyPairSync('rsa',{modulusLength:2048});
  const keys=[{...publicKey.export({format:'jwk'}),kid:'k'}];
  const enc=v=>Buffer.from(JSON.stringify(v)).toString('base64url');
  const msg=enc({alg:'RS256',kid:'k'})+'.'+enc({sub:'demo',iss:'https://auth.openai.com',aud:'a',exp:100,nonce:'n'});
  const jwt=msg+'.'+sign('RSA-SHA256',Buffer.from(msg),privateKey).toString('base64url');
  assert.equal(identity(jwt,keys,'a','n',1),'demo');
  for(const args of [[jwt,keys,'b','n',1],[jwt,keys,'a','n',101],[jwt,keys,'a','x',1],[jwt+'abc',keys,'a','n',1]])
    assert.throws(()=>identity(...args));
});
test('refus sans autorisation du forfait',()=>{
  assert.throws(()=>session({scope:'openid'},'a','s'),/Forfait/);
});
test('flux terminé obligatoire',async()=>{
  const lines=['data: {"type":"response.output_text.delta","delta":"réponse"}'];
  await assert.rejects(collect(lines));
  assert.equal(await collect([...lines,'data: {"type":"response.completed"}']),'réponse');
});
test('renouvellement, inférence et révocation simulés', async t=>{
  const dir=fs.mkdtempSync(join(tmpdir(),'school-test-'));
  const save=(n,v)=>fs.writeFileSync(join(dir,n),JSON.stringify(v),{mode:0o600});
  const old=global.fetch;
  t.after(()=>{global.fetch=old;fs.rmSync(dir,{recursive:true});});
  save('registration',{client_id:'demo',sub:'test'});
  save('session',{client_id:'demo',sub:'test',expires:0,scope:'chatgpt.tokens.use.direct',refresh_token:'old'});
  global.fetch=async (url,opts)=>{
    if(url.endsWith('/token')) return Response.json({access_token:'fake',refresh_token:'rotated',expires_in:3600});
    if(url.endsWith('/models')) return Response.json({models:[{slug:'test',visibility:'list'}]});
    if(url.endsWith('/responses')){
      assert.equal(opts.headers.Authorization,'Bearer fake');
      assert.equal(JSON.parse(opts.body).store,false);
      return new Response('data: {"type":"response.output_text.delta","delta":"Nous finissions"}\n\ndata: {"type":"response.completed"}\n\n');
    }
    assert.ok(url.endsWith('/revoke'));
    assert.equal(opts.body.get('token'),'rotated');
    return new Response('');
  };
  await main(dir,'test');
  assert.equal(JSON.parse(fs.readFileSync(join(dir,'session'))).refresh_token,'rotated');
  await main(dir,'logout');
  assert.ok(!fs.existsSync(join(dir,'session')));
});

import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
test('status via le lien current',()=>{
  const tmp=fs.mkdtempSync(join(tmpdir(),'school-status-'));
  try {
    fs.symlinkSync(fileURLToPath(new URL('.',import.meta.url)),join(tmp,'current'));
    const output=execFileSync(process.execPath,[join(tmp,'current','assistant.mjs'),'status'],
      {env:{SCHOOL_AUTH_DIR:join(tmp,'oauth')},encoding:'utf8'});
    assert.equal(output.trim(),'Aucune session locale');
  } finally {fs.rmSync(tmp,{recursive:true,force:true});}
});

test('catalogue des modèles visibles sans inférence',async t=>{
  const dir=fs.mkdtempSync(join(tmpdir(),'school-models-'));
  const save=(n,v)=>fs.writeFileSync(join(dir,n),JSON.stringify(v),{mode:0o600});
  const old=global.fetch, log=console.log;
  t.after(()=>{global.fetch=old;console.log=log;fs.rmSync(dir,{recursive:true});});
  save('registration',{client_id:'demo',sub:'test'});
  save('session',{client_id:'demo',sub:'test',expires:Date.now()+3600000,scope:'chatgpt.tokens.use.direct',access_token:'fake',refresh_token:'fake'});
  global.fetch=async (url,opts)=>{
    assert.ok(url.endsWith('/models'));
    assert.equal(opts.headers.Authorization,'Bearer fake');
    return Response.json({models:[{slug:'visible',visibility:'list',display_name:'Visible'},{slug:'hidden',visibility:'hidden'}]});
  };
  let output;
  console.log=value=>{output=value;};
  await main(dir,'models');
  assert.deepEqual(JSON.parse(output),[{slug:'visible',display_name:'Visible'}]);
});
