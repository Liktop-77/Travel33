(()=>{
const paths={
 wallet:'M4 6h15a2 2 0 0 1 2 2v11H5a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3h12v3 M21 10h-5a3 3 0 0 0 0 6h5 M16 13h.1',
 bars:'M4 19v-7h3v7z M11 19V5h3v14z M18 19V9h3v10z',
 route:'M8 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0M16 18a3 3 0 1 1 6 0 3 3 0 0 1-6 0M8 6h9a3 3 0 0 1 0 6H7a3 3 0 0 0 0 6h9',
 compass:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M16.5 7.5l-3 6-6 3 3-6z',
 city:'M2 21h20M4 21V8l9-5v18M13 10h7v11M8 10v1m0 4v1m8-2v2',
 list:'M3 6l2 2 4-5M12 6h9M3 13l2 2 4-5M12 13h9M3 20l2 2 4-5M12 20h9',
 pie:'M10 3a9 9 0 1 0 11 11H10zM14 2v8h8a9 9 0 0 0-8-8z',
 heart:'M12 21 3 12C-2 4 7 0 12 6c5-6 14-2 9 6z',
 time:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
 ticket:'M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4zM15 5v3m0 3v2m0 3v3',
 trend:'M3 18l7-7 4 4 7-9m-6 0h6v6',
 plane:'M3 12l8-4V4a1.5 1.5 0 0 1 3 0v4l8 4v2l-8-2v6l3 2v1l-5-1-5 1v-1l4-2v-6l-8 2z'
};
function icon(el,key){
 if(!el)return;
 el.insertAdjacentHTML('afterbegin','<svg aria-hidden="true" class="glyph" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[key]+'"/></svg>');
}
document.querySelectorAll('nav a').forEach((a,i)=>{
 icon(a,['wallet','bars','route','compass','city','list'][i]);
 if(a.classList.contains('active'))a.setAttribute('aria-current','page');
});
document.querySelectorAll('.metrics span').forEach((s,i)=>icon(s,['wallet','bars','pie','time'][i]));
for(const [sel,key] of Object.entries({'.charts article:first-child h2':'pie','.charts article:last-child h2':'bars','.deskGrid article:first-child h2':'list','.deskGrid article:nth-child(2) h2':'ticket','.deskGrid article:nth-child(3) h2':'heart','.agenda h2':'route','#air h2':'plane','.focusCard + article h2':'trend','.guide>h2':'compass','.cityDay h2':'time'}))icon(document.querySelector(sel),key);
const trash=document.querySelector('#trash');
for(const form of document.querySelectorAll('form[onsubmit*="confirm("]')){
 form.onsubmit=e=>{
  e.preventDefault();
  const whole=!!form.closest('.trip');
  trash.querySelector('h2').textContent=whole?'Удалить поездку?':'Удалить запись?';
  trash.querySelector('p').textContent=whole?'Будут удалены маршрут, бюджет, расходы и органайзер этой поездки.':(form.id==='removeNode'||form.closest('.stopRow'))?'Связанная статья сметы также будет удалена. Фактические расходы сохранятся.':'Восстановить запись после удаления не получится.';
  trash.returnValue='';
  trash.onclose=()=>{
   if(trash.returnValue!=='yes')return;
   const field=form.elements.namedItem('confirm');
   if(field)field.value='yes';
   form.onsubmit=null;form.requestSubmit(e.submitter);
  };
  trash.showModal();
 };
}
if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
 let job;
 document.addEventListener('pointermove',e=>{
  if(e.pointerType!=='mouse')return;
  const pane=e.target.closest('article,nav,#new,.metrics,dialog');
  if(!pane)return;
  cancelAnimationFrame(job);
  job=requestAnimationFrame(()=>{
   const r=pane.getBoundingClientRect();
   pane.style.setProperty('--shine',(e.clientX-r.left)+'px '+(e.clientY-r.top)+'px');
  });
 });
}
})();
