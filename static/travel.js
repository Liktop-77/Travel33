(()=>{
const byId=id=>document.getElementById(id);
const regions=new Intl.DisplayNames('ru',{type:'region'});
const cash=(amount)=> (amount/100n).toLocaleString('ru-RU')+','+String(amount%100n).padStart(2,'0');
async function showRate(box,cc){
 box.dataset.cc=cc;
 box.hidden=!cc;
 if(!cc)return;
 const text=box.querySelector('span');
 text.textContent='Загружаем курс…';
 try{
  const response=await fetch('/rate/'+cc);
  if(!response.ok)throw Error();
  const data=await response.json();
  if(box.dataset.cc!==cc)return;
  const code=data.currency;
  const title=regions.of(cc)+' · ';
  if(code==='RUB'||data.error){
   text.textContent=title+code+(data.error?' · '+data.error:' · российский рубль');return;
  }
  text.textContent=title+data.nominal+' '+code+' = '+data.value.replace('.',',')+' ₽';
  if(box.dataset.left!==undefined){
   const left=BigInt(box.dataset.left);
   const factor=10n**BigInt((data.value.split('.')[1]||'').length);
   const rate=BigInt(data.value.replace('.',''));
   const total=((left<0n?-left:left)*BigInt(data.nominal)*factor+rate/2n)/rate;
   text.append(' · '+(left<0n?'Превышение':'Остаток')+' ≈ '+cash(total)+' '+code);
  }
  const link=document.createElement('a');
  link.href='https://www.cbr.ru/currency_base/daily/';
  link.target='_blank';link.rel='noreferrer';
  link.textContent=(data.cached?'Сохранённый курс · ':'')+'ЦБ РФ · '+data.date;
  text.append(' ',link);
 }catch{if(box.dataset.cc===cc)text.textContent='Курс временно недоступен'}
}
document.querySelectorAll('.fx[data-cc]').forEach(box=>showRate(box,box.dataset.cc));
if(byId('countries')){
 const codes=JSON.parse(byId('countries').textContent);
 const city=document.querySelector('#sheet [name=place]'),country=document.querySelector('[name=country]');
 const list=byId('suggestions'),box=byId('previewRate');
 for(const key of Object.keys(codes).sort((a,b)=>regions.of(a).localeCompare(regions.of(b),'ru'))){
  country.add(new Option(regions.of(key)+' · '+codes[key],key));
 }
 country.value=country.dataset.value;
 country.onchange=()=>showRate(box,country.value);
 country.onchange();
 let cursor=-1,version=0;
 Object.entries({autocomplete:'off',role:'combobox','aria-controls':'suggestions','aria-expanded':'false','aria-autocomplete':'list',placeholder:'Начните вводить город'}).forEach(([k,v])=>city.setAttribute(k,v));
 function close(){
  version++;cursor=-1;list.hidden=true;
  city.setAttribute('aria-expanded','false');city.removeAttribute('aria-activedescendant');
 }
 async function lookup(){
  close();
  const q=city.value.trim(),id=version;
  if(!q)return;
  try{
   const {items}=await (await fetch('/cities?q='+encodeURIComponent(q))).json();
   if(version!==id||!items.length)return;
   list.replaceChildren();
   items.forEach(([name,cc],i)=>{
    const row=document.createElement('button');
    row.type='button';row.id='city'+i;row.tabIndex=-1;row.setAttribute('role','option');
    row.textContent=name;
    const sub=document.createElement('small');sub.textContent=regions.of(cc);
    row.append(sub);
    row.onmousedown=e=>e.preventDefault();
    row.onclick=()=>{city.value=name;country.value=cc;close();country.onchange()};
    list.append(row);
   });
   list.hidden=false;city.setAttribute('aria-expanded','true');
  }catch{close()}
 }
 city.oninput=()=>{country.value='';country.onchange();lookup()};
 city.onfocus=lookup;
 city.onblur=()=>setTimeout(close,180);
 city.onkeydown=e=>{
  if(list.hidden)return;
  if(e.key==='Escape'){e.preventDefault();close();return}
  if(e.key==='Enter'){e.preventDefault();list.children[Math.max(0,cursor)].click();return}
  if(!['ArrowDown','ArrowUp'].includes(e.key))return;
  e.preventDefault();
  cursor=(cursor+(e.key==='ArrowDown'?1:-1)+list.children.length)%list.children.length;
  [...list.children].forEach((el,i)=>el.setAttribute('aria-selected',String(i===cursor)));
  const active=list.children[cursor];city.setAttribute('aria-activedescendant',active.id);
  active.scrollIntoView({block:'nearest'});
 };
}
if(!window.flatpickr)return;
const modal=byId('calendar'),body=byId('calBody');
const start=document.querySelector('[name=start]'),end=document.querySelector('[name=end]');
let calendar;
byId('calClose').onclick=()=>modal.close();
function chooseDate(input){
 if(calendar)calendar.destroy();
 const target=document.createElement('input');target.type='hidden';body.replaceChildren(target);
 byId('calTitle').textContent=input===start?'Начало поездки':input===end?'Конец поездки':'Выберите дату';
 if(!modal.open)modal.showModal();
 const min=input===end?start.value:input.min;
 calendar=flatpickr(target,{
  inline:true,appendTo:body,disableMobile:true,locale:'ru',dateFormat:'Y-m-d',
  minDate:min||undefined,maxDate:input.max||undefined,
  defaultDate:input.value||min||undefined,
  onChange:(_,value)=>{
   if(!value)return;
   input.value=value;input.dispatchEvent(new Event('change',{bubbles:true}));
   if(input===start){chooseDate(end);return}
   modal.close();
  }
 });
}
if(start)start.onchange=()=>{end.min=start.value;if(end.value<start.value)end.value=''};
document.querySelectorAll('input[type=date]').forEach(input=>{
 input.addEventListener('click',e=>{e.preventDefault();chooseDate(input)});
 input.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();chooseDate(input)}});
});
})();
