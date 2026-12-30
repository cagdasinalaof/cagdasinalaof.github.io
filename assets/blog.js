/* Optional progressive enhancement of the static article list; no remote calls or storage. */
(()=>{'use strict';for(const root of document.querySelectorAll('[data-blog-carousel]')){
 const track=root.querySelector('.blog-track'), controls=root.querySelector('.blog-controls'), cards=[...track.children];
 if(cards.length<2)return;
 const previous=controls.querySelector('[data-blog-prev]'),next=controls.querySelector('[data-blog-next]'), toggle=controls.querySelector('[data-blog-toggle]'), counter=controls.querySelector('.blog-counter');
 const motion=matchMedia('(prefers-reduced-motion: reduce)');let index=0,paused=motion.matches,inView=false,hover=false,focused=false,timer=0;
 const paint=()=>{counter.textContent=`${index+1} / ${cards.length}`;toggle.textContent=paused?root.dataset.play:root.dataset.pause;toggle.setAttribute('aria-pressed',String(paused))};
 const schedule=()=>{clearTimeout(timer);if(!paused&&!motion.matches&&inView&&!hover&&!focused&&!document.hidden)timer=setTimeout(()=>{go(index+1);schedule()},7000)};
 const go=(n)=>{index=(n+cards.length)%cards.length;track.scrollTo({left:cards[index].offsetLeft-track.offsetLeft,behavior:motion.matches?'auto':'smooth'});paint()};
 root.dataset.ready='';controls.hidden=false;paint();previous.addEventListener('click',()=>{go(index-1);schedule()});next.addEventListener('click',()=>{go(index+1);schedule()});
 toggle.addEventListener('click',()=>{paused=!paused;paint();schedule()});
 root.addEventListener('mouseenter',()=>{hover=true;schedule()});root.addEventListener('mouseleave',()=>{hover=false;schedule()});root.addEventListener('focusin',()=>{focused=true;schedule()});root.addEventListener('focusout',ev=>{focused=root.contains(ev.relatedTarget);schedule()});
 track.addEventListener('focusin',ev=>{const i=cards.indexOf(ev.target.closest('.blog-card'));if(i>=0){index=i;paint()}});
 root.addEventListener('keydown',ev=>{if(ev.target.closest('button')&&['ArrowLeft','ArrowRight'].includes(ev.key)){ev.preventDefault();go(index+(ev.key==='ArrowRight'?1:-1));schedule()}});
 motion.addEventListener('change',()=>{if(motion.matches){paused=true;paint()}schedule()});document.addEventListener('visibilitychange',schedule);
 if('IntersectionObserver'in window){new IntersectionObserver(entries=>{inView=entries[0].isIntersecting;schedule()},{threshold:.25}).observe(root)}else{inView=true;schedule()}
 }} )();
