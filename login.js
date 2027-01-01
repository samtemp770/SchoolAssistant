const $=id=>document.getElementById(id);
let mode="off";
fetch("/api/auth-mode").then(r=>r.json()).then(data=>{
  mode=data.mode;
  $("passkey").hidden=!data.passkeys;
  $("passwordarea").hidden=mode==="only";
  if(mode==="only")$("password").disabled=true;
}).catch(()=>$("status").textContent="Service indisponible");
$("passkey").onclick=async()=>{
  $("passkey").disabled=true;$("status").textContent="";
  try{if(!$("username").value.trim())throw Error("Indiquez votre identifiant.");await pkCeremony("login",$("username").value.trim());location.replace("/");}
  catch(e){$("status").textContent=e.message;}finally{$("passkey").disabled=false;}
};
$("login").addEventListener("submit",async e=>{
  e.preventDefault();if(mode==="only"){$("passkey").click();return;}$("submit").disabled=true;$("status").textContent="";
  try{
    const response=await fetch("/api/login",{method:"POST",headers:{"X-School-Request":"1","Content-Type":"application/json"},body:JSON.stringify({username:$("username").value,password:$("password").value})});
    if(!response.ok){const data=await response.json();throw Error(typeof data.detail==="string"?data.detail:"Connexion impossible");}
    $("password").value="";location.replace("/");
  }catch(error){$("status").textContent=error.message;}finally{$("submit").disabled=false;}
});
