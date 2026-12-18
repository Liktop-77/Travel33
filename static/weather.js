const sky=document.querySelector('#sky'),statusBox=sky.querySelector('#outlook'),daysBox=sky.querySelector('#weatherDays');
const temp=n=>Math.round(n)+'°';
const weatherType=c=>c==null?['Нет данных','gray']:c===0?['Ясно','sun']:c<=2?['Переменная облачность','mix']:c===3?['Облачно','gray']:c<=48?['Туман','fog']:c>=95?['Гроза','storm']:(c>=71&&c<=77)||c===85||c===86?['Снег','snow']:c<=57?['Морось','rain']:['Дождь','rain'];
function symbol(type){
 const sun='<circle cx="18" cy="17" r="10" fill="#ffda59"/><path stroke="#ffda59" stroke-width="2.5" stroke-linecap="round" d="M18 2v2m0 26v2M3 17h2m26 0h2M7 6l2 2m18 18 2 2M7 28l2-2M27 8l2-2"/>';
 const cloud='<path fill="#f3faff" d="M12 30a8 8 0 0 1-1-16 12 12 0 0 1 23 1 7.6 7.6 0 1 1 1 15Z"/>';
 const extra={rain:'<path stroke="#a9eaff" stroke-width="3" stroke-linecap="round" d="M14 34l-2 4m11-4-2 4m11-4-2 4"/>',storm:'<path fill="#ffe575" d="M21 25h8l-5 7h5L17 42l3-8h-4Z"/>',snow:'<g fill="white"><circle cx="14" cy="35" r="2"/><circle cx="23" cy="39" r="2"/><circle cx="32" cy="35" r="2"/></g>',fog:'<path stroke="white" stroke-width="2" d="M6 34h31M11 39h21"/>'};
 return '<svg viewBox="0 0 46 44" aria-hidden="true">'+(type==='sun'?'<g transform="translate(0 1) scale(1.25)">'+sun+'</g>':(type==='mix'?sun:'')+cloud+(extra[type]||''))+'</svg>';
}
function showForecast(data){
 if(!data.days?.length)throw Error();
 sky.querySelector('h2').textContent=data.city;
 statusBox.textContent=data.trip?'На доступные даты поездки':'Ближайшая неделя · вне дат поездки';
 sky.querySelector('#skyBody').hidden=false;
 const tabs=[];
 function select(i,scroll){
  const day=data.days[i], [label,type]=weatherType(day.code);
  sky.dataset.sky=type;
  tabs.forEach((b,j)=>{b.setAttribute('aria-selected',i===j);b.tabIndex=i===j?0:-1});
  if(scroll)tabs[i].scrollIntoView({block:'nearest',inline:'nearest'});
  const panel=sky.querySelector('#weatherPanel');
  panel.setAttribute('aria-labelledby',tabs[i].id);
  panel.innerHTML=symbol(type)+'<div><div class="temp">'+temp(day.hi)+'</div><b>'+label+'</b><div>Макс. '+temp(day.hi)+' · Мин. '+temp(day.lo)+'</div></div>';
  const cond=sky.querySelector('.conditions');cond.replaceChildren();
  for(const [name,n,unit] of [['Осадки',day.rain,'%'],['Ветер до',day.wind,' м/с'],['УФ-индекс',day.uv,'']]){
   const cell=document.createElement('div'),b=document.createElement('b');
   cell.textContent=name;b.textContent=n==null?'—':n.toLocaleString('ru-RU',{maximumFractionDigits:1})+unit;
   cell.append(b);cond.append(cell);
  }
 }
 data.days.forEach((d,i)=>{
  const button=document.createElement('button'),dt=new Date(d.day+'T12:00:00');
  const [label,type]=weatherType(d.code);
  button.setAttribute('role','tab');button.id='dayTab'+i;button.setAttribute('aria-controls','weatherPanel');
  button.setAttribute('aria-label',dt.toLocaleDateString('ru-RU',{dateStyle:'long'})+' · '+label+' · '+temp(d.hi));
  button.innerHTML=dt.toLocaleDateString('ru-RU',{weekday:'short'})+'<b>'+d.day.slice(8)+'.'+d.day.slice(5,7)+'</b>'+symbol(type)+temp(d.hi);
  button.onclick=()=>select(i,true);
  button.onkeydown=e=>{
   const k=e.key;
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(k))return;
   e.preventDefault();
   const j=k==='Home'?0:k==='End'?tabs.length-1:(i+(k==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
   select(j,true);tabs[j].focus();
  };
  tabs.push(button);daysBox.append(button);
 });
 select(0,false);
}
async function loadWeather(){
 statusBox.textContent='Загружаем прогноз…';
 try{showForecast(await (await fetch(sky.dataset.url)).json())}
 catch{
  statusBox.textContent='Прогноз временно недоступен. ';
  const retry=document.createElement('button');retry.textContent='Повторить';retry.onclick=loadWeather;statusBox.append(retry);
 }
}
loadWeather();
