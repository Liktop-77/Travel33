const zoom=document.querySelector('#photoZoom');
const hero=document.querySelector('.cityHero');
for(const button of document.querySelectorAll('.viewPhoto')){
 const img=button.querySelector('img');
 const ready=()=>{
  if(hero && (!hero.dataset.ready || img.getAttribute('src')===hero.dataset.src)){
   hero.style.backgroundImage='url("'+img.src+'")';
   hero.dataset.ready='1';
   hero.querySelector('a').href=button.parentElement.querySelector('a').href;
  }
 };
 const retry=()=>{
  if(img.dataset.small){
   const url=img.dataset.small;
   delete img.dataset.small;
   img.src=url;
  }else button.hidden=true;
 };
 img.onload=ready;
 img.onerror=retry;
 if(img.complete)img.naturalWidth?ready():retry();
 button.onclick=()=>{
  const large=zoom.querySelector('img');
  large.src=img.src;
  large.alt=zoom.querySelector('div').textContent=img.alt;
  zoom.showModal();
 };
}
zoom.querySelector('button').onclick=()=>zoom.close();
zoom.onclick=e=>{if(e.target===zoom)zoom.close()};
