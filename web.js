const $=id=>document.getElementById(id);
let selected, grades, readingSource=false;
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
  if(!entries.length){$("library").textContent="Aucun document pour ce profil.";return;}
  for(const entry of entries){
    const row=document.createElement("div");row.className="entry";
    const label=document.createElement("span");label.textContent=(entry.title||"Exercice rapide")+" · "+entry.created;
    const links=document.createElement("div");
    for(const [kind,name] of (entry.kind==="revision"?[["revision","Fiche de révision PDF"]]:[["evaluation","Sujet PDF"],["corrige","Corrigé PDF"]])){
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
    if(!$("ai").hidden)button("Préparer une révision",async()=>{
      if(selected!==profile)return;
      $("question").value=("PDF fiche de révision de "+item.subject+" à partir de cette consigne :\n"+item.details).slice(0,4000);
      clearSource();
      if(item.captures){
        await withSourceRead(async()=>{
          const texts=[];let truncated=false;
          for(let i=1;i<=item.captures;i++){
            const response=await fetch(agendaPath(profile,item.id)+"/capture/"+i);
            if(!response.ok)throw Error("Capture indisponible.");
            const result=await readDocument(profile,await response.blob(),$("sourcelang").value);
            texts.push(result.text);truncated=truncated||result.truncated;
          }
          if(selected===profile)setSource(texts.join("\n\n"),"Captures du devoir",truncated);
        });
      }
      $("consent").checked=false;$("question").focus();
    });
    button("Supprimer",async()=>{
      if(!confirm("Supprimer ce devoir de SchoolAssistant ?"))return;
      await api(agendaPath(profile,item.id),{method:"DELETE"});
      if(selected===profile)await agenda();
    });
    const captures=document.createElement("div");captures.className="capture-strip";
    for(let i=1;i<=item.captures;i++){
      const link=document.createElement("a");link.href=agendaPath(profile,item.id)+"/capture/"+i;link.target="_blank";link.rel="noopener noreferrer";
      const img=document.createElement("img");img.src=link.href;img.alt="Capture "+i+" du devoir";img.loading="lazy";link.append(img);captures.append(link);
    }
    row.append(title,due,text,captures,actions);container.append(row);
  }
}
function select(name) {
  selected=name;clearSource();$("ocrtext").value="";$("answer").textContent="";$("question").value="";$("consent").checked=false;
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
  const files=Array.from($("agendacaptures").files);
  busy($("agendasave"),async()=>{
    checkCaptures(files);
    if(!data.details.trim()&&!files.length)throw Error("Ajoutez une consigne ou une capture.");
    data.screenshots=await Promise.all(files.map(toBase64));
    await api(agendaPath(profile),{method:"POST",headers:{"Content-Type":"application/json","X-School-Captures":"1"},body:JSON.stringify(data)});
    if(selected===profile){$("agendaform").reset();$("addhomework").open=false;await agenda();}
  });
};
function checkCaptures(files){
  if(files.length>3||files.some(f=>f.size>5*1024*1024)||files.reduce((n,f)=>n+f.size,0)>8*1024*1024)throw Error("3 captures maximum, 5 Mo chacune et 8 Mo au total.");
}
function toBase64(file){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(",")[1]);reader.onerror=()=>reject(Error("Lecture de la capture impossible."));reader.readAsDataURL(file);
  });
}
async function readDocument(profile,file,lang){
  if(file.size>8*1024*1024)throw Error("Fichier de 8 Mo maximum.");
  const mime=file.type||(file.name&&/\.txt$/i.test(file.name)?"text/plain":"application/octet-stream");
  return api("/api/source/"+encodeURIComponent(profile)+"?lang="+encodeURIComponent(lang),{method:"POST",headers:{"Content-Type":mime},body:file});
}
async function withSourceRead(fn){
  if(readingSource)throw Error("Une lecture est déjà en cours.");
  readingSource=true;$("sourcestatus").textContent="Lecture locale en cours…";$("consent").checked=false;
  try{await fn();}catch(e){$("sourcestatus").textContent="Lecture interrompue.";throw e;}finally{readingSource=false;}
}
function clearSource(){
  $("assistantfile").value="";$("sourcetext").value="";$("sourcestatus").textContent="";$("consent").checked=false;
}
function setSource(text,label,truncated=false){
  $("sourcetext").value=text.slice(0,12000);
  $("sourcestatus").textContent=label+(truncated||text.length>12000?" · Texte limité à 12 000 caractères : vérifiez et divisez si nécessaire.":" · Vérifiez le texte avant l’envoi.");
  $("consent").checked=false;
}
$("readcaptures").onclick=()=>busy($("readcaptures"),async()=>{
  const files=Array.from($("agendacaptures").files),profile=selected;
  checkCaptures(files);if(!files.length)throw Error("Choisissez au moins une capture.");
  const parts=[];
  for(const file of files)parts.push((await readDocument(profile,file,$("sourcelang").value)).text);
  if(selected!==profile)return;
  const text=parts.join("\n\n");$("agendadetails").value=text.slice(0,3000);
  if(text.length>3000)$("status").textContent="Consigne limitée à 3000 caractères. Les captures originales restent jointes.";
});
$("readfile").onclick=()=>busy($("readfile"),()=>withSourceRead(async()=>{
  const files=Array.from($("assistantfile").files),profile=selected;
  if(!files.length||files.length>3)throw Error("Choisissez de 1 à 3 fichiers.");
  const parts=[];let truncated=false;
  for(const file of files){
    const result=await readDocument(profile,file,$("sourcelang").value);
    parts.push(result.text);truncated=truncated||result.truncated;
  }
  if(selected===profile&&files.every((file,i)=>$("assistantfile").files[i]===file)&&$("assistantfile").files.length===files.length)setSource(parts.join("\n\n"),files.length+" fichier(s) lu(s)",truncated);
}));
$("clearsource").onclick=clearSource;
$("assistantfile").onchange=()=>{$("sourcetext").value="";$("sourcestatus").textContent="Cliquez sur Lire les fichiers.";$("consent").checked=false;};
$("sourcetext").oninput=$("question").oninput=()=>{$("consent").checked=false;};
$("ocragenda").onclick=()=>{
  const text=$("ocrtext").value.trim();
  if(!text){$("status").textContent="Le texte reconnu est vide.";return;}
  if(text.length>3000){$("status").textContent="Réduisez le texte reconnu à 3000 caractères.";return;}
  $("agendadetails").value=text;$("addhomework").open=true;$("agendadue").focus();
};
$("generate").onclick=()=>busy($("generate"),async()=>{await api("/api/generate/"+encodeURIComponent(selected),{method:"POST"});await library();});
$("ocr").onclick=()=>busy($("ocr"),async()=>{const file=$("photo").files[0],profile=selected;if(!file)throw Error("Choisissez une photo.");if(file.size>8*1024*1024)throw Error("Photo trop volumineuse.");const result=await api("/api/ocr/"+encodeURIComponent(profile)+"?lang="+encodeURIComponent($("lang").value),{method:"POST",body:file});if(selected===profile)$("ocrtext").value=result.text;});
async function sendAssistant(kind){
  const profile=selected,question=$("question").value.trim();
  if(readingSource)throw Error("Attendez la fin de la lecture du document.");
  if(!question)throw Error("Décrivez votre demande.");
  if($("assistantfile").files.length&&!$("sourcetext").value.trim())throw Error("Lisez les fichiers joints avant l’envoi.");
  if(!$("consent").checked)throw Error("Confirmez l’envoi à ChatGPT.");
  const body={profile,question,source:$("sourcetext").value,model:$("model").value,consent:true};
  if(kind==="assessment")body.count=Number($("count").value);
  const result=await api("/api/"+kind,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(selected!==profile)return;
  if(kind==="ask"){$("answer").textContent=result.text;return;}
  await library();
  if(selected!==profile)return;
  const name=kind==="revision"?"revision":"evaluation";
  const link=document.createElement("a");link.href="/api/pdf/"+[profile,result.folder,name].map(encodeURIComponent).join("/")+"/view";
  link.textContent=kind==="revision"?"Voir / imprimer la fiche de révision":"Voir / imprimer le sujet";
  $("answer").replaceChildren(document.createTextNode("Document généré. Vérifiez le contenu avant impression.\n"),link);
}
$("ask").onclick=()=>busy($("ask"),async()=>{
  const q=$("question").value.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
  const pdf=/\bpdf\b/.test(q),revision=/\b(fiche|revision)\b/.test(q),assessment=/\b(evaluation|controle)\b/.test(q);
  if(pdf&&revision&&assessment)throw Error("Choisissez le bouton Fiche de révision PDF ou Évaluation PDF.");
  await sendAssistant(pdf&&revision?"revision":pdf&&assessment?"assessment":"ask");
});
$("revision").onclick=()=>busy($("revision"),()=>sendAssistant("revision"));
$("useocr").onclick=()=>{if(!$("ocrtext").value.trim()){ $("status").textContent="Le texte reconnu est vide.";return;}if($("ai").hidden){$("status").textContent="Connexion ChatGPT personnelle requise.";return;}clearSource();setSource($("ocrtext").value,"Photo de cours");$("question").focus();};
$("assessment").onclick=()=>busy($("assessment"),()=>sendAssistant("assessment"));
$("logout").onclick=()=>busy($("logout"),async()=>{await api("/api/logout",{method:"POST"});location.replace("/");});
init().catch(e=>$("status").textContent=e.message);
