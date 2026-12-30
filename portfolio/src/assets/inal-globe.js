/* INAL Interactive Globe v1.0.0 — original component code. Third-party geography/rendering dependencies in vendor/. */
(function (global) {
 'use strict';
 let count = 0;
 const svgNS = 'http://www.w3.org/2000/svg';
 const defaultLocations = [
  {id:'izmir', name:'İzmir', country:'Türkiye', lat:38.4237, lon:27.1428, type:'Research & development', description:'Independent research, data and applied technology.'},
  {id:'istanbul', name:'İstanbul', country:'Türkiye', lat:41.0082, lon:28.9784, type:'Knowledge network', description:'Technology, culture and connecting communities.'},
  {id:'seoul', name:'Seoul', country:'Republic of Korea', lat:37.5665, lon:126.978, type:'International collaboration', description:'Cross-cultural and innovation opportunities.'},
  {id:'london', name:'London', country:'United Kingdom', lat:51.5074, lon:-0.1278, type:'Research network', description:'Academic and technology exchange.'},
  {id:'paris', name:'Paris', country:'France', lat:48.8566, lon:2.3522, type:'Knowledge network', description:'European cultural and research connections.'},
  {id:'singapore', name:'Singapore', country:'Singapore', lat:1.3521, lon:103.8198, type:'Innovation network', description:'Global research and emerging technology.'}
 ];
 const wrap = x => ((x+180)%360+360)%360-180;
 function element(tag, cls, text) {
   const e = document.createElement(tag);
   if(cls) e.className=cls;
   if(text!==undefined) e.textContent=text;
   return e;
 }
 function svg(tag,attrs) {
  const e=document.createElementNS(svgNS,tag);
  for(const [k,v] of Object.entries(attrs||{})) e.setAttribute(k,v);
  return e;
 }
 function mount(root, opts={}) {
  if(!(root instanceof Element)) throw new TypeError('Globe requires an element');
  if(!global.d3 || !global.topojson) throw new Error('D3 and TopoJSON Client must be loaded first');
  const data=opts.data||global.INAL_WORLD_ATLAS;
  if(!data || !data.objects || !data.objects.countries) throw new Error('Missing World Atlas country data');
  const locations=(opts.locations||defaultLocations).map((l,i)=>{
    const lon=Number(l.lon),lat=Number(l.lat);
    if(!Number.isFinite(lon)||!Number.isFinite(lat)||lon<-180||lon>180||lat<-90||lat>90) throw new RangeError('Invalid coordinates at '+i);
    return {id: String(l.id||i), name:String(l.name),country:String(l.country||''),type:String(l.type||''),description:String(l.description||''),lat,lon};
  });
  if(!locations.length) throw new Error('At least one location is required');
  if(new Set(locations.map(l=>l.id)).size!==locations.length) throw new Error('Location IDs must be unique');
  const instance = 'inal-globe-'+(++count);
  const previous = Array.from(root.childNodes);
  root.replaceChildren();
  root.classList.add('inal-globe');
  const left=element('section','ig-visual');
  const right=element('section','ig-detail');
  root.append(left,right);
  const visualHead=element('div','ig-visual-head');
  const drag=element('span','ig-chip','DRAG TO ROTATE');
  const status=element('span','ig-mini-status');
  visualHead.append(drag,status);
  left.append(visualHead);
  const viewport=element('div','ig-viewport');
  const scene=svg('svg',{viewBox:'0 0 620 620',role:'img','aria-label':'Interactive globe. Use arrow keys to rotate; choose a location in the list to focus.','tabindex':'0'});
  viewport.append(scene);left.append(viewport);
  const defs=svg('defs');
  const radial=svg('radialGradient',{id:instance+'-ocean',cx:'40%',cy:'30%',r:'76%'});
  radial.append(svg('stop',{offset:'0%','stop-color':'var(--ig-ocean-light)'}),svg('stop',{offset:'100%','stop-color':'var(--ig-ocean-dark)'}));
  defs.append(radial);scene.append(defs);
  const sphere=svg('path',{class:'ig-sphere'});
  sphere.setAttribute('fill','url(#'+instance+'-ocean)');
  const grid=svg('path',{class:'ig-grid'});
  const land=svg('path',{class:'ig-land'});
  const borders=svg('path',{class:'ig-borders'});
  const rim=svg('path',{class:'ig-rim'});
  const markerGroup=svg('g',{class:'ig-markers','aria-hidden':'true'});
  scene.append(sphere,grid,land,borders,rim,markerGroup);
  const markerEls=new Map();
  for(const l of locations){
    const g=svg('g',{class:'ig-marker','data-id':l.id});
    const title=svg('title');title.textContent=l.name+', '+l.country;
    const halo=svg('circle',{r:'13',class:'ig-halo'});
    const dot=svg('circle',{r:'5.5',class:'ig-dot'});
    const hit=svg('circle',{r:'18',class:'ig-hit'});
    const t=svg('text',{class:'ig-marker-label',x:'0',y:'-19','text-anchor':'middle'});t.textContent=l.name;
    g.append(title,halo,dot,hit,t);markerGroup.append(g);markerEls.set(l.id,g);
  }
  const controls=element('div','ig-controls');
  const controlsInfo=element('span','ig-controls-info','Mouse, touch or arrow keys');
  const toggle=element('button','ig-btn');toggle.type='button';
  const reset=element('button','ig-btn ig-secondary','Centre selected');reset.type='button';
  controls.append(controlsInfo,toggle,reset);left.append(controls);
  const current=element('div','ig-current');
  const currentLabel=element('span','ig-current-label');
  const currentCountry=element('span','ig-current-country');
  current.append(currentLabel,currentCountry);left.append(current);
  const overline=element('p','ig-eyebrow',opts.eyebrow||'GLOBAL CONNECTIONS');
  const heading=element('h2','ig-title',opts.title||'Ideas travel. Discover the network.');
  const paragraph=element('p','ig-intro',opts.description||'Rotate the world, select a city, and explore the regions that shape our research and innovation.');
  right.append(overline,heading,paragraph);
  const listHead=element('div','ig-list-head');
  listHead.append(element('span','','LOCATIONS'),element('span','ig-count',String(locations.length).padStart(2,'0')+' POINTS'));
  right.append(listHead);
  const list=element('div','ig-list');list.setAttribute('aria-label','Locations');
  const detail=element('div','ig-location-detail');detail.setAttribute('aria-live','polite');
  const buttons=new Map();
  for(const l of locations){
    const b=element('button','ig-location');
    b.type='button';b.setAttribute('aria-pressed','false');b.dataset.id=l.id;
    const sig=element('span','ig-location-dot');
    const txt=element('span','ig-location-text');
    txt.append(element('span','ig-location-name',l.name),element('span','ig-location-country',l.country));
    b.append(sig,txt,element('span','ig-arrow','↗'));
    b.addEventListener('click',()=>focus(l.id));buttons.set(l.id,b);list.append(b);
  }
  right.append(list,detail);
  const landData=global.topojson.merge(data,data.objects.countries.geometries);
  const borderData=global.topojson.mesh(data,data.objects.countries,(a,b)=>a!==b);
  const sphereData={type:'Sphere'};
  const graticule=global.d3.geoGraticule10();
  const projection=global.d3.geoOrthographic().scale(276).translate([310,310]).clipAngle(90).precision(0.4);
  const path=global.d3.geoPath(projection);
  const media=global.matchMedia('(prefers-reduced-motion: reduce)');
  let reduced=media.matches, rotating=opts.autoRotate!==false && !reduced, frame=0, disposed=false;
  let selected=locations.find(l=>l.id===opts.initialLocation)||locations[0];
  let yaw=-selected.lon,pitch=-selected.lat,focusAnim=null,pointer=null,last=0,holdUntil=0,visible=true;
  let dirty=true;
  const rate= Number.isFinite(Number(opts.rotationSpeed))?Math.max(0,Math.min(20,Number(opts.rotationSpeed))):3.2;
  const pauseMs=Number.isFinite(Number(opts.resumeDelay))?Math.max(0,Number(opts.resumeDelay)):3500;
  function render(){
    projection.rotate([yaw,pitch,0]);
    const d=path(sphereData); sphere.setAttribute('d',d);rim.setAttribute('d',d);
    grid.setAttribute('d',path(graticule));land.setAttribute('d',path(landData));borders.setAttribute('d',path(borderData));
    const centre=projection.invert([310,310]);
    for(const l of locations){
      const g=markerEls.get(l.id),distance=global.d3.geoDistance([l.lon,l.lat],centre);
      const front=distance < Math.PI/2 - 0.025;
      g.setAttribute('display',front?'':'none');
      if(front){const [x,y]=projection([l.lon,l.lat]);g.setAttribute('transform','translate('+x.toFixed(2)+','+y.toFixed(2)+')')}
      g.classList.toggle('is-selected',selected.id===l.id);
    }
    dirty=false;
  }
  function updateSelected(){
    for(const [id,b] of buttons)b.setAttribute('aria-pressed',String(id===selected.id));
    currentLabel.textContent=selected.name;
    currentCountry.textContent=selected.country;
    detail.replaceChildren(element('p','ig-eyebrow',selected.type),element('p','ig-selected-description',selected.description));
    dirty=true;
  }
  function controlState(){
    toggle.textContent=rotating?'Pause rotation':'Play rotation';toggle.setAttribute('aria-pressed',String(rotating));
    status.textContent=rotating?'AUTO ROTATION':'MANUAL MODE';
    status.classList.toggle('is-paused',!rotating);
  }
  function focus(id,instant=false){
    const l=locations.find(x=>x.id===id);
    if(!l) return false;
    selected=l;updateSelected();holdUntil=performance.now()+pauseMs;
    const destinationYaw=yaw+wrap(-l.lon-yaw), destinationPitch=-l.lat;
    if(reduced||instant){yaw=wrap(destinationYaw);pitch=destinationPitch;focusAnim=null;render();}
    else focusAnim={start:performance.now(),fromYaw:yaw,fromPitch:pitch,toYaw:destinationYaw,toPitch:destinationPitch};
    if(typeof opts.onSelect==='function')opts.onSelect({...l});
    root.dispatchEvent(new CustomEvent('ig:select',{detail:{...l}}));
    return true;
  }
  function tick(now){
    if(disposed)return;
    const dt=last?Math.min(60,now-last):0;last=now;
    if(visible&&!document.hidden){
      if(focusAnim){
        const t=Math.min(1,(now-focusAnim.start)/650);
        const eased=1-Math.pow(1-t,3);
        yaw=focusAnim.fromYaw+(focusAnim.toYaw-focusAnim.fromYaw)*eased;
        pitch=focusAnim.fromPitch+(focusAnim.toPitch-focusAnim.fromPitch)*eased;
        dirty=true;
        if(t>=1){yaw=wrap(yaw);focusAnim=null;holdUntil=now+pauseMs;}
      }else if(rotating&&!pointer&&now>holdUntil&&dt>0&&rate>0){
        yaw=wrap(yaw+rate*dt/1000);dirty=true;
      }
      if(dirty) render();
    }
    frame=requestAnimationFrame(tick);
  }
  function onDown(e){
    if(e.button!==0&&e.pointerType!=='touch')return;
    focusAnim=null;
    const marker=e.target.closest('.ig-marker');
    pointer={id:e.pointerId,x:e.clientX,y:e.clientY,startX:e.clientX,startY:e.clientY, marker:marker?.dataset.id};
    scene.setPointerCapture(e.pointerId);root.classList.add('is-dragging');
  }
  function onMove(e){
    if(!pointer||e.pointerId!==pointer.id)return;
    const scale=620/Math.max(1,scene.getBoundingClientRect().width);
    const dx=(e.clientX-pointer.x)*scale,dy=(e.clientY-pointer.y)*scale;
    if(Math.hypot(e.clientX-pointer.startX,e.clientY-pointer.startY)>5)pointer.moved=true;
    if(pointer.moved){yaw=wrap(yaw+dx*0.23);pitch=Math.max(-90,Math.min(90,pitch-dy*0.23));pointer.x=e.clientX;pointer.y=e.clientY;dirty=true;}
  }
  function onUp(e){
    if(!pointer||e.pointerId!==pointer.id)return;
    const markerId=pointer.marker;
    if(!pointer.moved&&markerId&&e.type==='pointerup')focus(markerId);
    pointer=null;root.classList.remove('is-dragging');holdUntil=performance.now()+pauseMs;
  }
  function onKey(e){
    if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home'].includes(e.key))return;
    e.preventDefault();focusAnim=null;
    if(e.key==='Home'){focus(selected.id);return;}
    if(e.key==='ArrowLeft')yaw=wrap(yaw-8);
    if(e.key==='ArrowRight')yaw=wrap(yaw+8);
    if(e.key==='ArrowUp')pitch=Math.min(90,pitch+8);
    if(e.key==='ArrowDown')pitch=Math.max(-90,pitch-8);
    holdUntil=performance.now()+pauseMs;dirty=true;
  }
  function onMotion(e){reduced=e.matches;if(reduced)rotating=false;controlState();}
  const observer=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{visible=entries[0]?.isIntersecting??true;}):null;
  observer?.observe(root);media.addEventListener?.('change',onMotion);
  scene.addEventListener('pointerdown',onDown);scene.addEventListener('pointermove',onMove);scene.addEventListener('pointerup',onUp);scene.addEventListener('pointercancel',onUp);scene.addEventListener('lostpointercapture',onUp);scene.addEventListener('keydown',onKey);
  toggle.addEventListener('click',()=>{rotating=!rotating;controlState();});
  reset.addEventListener('click',()=>focus(selected.id));
  updateSelected();controlState();render();frame=requestAnimationFrame(tick);
  root.dataset.globeReady='true';
  return {
    focus,
    setAutoRotate(value){rotating=Boolean(value);controlState();},
    getState(){return {selected:selected.id,rotation:[wrap(yaw),pitch],autoRotate:rotating};},
    destroy(){disposed=true;cancelAnimationFrame(frame);observer?.disconnect();media.removeEventListener?.('change',onMotion);root.classList.remove('inal-globe','is-dragging');delete root.dataset.globeReady;root.replaceChildren(...previous);}
  };
 }
 global.INALGlobe=Object.freeze({mount,defaultLocations});
})(globalThis);

