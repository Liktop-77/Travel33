const sheet=document.querySelector('#sheet');
function show(){
 sheet.showModal();
 if(!matchMedia('(prefers-reduced-motion:reduce)').matches)
 sheet.animate([{opacity:0,transform:'translateY(12px) scale(.97)'},{opacity:1,transform:'none'}],{duration:260,easing:'cubic-bezier(.2,.8,.2,1)'});
}
document.querySelector('#new').onclick=show;
document.querySelector('#close').onclick=()=>sheet.close();
if(sheet.querySelector('.red'))show();
const scene=document.querySelector('#scene'),lens=document.querySelector('#lens');
async function glass(){
 if(matchMedia('(prefers-reduced-transparency:reduce),(prefers-contrast:more)').matches)return;
 try{
 const {LiquidGlass}=await import('./liquid.js');
 await scene.querySelector('img').decode();
 lens.dataset.config=JSON.stringify({cornerRadius:25,zRadius:18,blurAmount:.055,refraction:.7,edgeHighlight:.35,chromAberration:.04,specular:.22});
 const instance=await LiquidGlass.init({root:scene,glassElements:[lens]});
 document.body.classList.add('ready');
 window.addEventListener('pagehide',()=>{instance.destroy();document.body.classList.remove('ready')},{once:true});
 }catch{lens.hidden=true}
}
window.addEventListener('pageshow',glass);
if(document.querySelector('#filters'))import('./budget.js');
for(const art of document.querySelectorAll('[data-cover]')){
 fetch('/cover/'+art.dataset.cover).then(r=>r.json()).then(data=>{
  if(!data.image)return;
  const pic=new Image();
  pic.referrerPolicy='no-referrer';
  pic.onload=()=>{
   art.style.backgroundImage='url("'+pic.src+'")';
   const credit=document.createElement('a');
   credit.href=data.credit;credit.target='_blank';credit.rel='noreferrer';
   credit.className='credit';credit.textContent='Фото · Wikimedia Commons ↗';
   art.append(credit);
  };
  pic.onerror=()=>{pic.onerror=null;pic.src=data.small};
  pic.src=data.image;
 }).catch(()=>{});
}
