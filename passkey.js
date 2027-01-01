const pkDecode=s=>Uint8Array.from(atob(s.replace(/-/g,"+").replace(/_/g,"/").padEnd(Math.ceil(s.length/4)*4,"=")),c=>c.charCodeAt(0));
const pkEncode=bytes=>btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
async function pkRequest(path,data){
  const r=await fetch(path,{method:"POST",headers:{"X-School-Request":"1","Content-Type":"application/json"},body:JSON.stringify(data||{})});
  const result=await r.json();if(!r.ok)throw Error(typeof result.detail==="string"?result.detail:"Passkey indisponible");return result;
}
async function pkCeremony(kind,username){
  if(!window.PublicKeyCredential||!navigator.credentials)throw Error("Ce navigateur ne prend pas en charge les passkeys.");
  const start=await pkRequest("/api/passkeys/"+kind+"/start",username?{username}:{});
  const opts=start.options;
  opts.challenge=pkDecode(opts.challenge);
  if(opts.user)opts.user.id=pkDecode(opts.user.id);
  for(const key of ["excludeCredentials","allowCredentials"])if(opts[key])opts[key]=opts[key].map(c=>({...c,id:pkDecode(c.id)}));
  const result=kind==="register"?await navigator.credentials.create({publicKey:opts}):await navigator.credentials.get({publicKey:opts});
  if(!result)throw Error("Connexion annulée.");
  const response={clientDataJSON:pkEncode(result.response.clientDataJSON)};
  if(kind==="register"){
    response.attestationObject=pkEncode(result.response.attestationObject);
    response.transports=result.response.getTransports?result.response.getTransports():[];
  }else{
    response.authenticatorData=pkEncode(result.response.authenticatorData);
    response.signature=pkEncode(result.response.signature);
    response.userHandle=result.response.userHandle?pkEncode(result.response.userHandle):null;
  }
  return pkRequest("/api/passkeys/"+kind+"/finish",{flow:start.flow,credential:{id:result.id,rawId:pkEncode(result.rawId),type:result.type,response,clientExtensionResults:result.getClientExtensionResults()}});
}
