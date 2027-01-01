import {randomBytes, randomUUID, createHash, createPublicKey, verify} from 'node:crypto';
import {createServer} from 'node:http';
import {execFileSync} from 'node:child_process';
import {createInterface} from 'node:readline';
import {Readable} from 'node:stream';
import {homedir} from 'node:os';
import {join, resolve, dirname, sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import * as fs from 'node:fs';

const issuer = 'https://auth.openai.com';
const api = 'https://api.openai.com/v1';
const direct = 'chatgpt.tokens.use.direct';
const scopes = 'openid profile email offline_access resource.invoke ' + direct;
const random = () => randomBytes(32).toString('base64url');
const source = fileURLToPath(import.meta.url);
function check(ok, reason) {
  if (!ok) throw new Error(reason);
}
async function request(url, options = {}) {
  const r = await fetch(url, {...options, redirect:'error', signal:AbortSignal.timeout(90000)});
  check(r.ok, 'HTTP ' + r.status);
  return r;
}
async function post(path, params) {
  return request(issuer+'/api/accounts/oauth/'+path, {method:'POST', body:new URLSearchParams(params)});
}

export function identity(raw, keys, client, nonce, now = Date.now()/1000) {
  const parts = raw.split('.');
  check(parts.length===3,'JWT');
  const [head, body, signature] = parts;
  const parse = s => JSON.parse(Buffer.from(s,'base64url').toString('utf8'));
  const header = parse(head);
  const jwk = keys.find(k => k.kid && k.kid===header.kid && k.kty==='RSA' &&
    (!k.use || k.use==='sig') && (!k.alg || k.alg==='RS256'));
  check(header.alg==='RS256' && !header.crit && jwk, 'JWKS');
  check(verify('RSA-SHA256', Buffer.from(head+'.'+body),
    createPublicKey({key:jwk,format:'jwk'}), Buffer.from(signature,'base64url')), 'Signature');
  const p = parse(body);
  const aud = Array.isArray(p.aud) ? p.aud : [p.aud];
  check(p.iss===issuer && aud.includes(client) &&
    ((aud.length===1 && p.azp===undefined) || p.azp===client), 'Audience');
  check(Number.isFinite(p.exp) && p.exp>now && (p.nbf===undefined || p.nbf<=now), 'Expiration');
  check(typeof p.sub==='string' && p.sub && (!nonce || p.nonce===nonce), 'Identité');
  return p.sub;
}
export function callback(url, state, previous) {
  const q = url.searchParams;
  for (const k of ['code','state','client_id','error']) check(q.getAll(k).length<=1,'Doublon');
  check(q.get('state')===state && !q.has('error') && q.get('code'), 'Autorisation refusée');
  const id = q.get('client_id') ?? previous;
  check(id && id!=='dynamic_agent_client' && (!previous || id===previous),'Client');
  return {client_id:id,code:q.get('code')};
}
async function login(dir, host, reg) {
  const state=random(), nonce=random(), verifier=random();
  const server=createServer();
  try {
    await new Promise((ok,fail)=>server.once('error',fail).listen(0,'127.0.0.1',ok));
    const local='127.0.0.1:'+server.address().port;
    const redirect_uri='http://'+local+'/auth/callback';
    const query=new URLSearchParams({
      ...(reg.client_id ? {client_id:reg.client_id} :
        {client_id:'dynamic_agent_client',agent_name_hint:'SchoolAssistant'}),
      ext_agent_host_id:host,response_type:'code',redirect_uri,scope:scopes,
      resource:api,state,nonce,code_challenge_method:'S256',
      code_challenge:createHash('sha256').update(verifier).digest('base64url')
    });
    const issued=await new Promise((ok,fail)=>{
      const timer=setTimeout(()=>fail(new Error('Délai')),180000);
      timer.unref();
      server.on('request',(req,res)=>{
        res.setHeader('Cache-Control','no-store');
        res.setHeader('Referrer-Policy','no-referrer');
        if(req.method!=='GET'||req.headers.host!==local||!req.url.startsWith('/auth/callback?'))
          return res.writeHead(404).end();
        const u=new URL(req.url,redirect_uri);
        if(u.searchParams.get('state')!==state) return res.writeHead(400).end();
        clearTimeout(timer);
        res.end('Retournez au terminal pour verifier le resultat. Vous pouvez fermer cet onglet.');
        try { ok(callback(u,state,reg.client_id)); } catch(e) { fail(e); }
      });
      console.log('Continue with ChatGPT — autorisez uniquement SchoolAssistant dans le navigateur.');
      execFileSync(process.platform==='darwin'?'/usr/bin/open':'xdg-open',
        [issuer+'/api/accounts/authorize?'+query],{stdio:'ignore',timeout:10000});
    });
    server.close();
    write(dir,'registration',{...reg,client_id:issued.client_id});
    const tokens=await (await post('token',{...issued,redirect_uri,resource:api,
      grant_type:'authorization_code',code_verifier:verifier})).json();
    const sub=identity(tokens.id_token,(await (await request(issuer+'/.well-known/jwks.json')).json()).keys,
      issued.client_id,nonce);
    check(!reg.sub || sub===reg.sub,'Identité');
    write(dir,'registration',{client_id:issued.client_id,sub});
    console.log('[OK] Identité vérifiée');
    return session(tokens,issued.client_id,sub);
  } finally {server.close();server.closeAllConnections();}
}
export function session(t,client_id,sub,old={}) {
  const scope=t.scope??old.scope;
  check(typeof scope==='string' && scope.split(/\s+/).includes(direct),'Forfait non autorisé');
  check(t.access_token && Number(t.expires_in)>0 && (t.refresh_token||old.refresh_token),'Session');
  return {client_id,sub,scope,expires:Date.now()+Number(t.expires_in)*1000,
    access_token:t.access_token,refresh_token:t.refresh_token||old.refresh_token};
}
export async function collect(lines) {
  let text='';
  for await (const line of lines) {
    if(!line.startsWith('data:')) continue;
    const data=line.slice(5).trim();
    if(!data || data==='[DONE]') continue;
    const e=JSON.parse(data);
    if(e.type==='response.output_text.delta') text+=e.delta;
    if(e.type==='response.completed' && text.trim()) return text.trim();
    if(['error','response.failed','response.incomplete'].includes(e.type)) break;
  }
  throw new Error('Réponse incomplète');
}
async function models(s) {
  const headers={Authorization:'Bearer '+s.access_token};
  const list=await (await request(api+'/models',{headers})).json();
  return list.models.filter(m=>m.visibility==='list' && typeof m.slug==='string' && m.slug)
    .map(m=>({slug:m.slug,display_name:typeof m.display_name==='string'?m.display_name:m.slug}));
}
async function ask(s,question) {
  const headers={Authorization:'Bearer '+s.access_token};
  const visible=await models(s);
  const model=process.env.SCHOOL_MODEL || visible[0]?.slug;
  check(model && visible.some(m=>m.slug===model),'Modèle indisponible');
  console.log('[OK] Modèle',model);
  const r=await request(api+'/responses',{method:'POST',headers:{...headers,'Content-Type':'application/json'},
    body:JSON.stringify({model,stream:true,store:false,input:[{role:'user',content:question}]})});
  return collect(createInterface({input:Readable.fromWeb(r.body),crlfDelay:Infinity}));
}
function write(dir,name,value) {
  const tmp=join(dir,random());
  fs.writeFileSync(tmp,JSON.stringify(value),{mode:0o600,flag:'wx'});
  fs.renameSync(tmp,join(dir,name));
}
function read(dir,name) {
  const path=join(dir,name);
  if(!fs.existsSync(path)) return null;
  const st=fs.lstatSync(path);
  check(st.isFile() && st.uid===process.getuid() && !(st.mode&0o077),'Permissions');
  return JSON.parse(fs.readFileSync(path,'utf8'));
}
export async function main(dir,cmd) {
  process.umask(0o077);
  check(process.getuid()!==0,'Compte non privilégié requis');
  check(['login','test','ask','logout','status','models'].includes(cmd),'Commande');
  fs.mkdirSync(dir,{recursive:true,mode:0o700});
  const st=fs.lstatSync(dir);
  check(st.isDirectory() && st.uid===process.getuid() && !(st.mode&0o077) &&
    !(fs.realpathSync(dir)+sep).startsWith(dirname(source)+sep),'Permissions');
  const lock=join(dir,'busy');
  fs.mkdirSync(lock);
  try {
    const reg=read(dir,'registration')||{};
    let s=read(dir,'session');
    if(cmd==='status') return console.log(s?'Session locale présente':'Aucune session locale');
    if(cmd==='logout'){
      if(!s) return;
      try {
        await post('revoke',{token:s.refresh_token,client_id:s.client_id,token_type_hint:'refresh_token'});
        console.log('[OK] Révocation confirmée');
      } finally { fs.unlinkSync(join(dir,'session')); }
      return;
    }
    if(cmd==='login'){
      check(!s,'Session déjà présente');
      const host=join(dir,'host-id');
      if(!fs.existsSync(host)) fs.writeFileSync(host,'urn:uuid:'+randomUUID(),{flag:'wx',mode:0o600});
      s=await login(dir,fs.readFileSync(host,'utf8').trim(),reg);
      write(dir,'session',s);
      console.log('[OK] Forfait autorisé. Gestion : https://chatgpt.com/settings/usage');
      return;
    }
    check(s && s.client_id===reg.client_id && s.sub===reg.sub,'Connexion requise');
    if(s.expires<Date.now()+90000) {
      const t=await (await post('token',{grant_type:'refresh_token',client_id:s.client_id,
        refresh_token:s.refresh_token,resource:api})).json();
      if(t.id_token) check(identity(t.id_token,(await (await request(issuer+'/.well-known/jwks.json')).json()).keys,
        s.client_id)===s.sub,'Identité');
      s=session(t,s.client_id,s.sub,s);
      write(dir,'session',s);
    }
    if(cmd==='models') return console.log(JSON.stringify(await models(s)));
    const question=cmd==='test'?'Conjugue le verbe finir à la première personne du pluriel à l’imparfait. Réponds uniquement par le pronom et le verbe.':fs.readFileSync(0,'utf8').trim();
    check(question.length>0 && question.length<=35000,'Longueur');
    const result=await ask(s,question);
    console.log('[OK] Réponse terminée');
    console.log(result.replace(/[\x00-\x09\x0b-\x1f\x7f-\x9f]/g,''));
  } finally {fs.rmdirSync(lock);}
}
if(process.argv[1] && fs.realpathSync(process.argv[1])===source) {
  main(resolve(process.env.SCHOOL_AUTH_DIR||join(homedir(),'.local/share/schoolassistant/oauth')),process.argv[2])
    .catch(e=>{
      const allowed=/^(HTTP \d{3}|JWT|JWKS|Signature|Audience|Expiration|Identité|Doublon|Autorisation refusée|Client|Délai|Forfait non autorisé|Session|Réponse incomplète|Modèle indisponible|Permissions|Compte non privilégié requis|Commande|Session déjà présente|Connexion requise|Longueur)$/;
      console.error('[ÉCHEC]',allowed.test(e.message)?e.message:'Erreur locale ou réseau');
      if(process.argv[2]==='logout') console.error('Révocation non confirmée. Vérifier les réglages ChatGPT.');
      process.exitCode=1;
    });
}
