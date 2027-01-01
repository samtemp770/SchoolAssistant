import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const script=readFileSync(new URL('./pdf-view.js',import.meta.url),'utf8');

function viewer(){
  function element(props={}){
    const events={};
    return Object.assign({addEventListener:(name,fn)=>events[name]=fn,emit:name=>events[name]()}, props);
  }
  const button=element({disabled:true}),status=element({textContent:''});
  const images=[element({complete:false,naturalWidth:0}),element({complete:false,naturalWidth:0})];
  let prints=0;
  runInNewContext(script,{
    document:{getElementById:id=>id==='printpdf'?button:status,querySelectorAll:()=>images},
    window:{print:()=>prints++},
  });
  return {button,status,images,prints:()=>prints};
}
test('impression disponible seulement après chargement de toutes les pages',()=>{
  const v=viewer();
  v.button.emit('click');assert.equal(v.prints(),0);
  Object.assign(v.images[0],{complete:true,naturalWidth:1800});v.images[0].emit('load');
  assert.equal(v.button.disabled,true);
  Object.assign(v.images[1],{complete:true,naturalWidth:1800});v.images[1].emit('load');
  assert.equal(v.button.disabled,false);
  assert.equal(v.status.textContent,'');
  v.button.emit('click');assert.equal(v.prints(),1);
});
test('erreur de chargement bloque une impression incomplète',()=>{
  const v=viewer();
  Object.assign(v.images[0],{complete:true,naturalWidth:0});v.images[0].emit('error');
  Object.assign(v.images[1],{complete:true,naturalWidth:1800});v.images[1].emit('load');
  assert.equal(v.button.disabled,true);
  assert.match(v.status.textContent,/PDF original/);
  v.button.emit('click');assert.equal(v.prints(),0);
});
