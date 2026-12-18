(()=>{
const $=q=>document.querySelector(q),data=JSON.parse($('#mapData').textContent);
const view=$('.viewport'),paper=$('.paper'),dialog=$('#sheet'),form=dialog.querySelector('form'),fields=form.elements;
const byId=new Map(data.nodes.map(n=>[n.id,n]));
for(const e of data.edges){
 const from=byId.get(e.src),to=byId.get(e.dst),x=from.x+220,y=from.y+70,u=to.x,v=to.y+70;
 const path=document.createElementNS('http://www.w3.org/2000/svg','path');
 const mid=Math.min(48,(u-x)/2);
 path.setAttribute('d','M'+x+' '+y+' C'+(x+mid)+' '+y+' '+(u-mid)+' '+v+' '+u+' '+v+' m-7 -5 l7 5 -7 5');
 path.setAttribute('class',e.lane);
 paper.querySelector('svg').append(path);
}
const submit=form.querySelector('button');
const remove=$('#removeNode');
function setup(lane,item){
 for(const key of ['day','place','note','clock','estimate','editing'])fields[key].value='';
 fields.lane.value=lane;
 fields.day.value=item?.day||fields.day.min;
 if(item){
  fields.place.value=item.place;fields.note.value=item.note;fields.estimate.value=item.input;
  fields.clock.value=item.clock||'';fields.editing.value=item.id;
  remove.querySelector('button').value=item.id;
 }
 $('#heading').textContent=item?'Изменить пункт':'Добавить пункт';
 submit.textContent=item?'Сохранить':'Добавить';
 remove.hidden=!item;
 form.querySelectorAll('.red').forEach(el=>el.hidden=true);
}
$('#new').addEventListener('click',()=>setup('both'));
if(fields.editing.value){submit.textContent='Сохранить';$('#heading').textContent='Изменить пункт'}
document.querySelectorAll('#map [data-lane],.point').forEach(btn=>btn.onclick=()=>{
 const n=data.nodes[btn.dataset.index];
 if(n?.kind==='end'){$('#choice').scrollIntoView({block:'center'});return}
 setup(n?.lane||btn.dataset.lane,n?.item);
 dialog.showModal();
});
let scale=1;
function resize(value){
 const old=scale;
 scale=Math.min(1.7,Math.max(.05,value));
 const middle=(view.scrollLeft+view.clientWidth/2)/old;
 paper.style.zoom=scale;
 view.scrollLeft=middle*scale-view.clientWidth/2;
}
document.querySelectorAll('[data-zoom]').forEach(btn=>btn.onclick=()=>{
 const mode=btn.dataset.zoom;
 resize(mode==='fit'?Math.min(1,(view.clientWidth-4)/data.width):mode==='in'?scale*1.25:scale/1.25);
});
if(view.clientWidth>700)resize(Math.min(1,(view.clientWidth-8)/Math.min(data.width,1200)));
else {resize(.84);view.scrollLeft=285*.84}
let drag;
view.onpointerdown=e=>{
 if(e.pointerType!=='mouse'||e.button!==0||e.target.closest('button'))return;
 drag=[e.clientX,e.clientY,view.scrollLeft,view.scrollTop];view.setPointerCapture(e.pointerId);
};
view.onpointermove=e=>{if(drag){view.scrollLeft=drag[2]+drag[0]-e.clientX;view.scrollTop=drag[3]+drag[1]-e.clientY}};
view.onlostpointercapture=()=>drag=null;
})();
