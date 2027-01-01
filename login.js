const $=id=>document.getElementById(id);
$("login").addEventListener("submit",async e=>{
  e.preventDefault();$("submit").disabled=true;$("status").textContent="";
  try{
    const response=await fetch("/api/login",{method:"POST",headers:{"X-School-Request":"1","Content-Type":"application/json"},body:JSON.stringify({username:$("username").value,password:$("password").value})});
    if(!response.ok){const data=await response.json();throw Error(typeof data.detail==="string"?data.detail:"Connexion impossible");}
    $("password").value="";location.replace("/");
  }catch(error){$("status").textContent=error.message;}finally{$("submit").disabled=false;}
});
