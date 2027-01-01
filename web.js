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
      const group=document.createElement("span");group.className="document-actions";
      const base="/api/pdf/"+[profile,entry.folder,kind].map(encodeURIComponent).join("/");
      const a=document.createElement("a");a.textContent=name+" · Voir / imprimer";a.href=base+"/view";
      const download=document.createElement("a");download.textContent="Télécharger";download.href=base;download.setAttribute("aria-label","Télécharger "+name);
      group.append(a,download);links.append(group);
    }row.append(label,links);$("library").append(row);
  }
}
function agendaPath(profile,id){
  return "/api/agenda/"+encodeURIComponent(profile)+(id===undefined?"":"/"+encodeURIComponent(id));
}
async function agenda(){
  const profile=selected,entries=await api(agendaPath(profile));
  if(profile!==selected)return;
  const container=$("agenda");container.replaceChildren();
  if(!entries.length){container.textContent="Aucun devoir enregistré pour ce profil.";return;}
  for(const item of entries){
    const row=document.createElement("article");row.className="homework"+(item.done?" done":"");
    const title=document.createElement("strong");
    title.textContent=item.subject+" · "+(item.kind==="evaluation"?"Contrôle":"Devoir");
    const due=document.createElement("span");due.className="muted";
    due.textContent="Pour le "+new Intl.DateTimeFormat("fr-FR",{dateStyle:"medium",timeZone:"UTC"}).format(new Date(item.due+"T00:00:00Z"))+(item.done?" · Terminé":"");
    const text=document.createElement("p");text.textContent=item.details;
    const actions=document.createElement("div");actions.className="homework-actions";
    const button=(label,fn)=>{const b=document.createElement("button");b.type="button";b.className="secondary";b.textContent=label;b.onclick=()=>busy(b,fn);actions.append(b);};
    button(item.done?"À refaire":"Terminé",async()=>{
      await api(agendaPath(profile,item.id)+"/status",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({done:!item.done})});
      if(selected===profile)await agenda();
    });
    if(!$("ai").hidden)button("Préparer une révision",()=>{
      if(selected!==profile)return;
      $("question").value=("Aide-moi à préparer une révision de "+item.subject+" à partir de cette consigne :\n"+item.details).slice(0,4000);
      $("consent").checked=false;$("question").focus();
    });
    button("Supprimer",async()=>{
      if(!confirm("Supprimer ce devoir de SchoolAssistant ?"))return;
      await api(agendaPath(profile,item.id),{method:"DELETE"});
      if(selected===profile)await agenda();
    });
    row.append(title,due,text,actions);container.append(row);
  }
}
function select(name) {
  selected=name;$("ocrtext").value="";$("answer").textContent="";$("question").value="";$("consent").checked=false;
  for(const b of $("profiles").children)b.setAttribute("aria-pressed",String(b.dataset.profile===name));
  $("agendaform").reset();$("addhomework").open=false;$("agenda").replaceChildren();
  return Promise.all([library(),agenda()]);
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
  }$("ai").hidden=!data.parent.ai;$("aidenied").hidden=data.parent.ai;
  await select(Object.keys(grades)[0]);
  if(data.parent.ai){
    const models=await api("/api/models");
    for(const m of models){const o=document.createElement("option");o.value=m.slug;o.textContent=m.display_name;$("model").append(o);}
    if(models.some(m=>m.slug==="gpt-6-luna"))$("model").value="gpt-6-luna";
  }
}
$("agendaform").onsubmit=e=>{
  e.preventDefault();const profile=selected;
  const data={due:$("agendadue").value,subject:$("agendasubject").value,kind:$("agendakind").value,details:$("agendadetails").value};
  busy($("agendasave"),async()=>{
    await api(agendaPath(profile),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
    if(selected===profile){$("agendaform").reset();$("addhomework").open=false;await agenda();}
  });
};
$("ocragenda").onclick=()=>{
  const text=$("ocrtext").value.trim();
  if(!text){$("status").textContent="Le texte reconnu est vide.";return;}
  if(text.length>3000){$("status").textContent="Réduisez le texte reconnu à 3000 caractères.";return;}
  $("agendadetails").value=text;$("addhomework").open=true;$("agendadue").focus();
};
$("generate").onclick=()=>busy($("generate"),async()=>{await api("/api/generate/"+encodeURIComponent(selected),{method:"POST"});await library();});
$("ocr").onclick=()=>busy($("ocr"),async()=>{const file=$("photo").files[0],profile=selected;if(!file)throw Error("Choisissez une photo.");if(file.size>8*1024*1024)throw Error("Photo trop volumineuse.");const result=await api("/api/ocr/"+encodeURIComponent(profile)+"?lang="+encodeURIComponent($("lang").value),{method:"POST",body:file});if(selected===profile)$("ocrtext").value=result.text;});
$("ask").onclick=()=>busy($("ask"),async()=>{const profile=selected;if(!$("consent").checked)throw Error("Confirmez l’envoi à ChatGPT.");const result=await api("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({profile,question:$("question").value,model:$("model").value,consent:true})});if(selected===profile)$("answer").textContent=result.text;});
$("useocr").onclick=()=>{if(!$("ocrtext").value.trim()){ $("status").textContent="Le texte reconnu est vide.";return;}if($("ai").hidden){$("status").textContent="Connexion ChatGPT personnelle requise.";return;}$("question").value=$("ocrtext").value.slice(0,4000);$("consent").checked=false;$("question").focus();};
$("assessment").onclick=()=>busy($("assessment"),async()=>{const profile=selected;if(!$("consent").checked)throw Error("Confirmez l’envoi à ChatGPT.");await api("/api/assessment",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({profile,question:$("question").value,model:$("model").value,consent:true,count:Number($("count").value)})});if(selected===profile){await library();$("answer").textContent="Évaluation et corrigé disponibles dans la bibliothèque. Vérifiez le contenu avant impression.";}});
$("logout").onclick=()=>busy($("logout"),async()=>{await api("/api/logout",{method:"POST"});location.replace("/");});
init().catch(e=>$("status").textContent=e.message);
