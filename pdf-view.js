"use strict";
const printButton=document.getElementById("printpdf");
const statusLine=document.getElementById("pdfstatus");
const images=Array.from(document.querySelectorAll("#pdfpages img"));
function updatePrint(){
  const failed=images.some(img=>img.complete&&!img.naturalWidth);
  const ready=images.length>0&&images.every(img=>img.complete&&img.naturalWidth>0);
  printButton.disabled=!ready;
  statusLine.textContent=failed?"Une page n’a pas pu être chargée. Actualisez ou ouvrez le PDF original.":ready?"":"Chargement des pages…";
}
for(const img of images){img.addEventListener("load",updatePrint);img.addEventListener("error",updatePrint);}
printButton.addEventListener("click",()=>{if(!printButton.disabled)window.print();});
updatePrint();
