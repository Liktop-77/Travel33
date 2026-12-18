const get=id=>document.getElementById(id);
const filters=get('filters').dataset, room=BigInt(filters.room);
const criteria=get('criteria'), dialog=get('pick'), form=get('savePlace'), fields=form.elements;
const panels=[...document.querySelectorAll('.selection')];
function cents(text){
 const m=text.trim().match(/^(\d{1,14})(?:[,.](\d{1,2}))?$/);
 return m?BigInt(m[1])*100n+BigInt((m[2]||'').padEnd(2,'0')):null;
}
function rub(n){
 return (n/100n).toLocaleString('ru-RU')+','+String(n%100n).padStart(2,'0')+' ₽';
}
function estimate(text){
 if(/бесплатн/i.test(text))return 0n;
 if(/[A-Z]{3}/.test(text))return null;
 const matches=[...text.matchAll(/([0-9][0-9\s]*(?:[.,]\d{1,2})?)\s*₽/g)];
 return matches.length?cents(matches.at(-1)[1].replace(/\s/g,'')):null;
}
function prepare(section,container){
 const hotel=section.dataset.category==='2';
 for(const card of container.querySelectorAll('article')){
  const label=card.querySelector('strong'), unit=card.hasAttribute("data-unit")?(card.dataset.unit?BigInt(card.dataset.unit):null):estimate(label.textContent);
  const cost=unit===null?null:unit*(hotel&&!card.dataset.stay?BigInt(filters.nights):1n);
  const rating=Number(card.dataset.stars||0)*(card.dataset.scale==='5'?2:1);
  const status=document.createElement('small');
  status.className='fitMark';
  const low=/\bот\s/i.test(label.textContent)||/от\s*\d/i.test(label.textContent);
  status.textContent=cost===null?'Укажите цену при выборе':
    (hotel&&!card.dataset.stay?rub(cost)+' за весь срок · ':'')+(cost>room?'Сверх бюджета на '+rub(cost-room):low?'По минимальной цене подходит':'В пределах бюджета');
  if(cost!==null&&cost>room)status.classList.add('red');
  label.after(status);
  card.info={cost,rating,unit,hotel};
 }
}
function refresh(section){
 const max=cents(get('ceiling').value), stars=Number(get('stars').value);
 const live=section.querySelector('.live'), local=section.querySelector('.local');
 const list=live.querySelector('article')?live:local;
 local.hidden=list===live;
 const cards=[...list.querySelectorAll('article')];
 const rank=c=>c.info.cost===null?2:c.info.cost<=room?0:1;
 cards.sort((a,b)=>rank(a)-rank(b)||Number(!!b.dataset.ticket)-Number(!!a.dataset.ticket)||b.info.rating-a.info.rating);
 let count=0;
 for(const card of cards){
  const {cost,rating}=card.info;
  const pass=(!stars||rating>=stars)&&(max===null||(cost!==null&&cost<=max))&&
     (!get('fits').checked||(cost!==null&&cost<=room));
  card.hidden=!pass||(++count>(section.limit||3));
  list.append(card);
 }
 section.querySelector('.empty').hidden=!cards.length||count>0;
 const more=section.querySelector('.more');
 const limit=section.limit||3;
 more.hidden=count<=3;
 more.textContent=count<=limit?'Свернуть':'Показать ещё ('+(count-limit)+')';
}
function applyFlightPrice(){
 const max=cents(get('ceiling').value),rows=[...document.querySelectorAll('#fares .flight')];
 const direct=get('directOnly'),more=get('moreFlights');
 let count=0;
 for(const row of rows){
  const skip=(max!==null&&row.info.cost>max)||(get('fits').checked&&row.info.cost>room)||(direct?.checked&&row.dataset.direct!=='1');
  row.hidden=skip||(++count>3&&more?.dataset.open!=='yes');
 }
 if(more){
  more.hidden=count<=3;
  more.textContent=more.dataset.open==='yes'?'Свернуть':'Ещё рейсы · '+Math.max(0,count-3);
  more.onclick=()=>{more.dataset.open=more.dataset.open==='yes'?'no':'yes';applyFlightPrice()};
  if(direct)direct.onchange=()=>{more.dataset.open='no';applyFlightPrice()};
 }
 const hint=get('noFlight');
 if(hint)hint.hidden=!rows.length||rows.some(row=>!row.hidden);
}
function update(){
 applyFlightPrice();
 for(const section of panels){section.limit=3;refresh(section)}
}
criteria.oninput=update;
criteria.onreset=e=>{e.preventDefault();get('ceiling').value='';get('stars').value='';get('fits').checked=false;if(get('directOnly'))get('directOnly').checked=false;update()};
criteria.onsubmit=e=>e.preventDefault();
function preview(){
 const include=fields.include.checked;
 fields.amount.required=include;
 form.querySelector('button').textContent=include?'Добавить в маршрут и смету':'Добавить в маршрут';
 const amount=cents(fields.amount.value), after=get('after');
 after.classList.remove('red');
 after.replaceChildren();
 if(!include){after.textContent='Только оценка на схеме. Смета не изменится.';return}
 if(amount===null)return;
 for(const lane of fields.lane.value==='both'?['a','b']:[fields.lane.value]){
  const total=BigInt(filters[lane])+amount;
  const line=document.createElement('div'),delta=BigInt(filters.cap)-total;
  line.textContent=(lane==='a'?'А':'Б')+' · Смета '+rub(total)+(delta<0n?' · Выше лимита на '+rub(-delta):' · До лимита '+rub(delta));
  if(delta<0n)line.classList.add('red');
  after.append(line);
 }
 if(amount>BigInt(filters.left))after.append('Сумма превышает остаток после расходов.');
}
function choose(section,button){
 form.reset();
 get('starPlace').textContent='♡ В избранное';
 get('starPlace').disabled=false;
 const card=button.closest('article'), {cost,hotel,unit}=card.info;
 fields.place.value=get('selected').textContent=button.dataset.place;
 fields.note.value=button.dataset.note;
 fields.clock.value=button.dataset.clock||'';
 fields.category.value=section.dataset.category;
 get('sumLabel').querySelector('span').textContent=section.dataset.label+' · сумма за всё, ₽';
 fields.amount.value=cost===null?'':rub(cost).replace(/[^0-9,]/g,'');
 get('basis').textContent=cost===null?'Цена неизвестна. Введите свою оценку.':
  card.dataset.stay?"Стоимость за весь срок проживания, один гость.":hotel?rub(unit)+' × '+filters.nights+' ноч. Измените итог при другом сроке.':
  card.querySelector('strong').textContent+' · Сумму можно изменить.';
 get('issue').textContent='';
 preview();
 dialog.showModal();
}
get('starPlace').onclick=async e=>{
 const btn=e.currentTarget;
 btn.disabled=true;
 const data=new FormData(form);
 data.set('op','favorite');data.set('title',fields.place.value);data.set('detail',fields.note.value);
 try{
  const result=await fetch(form.action.replace('/itinerary','/tools/save'),{method:'POST',body:data});
  if(!result.ok)throw Error();
  btn.textContent='♥ В избранном';
 }catch{btn.disabled=false;get('issue').textContent='Не удалось сохранить. Проверьте сумму или обновите страницу.'}
};
get('dismiss').onclick=()=>dialog.close();
form.oninput=preview;
form.onsubmit=async e=>{
 e.preventDefault();
 const submit=form.querySelector('button');
 if(submit.disabled)return;
 submit.disabled=true;
 try{
  const response=await fetch(form.action,{method:'POST',body:new FormData(form)});
  const result=await response.json();
  if(response.ok){location.assign(result.redirect);return}
  get('issue').textContent=Object.values(result.errors).join('. ');
 }catch{get('issue').textContent='Не удалось подтвердить сохранение. Проверьте маршрут и обновите страницу.'}
 submit.disabled=false;
};
for(const section of panels){
 const panel=section.querySelector('.live');
 prepare(section,section.querySelector('.local'));
 section.querySelector('.more').onclick=()=>{section.limit=section.querySelector('.more').textContent==='Свернуть'?3:(section.limit||3)+6;refresh(section)};
 section.addEventListener('click',e=>{
  const button=e.target.closest('.choose');
  if(button)choose(section,button);
 });
 refresh(section);
 const post=url=>fetch(url,{method:'POST',body:new URLSearchParams({csrf:fields.csrf.value})});
 async function loadOffers(){
  if(panel.dataset.period){
   const status=section.querySelector('.stayStatus');
   const response=await post(panel.dataset.url+'?dates=1').catch(()=>null);
   if(response?.status===200){
    status.textContent='Островок · '+panel.dataset.period+' · за весь срок для одного гостя. Цена может измениться. Сверьте итог на странице отеля.';
    return response.text();
   }
   status.textContent='Цены на эти даты получить не удалось. Ниже только справочные цены без проверки наличия.';
  }
  const response=await post(panel.dataset.url);
  if(!response.ok)throw Error();
  return response.text();
 }
 loadOffers()
 .then(html=>{panel.innerHTML=html;prepare(section,panel);refresh(section)})
 .catch(()=>{panel.textContent='Подборка недоступна. Попробуйте позже.'});
}

const air=get('air'),airportForm=get('airports'),fares=get('fares');
if(airportForm){
const origin=airportForm.elements.origin;
origin.oninput=async()=>{
 const q=origin.value.trim();
 if(q.length<2)return;
 try{
  const {items}=await (await fetch('/cities?q='+encodeURIComponent(q))).json();
  if(q===origin.value.trim())get('airCities').replaceChildren(...items.map(([name,cc])=>new Option(cc,name)));
 }catch{}
};
airportForm.onsubmit=e=>{
 e.preventDefault();
 loadFares();
};
let run=0;
airportForm.addEventListener("input",()=>{run++;airportForm.querySelector('button').disabled=false;fares.replaceChildren()});
async function loadFares(){
 const id=++run;
 const data=new FormData(airportForm);
 data.set('csrf',fields.csrf.value);
 const submit=airportForm.querySelector('button');
 submit.disabled=true;
 fares.textContent='Ищем рейсы и цены на обе даты…';

 try{
  const r=await fetch(airportForm.action,{method:'POST',body:data});
  const html=await r.text();if(id!==run)return;
  if(r.ok){fares.innerHTML=html;prepare(air,fares);applyFlightPrice()}
  else fares.textContent=r.status===422?html:'Обновите страницу и повторите поиск.';
 }catch{if(id===run)fares.textContent='Сервис временно недоступен.'}
 finally{if(id===run)submit.disabled=false}

};
fares.onclick=e=>{
 const b=e.target.closest('.choose');
 if(b)choose(air,b);
};

}
