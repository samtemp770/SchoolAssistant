const $=id=>document.getElementById(id);
let selected, grades;
async function api(path, options={}) {
  const response=await fetch(path,{...options,headers:{"X-School-Request":"1",...options.headers}});
  if(response.status===401){location.replace("/");throw Error("Session expirée");}
  const body=await response.json();
  if(!response.ok) throw Error(typeof body.detail==="string"?body.detail:"Demande invalide");
  return body;
}
function busy(button, fn) {
  button.disabled=true; $("status").textContent="";
  Promise.resolve().then(fn).catch(e=>$("status").textContent=e.message).finally(()=>button.disabled=false);
}
async function library() {
  const profile=selected, entries=await api("/api/library/"+encodeURIComponent(profile));
  if(profile!==selected)return;
  $("library").replaceChildren();
  if(!entries.length){$("library").textContent="Aucune évaluation pour ce profil.";return;}
  for(const entry of entries){
    const row=document.createElement("div");row.className="entry";
    const label=document.createElement("span");label.textContent=(entry.title||"Exercice rapide")+" · "+entry.created;
    const links=document.createElement("div");
    for(const [kind,name] of [["evaluation","Sujet PDF"],["corrige","Corrigé PDF"]]){
      const a=document.createElement("a");a.textContent=name;a.href="/api/pdf/"+[profile,entry.folder,kind].map(encodeURIComponent).join("/");links.append(a);
    }row.append(label,links);$("library").append(row);
  }
}
function select(name) {
  selected=name;$("ocrtext").value="";$("answer").textContent="";$("question").value="";$("consent").checked=false;
  for(const b of $("profiles").children)b.setAttribute("aria-pressed",String(b.dataset.profile===name));
  return library();
}
async function passkeyPanel(){
  const cfg=await api("/api/auth-mode");
  if(cfg.mode==="setup"&&cfg.passkeys){
    const status=await api("/api/passkeys/status");$("passkeypanel").hidden=false;
    $("passkeystate").textContent=status.tested?"Passkey enregistrée et testée.":status.registered?"Passkey enregistrée. Déconnectez-vous puis reconnectez-vous avec elle.":"Enregistrez une passkey sur votre appareil.";
  }
}
$("registerpasskey").onclick=()=>busy($("registerpasskey"),async()=>{await pkCeremony("register");await passkeyPanel();});
async function init(){
  await passkeyPanel();const data=await api("/api/profiles");grades=data.profiles;$("parent").textContent=data.parent.name;
  for(const [name,grade] of Object.entries(grades)){
    const b=document.createElement("button");b.dataset.profile=name;b.textContent=name.charAt(0).toUpperCase()+name.slice(1)+" · "+grade;
    b.addEventListener("click",()=>select(name).catch(e=>$("status").textContent=e.message));$("profiles").append(b);
  }await select(Object.keys(grades)[0]);
  $("ai").hidden=!data.parent.ai;$("aidenied").hidden=data.parent.ai;
  if(data.parent.ai){
    const models=await api("/api/models");
    for(const m of models){const o=document.createElement("option");o.value=m.slug;o.textContent=m.display_name;$("model").append(o);}
    if(models.some(m=>m.slug==="gpt-6-luna"))$("model").value="gpt-6-luna";
  }
}
$("generate").onclick=()=>busy($("generate"),async()=>{await api("/api/generate/"+encodeURIComponent(selected),{method:"POST"});await library();});
$("ocr").onclick=()=>busy($("ocr"),async()=>{const file=$("photo").files[0],profile=selected;if(!file)throw Error("Choisissez une photo.");if(file.size>8*1024*1024)throw Error("Photo trop volumineuse.");const result=await api("/api/ocr/"+encodeURIComponent(profile)+"?lang="+encodeURIComponent($("lang").value),{method:"POST",body:file});if(selected===profile)$("ocrtext").value=result.text;});
$("ask").onclick=()=>busy($("ask"),async()=>{const profile=selected;if(!$("consent").checked)throw Error("Confirmez l’envoi à ChatGPT.");const result=await api("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({profile,question:$("question").value,model:$("model").value,consent:true})});if(selected===profile)$("answer").textContent=result.text;});
$("useocr").onclick=()=>{if(!$("ocrtext").value.trim()){ $("status").textContent="Le texte reconnu est vide.";return;}if($("ai").hidden){$("status").textContent="Connexion ChatGPT personnelle requise.";return;}$("question").value=$("ocrtext").value.slice(0,4000);$("consent").checked=false;$("question").focus();};
$("assessment").onclick=()=>busy($("assessment"),async()=>{const profile=selected;if(!$("consent").checked)throw Error("Confirmez l’envoi à ChatGPT.");await api("/api/assessment",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({profile,question:$("question").value,model:$("model").value,consent:true,count:Number($("count").value)})});if(selected===profile){await library();$("answer").textContent="Évaluation et corrigé disponibles dans la bibliothèque. Vérifiez le contenu avant impression.";}});
$("logout").onclick=()=>busy($("logout"),async()=>{await api("/api/logout",{method:"POST"});location.replace("/");});
init().catch(e=>$("status").textContent=e.message);
