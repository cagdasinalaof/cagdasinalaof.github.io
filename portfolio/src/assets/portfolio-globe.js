/* Portfolio localisation adapter; original INAL Interactive Globe drawing and controls are unchanged. */
(() => {
 const root=document.getElementById('portfolio-globe');
 if(!root || !window.INALGlobe)return;
 const C={
 en:['Geographic illustration','City selection','Locations are illustrative, not evidence of an affiliation.','DRAG TO ROTATE','AUTO ROTATION','MANUAL MODE','Mouse, touch or arrow keys','Pause rotation','Play rotation','Centre selected','LOCATIONS','POINTS','Locations','City marker','Interactive globe. The arrow keys rotate the globe, and selecting a location brings it into focus.'],
 tr:['Coğrafi gösterim','Şehir seçimi','Şehirler örnek konumlardır; kurumsal bağlantı göstermez.','SÜRÜKLEYEREK DÖNDÜR','OTOMATİK DÖNÜŞ','MANUEL MOD','Fare, dokunma veya ok tuşları','Dönüşü duraklat','Dönüşü başlat','Seçili şehre dön','ŞEHİRLER','NOKTA','Şehirler','Şehir işareti','Etkileşimli dünya. Ok tuşlarıyla döndürebilir ve bir şehir seçerek o konuma odaklanabilirsiniz.'],
 es:['Ilustración geográfica','Selección de ciudad','Las ubicaciones son ilustrativas; no indican afiliación.','ARRASTRA PARA GIRAR','ROTACIÓN AUTOMÁTICA','MODO MANUAL','Ratón, pantalla táctil o flechas','Pausar rotación','Iniciar rotación','Centrar selección','CIUDADES','PUNTOS','Ciudades','Marcador de ciudad','Globo interactivo. Puede girarlo con las flechas y seleccionar una ciudad.'],
 zh:['地理示意','选择城市','这些地点仅供示意，不代表机构关联。','拖动旋转','自动旋转','手动模式','鼠标、触摸或方向键','暂停旋转','开始旋转','回到所选城市','城市','个地点','城市','城市标记','交互式地球。您可以通过方向键旋转，并选择城市进行聚焦。'],
 ko:['지리적 시각화','도시 선택','이 위치들은 지리적 예시이며 기관의 제휴를 뜻하지 않습니다.','드래그하여 회전','자동 회전','수동 모드','마우스, 터치 또는 방향키','회전 일시 정지','회전 시작','선택한 도시로 이동','도시','개 위치','도시','도시 표시','인터랙티브 지구본. 방향키로 회전하거나 도시를 선택하여 해당 위치에 초점을 맞출 수 있습니다.']};
 const c=C[root.dataset.locale]||C.en;
 const locations=window.INALGlobe.defaultLocations.map(l=>({...l,type:c[13],description:c[2]}));
 const wasOpen=root.querySelector('.ig-disclosure')?.open===true;
 const instance=window.INALGlobe.mount(root,{locations,eyebrow:c[0],title:c[1],description:c[2],initialLocation:'izmir',autoRotate:true});
 const detail=root.querySelector('.ig-detail');
 const disclosure=document.createElement('details'); disclosure.className='ig-disclosure'; disclosure.open=wasOpen;
 const summary=document.createElement('summary'); summary.className='ig-summary'; summary.append(document.createTextNode(c[0]));
 const count=document.createElement('span');count.className='ig-summary-count';count.textContent=String(locations.length).padStart(2,'0')+' '+c[11];summary.append(count);
 const body=document.createElement('div');body.className='ig-disclosure-body';
 detail.querySelector('.ig-eyebrow')?.remove();body.append(...detail.childNodes);disclosure.append(summary,body);detail.append(disclosure);
 const set=(selector,text)=>{const el=root.querySelector(selector);if(el&&el.textContent!==text)el.textContent=text;};
 const labels=()=>{
  const state=instance.getState();
  set('.ig-chip',c[3]); set('.ig-mini-status',c[state.autoRotate?4:5]); set('.ig-controls-info',c[6]);
  set('.ig-btn:not(.ig-secondary)',c[state.autoRotate?7:8]); set('.ig-secondary',c[9]);
  set('.ig-list-head span:first-child',c[10]); set('.ig-count',String(locations.length).padStart(2,'0')+' '+c[11]);
  root.querySelector('.ig-list')?.setAttribute('aria-label',c[12]);
  root.querySelector('.ig-viewport svg')?.setAttribute('aria-label',c[14]);
 };
 labels(); new MutationObserver(labels).observe(root,{subtree:true,childList:true});
})();
