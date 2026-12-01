class CaseLabLiveViewer {
  constructor(canvas, overlay, info, textLayer=null){
    this.canvas=canvas; this.overlay=overlay; this.info=info; this.textLayer=textLayer; this.textLabels=[]; this.pendingTextKeys=new Set();
    const contextResult=CaseLabWebGL.createContext(this.canvas);
    this.gl=contextResult.gl; this.glProfile=contextResult.profile; this.glContextAttributes=contextResult.attributes;
    this.contextLost=false; this.contextReloadTimer=0; this._lastProjectData=null; this._lastVisibility={};
    canvas.addEventListener('webglcontextlost',e=>{
      e.preventDefault(); this.contextLost=true;
      if(this.overlay){this.overlay.textContent='Utracono kontekst WebGL — oczekiwanie na odzyskanie…';this.overlay.style.display='flex'}
      try{sessionStorage.setItem('caselab-mini3d-webgl-lost',String(Date.now()))}catch(_e){}
      // Browser powinien najpierw dostać szansę na webglcontextrestored. Dopiero
      // gdy sterownik nie odzyska kontekstu, przeładowujemy viewer z runtime JSON.
      clearTimeout(this.contextReloadTimer); this.contextReloadTimer=setTimeout(()=>location.reload(),2500);
    },false);
    canvas.addEventListener('webglcontextrestored',()=>this._restoreContextResources(),false);
    this.meshes=[]; this.rotX=0.68; this.rotY=-0.72; this.panX=0; this.panY=0; this.distance=180; this.fitDistance=180;
    this.drag=false; this.mode='rotate'; this.last=[0,0]; this.bounds=null; this.sceneBounds=null; this.rebuildId=0;
    this.viewLock=null;
    this.exactOverlays=[]; this.exactOverlayMode=null; this.exactOverlayTransform={x:0,y:0,z:0};
    this.geometryCategory='shell';
    // Z150: przejściowe przesunięcia kategorii są nakładane macierzą GPU.
    // Bufory i geometria pozostają nietknięte przez cały gest drag.
    this.categoryPreviewOffsets=new Map();
    // Z152: trwałe podświetlenie aktywnego wyświetlacza nie zmienia geometrii ani buforów.
    this.categoryHighlights=new Map();
    this.drawQueued=false; this.lastBuildSignature=''; this.lastBuildMs=0; this.lastTriangleCount=0; this.lastLineCount=0;
    // R9.5A: osobny licznik faktycznie zatwierdzonych klatek sceny. Sam żywy
    // kontekst WebGL nie oznacza jeszcze, że pierwszy model został narysowany.
    this.sceneFrameSerial=0; this.sceneReady=false;
    this.interactionToken='';
    this.viewportAspect=1; this.viewportMetrics=null; this.viewportObserver=null;
    // R7.8b: pierwszy fit może powstać jeszcze na przejściowym rozmiarze
    // okna (start Edge, reparenting do Tk, DPI/ResizeObserver). Zapamiętujemy
    // rozmiar użyty przez kamerę i pozwalamy na jeden automatyczny refit,
    // gdy pierwszy rzeczywisty viewport różni się od niego.
    this._fitViewportCssSize=null; this._viewportRefitPending=true;
    if(!this.gl){overlay.textContent='WebGL nie jest dostępny'; return;}
    this.initGL(); this.bind();
    this.viewportObserver=CaseLabViewport.observe(this.canvas.parentElement||this.canvas,()=>this._handleViewportResize());
    this.resize(); this.draw();
  }
  _restoreContextResources(){
    clearTimeout(this.contextReloadTimer);this.contextReloadTimer=0;this.contextLost=false;
    if(!this.gl)return;
    try{
      // Po context restore wszystkie WebGLObject są nieważne. CPU-owe dane
      // projektu i dokładnych overlayów pozostają, więc tworzymy programy/bufory
      // od nowa i wymuszamy pełny rebuild ostatniego projektu.
      this.meshes=[];this.pr=null;this.linePr=null;this.drawQueued=false;
      this.initGL();this.resize(false);
      if(this._lastProjectData){
        this.lastBuildSignature='';
        this.rebuild(this._lastProjectData,this._lastVisibility||{});
        this.fit();
      }else this.draw();
      if(this.overlay)this.overlay.style.display='none';
    }catch(_e){
      clearTimeout(this.contextReloadTimer);this.contextReloadTimer=setTimeout(()=>location.reload(),250);
    }
  }
  shader(t,s){const g=this.gl,o=g.createShader(t);g.shaderSource(o,s);g.compileShader(o);if(!g.getShaderParameter(o,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(o));return o}
  initGL(){const g=this.gl,vs=`attribute vec3 p;attribute vec3 n;uniform mat4 mvp;uniform mat4 model;varying vec3 vn;void main(){vn=mat3(model)*n;gl_Position=mvp*vec4(p,1.0);}`,fs=`precision mediump float;uniform vec3 color;uniform float alpha;varying vec3 vn;void main(){vec3 N=normalize(vn);vec3 L=normalize(vec3(.45,.6,1.0));float d=.28+.72*max(dot(N,L),0.0);gl_FragColor=vec4(color*d+vec3(.05),alpha);}`;
    this.pr=g.createProgram();g.attachShader(this.pr,this.shader(g.VERTEX_SHADER,vs));g.attachShader(this.pr,this.shader(g.FRAGMENT_SHADER,fs));g.linkProgram(this.pr);
    this.ap=g.getAttribLocation(this.pr,'p');this.an=g.getAttribLocation(this.pr,'n');this.umvp=g.getUniformLocation(this.pr,'mvp');this.umodel=g.getUniformLocation(this.pr,'model');this.ucolor=g.getUniformLocation(this.pr,'color');this.ualpha=g.getUniformLocation(this.pr,'alpha');
    const lvs=`attribute vec3 p;uniform mat4 mvp;void main(){gl_Position=mvp*vec4(p,1.0);}`,lfs=`precision mediump float;uniform vec3 color;uniform float alpha;void main(){gl_FragColor=vec4(color,alpha);}`;
    this.linePr=g.createProgram();g.attachShader(this.linePr,this.shader(g.VERTEX_SHADER,lvs));g.attachShader(this.linePr,this.shader(g.FRAGMENT_SHADER,lfs));g.linkProgram(this.linePr);
    this.lineAp=g.getAttribLocation(this.linePr,'p');this.lineUmvp=g.getUniformLocation(this.linePr,'mvp');this.lineUcolor=g.getUniformLocation(this.linePr,'color');this.lineUalpha=g.getUniformLocation(this.linePr,'alpha');
    g.enable(g.DEPTH_TEST);g.depthFunc(g.LEQUAL);g.disable(g.CULL_FACE);g.clearDepth(1.0);g.clearColor(.965,.975,.985,1);
  }
  bind(){this.canvas.oncontextmenu=e=>e.preventDefault();this.canvas.onmousedown=e=>{this.drag=true;this.last=[e.clientX,e.clientY];this.mode=(e.button===2||e.shiftKey)?'pan':'rotate';if(this.mode==='rotate')this.viewLock=null};window.addEventListener('mouseup',()=>this.drag=false);window.addEventListener('mousemove',e=>{if(!this.drag)return;let dx=e.clientX-this.last[0],dy=e.clientY-this.last[1];this.last=[e.clientX,e.clientY];if(this.mode==='rotate'){this.rotY+=dx*.01;this.rotX+=dy*.01}else{this.panX+=dx/this.canvas.clientHeight*this.distance;this.panY-=dy/this.canvas.clientHeight*this.distance}this.draw()});this.canvas.addEventListener('wheel',e=>{e.preventDefault();let d=Math.max(-180,Math.min(180,e.deltaY));this.distance=Math.max(this.fitDistance*.28,Math.min(this.fitDistance*12,this.distance*Math.exp(d*.0018)));this.updateInfo();this.draw()},{passive:false});}
  box(cx,cy,cz,w,l,h,color,alpha=1){if(w<=0||l<=0||h<=0)return;const x0=cx-w/2,x1=cx+w/2,y0=cy-l/2,y1=cy+l/2,z0=cz-h/2,z1=cz+h/2;const faces=[[[x0,y0,z0],[x0,y1,z0],[x0,y1,z1],[x0,y0,z1],[-1,0,0]],[[x1,y0,z0],[x1,y0,z1],[x1,y1,z1],[x1,y1,z0],[1,0,0]],[[x0,y0,z0],[x0,y0,z1],[x1,y0,z1],[x1,y0,z0],[0,-1,0]],[[x0,y1,z0],[x1,y1,z0],[x1,y1,z1],[x0,y1,z1],[0,1,0]],[[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],[0,0,-1]],[[x0,y0,z1],[x0,y1,z1],[x1,y1,z1],[x1,y0,z1],[0,0,1]]];let v=[],n=[];for(const f of faces){for(const i of [0,1,2,0,2,3]){v.push(...f[i]);n.push(...f[4])}}this.meshes.push(this.upload(v,n,color,alpha))}
  // FIX278W1715G: geometria jest opisywana jawną kategorią elementu.
  // Bufory są łączone dopiero po rebuild(), ale wyłącznie w kolejnych,
  // zgodnych seriach. Dzięki temu batching nie zmienia kolejności renderowania.
  upload(v,n,color,alpha,layer=0){return{rawV:v,rawN:n,count:v.length/3,color,alpha,layer,type:'tri',category:this.geometryCategory||'shell'}}
  uploadLine(v,color,alpha=1,layer=40,depthTest=false){return{rawV:v,count:v.length/3,color,alpha,layer,type:'line',depthTest,category:this.geometryCategory||'shell'}}
  withGeometryCategory(category,drawFn){const previous=this.geometryCategory;this.geometryCategory=category;try{return drawFn()}finally{this.geometryCategory=previous}}
  setCategoryPreviewOffset(category,offset={},redraw=true){
    const key=String(category||'').trim();if(!key)throw Error('Brak kategorii podglądu.');
    const value={x:Number(offset.x??0),y:Number(offset.y??0),z:Number(offset.z??0)};
    if(!Object.values(value).every(Number.isFinite))throw Error('Nieprawidłowe przesunięcie podglądu.');
    if(!(this.categoryPreviewOffsets instanceof Map))this.categoryPreviewOffsets=new Map();
    if(Math.abs(value.x)<1e-12&&Math.abs(value.y)<1e-12&&Math.abs(value.z)<1e-12)this.categoryPreviewOffsets.delete(key);else this.categoryPreviewOffsets.set(key,value);
    if(redraw)this.draw();return value;
  }
  clearCategoryPreviewOffset(category,redraw=true){
    const changed=!!this.categoryPreviewOffsets?.delete(String(category||''));if(changed&&redraw)this.draw();return changed;
  }
  clearCategoryPreviewOffsets(redraw=true){
    const changed=!!this.categoryPreviewOffsets?.size;if(this.categoryPreviewOffsets)this.categoryPreviewOffsets.clear();if(changed&&redraw)this.draw();return changed;
  }
  setCategoryHighlight(category,color=[1,.50,.04],redraw=true){
    const key=String(category||'').trim();if(!key)throw Error('Brak kategorii podświetlenia.');
    const value=Array.from(color||[]).slice(0,3).map(Number);
    if(value.length!==3||!value.every(Number.isFinite))throw Error('Nieprawidłowy kolor podświetlenia.');
    if(!(this.categoryHighlights instanceof Map))this.categoryHighlights=new Map();
    this.categoryHighlights.set(key,value);
    if(redraw)this.draw();return value;
  }
  clearCategoryHighlight(category,redraw=true){
    const changed=!!this.categoryHighlights?.delete(String(category||''));if(changed&&redraw)this.draw();return changed;
  }
  clearCategoryHighlights(redraw=true){
    const changed=!!this.categoryHighlights?.size;if(this.categoryHighlights)this.categoryHighlights.clear();if(changed&&redraw)this.draw();return changed;
  }
  finalizeOrderedBatches(){
    const g=this.gl;if(!g||!this.meshes.length)return;
    const colorKey=c=>(c||[]).map(v=>Number(v).toFixed(6)).join(',');
    const meshKey=m=>[m.category||'shell',m.type,m.layer||0,Number(m.alpha).toFixed(6),colorKey(m.color),m.depthTest?1:0].join('|');
    const runs=[];
    for(const m of this.meshes){
      const key=meshKey(m),last=runs[runs.length-1];
      if(last&&last.key===key){last.items.push(m);last.vLen+=(m.rawV?.length||0);last.nLen+=(m.rawN?.length||0)}
      else runs.push({key,type:m.type,layer:m.layer||0,alpha:m.alpha,color:m.color,depthTest:!!m.depthTest,category:m.category||'shell',items:[m],vLen:m.rawV?.length||0,nLen:m.rawN?.length||0});
    }
    const batched=[];
    for(const q of runs){
      const vv=new Float32Array(q.vLen);let vo=0;
      const nn=q.type==='tri'?new Float32Array(q.nLen):null;let no=0;
      for(const m of q.items){if(m.rawV){vv.set(m.rawV,vo);vo+=m.rawV.length}if(nn&&m.rawN){nn.set(m.rawN,no);no+=m.rawN.length}}
      const bp=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,bp);g.bufferData(g.ARRAY_BUFFER,vv,g.STATIC_DRAW);
      if(q.type==='line')batched.push({bp,count:vv.length/3,color:q.color,alpha:q.alpha,layer:q.layer,type:'line',depthTest:q.depthTest,category:q.category});
      else{const bn=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,bn);g.bufferData(g.ARRAY_BUFFER,nn,g.STATIC_DRAW);batched.push({bp,bn,count:vv.length/3,color:q.color,alpha:q.alpha,layer:q.layer,type:'tri',category:q.category})}
    }
    this.meshes=batched;
  }
  clear(){const g=this.gl;if(!g)return;this.clearCategoryPreviewOffsets(false);this.interactionToken='';this.textLabels=[];if(this.textLayer)this.textLayer.replaceChildren();g.bindBuffer(g.ARRAY_BUFFER,null);for(const m of this.meshes){if(m.bp)g.deleteBuffer(m.bp);if(m.bn)g.deleteBuffer(m.bn)}this.meshes.length=0;g.depthMask(true);g.disable(g.BLEND);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT)}
  parseSTL(buf){const dv=new DataView(buf);let binary=false,count=0;if(buf.byteLength>=84){count=dv.getUint32(80,true);binary=84+count*50===buf.byteLength}const v=[],n=[];if(binary){let o=84;for(let i=0;i<count;i++,o+=50){const nx=dv.getFloat32(o,true),ny=dv.getFloat32(o+4,true),nz=dv.getFloat32(o+8,true);for(let j=0;j<3;j++){const q=o+12+j*12;v.push(dv.getFloat32(q,true),dv.getFloat32(q+4,true),dv.getFloat32(q+8,true));n.push(nx,ny,nz)}}}else{const text=new TextDecoder().decode(buf),re=/facet\s+normal\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)[\s\S]*?vertex\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)[\s\S]*?vertex\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)[\s\S]*?vertex\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)/g;let m;while((m=re.exec(text))){const nn=[+m[1],+m[2],+m[3]];for(let j=0;j<3;j++){v.push(+m[4+j*3],+m[5+j*3],+m[6+j*3]);n.push(...nn)}}}if(!v.length)throw new Error('Nie udało się odczytać trójkątów FAST SCAD');return{v,n}}
  async loadExactOverlay(url,mode='lid',transform={}){const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw new Error('Nie udało się pobrać FAST SCAD');const data=this.parseSTL(await r.arrayBuffer());const item={data,mode:String(mode||'lid'),transform:{x:Number(transform.x)||0,y:Number(transform.y)||0,z:Number(transform.z)||0}};const i=this.exactOverlays.findIndex(o=>o.mode===item.mode);if(i>=0)this.exactOverlays[i]=item;else this.exactOverlays.push(item);this.exactOverlayMode=item.mode;this.exactOverlayTransform=item.transform;this.lastBuildSignature='';return data.v.length/9}
  clearExactOverlay(){this.exactOverlays=[];this.exactOverlayMode=null;this.exactOverlayTransform={x:0,y:0,z:0};this.lastBuildSignature=''}
  removeExactOverlayModes(modes=[]){const wanted=new Set((Array.isArray(modes)?modes:[]).map(v=>String(v||'')));if(!wanted.size)return false;const before=this.exactOverlays.length;this.exactOverlays=this.exactOverlays.filter(item=>!wanted.has(String(item?.mode||'')));this.exactOverlayMode=this.exactOverlays.length?this.exactOverlays[this.exactOverlays.length-1].mode:null;this.lastBuildSignature='';return this.exactOverlays.length!==before}
  appendExactOverlay(vis={}){if(!Array.isArray(this.exactOverlays)||!this.exactOverlays.length)return;const visibleModes=new Set(Array.isArray(vis.exactParts)?vis.exactParts.map(v=>String(v||'')):[String(vis.exactPart||'')]);for(const item of this.exactOverlays){if(!item||item.mode==='assembly'||!visibleModes.has(String(item.mode||''))||!item.data||!item.data.v||!item.data.v.length)continue;const t=item.transform||{x:0,y:0,z:0},v=item.data.v.slice();let ox=t.x||0,oy=t.y||0,oz=t.z||0;if(String(vis.mode||'')==='exploded'){const ex=Math.max(0,Number(vis.explode)||0);if(item.mode==='lid'||item.mode==='feature_lid'||item.mode==='display_clamp'){oy+=ex*.34;oz+=ex}else if(item.mode==='battery_cover'){oz-=ex*.28}}for(let i=0;i<v.length;i+=3){v[i]+=ox;v[i+1]+=oy;v[i+2]+=oz}this.withGeometryCategory('exact_overlay_'+item.mode,()=>this.meshes.push(this.upload(v,item.data.n,[.20,.52,.82],1,19)))}}
  num(p,k,d=0){const v=Number(p[k]);return Number.isFinite(v)?v:d}
  enabled(p,k,d=false){const v=p[k];if(v===undefined||v===null||v==='')return d;if(typeof v==='string'){const t=v.trim().toLowerCase();if(['0','false','off','no','nie'].includes(t))return false;if(['1','true','on','yes','tak'].includes(t))return true}return !!Number(v)||v===true}
  hasOwn(p,k){return !!p&&Object.prototype.hasOwnProperty.call(p,k)}
  hasPositive(p,keys=[]){for(const k of keys){if(this.hasOwn(p,k)&&this.num(p,k,0)>0)return true}return false}
  pcbReferenceState(p){const enabled=this.enabled(p,'pcb_board_enabled',this.enabled(p,'pcb_enabled',false));const configured=(this.hasOwn(p,'pcb_board_w')||this.hasOwn(p,'pcb_w'))&&(this.hasOwn(p,'pcb_board_l')||this.hasOwn(p,'pcb_board_h')||this.hasOwn(p,'pcb_l'))&&this.hasPositive(p,['pcb_board_w','pcb_w'])&&this.hasPositive(p,['pcb_board_l','pcb_board_h','pcb_l']);return{configured,enabled,reference:configured&&!enabled}}
  lipoReferenceState(p){const enabled=this.enabled(p,'battery_lipo_enabled',this.enabled(p,'lipo_enabled',false));const configured=(this.hasOwn(p,'battery_lipo_w')||this.hasOwn(p,'lipo_w'))&&(this.hasOwn(p,'battery_lipo_l')||this.hasOwn(p,'lipo_l'))&&this.hasPositive(p,['battery_lipo_w','lipo_w'])&&this.hasPositive(p,['battery_lipo_l','lipo_l']);return{configured,enabled,reference:configured&&!enabled}}
  lipoHatchReferenceState(p,lipoState=null){const lipo=lipoState||this.lipoReferenceState(p);const flag=this.enabled(p,'battery_lipo_hatch_enabled',this.enabled(p,'lipo_bottom_cover_enabled',false));const configured=lipo.configured&&(this.hasOwn(p,'battery_lipo_hatch_enabled')||this.hasOwn(p,'battery_lipo_hatch_cover_th')||this.hasOwn(p,'lipo_bottom_cover_enabled'));const enabled=lipo.enabled&&flag;return{configured,enabled,reference:configured&&!enabled}}

  normalizeTextMode(v){const s=String(v||'').trim().toLowerCase();return (s.includes('wypuk')||s==='raised'||s==='add')?'raised':'engraved'}

  textItemKey(t){
    if(!t)return '';
    const explicit=String(t._constraint_id||t.id||t.uid||t.uuid||'').trim();
    if(explicit)return explicit;
    const wall=this.normalizeWall(t.wall||t.side||t.target||t.surface);
    const text=String(t.text??t.value??t.label??t.name??'').trim();
    const x=this.num(t,'x',this.num(t,'pos_x')),y=this.num(t,'y',this.num(t,'pos_y')),z=this.num(t,'z',this.num(t,'pos_z'));
    return [wall,text,x.toFixed(4),y.toFixed(4),z.toFixed(4)].join('|');
  }
  setPendingTextKeys(keys){this.pendingTextKeys=new Set(Array.isArray(keys)?keys:[])}
  clearPendingTextKeys(){this.pendingTextKeys.clear()}
  autoTextVisibility(p){
    const raw=(p&&typeof p._preview_auto_part_visibility==='object'&&p._preview_auto_part_visibility)||{};
    const flag=(name)=>raw[name]===undefined?true:!(raw[name]===false||raw[name]===0||String(raw[name]).trim().toLowerCase()==='false');
    return{body:flag('body'),left:flag('left'),right:flag('right'),front:flag('front'),back:flag('back'),lid:flag('lid')};
  }
  textWallAutoGroup(wall){
    const w=this.normalizeWall(wall);
    // Widok AUTO pokazuje zewnętrzne rzuty LEFT/RIGHT/FRONT/BACK/LID.
    // Dlatego napisy *_inside nie mogą pojawiać się tylko dlatego, że
    // zaznaczono fizycznie tę samą część. BODY obejmuje obie strony dna,
    // ponieważ nie ma osobnego przełącznika dna w pasku AUTO.
    if(w==='bottom'||w==='bottom_inside')return'body';
    if(w==='left')return'left';
    if(w==='right')return'right';
    if(w==='front'||w==='panel_front')return'front';
    if(w==='back'||w==='panel_back')return'back';
    if(w==='lid')return'lid';
    return'';
  }
  textWallVisible(wall,p,vis={},activeSurface='auto'){
    const w=this.normalizeWall(wall),requested=this.normalizeWall(activeSurface||'auto');

    // FIX278W1740Q: filtr pojedynczego rzutu jest jednoznaczny. BODY oznacza
    // obie powierzchnie dna, natomiast FRONT/BACK nie dziedziczą napisów panelu.
    if(requested!=='auto'){
      const allowed={
        body:new Set(['bottom','bottom_inside']),
        bottom:new Set(['bottom']),bottom_inside:new Set(['bottom_inside']),
        lid:new Set(['lid']),lid_inside:new Set(['lid_inside']),
        front:new Set(['front']),front_inside:new Set(['front_inside']),
        back:new Set(['back']),back_inside:new Set(['back_inside']),
        left:new Set(['left']),left_inside:new Set(['left_inside']),
        right:new Set(['right']),right_inside:new Set(['right_inside']),
        panel_front:new Set(['panel_front']),panel_front_inside:new Set(['panel_front_inside']),
        panel_back:new Set(['panel_back']),panel_back_inside:new Set(['panel_back_inside'])
      };
      const set=allowed[requested];
      if(!set||!set.has(w))return false;
    }else{
      // Widok AUTO używa dokładnie tych samych przełączników co kafle 2D.
      // Przykład: po pozostawieniu wyłącznie LID znikają napisy BODY/ścian/paneli.
      const group=this.textWallAutoGroup(w),flags=this.autoTextVisibility(p);
      if(!group||!flags[group])return false;
    }

    // Przełączniki w samym oknie Mini3D również nie mogą pozostawiać etykiet
    // elementu, którego geometria została wyłączona.
    const part=this.partWall(w);
    if(part==='lid'&&vis.lid===false)return false;
    if((part==='panel_front'||part==='panel_back')&&vis.panels===false)return false;
    if(!['lid','panel_front','panel_back'].includes(part)&&vis.body===false)return false;
    return true;
  }
  collectTextLabels(p,W,L,H,wl,wr,wf,wb,roof,lidDy=0,lidDz=0,exactParts=new Set(),vis={}){
    const src=[],textPositions=new Map();for(const key of ['texts','text_items','labels','project_texts'])if(Array.isArray(p[key]))for(const raw of p[key]){if(!raw||typeof raw!=='object')continue;const item={...raw},identity=this.textItemKey(item)||JSON.stringify(item);if(textPositions.has(identity)){const i=textPositions.get(identity);src[i]={...src[i],...item}}else{textPositions.set(identity,src.length);src.push(item)}}
    this.textLabels=[];
    const activeSurface=vis.activeSurface||'auto';
    const covered=(wall)=>{const part=this.partWall(wall);if(part==='lid')return exactParts.has('lid')||exactParts.has('feature_lid');if(part==='panel_front')return exactParts.has('panel_front');if(part==='panel_back')return exactParts.has('panel_back');return exactParts.has('body')||exactParts.has('feature_body')};
    // Z159: pionowe ściany konstrukcji „2 połówki” należą częściowo do BODY,
    // a częściowo do LID. Szybki napis DOM musi podążać za tą samą połówką.
    const modeText=String(p?.shell_construction_mode||p?.construction_mode||'').trim().toLowerCase();
    const twoHalves=modeText.includes('2 połówki')||modeText.includes('2 polowki')||modeText.includes('two halves');
    const split=this.num(p,'shell_split_z',H/2);
    const verticalWalls=new Set(['front','front_inside','back','back_inside','left','left_inside','right','right_inside']);
    const pushLabel=(base,half,pos,clip=null)=>{
      const key=half?`${base.key}:${half}`:base.key;
      this.textLabels.push({...base,key,half:half||null,pos,clip});
    };
    for(const t of src){
      if(!t||t.enabled===false||t.enabled===0||String(t.enabled).toLowerCase()==='false')continue;
      const text=String(t.text??t.value??t.label??t.name??'').trim();if(!text)continue;
      const wall=this.normalizeWall(t.wall||t.side||t.target||t.surface),itemKey=this.textItemKey(t);
      const verticalSplitSurface=twoHalves&&verticalWalls.has(wall)&&Number.isFinite(split);
      // Dla pionowej ściany w 2 połówkach filtr powierzchni sprawdzamy bez
      // wymuszania BODY/LID, a widoczność konkretnej połówki rozstrzygamy niżej.
      const wallVisible=verticalSplitSurface
        ?this.textWallVisible(wall,p,{...vis,body:true,lid:true},activeSurface)
        :this.textWallVisible(wall,p,vis,activeSurface);
      if(!wallVisible)continue;
      // Gdy stary dokładny mesh części nadal jest widoczny, pokazujemy lekki
      // DOM tylko dla napisu nowego lub zmienionego. Pozostałe napisy są już
      // obecne w zachowanym mesh-u exact.
      if(covered(wall)&&!this.pendingTextKeys.has(itemKey))continue;
      const x=this.num(t,'x',this.num(t,'pos_x')),y=this.num(t,'y',this.num(t,'pos_y')),z=this.num(t,'z',this.num(t,'pos_z'));let pos=null,normal=null;
      if(wall==='front'||wall==='panel_front'||wall==='front_inside'){pos=[x,-L/2+(wall==='front_inside'?wf+.08:-.08),z];normal=[0,wall==='front_inside'?1:-1,0]}
      else if(wall==='back'||wall==='panel_back'||wall==='back_inside'){pos=[x,L/2-(wall==='back_inside'?wb+.08:-.08),z];normal=[0,wall==='back_inside'?-1:1,0]}
      else if(wall==='left'||wall==='left_inside'){pos=[-W/2+(wall==='left_inside'?wl+.08:-.08),y,z];normal=[wall==='left_inside'?1:-1,0,0]}
      else if(wall==='right'||wall==='right_inside'){pos=[W/2-(wall==='right_inside'?wr+.08:-.08),y,z];normal=[wall==='right_inside'?-1:1,0,0]}
      else if(wall==='bottom'||wall==='bottom_inside'){pos=[x,y,wall==='bottom_inside'?.08:-.08];normal=[0,0,wall==='bottom_inside'?1:-1]}
      else if(wall==='lid'||wall==='lid_inside'){pos=[x,y+lidDy,H+(wall==='lid_inside'?-roof-.08:.08)+lidDz];normal=[0,0,wall==='lid_inside'?-1:1,0]}
      if(!pos)continue;
      const size=Math.max(1,this.num(t,'size',this.num(t,'font_size',this.num(t,'height',5))));
      const base={key:itemKey,text,normal,inside:wall.endsWith('_inside'),wall,pending:this.pendingTextKeys.has(itemKey),mode:this.normalizeTextMode(t.mode||t.type||t.text_mode),size,rotate:this.num(t,'rotate',this.num(t,'rotation',this.num(t,'angle',0)))};
      if(verticalSplitSurface){
        const z0=z-size/2,z1=z+size/2;
        const bodyVisible=vis.body!==false,lidVisible=vis.lid!==false;
        if(z1<=split+1e-9){if(bodyVisible)pushLabel(base,'body',pos);continue}
        const lidPos=[pos[0],pos[1]+lidDy,pos[2]+lidDz];
        if(z0>=split-1e-9){if(lidVisible)pushLabel(base,'lid',lidPos);continue}
        const lidFraction=Math.max(0,Math.min(1,(z1-split)/Math.max(size,1e-9)));
        if(bodyVisible)pushLabel(base,'body',pos,{from:lidFraction,to:1});
        if(lidVisible)pushLabel(base,'lid',lidPos,{from:0,to:lidFraction});
        continue;
      }
      pushLabel(base,null,pos);
    }
    this.syncTextDom();
  }
  syncTextDom(){
    if(!this.textLayer)return;this.textLayer.replaceChildren();
    for(const item of this.textLabels){const el=document.createElement('div');el.className='text-tag '+item.mode+(item.pending?' pending':'');el.textContent=item.text;el.style.fontSize=Math.max(8,Math.min(16,7+item.size*.55))+'px';if(item.clip){const from=Math.max(0,Math.min(1,Number(item.clip.from)||0)),to=Math.max(from,Math.min(1,Number(item.clip.to)??1));el.style.clipPath=`inset(${from*100}% 0 ${(1-to)*100}% 0)`}item.el=el;this.textLayer.appendChild(el)}
  }
  projectTextLabels(mvp,modelView){
    if(!this.textLayer||!this.textLabels.length)return;const w=this.canvas.clientWidth||1,h=this.canvas.clientHeight||1;
    for(const item of this.textLabels){const [x,y,z]=item.pos;const q=[x,y,z,1],r=[0,0,0,0];for(let row=0;row<4;row++)for(let c=0;c<4;c++)r[row]+=mvp[c*4+row]*q[c];const visible=r[3]>.01;const nx=visible?r[0]/r[3]:9,ny=visible?r[1]/r[3]:9,nz=visible?r[2]/r[3]:9;let facing=true;if(item.inside&&item.normal&&modelView){const n=item.normal;const vz=modelView[2]*n[0]+modelView[6]*n[1]+modelView[10]*n[2];facing=vz>.02}const on=visible&&facing&&nx>=-1.15&&nx<=1.15&&ny>=-1.15&&ny<=1.15&&nz>=-1.2&&nz<=1.2;item.el.style.display=on?'block':'none';if(on){item.el.style.left=((nx*.5+.5)*w)+'px';item.el.style.top=((-ny*.5+.5)*h)+'px';item.el.style.transform=`translate(-50%,-50%) rotate(${-item.rotate}deg)`}}
  }
  holeSize(h){const r=this.num(h,'radius',0);let w=this.num(h,'w',r*2||3),hh=this.num(h,'h',w);if(String(h.type||'').toLowerCase()==='circle'){w=Math.max(w,r*2);hh=Math.max(hh,r*2)}return[Math.max(.1,w),Math.max(.1,hh)]}
  normalizeWall(v){const w=String(v||'').trim().toLowerCase();const a={top:'lid',pokrywka:'lid',cover:'lid',upper:'lid',shell_upper:'lid',lid_top:'lid',dach:'lid',spod:'bottom','spód':'bottom',body_bottom:'bottom',floor:'bottom'};return a[w]||w}
  holesFor(p,names){const set=new Set(names.map(v=>this.partWall(v)));return (p.holes||[]).filter(h=>h&&h.enabled!==false&&h.enabled!==0&&String(h.enabled).toLowerCase()!=='false'&&set.has(this.partWall(h.wall))).map(h=>{const [w,hh]=this.holeSize(h),surface=this.normalizeWall(h.wall);return{...(p._web_display_workspace&&h._display_module_id?{_display_module_id:h._display_module_id}:{}),x:this.num(h,'x'),z:this.num(h,'z'),y:this.num(h,'y'),w,h:hh,type:String(h.type||'rect'),radius:this.num(h,'radius',0),corner_r:this.num(h,'corner_r',this.num(h,'r',0)),depth:this.num(h,'feature_depth',this.num(h,'depth',this.num(h,'cut_depth',1))),recess_depth:this.num(h,'feature_depth',this.num(h,'recess_depth',this.num(h,'pocket_depth',1))),counterbore_d:this.num(h,'counterbore_d',this.num(h,'cbore_d',0)),countersink_d:this.num(h,'countersink_d',this.num(h,'csink_d',0)),feature_mode:String(h.feature_mode||h.mode||'cut').toLowerCase(),rotate:this.num(h,'rotate',this.num(h,'rotation',0)),surface,inside:surface.endsWith('_inside'),name:String(h.name||''),label:String(h.label||''),group_name:String(h.group_name||''),group_role:String(h.group_role||'')}})}
  normalizeWall(v){const w=String(v||'').trim().toLowerCase().replace(/\s+/g,'_').replace(/-/g,'_');const a={top:'lid',pokrywka:'lid',cover:'lid',upper:'lid',shell_upper:'lid',lid_top:'lid',dach:'lid',inside_lid:'lid_inside',pokrywka_inside:'lid_inside',spod:'bottom',body_bottom:'bottom',floor:'bottom',inside_bottom:'bottom_inside',front_inside:'front_inside',inside_front:'front_inside',back_inside:'back_inside',inside_back:'back_inside',left_inside:'left_inside',inside_left:'left_inside',right_inside:'right_inside',inside_right:'right_inside',panel_front_inside:'panel_front_inside',front_panel:'panel_front',panel_back_inside:'panel_back_inside',back_panel:'panel_back'};return a[w]||w}
  partWall(v){const w=this.normalizeWall(v);const a={lid_inside:'lid',bottom_inside:'bottom',front_inside:'front',back_inside:'back',left_inside:'left',right_inside:'right',panel_front_inside:'panel_front',panel_back_inside:'panel_back'};return a[w]||w}
  holesSource(p){const out=[];for(const key of ['holes','hole_items','project_holes']){if(Array.isArray(p[key]))out.push(...p[key])}return out}
  holesFor(p,names){const set=new Set(names.map(v=>this.partWall(v)));return this.holesSource(p).filter(h=>h&&h.enabled!==false&&h.enabled!==0&&String(h.enabled).toLowerCase()!=='false'&&set.has(this.partWall(h.wall||h.side||h.target))).map(h=>{const rawWall=h.wall||h.side||h.target,[w,hh]=this.holeSize(h),surface=this.normalizeWall(rawWall);return{...(p._web_display_workspace&&h._display_module_id?{_display_module_id:h._display_module_id}:{}),x:this.num(h,'x'),z:this.num(h,'z'),y:this.num(h,'y'),w,h:hh,type:String(h.type||'rect'),radius:this.num(h,'radius',0),corner_r:this.num(h,'corner_r',this.num(h,'r',0)),depth:this.num(h,'feature_depth',this.num(h,'depth',this.num(h,'cut_depth',1))),recess_depth:this.num(h,'feature_depth',this.num(h,'recess_depth',this.num(h,'pocket_depth',1))),counterbore_d:this.num(h,'counterbore_d',this.num(h,'cbore_d',0)),countersink_d:this.num(h,'countersink_d',this.num(h,'csink_d',0)),feature_mode:String(h.feature_mode||h.mode||'cut').toLowerCase(),rotate:this.num(h,'rotate',this.num(h,'rotation',0)),surface,inside:surface.endsWith('_inside'),name:String(h.name||''),label:String(h.label||''),group_name:String(h.group_name||''),group_role:String(h.group_role||'')}})}
  cornerWrapsFor(p,corner){
    const out=[],seen=new Set();
    for(const h of this.holesSource(p)){
      if(!h||!h.corner_wrap_active||h.corner_wrap_virtual||String(h.corner_wrap_corner||'')!==String(corner||''))continue;
      const key=String(h._core_id||h.preset_member_id||h.id||`${h.name||''}|${h.z||0}|${h.corner_wrap_corner||''}`);if(seen.has(key))continue;seen.add(key);
      const a0=this.num(h,'corner_wrap_arc_a0_deg',0)*Math.PI/180,a1=this.num(h,'corner_wrap_arc_a1_deg',0)*Math.PI/180;
      if(a1-a0<=1e-6)continue;
      out.push({a0:Math.min(a0,a1),a1:Math.max(a0,a1),z:this.num(h,'z',0),h:Math.max(.05,this.num(h,'h',1))});
    }
    return out
  }
  segmentedCornerArc(cx,cy,outer,inner,a0,a1,z0,height,wraps,color,alpha=1){
    if(!wraps||!wraps.length){this.arcWall(cx,cy,outer,inner,a0,a1,z0,height,color,alpha,14);return}
    const z1=z0+height,aa=[a0,a1],zz=[z0,z1],cuts=[];
    for(const w of wraps){const ca0=Math.max(a0,Math.min(a1,w.a0)),ca1=Math.max(a0,Math.min(a1,w.a1)),cz0=Math.max(z0,w.z-w.h/2),cz1=Math.min(z1,w.z+w.h/2);if(ca1-ca0>1e-6&&cz1-cz0>1e-6){cuts.push({a0:ca0,a1:ca1,z0:cz0,z1:cz1});aa.push(ca0,ca1);zz.push(cz0,cz1)}}
    aa.sort((a,b)=>a-b);zz.sort((a,b)=>a-b);
    const au=[...new Set(aa.map(v=>v.toFixed(7)))].map(Number),zu=[...new Set(zz.map(v=>v.toFixed(5)))].map(Number);
    for(let i=0;i<au.length-1;i++)for(let j=0;j<zu.length-1;j++){const x0=au[i],x1=au[i+1],q0=zu[j],q1=zu[j+1];if(x1-x0<1e-6||q1-q0<.01)continue;const am=(x0+x1)/2,zm=(q0+q1)/2;if(cuts.some(c=>am>c.a0+1e-7&&am<c.a1-1e-7&&zm>c.z0+1e-5&&zm<c.z1-1e-5))continue;this.arcWall(cx,cy,outer,inner,x0,x1,q0,q1-q0,color,alpha,Math.max(4,Math.ceil((x1-x0)*12)))}
  }
  cutHoles(holes){return (holes||[]).filter(h=>String(h.feature_mode||'cut').toLowerCase()==='cut')}
  recessHoles(holes){return (holes||[]).filter(h=>String(h.feature_mode||'cut').toLowerCase()==='recess')}
  raisedHoles(holes){return (holes||[]).filter(h=>String(h.feature_mode||'cut').toLowerCase()==='raised')}
  holeText(h){return `${h.type||''} ${h.name||''} ${h.label||''} ${h.group_name||''} ${h.group_role||''}`.toLowerCase()}
  isDb9Hole(h){
    // FIX271X: kształt wynika wyłącznie z pola type.
    // Nazwa lub group_name może nadal zawierać "DB9" po zmianie starego
    // presetu na własny prostokąt. Nie wolno wtedy odtwarzać trapezu.
    const type=String(h.type||'').trim().toLowerCase().replace(/[\s-]+/g,'_');
    return type==='db9'||type==='db9_module'||type==='d_sub'||type==='dsub';
  }
  isCircleHole(h){
    const type=String(h.type||'').trim().toLowerCase();
    // Zaokrąglony prostokąt/slot ma parametr radius, ale nie jest otworem kołowym.
    if(type.includes('rounded')||type.includes('slot'))return false;
    if(this.num(h,'radius',0)>0)return true;
    const compact=type.replace(/[\s_-]+/g,'');
    return ['circle','round','okr','okrag','okrąg','okragly','okrągły','kol','kolo','koło'].includes(compact)||compact.includes('circle')||compact.includes('roundhole')||compact.includes('holeround');
  }
  isKeyhole(h){return String(h.type||'').trim().toLowerCase().replace(/[\s_-]+/g,'')==='keyhole'}
  holePlaneInfo(h,uKey,vKey){
    const u=this.num(h,uKey),v=this.num(h,vKey),w=Math.max(.1,this.num(h,'w',3)),hh=Math.max(.1,this.num(h,'h',w));
    const angle=this.num(h,'rotate',this.num(h,'rotation',0))*Math.PI/180,ca=Math.abs(Math.cos(angle)),sa=Math.abs(Math.sin(angle));
    const circle=this.isCircleHole(h),rx=w/2,ry=hh/2,bw=circle?w:(w*ca+hh*sa),bh=circle?hh:(w*sa+hh*ca);
    return{src:h,u,v,w,h:hh,rx,ry,circle,angle,umin:u-bw/2,umax:u+bw/2,vmin:v-bh/2,vmax:v+bh/2};
  }
  insidePlaneHole(q,u,v){
    let du=u-q.u,dv=v-q.v;
    if(q.circle)return (du/(q.rx||.001))**2+(dv/(q.ry||.001))**2<1-1e-5;
    if(Math.abs(q.angle)>1e-8){const ca=Math.cos(q.angle),sa=Math.sin(q.angle),lu=du*ca+dv*sa,lv=-du*sa+dv*ca;du=lu;dv=lv}
    const au=Math.abs(du),av=Math.abs(dv);if(au>q.w/2||av>q.h/2)return false;
    const r=Math.max(0,Math.min(q.w/2,q.h/2,this.num(q.src,'radius',0)));
    if(r<=.02)return true;
    const cu=Math.max(0,au-(q.w/2-r)),cv=Math.max(0,av-(q.h/2-r));return cu*cu+cv*cv<=r*r+.0001;
  }
  planeCuts(holes,uKey,vKey,u0,u1,v0,v1){
    return (holes||[]).map(h=>this.holePlaneInfo(h,uKey,vKey)).filter(q=>q.umax>u0&&q.umin<u1&&q.vmax>v0&&q.vmin<v1);
  }
  addPlaneBreaks(axis,q,a0,a1,which){
    const lo=Math.max(a0,which==='u'?q.umin:q.vmin),hi=Math.min(a1,which==='u'?q.umax:q.vmax);if(hi<=lo)return;
    axis.push(lo,hi);const rotated=Math.abs(q.angle)>1e-8;
    // Rotated slots need a few internal cells, otherwise an axis-aligned tessellation
    // can only show their bounding rectangle. Six slices are a good FAST compromise.
    if(rotated&&!q.circle){const n=6;for(let i=1;i<n;i++)axis.push(lo+(hi-lo)*i/n)}
    if(q.circle){const n=12;for(let i=1;i<n;i++)axis.push(lo+(hi-lo)*i/n)}
  }
  uniqueBreaks(a){return a.sort((u,v)=>u-v).filter((v,i,q)=>i===0||Math.abs(v-q[i-1])>.015)}
  segmentedXZ(cx,cy,zMin,w,depth,height,holes,color,alpha=1){
    if(w<=0||depth<=0||height<=0)return;const x0=cx-w/2,x1=cx+w/2,z0=zMin,z1=zMin+height,hs=this.planeCuts(holes,'x','z',x0,x1,z0,z1),xs=[x0,x1],zs=[z0,z1];
    for(const q of hs){this.addPlaneBreaks(xs,q,x0,x1,'u');this.addPlaneBreaks(zs,q,z0,z1,'v')}const ux=this.uniqueBreaks(xs),uz=this.uniqueBreaks(zs);
    for(let i=0;i<ux.length-1;i++)for(let j=0;j<uz.length-1;j++){const a=ux[i],b=ux[i+1],c=uz[j],d=uz[j+1];if(b-a<.03||d-c<.03)continue;const mx=(a+b)/2,mz=(c+d)/2;if(hs.some(q=>this.insidePlaneHole(q,mx,mz)))continue;this.box((a+b)/2,cy,(c+d)/2,b-a,depth,d-c,color,alpha)}
  }
  segmentedYZ(cx,cy,zMin,depth,l,height,holes,color,alpha=1){
    if(depth<=0||l<=0||height<=0)return;const y0=cy-l/2,y1=cy+l/2,z0=zMin,z1=zMin+height,hs=this.planeCuts(holes,'y','z',y0,y1,z0,z1),ys=[y0,y1],zs=[z0,z1];
    for(const q of hs){this.addPlaneBreaks(ys,q,y0,y1,'u');this.addPlaneBreaks(zs,q,z0,z1,'v')}const uy=this.uniqueBreaks(ys),uz=this.uniqueBreaks(zs);
    for(let i=0;i<uy.length-1;i++)for(let j=0;j<uz.length-1;j++){const a=uy[i],b=uy[i+1],c=uz[j],d=uz[j+1];if(b-a<.03||d-c<.03)continue;const my=(a+b)/2,mz=(c+d)/2;if(hs.some(q=>this.insidePlaneHole(q,my,mz)))continue;this.box(cx,(a+b)/2,(c+d)/2,depth,b-a,d-c,color,alpha)}
  }
  segmentedXY(cx,cy,cz,w,l,depth,holes,color,alpha=1){
    if(w<=0||l<=0||depth<=0)return;const x0=cx-w/2,x1=cx+w/2,y0=cy-l/2,y1=cy+l/2,hs=this.planeCuts(holes,'x','y',x0,x1,y0,y1),xs=[x0,x1],ys=[y0,y1];
    for(const q of hs){this.addPlaneBreaks(xs,q,x0,x1,'u');this.addPlaneBreaks(ys,q,y0,y1,'v')}const ux=this.uniqueBreaks(xs),uy=this.uniqueBreaks(ys);
    for(let i=0;i<ux.length-1;i++)for(let j=0;j<uy.length-1;j++){const a=ux[i],b=ux[i+1],c=uy[j],d=uy[j+1];if(b-a<.03||d-c<.03)continue;const mx=(a+b)/2,my=(c+d)/2;if(hs.some(q=>this.insidePlaneHole(q,mx,my)))continue;this.box((a+b)/2,(c+d)/2,cz,b-a,d-c,depth,color,alpha)}
  }
  circularHoleWall(cx,cy,z0,d,h,color,alpha=1,segments=36){
    if(d<=0||h<=0)return;const r=d/2,z1=z0+h,v=[],n=[];
    for(let i=0;i<segments;i++){const a=2*Math.PI*i/segments,b=2*Math.PI*(i+1)/segments,ca=Math.cos(a),sa=Math.sin(a),cb=Math.cos(b),sb=Math.sin(b),q=[[cx+r*ca,cy+r*sa,z0],[cx+r*ca,cy+r*sa,z1],[cx+r*cb,cy+r*sb,z1],[cx+r*cb,cy+r*sb,z0]];for(const k of [0,1,2,0,2,3]){v.push(...q[k]);const t=(k===0||k===1)?a:b;n.push(-Math.cos(t),-Math.sin(t),0)}}
    this.meshes.push(this.upload(v,n,color,alpha));
  }

  quarterSlab(cx,cy,z0,r,h,a0,color,alpha=1,segments=14){if(r<=0||h<=0)return;const z1=z0+h,v=[],n=[],pts=[[cx,cy]];for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx+r*Math.cos(a),cy+r*Math.sin(a)])}for(let i=1;i<pts.length-1;i++){for(const tri of [[[...pts[0],z1],[...pts[i],z1],[...pts[i+1],z1],[0,0,1]],[[...pts[0],z0],[...pts[i+1],z0],[...pts[i],z0],[0,0,-1]]])for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...tri[3])}}for(let i=1;i<pts.length-1;i++){const a=pts[i],b=pts[i+1],dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy)||1,nn=[dy/len,-dx/len,0],q=[[...a,z0],[...b,z0],[...b,z1],[...a,z1]];for(const k of [0,1,2,0,2,3]){v.push(...q[k]);n.push(...nn)}}this.meshes.push(this.upload(v,n,color,alpha))}
  roundedSlabWithHoles(cx,cy,z0,w,l,h,r,holes,color,alpha=1){r=Math.max(0,Math.min(r,w/2,l/2));if(!holes||!holes.length){this.roundedSlab(cx,cy,z0,w,l,h,r,color,alpha,18);return}const hs=holes.map(q=>({x:this.num(q,'x'),y:this.num(q,'y'),w:Math.max(.1,this.num(q,'w',3)),h:Math.max(.1,this.num(q,'h',3)),type:String(q.type||'rect'),radius:this.num(q,'radius',0),rotate:this.num(q,'rotate',this.num(q,'rotation',0)),name:String(q.name||''),label:String(q.label||'')}));const centerW=Math.max(.1,w-2*r),centerL=Math.max(.1,l-2*r);this.segmentedXY(cx,cy,z0+h/2,centerW,l,h,hs,color,alpha);if(r>.05){this.segmentedXY(cx-w/2+r/2,cy,z0+h/2,r,centerL,h,hs,color,alpha);this.segmentedXY(cx+w/2-r/2,cy,z0+h/2,r,centerL,h,hs,color,alpha);this.quarterSlab(cx+w/2-r,cy+l/2-r,z0,r,h,0,color,alpha,16);this.quarterSlab(cx-w/2+r,cy+l/2-r,z0,r,h,Math.PI/2,color,alpha,16);this.quarterSlab(cx-w/2+r,cy-l/2+r,z0,r,h,Math.PI,color,alpha,16);this.quarterSlab(cx+w/2-r,cy-l/2+r,z0,r,h,Math.PI*1.5,color,alpha,16)}for(const q of hs)if(this.isCircleHole(q))this.circularHoleWall(q.x,q.y,z0,Math.min(q.w,q.h),h,color,alpha,40)}
  cylinder(cx,cy,z0,d,h,color,alpha=1,segments=24){
    if(d<=0||h<=0)return;const r=d/2,z1=z0+h,v=[],n=[];
    for(let i=0;i<segments;i++){const a=2*Math.PI*i/segments,b=2*Math.PI*(i+1)/segments,ca=Math.cos(a),sa=Math.sin(a),cb=Math.cos(b),sb=Math.sin(b);
      const q=[[cx+r*ca,cy+r*sa,z0],[cx+r*cb,cy+r*sb,z0],[cx+r*cb,cy+r*sb,z1],[cx+r*ca,cy+r*sa,z1]];
      for(const k of [0,1,2,0,2,3]){v.push(...q[k]);const ang=(k===0||k===3)?a:b;n.push(Math.cos(ang),Math.sin(ang),0)}
      for(const tri of [[[cx,cy,z0],[cx+r*cb,cy+r*sb,z0],[cx+r*ca,cy+r*sa,z0],[0,0,-1]],[[cx,cy,z1],[cx+r*ca,cy+r*sa,z1],[cx+r*cb,cy+r*sb,z1],[0,0,1]]])for(const k of [0,1,2]){v.push(...tri[k]);n.push(...tri[3])}
    }this.meshes.push(this.upload(v,n,color,alpha))
  }
  radialFrustum(cx,cy,cz,angle,r0,r1,h,color,alpha=1,segments=18){
    if(h<=0||r0<=0||r1<0)return;
    const ux=Math.cos(angle),uy=Math.sin(angle), b2x=uy,b2y=-ux, v=[],n=[];
    const sx=cx,sy=cy, ex=cx+ux*h,ey=cy+uy*h;
    for(let i=0;i<segments;i++){
      const a=2*Math.PI*i/segments,b=2*Math.PI*(i+1)/segments,ca=Math.cos(a),sa=Math.sin(a),cb=Math.cos(b),sb=Math.sin(b);
      const p0=[sx+b2x*r0*sa,sy+b2y*r0*sa,cz+r0*ca],p1=[sx+b2x*r0*sb,sy+b2y*r0*sb,cz+r0*cb];
      const q0=[ex+b2x*r1*sa,ey+b2y*r1*sa,cz+r1*ca],q1=[ex+b2x*r1*sb,ey+b2y*r1*sb,cz+r1*cb];
      const nm=(t,rr)=>{const c=Math.cos(t),si=Math.sin(t),slope=(r0-r1)/Math.max(h,.001);let nx=b2x*si+ux*slope,ny=b2y*si+uy*slope,nz=c;const ln=Math.hypot(nx,ny,nz)||1;return[nx/ln,ny/ln,nz/ln]};
      for(const [pt,nn] of [[p0,nm(a,r0)],[p1,nm(b,r0)],[q1,nm(b,r1)],[p0,nm(a,r0)],[q1,nm(b,r1)],[q0,nm(a,r1)]]){v.push(...pt);n.push(...nn)}
      for(const [tri,nn] of [[[ [sx,sy,cz],p1,p0],[-ux,-uy,0]],[[[ex,ey,cz],q0,q1],[ux,uy,0]]])for(const pt of tri){v.push(...pt);n.push(...nn)}
    }
    this.meshes.push(this.upload(v,n,color,alpha));
  }
  arcWall(cx,cy,ro,ri,a0,a1,z0,h,color,alpha=1,segments=10){
    if(ro<=0||ri<0||h<=0||a1<=a0)return;ri=Math.max(0.05,ri);const z1=z0+h,v=[],n=[];
    const pushQuad=(q,nn)=>{for(const k of [0,1,2,0,2,3]){v.push(...q[k]);n.push(...nn(k))}};
    for(let i=0;i<segments;i++){const a=a0+(a1-a0)*i/segments,b=a0+(a1-a0)*(i+1)/segments;
      const oa=[cx+ro*Math.cos(a),cy+ro*Math.sin(a)],ob=[cx+ro*Math.cos(b),cy+ro*Math.sin(b)],ia=[cx+ri*Math.cos(a),cy+ri*Math.sin(a)],ib=[cx+ri*Math.cos(b),cy+ri*Math.sin(b)];
      pushQuad([[...oa,z0],[...ob,z0],[...ob,z1],[...oa,z1]],k=>{const t=(k===0||k===3)?a:b;return[Math.cos(t),Math.sin(t),0]});
      pushQuad([[...ia,z0],[...ia,z1],[...ib,z1],[...ib,z0]],k=>{const t=(k===0||k===1)?a:b;return[-Math.cos(t),-Math.sin(t),0]});
      pushQuad([[...ia,z1],[...oa,z1],[...ob,z1],[...ib,z1]],()=>[0,0,1]);
      pushQuad([[...ia,z0],[...ib,z0],[...ob,z0],[...oa,z0]],()=>[0,0,-1]);
    }this.meshes.push(this.upload(v,n,color,alpha))
  }
  roundedSlab(cx,cy,z0,w,l,h,r,color,alpha=1,segments=8){
    r=Math.max(0,Math.min(r,w/2,l/2));if(r<.05){this.box(cx,cy,z0+h/2,w,l,h,color,alpha);return}
    const pts=[];for(const [ccx,ccy,a0] of [[w/2-r,l/2-r,0],[-w/2+r,l/2-r,Math.PI/2],[-w/2+r,-l/2+r,Math.PI],[w/2-r,-l/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx+ccx+r*Math.cos(a),cy+ccy+r*Math.sin(a)])}
    // Pełny wachlarz trójkątów dla górnej i dolnej powierzchni.
    // Poprzednio pomijane były krawędzie pts[0]→pts[1] oraz ostatni→pierwszy,
    // co zostawiało duży trójkątny ubytek w dnie/dachu.
    const v=[],n=[],z1=z0+h;
    for(let i=0;i<pts.length;i++){
      const j=(i+1)%pts.length;
      for(const tri of [
        [[cx,cy,z1],[...pts[i],z1],[...pts[j],z1],[0,0,1]],
        [[cx,cy,z0],[...pts[j],z0],[...pts[i],z0],[0,0,-1]]
      ])for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...tri[3])}
    }
    for(let i=0;i<pts.length;i++){const j=(i+1)%pts.length,a=pts[i],b=pts[j],dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy)||1,nn=[dy/len,-dx/len,0],q=[[...a,z0],[...b,z0],[...b,z1],[...a,z1]];for(const k of [0,1,2,0,2,3]){v.push(...q[k]);n.push(...nn)}}this.meshes.push(this.upload(v,n,color,alpha))
  }
  roundedPanelXZ(cx,cy,zc,w,depth,h,r,color,alpha=1,segments=10){
    r=Math.max(0,Math.min(r,w/2,h/2));if(r<.05){this.box(cx,cy,zc,w,depth,h,color,alpha);return}
    const pts=[];for(const [ccx,ccz,a0] of [[w/2-r,h/2-r,0],[-w/2+r,h/2-r,Math.PI/2],[-w/2+r,-h/2+r,Math.PI],[w/2-r,-h/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx+ccx+r*Math.cos(a),zc+ccz+r*Math.sin(a)])}
    const y0=cy-depth/2,y1=cy+depth/2,v=[],n=[];
    for(let i=0;i<pts.length;i++){
      const j=(i+1)%pts.length;
      for(const tri of [
        [[pts[i][0],y1,pts[i][1]],[pts[j][0],y1,pts[j][1]],[cx,y1,zc],[0,1,0]],
        [[pts[j][0],y0,pts[j][1]],[pts[i][0],y0,pts[i][1]],[cx,y0,zc],[0,-1,0]]
      ])for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...tri[3])}
    }
    for(let i=0;i<pts.length;i++){const j=(i+1)%pts.length,a=pts[i],b=pts[j],dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz)||1,nn=[dz/len,0,-dx/len],q=[[a[0],y0,a[1]],[b[0],y0,b[1]],[b[0],y1,b[1]],[a[0],y1,a[1]]];for(const k of [0,1,2,0,2,3]){v.push(...q[k]);n.push(...nn)}}
    this.meshes.push(this.upload(v,n,color,alpha))
  }
  roundedPanelYZ(cx,cy,zc,depth,w,h,r,color,alpha=1,segments=10){
    r=Math.max(0,Math.min(r,w/2,h/2));if(r<.05){this.box(cx,cy,zc,depth,w,h,color,alpha);return}
    const pts=[];for(const [ccy,ccz,a0] of [[w/2-r,h/2-r,0],[-w/2+r,h/2-r,Math.PI/2],[-w/2+r,-h/2+r,Math.PI],[w/2-r,-h/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cy+ccy+r*Math.cos(a),zc+ccz+r*Math.sin(a)])}
    const x0=cx-depth/2,x1=cx+depth/2,v=[],n=[];
    for(let i=0;i<pts.length;i++){
      const j=(i+1)%pts.length;
      for(const tri of [
        [[x1,pts[i][0],pts[i][1]],[x1,pts[j][0],pts[j][1]],[x1,cy,zc],[1,0,0]],
        [[x0,pts[j][0],pts[j][1]],[x0,pts[i][0],pts[i][1]],[x0,cy,zc],[-1,0,0]]
      ])for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...tri[3])}
    }
    for(let i=0;i<pts.length;i++){const j=(i+1)%pts.length,a=pts[i],b=pts[j],dy=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dy,dz)||1,nn=[0,dz/len,-dy/len],q=[[x0,a[0],a[1]],[x1,a[0],a[1]],[x1,b[0],b[1]],[x0,b[0],b[1]]];for(const k of [0,1,2,0,2,3]){v.push(...q[k]);n.push(...nn)}}
    this.meshes.push(this.upload(v,n,color,alpha))
  }
  outlinePath(pts,color=[.02,.03,.04],alpha=1,closed=true,layer=40,depthTest=false){
    if(!pts||pts.length<2)return;
    const v=[];
    for(let i=0;i<pts.length-(closed?0:1);i++){
      const a=pts[i],b=pts[(i+1)%pts.length];
      v.push(...a,...b);
    }
    this.meshes.push(this.uploadLine(v,color,alpha,layer,depthTest));
  }
  roundedRectPtsXZ(cx,cy,zc,w,h,r,segments=12){
    r=Math.max(0,Math.min(r,w/2,h/2));
    if(r<.05)return[[cx-w/2,cy,zc-h/2],[cx+w/2,cy,zc-h/2],[cx+w/2,cy,zc+h/2],[cx-w/2,cy,zc+h/2]];
    const pts=[];
    for(const [ccx,ccz,a0] of [[w/2-r,h/2-r,0],[-w/2+r,h/2-r,Math.PI/2],[-w/2+r,-h/2+r,Math.PI],[w/2-r,-h/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx+ccx+r*Math.cos(a),cy,zc+ccz+r*Math.sin(a)])}
    return pts;
  }
  roundedRectPtsXY(cx,cy,cz,w,l,r,segments=12){
    r=Math.max(0,Math.min(r,w/2,l/2));
    if(r<.05)return[[cx-w/2,cy-l/2,cz],[cx+w/2,cy-l/2,cz],[cx+w/2,cy+l/2,cz],[cx-w/2,cy+l/2,cz]];
    const pts=[];
    for(const [ccx,ccy,a0] of [[w/2-r,l/2-r,0],[-w/2+r,l/2-r,Math.PI/2],[-w/2+r,-l/2+r,Math.PI],[w/2-r,-l/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx+ccx+r*Math.cos(a),cy+ccy+r*Math.sin(a),cz])}
    return pts;
  }
  roundedRectPtsYZ(cx,cy,zc,w,h,r,segments=12){
    r=Math.max(0,Math.min(r,w/2,h/2));const pts=[];
    if(r<.05)return[[cx,cy-w/2,zc-h/2],[cx,cy+w/2,zc-h/2],[cx,cy+w/2,zc+h/2],[cx,cy-w/2,zc+h/2]];
    for(const [ccy,ccz,a0] of [[w/2-r,h/2-r,0],[-w/2+r,h/2-r,Math.PI/2],[-w/2+r,-h/2+r,Math.PI],[w/2-r,-h/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx,cy+ccy+r*Math.cos(a),zc+ccz+r*Math.sin(a)])}return pts;
  }
  rotatePtsXZ(pts,cx,zc,angle){if(Math.abs(angle)<1e-8)return pts;const ca=Math.cos(angle),sa=Math.sin(angle);return pts.map(p=>{const dx=p[0]-cx,dz=p[2]-zc;return[cx+dx*ca-dz*sa,p[1],zc+dx*sa+dz*ca]})}
  rotatePtsXY(pts,cx,cy,angle){if(Math.abs(angle)<1e-8)return pts;const ca=Math.cos(angle),sa=Math.sin(angle);return pts.map(p=>{const dx=p[0]-cx,dy=p[1]-cy;return[cx+dx*ca-dy*sa,cy+dx*sa+dy*ca,p[2]]})}
  rotatePtsYZ(pts,cy,zc,angle){if(Math.abs(angle)<1e-8)return pts;const ca=Math.cos(angle),sa=Math.sin(angle);return pts.map(p=>{const dy=p[1]-cy,dz=p[2]-zc;return[p[0],cy+dy*ca-dz*sa,zc+dy*sa+dz*ca]})}
  rotateMeshesAroundX(startIndex,cy,cz,angle){
    if(Math.abs(angle)<1e-8)return;
    const ca=Math.cos(angle),sa=Math.sin(angle),start=Math.max(0,Number(startIndex)||0);
    for(let mi=start;mi<this.meshes.length;mi++){
      const mesh=this.meshes[mi];if(!mesh)continue;
      const v=mesh.rawV;
      if(Array.isArray(v))for(let i=0;i+2<v.length;i+=3){const dy=v[i+1]-cy,dz=v[i+2]-cz;v[i+1]=cy+dy*ca-dz*sa;v[i+2]=cz+dy*sa+dz*ca}
      const n=mesh.rawN;
      if(Array.isArray(n))for(let i=0;i+2<n.length;i+=3){const ny=n[i+1],nz=n[i+2];n[i+1]=ny*ca-nz*sa;n[i+2]=ny*sa+nz*ca}
    }
  }
  drawFastLidInsideUsbPocket(p,ctx={}){
    const present=!!p._mini3d_usb_pocket_present;
    if(!present)return null;
    const W=Math.max(10,Number(ctx.W)||70),L=Math.max(10,Number(ctx.L)||90),H=Math.max(1,Number(ctx.H)||30),roof=Math.max(.4,Number(ctx.roof)||2);
    const wb=Math.max(.4,Number(ctx.wb)||this.num(p,'wall_back',2)),wl=Math.max(.4,Number(ctx.wl)||this.num(p,'wall_left',2)),wr=Math.max(.4,Number(ctx.wr)||this.num(p,'wall_right',2));
    const lidDy=Number(ctx.lidDy)||0,lidDz=Number(ctx.lidDz)||0,isTwoHalves=!!ctx.isTwoHalves;
    const x=this.num(p,'lid_inside_usb_x',-14),backY=this.num(p,'lid_inside_usb_y',40.7)+lidDy;
    const innerW=Math.max(.2,this.num(p,'lid_inside_usb_inner_w',21)),innerH=Math.max(.2,this.num(p,'lid_inside_usb_inner_h',8));
    const depth=Math.max(.2,this.num(p,'lid_inside_usb_depth',15.5)),wall=Math.max(.2,this.num(p,'lid_inside_usb_wall',1.4));
    const floorTh=Math.max(.2,this.num(p,'lid_inside_usb_floor_th',1.4)),zFromRoof=Math.max(0,this.num(p,'lid_inside_usb_z_from_roof',8.4));
    const wireW=Math.max(.8,this.num(p,'lid_inside_usb_wire_w',5)),wireH0=Math.max(.8,this.num(p,'lid_inside_usb_wire_h',3));
    const lidPlaneZ=(isTwoHalves?(H-roof):H)+lidDz;
    const cavityZ=lidPlaneZ-zFromRoof,floorTopZ=cavityZ-innerH/2,cavityTopZ=cavityZ+innerH/2;
    const frontInnerY=backY-depth,frontOuterY=frontInnerY-wall;

    // Z108: dokładnie ta sama kotwa BACK/side co w SCAD. W Z107 FAST kończył
    // ściany na backY, podczas gdy exact w razie przesunięcia Y dociąga je do
    // rzeczywistej wewnętrznej płaszczyzny BACK. To dawało rozjazd po edycji.
    const hostBackY=L/2-wb+lidDy,hostBackAnchorY=hostBackY+.45*wb;
    const backFuseY=Math.max(backY+.12,hostBackY+.12);
    const sideSign=x<=0?-1:1,hostSideX=(sideSign<0?-W/2+wl:W/2-wr);
    const outerW=innerW+2*wall;
    const floorBottomZ=floorTopZ-floorTh,floorY=(frontOuterY+backFuseY)/2,floorDepth=Math.max(.2,backFuseY-frontOuterY),floorZ=(floorBottomZ+floorTopZ)/2;
    const sideY=(frontInnerY+backFuseY)/2,sideDepth=Math.max(.2,backFuseY-frontInnerY),sideH=Math.max(.2,cavityTopZ-floorBottomZ),sideZ=(floorBottomZ+cavityTopZ)/2;
    const frontY=(frontOuterY+frontInnerY)/2,frontH=sideH,frontZ=sideZ;
    const col=[.18,.42,.66];

    this.withGeometryCategory('lid_inside_usb_pocket',()=>{
      // Dno/półka.
      this.box(x,floorY,floorZ,outerW,floorDepth,floorTh,col,1);

      // RIGHT jest pełny. LEFT ma rzeczywisty kanał przewodów. FAST używa
      // prostokątnego bbox kapsuły exact — ważniejsze jest pokazanie fizycznego
      // przelotu niż fałszywie pełnej ściany z Z107.
      const rightX=x+innerW/2+wall/2;
      this.box(rightX,sideY,sideZ,wall,sideDepth,sideH,col,1);
      const leftX=x-innerW/2-wall/2;
      const wireLen=Math.min(Math.max(wireW,1),Math.max(depth-wall,1));
      const wireH=Math.min(Math.max(wireH0,.8),Math.max(innerH-.4,.8));
      const wireY0=frontInnerY+wall,wireY1=Math.min(wireY0+wireLen,backY-wall);
      const wireCy=(wireY0+wireY1)/2,wireL=Math.max(wireY1-wireY0,.8);
      const wireCz=floorTopZ+Math.max(wireH/2+.25,.8);
      const wallY0=frontInnerY,wallY1=backFuseY,wallZ0=floorBottomZ,wallZ1=cavityTopZ;
      const cutY0=Math.max(wallY0,wireCy-wireL/2),cutY1=Math.min(wallY1,wireCy+wireL/2);
      const cutZ0=Math.max(wallZ0,wireCz-wireH/2),cutZ1=Math.min(wallZ1,wireCz+wireH/2);
      const addY=(a,b)=>{if(b-a>.02)this.box(leftX,(a+b)/2,sideZ,wall,b-a,sideH,col,1)};
      const addZ=(a,b)=>{if(b-a>.02)this.box(leftX,(cutY0+cutY1)/2,(a+b)/2,wall,Math.max(.02,cutY1-cutY0),b-a,col,1)};
      if(cutY1>cutY0+.02&&cutZ1>cutZ0+.02){
        addY(wallY0,cutY0); addY(cutY1,wallY1);
        addZ(wallZ0,cutZ0); addZ(cutZ1,wallZ1);
        this.boxWire(leftX,wireCy,wireCz,wall+.82,wireL,wireH,[.02,.52,.78],.95,48,true);
      }else{
        this.box(leftX,sideY,sideZ,wall,sideDepth,sideH,col,1);
      }

      // FRONT pełny.
      this.box(x,frontY,frontZ,outerW,wall,frontH,col,1);

      // Z65/exact: cienka kotwa dna do najbliższego narożnika LID.
      const pocketSideX=x+sideSign*(innerW/2+wall),hostSideFuseX=hostSideX+sideSign*.20;
      const ax0=Math.min(pocketSideX,hostSideFuseX),ax1=Math.max(pocketSideX,hostSideFuseX);
      const ay0=Math.min(backY-Math.max(wall,1.40),hostBackAnchorY),ay1=Math.max(backY+.12,hostBackAnchorY);
      this.box((ax0+ax1)/2,(ay0+ay1)/2,floorZ,Math.max(ax1-ax0,.40),Math.max(ay1-ay0,.80),floorTh,col,1);

      // Światło wnęki jako techniczny obrys; nie udaje dodatkowej bryły.
      this.boxWire(x,(frontInnerY+backY)/2,cavityZ,innerW,depth,innerH,[1.0,.48,.03],.9,48,true);
    });
    return{safe:!!p._mini3d_safe_z46_reference_available,x,backY,innerW,innerH,depth,hostBackY};
  }
  // Z138: fizyczna kuweta pod klapką, zamiast czarnej maski na płaszczyźnie LID.
  // To szybki obrys z pól projektu; połączenia i kanały wykonuje dokładny SCAD.
  drawWebTftReceiver(p,ctx){
    if(!p._web_display_workspace||!p.tilting_display_enabled||p.lid_mode!=='tilting_tft'||p.lid_inside_tft_zero_enabled===false||p.lid_inside_tft_zero_enabled===0)return null;
    if(String(p.tilting_display_lid_integration_mode||'flush').toLowerCase()!=='flush')return null;
    const {W,L,H,roof,lidDy,lidDz,isTwoHalves}=ctx;
    const x=this.num(p,'lid_inside_tft_zero_x',this.num(p,'lid_display_x'));
    const y=this.num(p,'lid_inside_tft_zero_y',this.num(p,'lid_display_y'))+lidDy;
    const w=Math.max(1,this.num(p,'lid_inside_tft_zero_outer_w',56.8)),h=Math.max(1,this.num(p,'lid_inside_tft_zero_outer_h',47.2));
    const wall=Math.min(w/3,h/3,Math.max(.2,this.num(p,'lid_inside_tft_zero_wall',1.6)));
    const depth=Math.max(.8,this.num(p,'lid_inside_tft_zero_depth',8.4)),floor=Math.max(.2,this.num(p,'lid_inside_tft_zero_floor_th',1.5));
    const top=(isTwoHalves?H-roof:H)+lidDz,bottom=top-depth;
    this.withGeometryCategory('web_tft_receiver',()=>{
      const color=[.20,.46,.65];
      this.box(x,y,bottom-floor/2,w,h,floor,color,1);
      this.box(x-w/2+wall/2,y,top-depth/2,wall,h,depth,color,1);
      this.box(x+w/2-wall/2,y,top-depth/2,wall,h,depth,color,1);
      this.box(x,y-h/2+wall/2,top-depth/2,w-2*wall,wall,depth,color,1);
      this.box(x,y+h/2-wall/2,top-depth/2,w-2*wall,wall,depth,color,1);
    });
    return {x,y,w,h,depth};
  }
  drawWebDisplayModules(p,ctx){
    if(!p._web_display_workspace||ctx.vis.display===false)return;
    for(const d of (p._web_displays||[])){
      if(d.enabled===false)continue;
      const {W,L,H,roof,lidDy,lidDz,lidOn,bodyOn,isTwoHalves,split}=ctx;
      const x=Number(d.x),y=Number(d.y),z=Number(d.z),w=Number(d.module_w),h=Number(d.module_h),t=1.6;
      const recess=Math.max(0,Number(d.recess_depth)||0);
      if(![x,y,z,w,h].every(Number.isFinite))continue;
      // Z157: na pionowych ścianach w trybie 2 połówki moduł może należeć
      // do BODY, do LID albo być podzielony na obu połówkach. W widoku
      // rozstrzelonym rysujemy wtedy dwie części w odpowiednich proporcjach.
      const host=String(d._display_half||'').toLowerCase();
      const inferredSplit=isTwoHalves&&['front','back','left','right'].includes(d.wall)&&z-h/2<split&&z+h/2>split;
      const splitMount=host==='split'||(!host&&inferredSplit);
      const upper=isTwoHalves&&['front','back','left','right'].includes(d.wall)&&(host==='lid'||(!host&&!splitMount&&z>=split));
      const dy=upper?lidDy:0,dz=upper?lidDz:0;
      this.withGeometryCategory('web_display_module:'+d.id,()=>{
        const col=[.06,.34,.24];
        if(d.wall==='lid'&&lidOn)this.box(x,y+lidDy,(isTwoHalves?H-roof:H)+recess-t/2+lidDz,w,h,t,col,1);
        else if(d.wall==='bottom'&&bodyOn)this.box(x,y,this.num(p,'bottom',2)-recess+t/2,w,h,t,col,1);
        else if(splitMount&&['front','back','left','right'].includes(d.wall)){
          // Z160: SPLIT oznacza wyłącznie podział OTWORU/KIESZENI między BODY i LID.
          // Fizyczny moduł TFT pozostaje jednym elementem w pozycji złożonej obudowy;
          // nie może być rozrywany na dwie bryły w widoku rozstrzelonym.
          if(bodyOn||lidOn){
            if(d.wall==='front')this.box(x,-L/2+this.num(p,'wall_front',this.num(p,'wall',2))-recess+t/2,z,w,t,h,col,1);
            if(d.wall==='back')this.box(x,L/2-this.num(p,'wall_back',this.num(p,'wall',2))+recess-t/2,z,w,t,h,col,1);
            if(d.wall==='left')this.box(-W/2+this.num(p,'wall_left',this.num(p,'wall',2))-recess+t/2,y,z,t,w,h,col,1);
            if(d.wall==='right')this.box(W/2-this.num(p,'wall_right',this.num(p,'wall',2))+recess-t/2,y,z,t,w,h,col,1);
          }
        }
        else if(upper?lidOn:bodyOn){
          if(d.wall==='front'||d.wall==='panel_front')this.box(x,-L/2+this.num(p,'wall_front',this.num(p,'wall',2))-recess+t/2+dy,z+dz,w,t,h,col,1);
          if(d.wall==='back'||d.wall==='panel_back')this.box(x,L/2-this.num(p,'wall_back',this.num(p,'wall',2))+recess-t/2+dy,z+dz,w,t,h,col,1);
          if(d.wall==='left')this.box(-W/2+this.num(p,'wall_left',this.num(p,'wall',2))-recess+t/2,y+dy,z+dz,t,w,h,col,1);
          if(d.wall==='right')this.box(W/2-this.num(p,'wall_right',this.num(p,'wall',2))+recess-t/2,y+dy,z+dz,t,w,h,col,1);
        }
      });
    }
  }
  drawFastTiltingTft(p,ctx={}){
    const enabled=p&&p.tilting_display_enabled!==false&&p.tilting_display_enabled!==0&&String(p.tilting_display_enabled).toLowerCase()!=='false';
    if(!enabled||String(p.lid_mode||'').trim().toLowerCase()!=='tilting_tft')return null;
    // Z102: checkbox TFT steruje tylko modułem/ekranem, a Ramka tylko
    // ramką-klapką i zawiasem. Wcześniej oba elementy były spięte z vis.display.
    const showDisplay=!ctx.vis||ctx.vis.display!==false;
    const showFrame=!ctx.vis||ctx.vis.frames!==false;
    if(!showDisplay&&!showFrame)return null;
    const displayMode=String(p.tilting_display_mode||'raised').trim().toLowerCase();
    if(['off','wylaczony','wyłączony'].includes(displayMode))return null;
    const angleDeg=['closed','zamkniety','zamknięty'].includes(displayMode)?0:Math.max(0,Math.min(90,this.num(p,'tilting_display_angle_deg',35)));
    const angle=angleDeg*Math.PI/180;
    const W=Math.max(10,Number(ctx.W)||70),L=Math.max(10,Number(ctx.L)||90),H=Math.max(1,Number(ctx.H)||30),roof=Math.max(.4,Number(ctx.roof)||2);
    const lidDy=Number(ctx.lidDy)||0,lidDz=Number(ctx.lidDz)||0,isTwoHalves=!!ctx.isTwoHalves;
    const panelW=Math.min(W-3,Math.max(8,this.num(p,'tilting_display_panel_w',this.num(p,'lid_display_pocket_w',47)+8)));
    const panelH=Math.min(L-3,Math.max(8,this.num(p,'tilting_display_panel_h',this.num(p,'lid_display_pocket_h',35)+8)));
    const panelTh=Math.max(.8,this.num(p,'tilting_display_panel_thickness',2.2));
    const windowW=Math.min(panelW-3,Math.max(2,this.num(p,'tilting_display_window_w',this.num(p,'lid_display_window_w',38))));
    const windowH=Math.min(panelH-3,Math.max(2,this.num(p,'tilting_display_window_h',this.num(p,'lid_display_window_h',32))));
    const parametric=!!p.z47_parametric_tft_pocket_enabled;
    const sourceX=this.num(p,parametric?'lid_display_frame_x':'lid_display_x',0);
    const sourceY=this.num(p,parametric?'lid_display_frame_y':'lid_display_y',0);
    const safeX=panelW/2+2.5,safeY=panelH/2+2.5;
    const centerX=W>=2*safeX?Math.max(-W/2+safeX,Math.min(W/2-safeX,sourceX)):0;
    const centerY=L>=2*safeY+3?Math.max(-L/2+safeY+3,Math.min(L/2-safeY,sourceY)):0;
    const drawY=centerY+lidDy,hingeY=drawY-panelH/2;
    const roofTop=(isTwoHalves?H:H+roof)+lidDz;

    // Pomarańczowy obrys 0° należy do ramki/klapki, nie do samego TFT.
    if(showFrame&&angleDeg>.05)this.withGeometryCategory('tilting_tft_zero_outline',()=>this.boxWire(centerX,drawY,roofTop+.045,panelW,panelH,.09,[1.0,.48,.03],1,49));

    // To celowo lekki, natychmiastowy zarys. Dokładny model nadal generuje OpenSCAD.
    const start=this.meshes.length;
    if(showFrame)this.withGeometryCategory('tilting_tft_fast_frame',()=>{
      const frameHoles=[{x:centerX,y:drawY,w:windowW,h:windowH,type:'rounded',radius:1.4}];
      this.roundedSlabWithHoles(centerX,drawY,roofTop+.06,panelW,panelH,panelTh,2.2,frameHoles,[.18,.52,.82],1);
    });
    if(showDisplay)this.withGeometryCategory('tilting_tft_fast_display',()=>{
      this.roundedSlab(centerX,drawY,roofTop+.06+panelTh-.25,windowW,windowH,.18,1.2,[.015,.035,.045],1,12);
    });
    this.rotateMeshesAroundX(start,hingeY,roofTop+.06,angle);
    if(showFrame)this.withGeometryCategory('tilting_tft_fast_hinge',()=>this.box(centerX,hingeY,roofTop+.42,panelW+1.2,1.8,.85,[.95,.42,.06],1));
    return{angleDeg,raised:angleDeg>.05,centerX,centerY,hingeY,roofTop,panelH,showDisplay,showFrame,projectedHeight:Math.sin(angle)*panelH+panelTh+1};
  }
  boxWire(cx,cy,cz,w,l,h,color=[.02,.06,.09],alpha=.9,layer=42,depthTest=false){
    if(w<=0||l<=0||h<=0)return;
    const x0=cx-w/2,x1=cx+w/2,y0=cy-l/2,y1=cy+l/2,z0=cz-h/2,z1=cz+h/2;
    const p=[[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]];
    const edges=[[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]],v=[];
    for(const [a,b] of edges)v.push(...p[a],...p[b]);
    this.meshes.push(this.uploadLine(v,color,alpha,layer,depthTest));
  }
  clearInteractionOverlay(redraw=true){
    const g=this.gl;if(!g)return false;
    let changed=false;const keep=[];
    for(const m of this.meshes){
      if(String(m&&m.category||'')==='live_interaction'){
        changed=true;if(m.bp)g.deleteBuffer(m.bp);if(m.bn)g.deleteBuffer(m.bn);
      }else keep.push(m);
    }
    this.meshes=keep;this.interactionToken='';
    if(changed&&redraw)this.draw();
    return changed;
  }
  setInteractionOverlay(payload,p={}){
    const now=Date.now()/1000;
    if(!payload||payload.active!==true||(Number(payload.expires_at)||0)<now){this.clearInteractionOverlay();return false}
    const token=[Number(payload.sequence)||0,Number(payload.updated_at)||0,Number(payload.base_revision)||0].join('|');
    if(token===this.interactionToken)return false;
    this.clearInteractionOverlay(false);
    const base=this.meshes,previousCategory=this.geometryCategory;this.meshes=[];this.geometryCategory='live_interaction';
    const ctx=Object.assign({},p||{},payload.case||{}),W=Math.max(1,this.num(ctx,'case_w',70)),L=Math.max(1,this.num(ctx,'case_l',90)),H=Math.max(1,this.num(ctx,'case_h',30));
    const bottom=Math.max(.1,this.num(ctx,'bottom',2)),roof=Math.max(.1,this.num(ctx,'roof',this.num(ctx,'lid_th',2)));
    const wallFront=Math.max(.1,this.num(ctx,'wall_front',2)),wallBack=Math.max(.1,this.num(ctx,'wall_back',2)),wallLeft=Math.max(.1,this.num(ctx,'wall_left',2)),wallRight=Math.max(.1,this.num(ctx,'wall_right',2));
    const orange=[1,.34,.015],gold=[1,.66,.08];
    const ghostBox=(x,y,z,w,l,h)=>{w=Math.max(.25,w);l=Math.max(.25,l);h=Math.max(.25,h);this.box(x,y,z,w,l,h,orange,.22);this.boxWire(x,y,z,w,l,h,gold,1,96)};
    const surfaceBox=(item,w,h)=>{
      const raw=this.normalizeWall(item.wall||item.side||item.target||'lid'),wall=this.partWall(raw),inside=raw.endsWith('_inside'),x=this.num(item,'x'),y=this.num(item,'y'),z=this.num(item,'z');
      if(wall==='front'||wall==='panel_front')ghostBox(x,inside?-L/2+wallFront+.28:-L/2-.28,z,w,.56,h);
      else if(wall==='back'||wall==='panel_back')ghostBox(x,inside?L/2-wallBack-.28:L/2+.28,z,w,.56,h);
      else if(wall==='left')ghostBox(inside?-W/2+wallLeft+.28:-W/2-.28,y,z,.56,w,h);
      else if(wall==='right')ghostBox(inside?W/2-wallRight-.28:W/2+.28,y,z,.56,w,h);
      else if(wall==='bottom')ghostBox(x,y,inside?bottom+.28:-.28,w,h,.56);
      else ghostBox(x,y,inside?H-roof-.28:H+.28,w,h,.56);
    };
    let overlayMeshes=[];
    try{
      for(const item of (Array.isArray(payload.items)?payload.items:[])){
        if(!item||typeof item!=='object')continue;
        const kind=String(item.kind||'').toLowerCase();
        if(kind==='hole'){
          const w=Math.max(.05,this.num(item,'w',this.num(item,'d',3))),h=Math.max(.05,this.num(item,'h',w));surfaceBox(item,w,h);
          if(item.corner_wrap_active){const tw=Math.max(0,this.num(item,'corner_wrap_target_w',0)),target=String(item.corner_wrap_target_wall||''),axis=String(item.corner_wrap_target_axis||'');if(tw>.03&&target){const q=Object.assign({},item,{wall:target,w:tw});q[axis]=this.num(item,'corner_wrap_target_center',0);surfaceBox(q,tw,h)}const al=Math.max(0,this.num(item,'corner_wrap_arc_length',0)),rr=Math.max(.1,this.num(item,'corner_wrap_radius',0)),a0=this.num(item,'corner_wrap_arc_a0_deg',0)*Math.PI/180,a1=this.num(item,'corner_wrap_arc_a1_deg',0)*Math.PI/180;if(al>.02&&a1-a0>1e-6){const cx=this.num(item,'corner_wrap_corner_cx',0),cy=this.num(item,'corner_wrap_corner_cy',0),zz=this.num(item,'z',0);this.arcWall(cx,cy,rr+.34,Math.max(.04,rr-.34),a0,a1,zz-h/2,h,orange,.30,Math.max(5,Math.ceil((a1-a0)*14)))}}
        }else if(kind==='text'){
          const size=Math.max(1,this.num(item,'size',this.num(item,'font_size',5))),label=String(item.text??item.value??item.label??'TEKST');
          surfaceBox(item,Math.max(3,label.length*size*.55),Math.max(2,size*1.25));
        }else if(kind==='panel'){
          const front=String(item.side||'front').toLowerCase()==='front',th=Math.max(.2,this.num(item,'th',1.5));
          ghostBox(this.num(item,'x'),front?-L/2-th/2-.12:L/2+th/2+.12,this.num(item,'z'),this.num(item,'w',20),th+.3,this.num(item,'h',15));
        }else if(kind==='post'){
          const d=Math.max(.5,this.num(item,'d',5)),hh=Math.max(.2,this.num(item,'h',8)),z=this.num(item,'z',bottom);
          this.cylinder(this.num(item,'x'),this.num(item,'y'),z,d,hh,orange,.32,18);this.boxWire(this.num(item,'x'),this.num(item,'y'),z+hh/2,d,d,hh,gold,1,96);
        }else if(kind==='display'){
          const target=String(item.target||'lid_display_window'),subtype=String(item.subtype||''),x=this.num(item,'x'),y=this.num(item,'y');
          if(target==='lid_display_posts'){
            const sx=Math.max(0,this.num(item,'spacing_x',40)),sy=Math.max(0,this.num(item,'spacing_y',55)),d=Math.max(.5,this.num(item,'post_d',4.5)),hh=Math.max(.2,this.num(item,'post_h',5));
            for(const xx of [-1,1])for(const yy of [-1,1]){const px=x+xx*sx/2,py=y+yy*sy/2;this.cylinder(px,py,H-roof-hh,d,hh,orange,.32,16);this.boxWire(px,py,H-roof-hh/2,d,d,hh,gold,1,96)}
          }else if(subtype==='lid_post'||target.startsWith('lid_post_')){
            const d=Math.max(.5,this.num(item,'d',5)),hh=Math.max(.2,this.num(item,'post_h',5));this.cylinder(x,y,H-roof-hh,d,hh,orange,.32,18);this.boxWire(x,y,H-roof-hh/2,d,d,hh,gold,1,96);
          }else if(subtype==='lid_hole'||target.startsWith('lid_hole_')){
            const d=Math.max(.5,this.num(item,'d',3.2));this.cylinder(x,y,H-roof-.16,d,roof+.32,orange,.22,20);this.boxWire(x,y,H-roof/2,d,d,roof+.4,gold,1,96);
          }else ghostBox(x,y,H+.28,this.num(item,'w',38),this.num(item,'h',50),.56);
        }else if(kind==='pcb_board'){
          const th=Math.max(.2,this.num(item,'th',1.6));ghostBox(this.num(item,'x'),this.num(item,'y'),this.num(item,'z',8)+th/2,this.num(item,'w',65),this.num(item,'l',80),th+.35);
        }else if(kind==='pcb_clip'){
          const side=String(item.side||'front').toLowerCase(),len=Math.max(.5,this.num(item,'length',20)),depth=Math.max(.5,this.num(item,'depth',5)),hh=Math.max(.5,this.num(item,'slot_h',2)+2*this.num(item,'wall',1.4)),x=this.num(item,'x'),y=this.num(item,'y'),z=this.num(item,'z',bottom)+hh/2;
          if(side==='left'||side==='right')ghostBox(x,y,z,depth,len,hh);else ghostBox(x,y,z,len,depth,hh);
        }
      }
      this.finalizeOrderedBatches();
      overlayMeshes=this.meshes;
    }catch(_interactionError){
      for(const m of this.meshes){if(m.bp)this.gl.deleteBuffer(m.bp);if(m.bn)this.gl.deleteBuffer(m.bn)}
      overlayMeshes=[];
    }finally{
      this.geometryCategory=previousCategory;
      this.meshes=base.concat(overlayMeshes);
    }
    this.interactionToken=token;this.draw();return overlayMeshes.length>0;
  }
  flatFaceXZ(cx,cy,zc,w,h,r,color,alpha=1,normalY=1,segments=12,layer=20){
    if(w<=0||h<=0)return;
    r=Math.max(0,Math.min(r,w/2,h/2));
    const pts=[];
    if(r<.05){
      pts.push([cx-w/2,zc-h/2],[cx+w/2,zc-h/2],[cx+w/2,zc+h/2],[cx-w/2,zc+h/2]);
    }else{
      for(const [ccx,ccz,a0] of [[w/2-r,h/2-r,0],[-w/2+r,h/2-r,Math.PI/2],[-w/2+r,-h/2+r,Math.PI],[w/2-r,-h/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx+ccx+r*Math.cos(a),zc+ccz+r*Math.sin(a)])}
    }
    const v=[],n=[],nn=[0,normalY>=0?1:-1,0];
    for(let i=0;i<pts.length;i++){
      const j=(i+1)%pts.length;
      const tri=normalY>=0?[[pts[i][0],cy,pts[i][1]],[pts[j][0],cy,pts[j][1]],[cx,cy,zc]]:[[pts[j][0],cy,pts[j][1]],[pts[i][0],cy,pts[i][1]],[cx,cy,zc]];
      for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...nn)}
    }
    this.meshes.push(this.upload(v,n,color,alpha,layer));
  }
  flatPolyXZ(pts,cy,color,alpha=1,normalY=1,layer=21){
    if(!pts||pts.length<3)return;
    const cx=pts.reduce((s,p)=>s+p[0],0)/pts.length,cz=pts.reduce((s,p)=>s+p[1],0)/pts.length;
    const v=[],n=[],nn=[0,normalY>=0?1:-1,0];
    for(let i=0;i<pts.length;i++){
      const j=(i+1)%pts.length;
      const tri=normalY>=0?[[pts[i][0],cy,pts[i][1]],[pts[j][0],cy,pts[j][1]],[cx,cy,cz]]:[[pts[j][0],cy,pts[j][1]],[pts[i][0],cy,pts[i][1]],[cx,cy,cz]];
      for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...nn)}
    }
    this.meshes.push(this.upload(v,n,color,alpha,layer));
  }
  flatFaceXY(cx,cy,cz,w,l,r,color,alpha=1,normalZ=1,segments=12,layer=20){
    if(w<=0||l<=0)return;
    r=Math.max(0,Math.min(r,w/2,l/2));
    const pts=[];
    if(r<.05){
      pts.push([cx-w/2,cy-l/2],[cx+w/2,cy-l/2],[cx+w/2,cy+l/2],[cx-w/2,cy+l/2]);
    }else{
      for(const [ccx,ccy,a0] of [[w/2-r,l/2-r,0],[-w/2+r,l/2-r,Math.PI/2],[-w/2+r,-l/2+r,Math.PI],[w/2-r,-l/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cx+ccx+r*Math.cos(a),cy+ccy+r*Math.sin(a)])}
    }
    const v=[],n=[],nn=[0,0,normalZ>=0?1:-1];
    for(let i=0;i<pts.length;i++){
      const j=(i+1)%pts.length;
      const tri=normalZ>=0?[[cx,cy,cz],[pts[i][0],pts[i][1],cz],[pts[j][0],pts[j][1],cz]]:[[cx,cy,cz],[pts[j][0],pts[j][1],cz],[pts[i][0],pts[i][1],cz]];
      for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...nn)}
    }
    this.meshes.push(this.upload(v,n,color,alpha,layer));
  }
  flatFaceYZ(cx,cy,zc,w,h,r,color,alpha=1,normalX=1,segments=12,layer=20){
    if(w<=0||h<=0)return;
    r=Math.max(0,Math.min(r,w/2,h/2));
    const pts=[];
    if(r<.05){
      pts.push([cy-w/2,zc-h/2],[cy+w/2,zc-h/2],[cy+w/2,zc+h/2],[cy-w/2,zc+h/2]);
    }else{
      for(const [ccy,ccz,a0] of [[w/2-r,h/2-r,0],[-w/2+r,h/2-r,Math.PI/2],[-w/2+r,-h/2+r,Math.PI],[w/2-r,-h/2+r,Math.PI*1.5]])for(let i=0;i<=segments;i++){const a=a0+i*Math.PI/2/segments;pts.push([cy+ccy+r*Math.cos(a),zc+ccz+r*Math.sin(a)])}
    }
    const v=[],n=[],nn=[normalX>=0?1:-1,0,0];
    for(let i=0;i<pts.length;i++){
      const j=(i+1)%pts.length;
      const tri=normalX>=0?[[cx,pts[i][0],pts[i][1]],[cx,pts[j][0],pts[j][1]],[cx,cy,zc]]:[[cx,pts[j][0],pts[j][1]],[cx,pts[i][0],pts[i][1]],[cx,cy,zc]];
      for(let k=0;k<3;k++){v.push(...tri[k]);n.push(...nn)}
    }
    this.meshes.push(this.upload(v,n,color,alpha,layer));
  }
  panelHoleShape(h){
    const keyhole=this.isKeyhole(h),circle=!keyhole&&this.isCircleHole(h);
    const x=this.num(h,'x'),z=this.num(h,'z'),w=Math.max(.35,this.num(h,'w',3)),hh=Math.max(.35,this.num(h,'h',w));
    const db9=this.isDb9Hole(h);
    const explicitR=Math.max(0,this.num(h,'corner_r',this.num(h,'radius',0)));
    const rr=circle?Math.min(w,hh)/2:(db9?0:Math.min(w/2,hh/2,explicitR>0?explicitR:Math.min(.8,w/6,hh/6)));
    const recessDepth=Math.max(0,this.num(h,'recess_depth',0));
    const counterboreD=Math.max(0,this.num(h,'counterbore_d',0));
    const countersinkD=Math.max(0,this.num(h,'countersink_d',0));
    const angle=this.num(h,'rotate',this.num(h,'rotation',0))*Math.PI/180;
    return{x,z,w,h:hh,circle,db9,keyhole,rr,recessDepth,counterboreD,countersinkD,angle};
  }
  db9PtsXZ(cx,zc,w,h){
    const top=w*.94,bottom=w*.66;
    return[[cx-top/2,zc+h/2],[cx+top/2,zc+h/2],[cx+bottom/2,zc-h/2],[cx-bottom/2,zc-h/2]];
  }
  segmentedPanelXZ(cx,cy,zc,w,depth,h,r,holes,color,alpha=1){
    const shapes=(holes||[]).map(h=>this.panelHoleShape(h));
    const x0=cx-w/2,x1=cx+w/2,z0=zc-h/2,z1=zc+h/2;
    const xs=[x0,x1],zs=[z0,z1];
    for(const s of shapes){
      const steps=s.circle?24:(s.db9?4:8);
      for(let i=0;i<=steps;i++){
        const t=-1+2*i/steps;
        xs.push(s.x+t*s.w/2);
        zs.push(s.z+t*s.h/2);
      }
    }
    xs.sort((a,b)=>a-b);zs.sort((a,b)=>a-b);
    const insideRounded=(x,z)=>{
      if(r<=.05)return true;
      const ix=Math.max(x0+r,Math.min(x,x1-r)),iz=Math.max(z0+r,Math.min(z,z1-r));
      return Math.hypot(x-ix,z-iz)<=r+.001;
    };
    const insideHole=(x,z)=>shapes.some(s=>{
      if(s.circle){const dx=(x-s.x)/(s.w/2),dz=(z-s.z)/(s.h/2);return dx*dx+dz*dz<=1}
      if(s.db9){const nz=(z-(s.z-s.h/2))/Math.max(.001,s.h);if(nz<0||nz>1)return false;const half=(s.w*.66/2)+(s.w*(.94-.66)/2)*nz;return Math.abs(x-s.x)<=half}
      if(s.keyhole){const big=Math.max(s.w*.45,s.h*.24),small=Math.max(big*.55,Math.min(s.w,s.h)*.22),topZ=s.z+s.h*.25,bottomZ=s.z-s.h*.28,slotW=Math.max(small*.78,s.w*.32);return (((x-s.x)/big)**2+((z-topZ)/big)**2<=1)||(((x-s.x)/small)**2+((z-bottomZ)/small)**2<=1)||(Math.abs(x-s.x)<=slotW/2&&z>=bottomZ&&z<=topZ)}
      let dx=x-s.x,dz=z-s.z;if(Math.abs(s.angle)>1e-8){const ca=Math.cos(s.angle),sa=Math.sin(s.angle),lx=dx*ca+dz*sa,lz=-dx*sa+dz*ca;dx=lx;dz=lz}const rr=s.rr,ax=Math.abs(dx),az=Math.abs(dz);if(ax>s.w/2||az>s.h/2)return false;if(rr<=.05)return true;const qx=Math.max(0,ax-(s.w/2-rr)),qz=Math.max(0,az-(s.h/2-rr));return qx*qx+qz*qz<=rr*rr+.001;
    });
    for(let i=0;i<xs.length-1;i++)for(let j=0;j<zs.length-1;j++){
      const a=xs[i],b=xs[i+1],c=zs[j],d=zs[j+1],mx=(a+b)/2,mz=(c+d)/2;
      if(b-a<.04||d-c<.04)continue;
      if(!insideRounded(mx,mz)||insideHole(mx,mz))continue;
      this.box((a+b)/2,cy,(c+d)/2,b-a,depth,d-c,color,alpha);
    }
  }
  panelHoleWallsXZ(holes,cy,depth,front,color=[.075,.055,.035],alpha=1){
    const y0=cy-depth/2,y1=cy+depth/2;
    const quad=(a,b)=>{const dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz)||1,ny=front?-1:1;const nn=[-dz/len*ny,0,dx/len*ny],v=[],n=[];const q=[[a[0],y0,a[1]],[b[0],y0,b[1]],[b[0],y1,b[1]],[a[0],y1,a[1]]];for(const k of [0,1,2,0,2,3]){v.push(...q[k]);n.push(...nn)}this.meshes.push(this.upload(v,n,color,alpha,22))};
    for(const h of holes||[]){
      const s=this.panelHoleShape(h);let pts=[];
      if(s.db9&&!s.circle)pts=this.db9PtsXZ(s.x,s.z,s.w,s.h);
      else{const seg=s.circle?40:32;for(let i=0;i<seg;i++){const a=2*Math.PI*i/seg;if(s.circle)pts.push([s.x+s.w/2*Math.cos(a),s.z+s.h/2*Math.sin(a)]);else{const ca=Math.cos(a),sa=Math.sin(a),rx=s.w/2,rz=s.h/2,rr=Math.max(.001,s.rr),px=Math.sign(ca)*Math.min(rx-rr,Math.abs(ca)*(rx-rr))+rr*ca,pz=Math.sign(sa)*Math.min(rz-rr,Math.abs(sa)*(rz-rr))+rr*sa;pts.push([s.x+px,s.z+pz])}}}
      if(Math.abs(s.angle)>1e-8&&!s.db9&&!s.keyhole){const ca=Math.cos(s.angle),sa=Math.sin(s.angle);pts=pts.map(p=>{const dx=p[0]-s.x,dz=p[1]-s.z;return[s.x+dx*ca-dz*sa,s.z+dx*sa+dz*ca]})}
      for(let i=0;i<pts.length;i++)quad(pts[i],pts[(i+1)%pts.length]);
      const faceY=front?y0-.018:y1+.018;
      const pocketD=Math.max(s.counterboreD,s.countersinkD);
      if(pocketD>Math.max(s.w,s.h)+.05){const rr=s.circle?pocketD/2:Math.min(1,pocketD/8);this.flatFaceXZ(s.x,faceY,s.z,pocketD,pocketD,rr,[.11,.075,.035],.78,front?-1:1,s.circle?36:10,23)}
    }
  }
  simplePanelHoleMarksXZ(holes,cy,dark=[.025,.02,.016]){
    for(const h of holes||[]){
      const s=this.panelHoleShape(h);
      if(s.db9&&!s.circle){
        const pts=this.db9PtsXZ(s.x,s.z,s.w,s.h);
        this.flatPolyXZ(pts,cy,dark,1,cy<0?-1:1,21);
        if(this.technicalLines)this.outlinePath(pts.map(p=>[p[0],cy+(cy<0?-.012:.012),p[1]]),[.95,.72,.36],1,true,43);
        continue;
      }
      if(s.keyhole){
        const big=Math.max(s.w*.45,s.h*.24),small=Math.max(big*.55,Math.min(s.w,s.h)*.22),slotW=Math.max(small*.78,s.w*.32);
        this.flatFaceXZ(s.x,cy,s.z+s.h*.25,big*2,big*2,big,dark,1,cy<0?-1:1,28,21);
        this.flatFaceXZ(s.x,cy,s.z-s.h*.28,small*2,small*2,small,dark,1,cy<0?-1:1,24,21);
        this.flatFaceXZ(s.x,cy,s.z,slotW,Math.max(.1,s.h*.55),Math.min(.3,slotW/2),dark,1,cy<0?-1:1,6,21);
        continue;
      }
      const rr=s.rr,pts=this.rotatePtsXZ(this.roundedRectPtsXZ(s.x,cy,s.z,s.w,s.h,rr,s.circle?32:8),s.x,s.z,s.angle||0);
      this.flatPolyXZ(pts.map(p=>[p[0],p[2]]),cy,dark,1,cy<0?-1:1,21);
      if(this.technicalLines)this.outlinePath(this.rotatePtsXZ(this.roundedRectPtsXZ(s.x,cy+(cy<0?-.012:.012),s.z,s.w,s.h,rr,s.circle?32:8),s.x,s.z,s.angle||0),[.95,.72,.36],1,true,43);
    }
  }
  // Z160: jedno logiczne okno TFT może przecinać seam dwóch połówek,
  // ale każda połówka pokazuje tylko swój rzeczywisty fragment otworu.
  clipDisplayHoleToZRange(h,z0,z1,yOff=0,zOff=0){
    if(!h||!h._display_module_id)return null;
    const angle=this.num(h,'rotate',this.num(h,'rotation',0));
    if(Math.abs(angle)>1e-9)return null;
    const hh=Math.max(.1,this.num(h,'h',this.num(h,'w',3))),cz=this.num(h,'z');
    const a=Math.max(cz-hh/2,z0),b=Math.min(cz+hh/2,z1);
    if(!(b>a+1e-9))return null;
    return Object.assign({},h,{y:this.num(h,'y')+yOff,z:(a+b)/2+zOff,h:b-a});
  }
  panelHoleMarkersXZ(holes,cy,color=[.03,.045,.055],alpha=.98){
    for(const h of holes||[]){
      const isCircle=this.isCircleHole(h);
      const w=Math.max(.35,this.num(h,'w',3)),hh=Math.max(.35,this.num(h,'h',w));
      const rr=isCircle?Math.min(w,hh)/2:Math.min(.65,w/8,hh/8);
      this.roundedPanelXZ(this.num(h,'x'),cy,this.num(h,'z'),w,.08,hh,rr,color,alpha,16);
    }
  }
  surfaceHoleMarkers(holes,z,color=[.025,.055,.08],alpha=.98){
    for(const h of holes||[]){
      const s=this.panelHoleShape(h);
      const x=this.num(h,'x'),y=this.num(h,'y'),w=Math.max(.4,s.w),hh=Math.max(.4,s.h);
      const rr=s.circle?Math.min(w,hh)/2:Math.min(.7,w/8,hh/8);
      const pts=this.rotatePtsXY(this.roundedRectPtsXY(x,y,z,w,hh,rr,s.circle?32:8),x,y,s.angle||0),v=[],n=[];for(let i=1;i<pts.length-1;i++)for(const q of [pts[0],pts[i],pts[i+1]]){v.push(...q);n.push(0,0,1)}this.meshes.push(this.upload(v,n,color,alpha,21));
      if(this.technicalLines)this.outlinePath(this.rotatePtsXY(this.roundedRectPtsXY(x,y,z+.025,w,hh,rr,s.circle?32:8),x,y,s.angle||0),[.82,.93,1],1,true,43);
    }
  }
  frontBackHoleMarkers(holes,cy,front=true,color=[.018,.022,.026],alpha=1){
    const y=cy+(front?-.018:.018);
    this.simplePanelHoleMarksXZ(holes,y,color);
  }
  sideHoleMarkers(holes,cx,right=true,color=[.018,.022,.026],alpha=1){
    const x=cx+(right?.018:-.018);
    for(const h of holes||[]){
      const s=this.panelHoleShape(h);
      const y=this.num(h,'y'),z=this.num(h,'z'),w=Math.max(.4,s.w),hh=Math.max(.4,s.h);
      const rr=s.circle?Math.min(w,hh)/2:Math.min(.7,w/8,hh/8);
      const pts=this.rotatePtsYZ(this.roundedRectPtsYZ(x,y,z,w,hh,rr,s.circle?32:8),y,z,s.angle||0),v=[],n=[],nx=right?1:-1;for(let i=1;i<pts.length-1;i++){const tri=right?[pts[0],pts[i],pts[i+1]]:[pts[0],pts[i+1],pts[i]];for(const q of tri){v.push(...q);n.push(nx,0,0)}}this.meshes.push(this.upload(v,n,color,alpha,21));
    }
  }
  roundedRim(z,w,l,r,th,color,alpha=1,yOff=0,zOff=0,segments=14,height=.16){
    const h=Math.max(.02,Number(height)||.16), zz=z+zOff+h/2, outerR=Math.max(0,r), innerR=Math.max(0,r-th);
    if(w<=0||l<=0||th<=0)return;
    this.box(0,-l/2+th/2+yOff,zz,w-2*Math.max(0,outerR),th,h,color,alpha);
    this.box(0,l/2-th/2+yOff,zz,w-2*Math.max(0,outerR),th,h,color,alpha);
    this.box(-w/2+th/2,yOff,zz,th,l-2*Math.max(0,outerR),h,color,alpha);
    this.box(w/2-th/2,yOff,zz,th,l-2*Math.max(0,outerR),h,color,alpha);
    if(outerR>.05){
      const corners=[[w/2-outerR,l/2-outerR+yOff,0,Math.PI/2],[-w/2+outerR,l/2-outerR+yOff,Math.PI/2,Math.PI],[-w/2+outerR,-l/2+outerR+yOff,Math.PI,Math.PI*1.5],[w/2-outerR,-l/2+outerR+yOff,Math.PI*1.5,Math.PI*2]];
      for(const c of corners)this.arcWall(c[0],c[1],outerR,Math.max(.05,innerR),c[2],c[3],z+zOff,h,color,alpha,segments);
    }
  }

  panelGeometry(p,side,ctx={}){
    const front=side==='front';
    const W=Number(ctx.W)||this.num(p,'case_w',70),L=Number(ctx.L)||this.num(p,'case_l',90);
    const wf=Number(ctx.wf)||this.num(p,'wall_front',this.num(p,'wall',2));
    const wb=Number(ctx.wb)||this.num(p,'wall_back',this.num(p,'wall',2));
    const mode=String(ctx.mode||'assembly'),explode=Math.max(0,Number(ctx.explode)||0);
    const enabled=this.enabled(p,`${side}_panel_enabled`,false);
    const mount=String(p[`${side}_panel_mount`]||'wpuszczany od przodu').trim().toLowerCase();
    // W1746A5: panel „scalony — udawany” nie jest osobną wkładką.
    // Mini3D nie może więc rysować jego starej płytki, prowadnic ani otworu
    // montażowego — wszystkie te elementy należą już do dokładnej bryły BODY.
    const integrated=mount==='scalony — udawany panel w ścianie'||mount.includes('udawany panel');
    const slide=!integrated&&(mount.includes('wsuw')||mount.includes('slide'));
    const recessed=!integrated&&(mount.includes('wpuszcz')||mount.includes('recess'));
    const panelW=Math.max(.1,this.num(p,`${side}_panel_w`,W-8));
    const panelH=Math.max(.1,this.num(p,`${side}_panel_h`,this.num(p,'case_h',30)*.6));
    const panelX=this.num(p,`${side}_panel_x`,0);
    const panelZ=this.num(p,`${side}_panel_z`,this.num(p,'case_h',30)/2);
    const panelTh=Math.max(.35,this.num(p,`${side}_panel_th`,this.num(p,'panel_th',2)));
    const panelR=Math.max(0,this.num(p,`${side}_panel_r`,this.num(p,'panel_corner_r',2)));
    const wallTh=front?wf:wb;
    const pocketClear=Math.max(0,this.num(p,`${side}_panel_pocket_clearance`,this.num(p,'panel_pocket_clearance',this.num(p,'panel_clearance',.25))));
    const rawPocketW=slide?this.num(p,`${side}_slide_pocket_w`,panelW):panelW;
    const rawPocketH=slide?this.num(p,`${side}_slide_pocket_h`,panelH):panelH;
    const pocketX=slide?this.num(p,`${side}_slide_pocket_x`,panelX):panelX;
    const pocketZ=slide?this.num(p,`${side}_slide_pocket_z`,panelZ):panelZ;
    const pocketW=Math.max(panelW,rawPocketW)+2*pocketClear;
    const pocketH=Math.max(panelH,rawPocketH)+2*pocketClear;
    const sink=Math.max(0,this.num(p,`${side}_panel_recess_sink_extra`,this.num(p,'panel_recess_sink_extra',.15)));
    const recessDepth=Math.max(panelTh,this.num(p,`${side}_panel_recess_depth`,this.num(p,'panel_recess_depth',panelTh)));
    // Jedna definicja pozycji Y dla panelu. Zewnętrzna powierzchnia panelu
    // wpuszczanego jest cofnięta o sink, a panel wsuwany siedzi w osi kieszeni.
    let seatedY;
    if(recessed){
      seatedY=front?(-L/2+sink+panelTh/2):(L/2-sink-panelTh/2);
    }else{
      const seatDepth=Math.min(wallTh,Math.max(panelTh,recessDepth));
      seatedY=front?(-L/2+seatDepth-panelTh/2):(L/2-seatDepth+panelTh/2);
    }
    const explodeOffset=mode==='exploded'?Math.max(8,explode*.42):0;
    const renderY=front?seatedY-explodeOffset:seatedY+explodeOffset;
    const railDepth=Math.max(.6,this.num(p,`${side}_slide_rail_d`,this.num(p,'panel_rail_d',1.6)));
    const railWidth=Math.max(.8,this.num(p,`${side}_slide_rail_w`,this.num(p,'panel_rail_w',2)));
    const railY=front?(-L/2+wallTh+railDepth/2):(L/2-wallTh-railDepth/2);
    const opening={x:pocketX,z:pocketZ,w:pocketW,h:pocketH,type:'rect'};
    // Rzeczywiste luzy montażowe wynikające z tej samej geometrii.
    const clearanceX=Math.max(0,(pocketW-panelW)/2);
    const clearanceZ=Math.max(0,(pocketH-panelH)/2);
    const clearanceDepth=Math.max(0,recessDepth-panelTh);
    const fitMin=Math.min(clearanceX,clearanceZ);
    const fitState=fitMin<0.08?'collision':(fitMin<0.18?'tight':(fitMin<=0.55?'good':'loose'));
    const guideBottomZ=pocketZ-pocketH/2;
    const guideTopZ=pocketZ+pocketH/2;
    return{side,front,enabled,integrated,mount,slide,recessed,panelW,panelH,panelX,panelZ,panelTh,panelR,wallTh,pocketClear,pocketW,pocketH,pocketX,pocketZ,sink,recessDepth,seatedY,renderY,explodeOffset,railDepth,railWidth,railY,opening,clearanceX,clearanceZ,clearanceDepth,fitMin,fitState,guideBottomZ,guideTopZ,holes:this.holesFor(p,[`panel_${side}`])};
  }

  lightpipeInstances(p){
    const src=this.holesSource(p),out=[],seen=new Map();
    for(let i=0;i<src.length;i++){
      const h=src[i];if(!h||h.enabled===false||h.enabled===0||String(h.enabled).toLowerCase()==='false')continue;
      const lp=h.lightpipe_params&&typeof h.lightpipe_params==='object'?h.lightpipe_params:null;
      const role=String(h.group_role||'').toLowerCase(),kind=String(lp&&lp.kind||'').toLowerCase();
      if(role!=='lightpipe_opening'&&kind!=='rounded_rect_lightpipe')continue;
      const key=String(h.group_id||h.preset_instance_id||h._core_id||h._constraint_id||`lp:${i}`),priority=role==='lightpipe_opening'?2:1;
      const old=seen.get(key);if(old&&old.priority>=priority)continue;
      const w=Math.max(.6,this.num(lp||{},'insert_w',8)),hh=Math.max(.6,this.num(lp||{},'insert_h',3)),r=Math.max(0,Math.min(this.num(lp||{},'corner_r',1),w/2-.001,hh/2-.001));
      const item={key,priority,wall:this.partWall(h.wall||h.side||h.target||'lid'),x:this.num(h,'x'),y:this.num(h,'y'),z:this.num(h,'z'),rotate:this.num(h,'rotate',this.num(h,'rotation_deg',this.num(h,'rotation',0))),w,h:hh,r,projection:Math.max(0,this.num(lp||{},'outside_projection',.3)),margin:Math.max(.2,this.num(lp||{},'flange_margin',.8)),flangeTh:Math.max(.2,this.num(lp||{},'flange_th',1)),ledPosition:String(lp&&lp.led_position||'none'),ledType:String(lp&&lp.led_type||'3mm'),ledShape:String(lp&&lp.led_custom_shape||'round'),ledSizeX:Math.max(.4,this.num(lp||{},'led_size_x',3)),ledSizeY:Math.max(.4,this.num(lp||{},'led_size_y',3)),ledClearance:Math.max(0,this.num(lp||{},'led_clearance',.15)),ledPocketDepth:Math.max(0,this.num(lp||{},'led_pocket_depth',.7)),sideLen:Math.max(.8,this.num(lp||{},'side_coupler_len',2)),opticalTongueTh:Math.max(.6,this.num(lp||{},'optical_tongue_th',2.4)),holderEnabled:lp&&lp.holder_enabled===false?false:true,holderFit:this.num(lp||{},'holder_fit_clearance',.1),holderWall:Math.max(.45,this.num(lp||{},'holder_wall',.8)),holderBaseTh:Math.max(.5,this.num(lp||{},'holder_base_th',1)),holderRimH:Math.max(.3,this.num(lp||{},'holder_rim_h',.8))};
      if(!old)out.push(item);else{const idx=out.findIndex(q=>q.key===key);if(idx>=0)out[idx]=item}seen.set(key,item);
    }
    return out;
  }
  drawLightpipes(p,vis,ctx={}){
    if(vis.lightpipe===false)return;
    const items=this.lightpipeInstances(p);if(!items.length)return;
    const W=Number(ctx.W)||this.num(p,'case_w',70),L=Number(ctx.L)||this.num(p,'case_l',90),H=Number(ctx.H)||this.num(p,'case_h',30);
    const wf=Number(ctx.wf)||this.num(p,'wall_front',2),wb=Number(ctx.wb)||this.num(p,'wall_back',2),wl=Number(ctx.wl)||this.num(p,'wall_left',2),wr=Number(ctx.wr)||this.num(p,'wall_right',2),bottom=Number(ctx.bottom)||this.num(p,'bottom',2),roof=Number(ctx.roof)||this.num(p,'lid_th',2);
    const isTwoHalves=!!ctx.isTwoHalves,split=Number(ctx.split)||H*.5,lidDy=Number(ctx.lidDy)||0,lidDz=Number(ctx.lidDz)||0,bodyOnly=!!ctx.bodyOnly,lidOnly=!!ctx.lidOnly;
    const integrated=side=>String(p[`${side}_panel_mount`]||'').toLowerCase().includes('udawany panel');
    const panelTh=Math.max(.2,this.num(p,'panel_th',1.2));
    const color=[.36,.88,1.0],alpha=.72,holderColor=[.035,.035,.04],holderAlpha=.78;
    const draw=item=>{
      const wall=item.wall,side=wall==='panel_front'?'front':(wall==='panel_back'?'back':wall);
      let upper=wall==='lid';
      if(isTwoHalves&&['front','back','left','right'].includes(wall))upper=item.z>=split;
      if(wall==='panel_front'||wall==='panel_back'||wall==='bottom')upper=false;
      if(bodyOnly&&upper)return;if(lidOnly&&!upper)return;
      if((wall==='panel_front'||wall==='panel_back')&&!integrated(side)&&vis.panels===false)return;
      if(upper&&vis.lid===false)return;if(!upper&&vis.body===false&&!(wall.startsWith('panel_')&&vis.panels!==false))return;
      const dy=upper?lidDy:0,dz=upper?lidDz:0,w=item.w,h=item.h,r=item.r,proj=item.projection,m=item.margin,ft=item.flangeTh,fw=w+2*m,fh=h+2*m; const sideMode=['left','right','both_sides'].includes(item.ledPosition),pw=item.ledSizeX+2*item.ledClearance,ph=item.ledSizeY+2*item.ledClearance,tongueTh=sideMode?Math.max(item.opticalTongueTh,ph):item.opticalTongueTh,tongueY=sideMode?Math.max(h,Math.min(pw,h+2)):h,sideLen=item.sideLen,sideLeft=item.ledPosition==='left'||item.ledPosition==='both_sides',sideRight=item.ledPosition==='right'||item.ledPosition==='both_sides',hw=item.holderWall,hb=item.holderBaseTh,hfw=fw+2*hw,hfh=fh+2*hw,socketExtra=Math.max(.4,item.ledPocketDepth)+hw,housingLen=sideLen+socketExtra,housingY=Math.max(tongueY+2*(hw+Math.max(0,item.holderFit)),pw+2*hw),housingZ=Math.max(tongueTh+hw,ph+2*hw);
      let th=panelTh;if(wall==='front')th=wf;else if(wall==='back')th=wb;else if(wall==='left')th=wl;else if(wall==='right')th=wr;else if(wall==='bottom')th=bottom;else if(wall==='lid')th=isTwoHalves?roof:Math.max(.2,this.num(p,'lid_th',roof));else if(wall==='panel_front')th=integrated('front')?wf:panelTh;else if(wall==='panel_back')th=integrated('back')?wb:panelTh;
      if(wall==='front'||wall==='panel_front'){
        const outer=-L/2,inner=outer+th,cy=(outer-proj+inner)/2+dy;if(item.holderEnabled){this.roundedPanelXZ(item.x,inner+ft+hb/2+dy,item.z+dz,hfw,hb,hfh,Math.min(r+m+hw,hfw/2,hfh/2),holderColor,holderAlpha,10);if(sideLeft)this.roundedPanelXZ(item.x-fw/2-housingLen/2,inner+ft+housingZ/2+dy,item.z+dz,housingLen,housingZ,housingY,0,holderColor,holderAlpha,8);if(sideRight)this.roundedPanelXZ(item.x+fw/2+housingLen/2,inner+ft+housingZ/2+dy,item.z+dz,housingLen,housingZ,housingY,0,holderColor,holderAlpha,8);}this.roundedPanelXZ(item.x,cy,item.z+dz,w,th+proj,h,r,color,alpha,12);this.roundedPanelXZ(item.x,inner+ft/2+dy,item.z+dz,fw,ft,fh,Math.min(r+m,fw/2,fh/2),color,alpha,12);if(sideLeft)this.roundedPanelXZ(item.x-fw/2-sideLen/2,inner+ft+tongueTh/2+dy,item.z+dz,sideLen,tongueTh,tongueY,0,color,alpha,8);if(sideRight)this.roundedPanelXZ(item.x+fw/2+sideLen/2,inner+ft+tongueTh/2+dy,item.z+dz,sideLen,tongueTh,tongueY,0,color,alpha,8);
      }else if(wall==='back'||wall==='panel_back'){
        const outer=L/2,inner=outer-th,cy=(inner+outer+proj)/2+dy;if(item.holderEnabled){this.roundedPanelXZ(item.x,inner-ft-hb/2+dy,item.z+dz,hfw,hb,hfh,Math.min(r+m+hw,hfw/2,hfh/2),holderColor,holderAlpha,10);if(sideLeft)this.roundedPanelXZ(item.x-fw/2-housingLen/2,inner-ft-housingZ/2+dy,item.z+dz,housingLen,housingZ,housingY,0,holderColor,holderAlpha,8);if(sideRight)this.roundedPanelXZ(item.x+fw/2+housingLen/2,inner-ft-housingZ/2+dy,item.z+dz,housingLen,housingZ,housingY,0,holderColor,holderAlpha,8);}this.roundedPanelXZ(item.x,cy,item.z+dz,w,th+proj,h,r,color,alpha,12);this.roundedPanelXZ(item.x,inner-ft/2+dy,item.z+dz,fw,ft,fh,Math.min(r+m,fw/2,fh/2),color,alpha,12);if(sideLeft)this.roundedPanelXZ(item.x-fw/2-sideLen/2,inner-ft-tongueTh/2+dy,item.z+dz,sideLen,tongueTh,tongueY,0,color,alpha,8);if(sideRight)this.roundedPanelXZ(item.x+fw/2+sideLen/2,inner-ft-tongueTh/2+dy,item.z+dz,sideLen,tongueTh,tongueY,0,color,alpha,8);
      }else if(wall==='left'){
        const outer=-W/2,inner=outer+th,cx=(outer-proj+inner)/2;if(item.holderEnabled){this.roundedPanelYZ(inner+ft+hb/2,item.y+dy,item.z+dz,hb,hfw,hfh,Math.min(r+m+hw,hfw/2,hfh/2),holderColor,holderAlpha,10);if(sideLeft)this.roundedPanelYZ(inner+ft+housingZ/2,item.y-fw/2-housingLen/2+dy,item.z+dz,housingZ,housingLen,housingY,0,holderColor,holderAlpha,8);if(sideRight)this.roundedPanelYZ(inner+ft+housingZ/2,item.y+fw/2+housingLen/2+dy,item.z+dz,housingZ,housingLen,housingY,0,holderColor,holderAlpha,8);}this.roundedPanelYZ(cx,item.y+dy,item.z+dz,th+proj,w,h,r,color,alpha,12);this.roundedPanelYZ(inner+ft/2,item.y+dy,item.z+dz,ft,fw,fh,Math.min(r+m,fw/2,fh/2),color,alpha,12);if(sideLeft)this.roundedPanelYZ(inner+ft+tongueTh/2,item.y-fw/2-sideLen/2+dy,item.z+dz,tongueTh,sideLen,tongueY,0,color,alpha,8);if(sideRight)this.roundedPanelYZ(inner+ft+tongueTh/2,item.y+fw/2+sideLen/2+dy,item.z+dz,tongueTh,sideLen,tongueY,0,color,alpha,8);
      }else if(wall==='right'){
        const outer=W/2,inner=outer-th,cx=(inner+outer+proj)/2;if(item.holderEnabled){this.roundedPanelYZ(inner-ft-hb/2,item.y+dy,item.z+dz,hb,hfw,hfh,Math.min(r+m+hw,hfw/2,hfh/2),holderColor,holderAlpha,10);if(sideLeft)this.roundedPanelYZ(inner-ft-housingZ/2,item.y-fw/2-housingLen/2+dy,item.z+dz,housingZ,housingLen,housingY,0,holderColor,holderAlpha,8);if(sideRight)this.roundedPanelYZ(inner-ft-housingZ/2,item.y+fw/2+housingLen/2+dy,item.z+dz,housingZ,housingLen,housingY,0,holderColor,holderAlpha,8);}this.roundedPanelYZ(cx,item.y+dy,item.z+dz,th+proj,w,h,r,color,alpha,12);this.roundedPanelYZ(inner-ft/2,item.y+dy,item.z+dz,ft,fw,fh,Math.min(r+m,fw/2,fh/2),color,alpha,12);if(sideLeft)this.roundedPanelYZ(inner-ft-tongueTh/2,item.y-fw/2-sideLen/2+dy,item.z+dz,tongueTh,sideLen,tongueY,0,color,alpha,8);if(sideRight)this.roundedPanelYZ(inner-ft-tongueTh/2,item.y+fw/2+sideLen/2+dy,item.z+dz,tongueTh,sideLen,tongueY,0,color,alpha,8);
      }else if(wall==='lid'){
        const outer=H+lidDz,inner=H-th+lidDz;if(item.holderEnabled){this.roundedSlab(item.x,item.y+lidDy,inner-ft-hb,hfw,hfh,hb,Math.min(r+m+hw,hfw/2,hfh/2),holderColor,holderAlpha,10);if(sideLeft)this.roundedSlab(item.x-fw/2-housingLen/2,item.y+lidDy,inner-ft-housingZ,housingLen,housingY,housingZ,0,holderColor,holderAlpha,8);if(sideRight)this.roundedSlab(item.x+fw/2+housingLen/2,item.y+lidDy,inner-ft-housingZ,housingLen,housingY,housingZ,0,holderColor,holderAlpha,8);}this.roundedSlab(item.x,item.y+lidDy,inner,w,h,th+proj,r,color,alpha,12);this.roundedSlab(item.x,item.y+lidDy,inner-ft,fw,fh,ft,Math.min(r+m,fw/2,fh/2),color,alpha,12);if(sideLeft)this.roundedSlab(item.x-fw/2-sideLen/2,item.y+lidDy,inner-ft-tongueTh,sideLen,tongueY,tongueTh,0,color,alpha,8);if(sideRight)this.roundedSlab(item.x+fw/2+sideLen/2,item.y+lidDy,inner-ft-tongueTh,sideLen,tongueY,tongueTh,0,color,alpha,8);
      }else if(wall==='bottom'){
        const outer=0,inner=bottom;if(item.holderEnabled){this.roundedSlab(item.x,item.y,inner+ft,hfw,hfh,hb,Math.min(r+m+hw,hfw/2,hfh/2),holderColor,holderAlpha,10);if(sideLeft)this.roundedSlab(item.x-fw/2-housingLen/2,item.y,inner+ft,housingLen,housingY,housingZ,0,holderColor,holderAlpha,8);if(sideRight)this.roundedSlab(item.x+fw/2+housingLen/2,item.y,inner+ft,housingLen,housingY,housingZ,0,holderColor,holderAlpha,8);}this.roundedSlab(item.x,item.y,-proj,w,h,bottom+proj,r,color,alpha,12);this.roundedSlab(item.x,item.y,inner,fw,fh,ft,Math.min(r+m,fw/2,fh/2),color,alpha,12);if(sideLeft)this.roundedSlab(item.x-fw/2-sideLen/2,item.y,inner+ft,sideLen,tongueY,tongueTh,0,color,alpha,8);if(sideRight)this.roundedSlab(item.x+fw/2+sideLen/2,item.y,inner+ft,sideLen,tongueY,tongueTh,0,color,alpha,8);
      }
    };
    this.withGeometryCategory('lightpipe',()=>items.forEach(draw));
  }

  rebuild(p,vis={}){
    // R7.8h: CPU-owy payload pozostaje dostępny do odbudowy zasobów GPU po
    // webglcontextrestored. Nie współdzielimy kontekstu między canvasami.
    this._lastProjectData=p;this._lastVisibility=vis;
    if(this.contextLost||(this.gl&&typeof this.gl.isContextLost==='function'&&this.gl.isContextLost()))return;
    // Każdy pełny rebuild kończy ewentualny lekki offset drag.
    this.clearCategoryPreviewOffsets(false);
    // Identyczny projekt i identyczny preset nie wymagają ponownego tworzenia
    // tysięcy buforów WebGL. To szczególnie ważne po pageshow i przy zmianach UI,
    // które nie wpływają na geometrię.
    const signature=JSON.stringify([p,vis]);
    if(signature===this.lastBuildSignature){
      this.overlay.style.display='none';
      this.updateInfo();
      this.draw();
      return;
    }
    this.lastBuildSignature=signature;
    const buildStarted=performance.now();
    const rid=++this.rebuildId;this.clear();
    const shapeRaw=String(p.case_shape||p.shape||'').trim().toLowerCase();
    const isRoundCase=shapeRaw.includes('okr')||shapeRaw.includes('round')||shapeRaw.includes('circle');
    const roundD=Math.max(10,this.num(p,'round_d',this.num(p,'case_w',70)));
    const W=isRoundCase?roundD:this.num(p,'case_w',70),L=isRoundCase?roundD:this.num(p,'case_l',90),H=this.num(p,'case_h',30),wf=this.num(p,'wall_front',this.num(p,'round_wall',this.num(p,'wall',2))),wb=this.num(p,'wall_back',this.num(p,'round_wall',this.num(p,'wall',2))),wl=this.num(p,'wall_left',this.num(p,'round_wall',this.num(p,'wall',2))),wr=this.num(p,'wall_right',this.num(p,'round_wall',this.num(p,'wall',2))),bottom=this.num(p,'bottom',2),roof=this.num(p,'shell_upper_top_th',this.num(p,'lid_th',2));
    const constructionRaw=String(p.shell_construction_mode||p.construction_mode||'').trim().toLowerCase();
    const isTwoHalves=constructionRaw.includes('2 połówki')||constructionRaw.includes('2 polowki')||constructionRaw.includes('two halves');
    let split=isTwoHalves?this.num(p,'shell_split_z',H*.6):H;
    if(isTwoHalves&&(split<=bottom+.1||split>=H-roof-.1))split=H*.6;
    const mode=vis.mode||'assembly', cleanMode=mode==='clean', explode=Math.max(0,Number(vis.explode)||0), bodyOnly=mode==='body',lidOnly=mode==='lid',fitCheck=mode==='fitcheck';
    const technicalInterior=(mode==='interior'||mode==='cutaway'||fitCheck);
    this.technicalLines=(mode==='fitcheck'||mode==='interior'||mode==='cutaway');
    if(this.lastViewMode!==mode){this.lastViewMode=mode;if(this.viewLock){this.applyViewAngles(this.viewLock)}else if(bodyOnly){this.rotX=0.72;this.rotY=-0.72}else if(lidOnly){this.rotX=-0.72;this.rotY=-0.72}else if(mode==='cutaway'){this.rotX=0.78;this.rotY=-0.92}else if(fitCheck){this.rotX=0.68;this.rotY=-0.82}else if(cleanMode){this.rotX=0.58;this.rotY=-0.68}else{this.rotX=0.62;this.rotY=-0.72}this.boundsInitialized=false;}
    this.fastTiltingTftBadge='';
    this.referencePartsBadge=[];
    const exactParts=Array.isArray(vis.exactParts)?vis.exactParts.map(v=>String(v||'')).filter(Boolean):[String(vis.exactPart||'')].filter(Boolean);
    const exactPartSet=new Set(exactParts);
    const bodyOn=vis.body!==false&&!lidOnly&&!exactPartSet.has('body'),lidOn=vis.lid!==false&&!bodyOnly&&!exactPartSet.has('lid');
    // FIX278W1720F: okrągłe BODY/PCB/LID wymagają większego rozdzielenia.
    // Małe przesunięcie z wersji prostokątnej powodowało, że duży dysk LID
    // zasłaniał pozostałe elementy w widoku rozstrzelonym.
    const lidDz=mode==='exploded'?(isRoundCase?explode*1.35:explode):0;
    const lidDy=mode==='exploded'?(isRoundCase?explode*1.05:explode*.34):0;
    const roundPcbDy=mode==='exploded'&&isRoundCase?explode*.46:0;
    const roundPcbDz=mode==='exploded'&&isRoundCase?explode*.42:0;
    // FIX278W1740B: widoki *_inside korzystają nadal ze stabilnego trybu
    // 'interior' (kamera i elementy wewnętrzne), ale bryły BODY/LID pozostają
    // pełne i nieprzezroczyste. Przezroczystość była myląca i wyglądała jak
    // diagnostyczny szkielet zamiast rzeczywistej części oglądanej od środka.
    const alphaShell=1;
    const alphaLid=cleanMode ? 1 : (fitCheck ? .36 : 1);
    const R=isRoundCase?W/2:Math.max(0,Math.min(this.num(p,'corner_r',5),W/2-0.2,L/2-0.2)), bodyColor=[.14,.42,.72],lidColor=[.2,.52,.82];
    const frontProjectHoles=this.holesFor(p,['front']),backProjectHoles=this.holesFor(p,['back']),leftProjectHoles=this.holesFor(p,['left']),rightProjectHoles=this.holesFor(p,['right']);
    const frontHoles=[...frontProjectHoles],backHoles=[...backProjectHoles],leftHoles=[...leftProjectHoles],rightHoles=[...rightProjectHoles];
    // A42: rekordy meta EDGE ARMOR nie są zwykłymi otworami. FAST WebGL
    // rysuje je parametrycznie, żeby łuk rounded corner był ciągły.
    const edgeArmorConfigs=this.holesSource(p).filter(h=>h&&h.edge_armor_config&&h.enabled!==false&&h.enabled!==0&&String(h.enabled).toLowerCase()!=='false');
    const edgeBodyCfg=edgeArmorConfigs.find(h=>String(h.edge_armor_scope||'').toLowerCase()==='body')||null;
    const edgeLidCfg=edgeArmorConfigs.find(h=>String(h.edge_armor_scope||'').toLowerCase()==='lid')||null;
    // A43: jedna konfiguracja meta opisuje poziome seam'y dookoła całego BODY.
    const panelSeamCfg=this.holesSource(p).find(h=>h&&h.panel_seam_config&&h.enabled!==false&&h.enabled!==0&&String(h.enabled).toLowerCase()!=='false')||null;

    // Panele są wkładkami zastępującymi fragment ściany, a nie nakładkami
    // zawieszonymi przed pełną ścianą. Najpierw wycinamy w FRONT/BACK
    // rzeczywiste okno montażowe z luzem kieszeni, a dopiero potem osadzamy panel.
    const panelCtx={W,L,H,wf,wb,mode,explode};
    const frontPanel=this.panelGeometry(p,'front',panelCtx);
    const backPanel=this.panelGeometry(p,'back',panelCtx);
    // W1746A5: tylko prawdziwy, osobny panel zastępuje fragment ściany.
    // Panel scalony jest samą ścianą BODY, więc jego dawne okno montażowe
    // nie może zostać w lekkim WebGL jako wielka dziura. Otwory panelu
    // przelotowego nadal trafiają do uproszczonej ściany, żeby FAST preview
    // nie kłamał przed pojawieniem się dokładnego STL.
    if(frontPanel.enabled&&!frontPanel.integrated)frontHoles.push(frontPanel.opening);
    if(backPanel.enabled&&!backPanel.integrated)backHoles.push(backPanel.opening);
    if(frontPanel.enabled&&frontPanel.integrated){
      const cuts=this.cutHoles(frontPanel.holes);
      frontHoles.push(...cuts);
      frontProjectHoles.push(...frontPanel.holes);
    }
    if(backPanel.enabled&&backPanel.integrated){
      const cuts=this.cutHoles(backPanel.holes);
      backHoles.push(...cuts);
      backProjectHoles.push(...backPanel.holes);
    }

    const lidHoles=this.holesFor(p,['lid']);
    if(p.lid_display_enabled){lidHoles.push({_tftOpening:!!p._web_display_workspace&&p.lid_mode==='tilting_tft',x:this.num(p,'lid_display_x'),y:this.num(p,'lid_display_y'),w:this.num(p,'lid_display_window_w',38),h:this.num(p,'lid_display_window_h',50),type:'rounded'})}
    // Z100: master OFF nie może kasować informacji projektowej z podglądu.
    // Referencje są tylko wizualne — otwory i geometria produkcyjna nadal
    // zależą wyłącznie od rzeczywistych flag enabled.
    const pcbState=this.pcbReferenceState(p),pcbEnabled=pcbState.enabled,pcbConfigured=pcbState.configured;
    const lipoState=this.lipoReferenceState(p),lipoEnabled=lipoState.enabled,lipoConfigured=lipoState.configured;
    const hatchState=this.lipoHatchReferenceState(p,lipoState),lipoHatchEnabled=hatchState.enabled,lipoHatchConfigured=hatchState.configured;
    const lipoPocketEnabled=lipoEnabled&&this.enabled(p,'battery_lipo_pocket_enabled',this.enabled(p,'lipo_pocket_enabled',false));
    const lipoX=this.num(p,'battery_lipo_x',this.num(p,'lipo_x')),lipoY=this.num(p,'battery_lipo_y',this.num(p,'lipo_y')),lipoW=this.num(p,'battery_lipo_w',this.num(p,'lipo_w',35)),lipoL=this.num(p,'battery_lipo_l',this.num(p,'lipo_l',45)),lipoH=this.num(p,'battery_lipo_h',this.num(p,'lipo_h',7));
    const bottomProjectHoles=this.holesFor(p,['bottom']);
    const bottomHoles=[...bottomProjectHoles];if(lipoEnabled&&lipoHatchEnabled)bottomHoles.push({x:lipoX,y:lipoY,w:lipoW+this.num(p,'battery_lipo_clearance',this.num(p,'lipo_clearance',.6))*2,h:lipoL+this.num(p,'battery_lipo_clearance',this.num(p,'lipo_clearance',.6))*2});

    // FIX278W1720L: wspólne pozycje otworów montażowych LID/BOTTOM.
    // Dla obudowy okrągłej pozycje wynikają z okręgu słupków. Dla prostokątnej
    // używamy rzeczywistych współrzędnych otworów LID i słupków BODY.
    const mountHoleD=Math.max(.5,this.num(p,'screw_hole_d',this.num(p,'body_post_hole_d',2.8)));
    const roundMountPoints=()=>{
      let count=Math.round(this.num(p,'round_post_count',4));
      if(![3,4,6].includes(count))count=4;
      const postD=Math.max(.5,this.num(p,'body_post_d',this.num(p,'post_d',5)));
      const wall=Math.max(.2,this.num(p,'round_wall',Math.max(wf,wb,wl,wr)));
      const requested=Math.max(0,this.num(p,'round_post_circle_d',Math.max(10,W-22)));
      const safe=Math.max(0,W-2*(wall+postD/2+.8));
      const circleD=Math.min(requested,safe),startDeg=count===4?45:0,pts=[];
      for(let i=0;i<count;i++){
        if(count===4){const q=['fr','br','bl','fl'][i];if(p['post_enabled_'+q]===false)continue}
        const a=(startDeg+i*360/count)*Math.PI/180;
        pts.push({x:Math.cos(a)*circleD/2,y:Math.sin(a)*circleD/2,w:mountHoleD,h:mountHoleD,type:'circle'});
      }
      return pts;
    };
    const rectLidMountPoints=()=>{
      const defaults={fl:[-W/2+Math.max(wl,6),-L/2+Math.max(wf,6)],fr:[W/2-Math.max(wr,6),-L/2+Math.max(wf,6)],bl:[-W/2+Math.max(wl,6),L/2-Math.max(wb,6)],br:[W/2-Math.max(wr,6),L/2-Math.max(wb,6)]};
      const pts=[];
      for(const q of ['fl','fr','bl','br']){
        if(p['post_enabled_'+q]===false)continue;
        const d=defaults[q];
        pts.push({x:this.num(p,'lid_hole_'+q+'_x',d[0]),y:this.num(p,'lid_hole_'+q+'_y',d[1]),w:mountHoleD,h:mountHoleD,type:'circle'});
      }
      return pts;
    };
    const rectBottomMountPoints=()=>{
      const defaults={fl:[-W/2+Math.max(wl,6),-L/2+Math.max(wf,6)],fr:[W/2-Math.max(wr,6),-L/2+Math.max(wf,6)],bl:[-W/2+Math.max(wl,6),L/2-Math.max(wb,6)],br:[W/2-Math.max(wr,6),L/2-Math.max(wb,6)]};
      const pts=[];
      for(const q of ['fl','fr','bl','br']){
        if(p['post_enabled_'+q]===false)continue;
        const d=defaults[q];
        pts.push({x:this.num(p,'post_'+q+'_x',d[0]),y:this.num(p,'post_'+q+'_y',d[1]),w:mountHoleD,h:mountHoleD,type:'circle'});
      }
      return pts;
    };
    const rectLidPostPoints=()=>{
      const defaults={fl:[-W/2+Math.max(wl,6),-L/2+Math.max(wf,6)],fr:[W/2-Math.max(wr,6),-L/2+Math.max(wf,6)],bl:[-W/2+Math.max(wl,6),L/2-Math.max(wb,6)],br:[W/2-Math.max(wr,6),L/2-Math.max(wb,6)]};
      const pts=[];
      for(const q of ['fl','fr','bl','br']){
        if(p['post_enabled_'+q]===false)continue;
        const d=defaults[q];
        pts.push({x:this.num(p,'lid_post_'+q+'_x',d[0]),y:this.num(p,'lid_post_'+q+'_y',d[1])});
      }
      return pts;
    };
    const lidMountPoints=isRoundCase?roundMountPoints():rectLidMountPoints();
    const lidPostPoints=isRoundCase?[]:rectLidPostPoints();
    const bottomMountPoints=isRoundCase?roundMountPoints():rectBottomMountPoints();
    const showLidMountHoles=this.enabled(p,'lid_mount_holes',true);
    const showLidPosts=this.enabled(p,'lid_posts',false),showLidSnaps=this.enabled(p,'lid_snaps',false);
    const showBodySnapReceivers=this.enabled(p,'body_snap_receivers',false);
    const showBottomMountHoles=this.enabled(p,'body_posts',false);
    if(showLidMountHoles)lidHoles.push(...lidMountPoints);
    if(showBottomMountHoles)bottomHoles.push(...bottomMountPoints);

    // R9.2A2: szybki WebGL musi pokazywać drugą połowę klasycznego
    // zatrzasku: cztery gniazda wycinane w górnej części ścian BODY.
    // Dokładny SCAD robi to przez body_snap_receiver_cuts(); tutaj dodajemy
    // równoważne prostokątne cut-outy do tessellacji ścian FAST.
    if(showBodySnapReceivers&&!isRoundCase){
      const sw=Math.max(.5,this.num(p,'lid_snap_w',8));
      const sd=Math.max(.2,this.num(p,'lid_snap_d',1.2));
      const sh=Math.max(.2,this.num(p,'lid_snap_h',2));
      const clr=Math.max(0,this.num(p,'body_snap_clearance',.2));
      // R9.2A3: zostaw mocny mostek BODY nad gniazdem zamiast wycinać je
      // praktycznie do samej górnej krawędzi ściany.
      const cutW=sw+2*clr,cutH=sh+2*clr+.2,snapBridge=Math.max(1.2,sh/2+.2),cutZ=H-snapBridge-cutH/2;
      const mk=(axis)=>axis==='x'?{x:0,z:cutZ,w:cutW,h:cutH,type:'rect',feature_mode:'cut'}:{y:0,z:cutZ,w:cutW,h:cutH,type:'rect',feature_mode:'cut'};
      frontHoles.push(mk('x'));
      backHoles.push(mk('x'));
      leftHoles.push(mk('y'));
      rightHoles.push(mk('y'));
    }
    const holesInZ=(holes,z0,z1,yOff=0,zOff=0)=>this.cutHoles(holes).flatMap(h=>{
      if(h._display_module_id){const clipped=this.clipDisplayHoleToZRange(h,z0,z1,yOff,zOff);if(clipped)return[clipped];}
      const a=this.num(h,'rotate',this.num(h,'rotation',0))*Math.PI/180,w=Math.max(.1,this.num(h,'w',3)),hh=Math.max(.1,this.num(h,'h',h.h||w)),vh=(Math.abs(Math.sin(a))*w+Math.abs(Math.cos(a))*hh)/2,z=this.num(h,'z');
      return z+vh>z0&&z-vh<z1?[Object.assign({},h,{y:this.num(h,'y')+yOff,z:this.num(h,'z')+zOff})]:[];
    });
    const shellSection=(z0,h,col,alpha,yOff=0,zOff=0)=>{if(h<=0)return;const sw=Math.max(.1,W-2*R),sl=Math.max(.1,L-2*R),cut=mode==='cutaway';
      if(isRoundCase){
        const wall=Math.max(.2,this.num(p,'round_wall',Math.max(wf,wb,wl,wr)));
        const outer=W/2,inner=Math.max(.1,outer-wall);
        const a0=cut?Math.PI/2:0,a1=cut?Math.PI*2:Math.PI*2;
        this.arcWall(0,yOff,outer,inner,a0,a1,z0+zOff,h,col,alpha,48);
        return;
      }
      // FIX278W1715C: wycinaj tylko tę część otworu/panelu, która rzeczywiście
      // przecina aktualną połówkę. W trybie exploded otwory LID muszą dostać
      // ten sam offset co górna połówka, inaczej panel przecinający linię
      // podziału wycina tylko BODY, a nie wycina LID.
      const sectionFrontHoles=holesInZ(frontHoles,z0,z0+h,yOff,zOff);
      const sectionBackHoles=holesInZ(backHoles,z0,z0+h,yOff,zOff);
      const sectionLeftHoles=holesInZ(leftHoles,z0,z0+h,yOff,zOff);
      const sectionRightHoles=holesInZ(rightHoles,z0,z0+h,yOff,zOff);
      if(!cut)this.segmentedXZ(0,-L/2+wf/2+yOff,z0+zOff,sw,wf,h,sectionFrontHoles,col,alpha);
      this.segmentedXZ(0,L/2-wb/2+yOff,z0+zOff,sw,wb,h,sectionBackHoles,col,alpha);
      this.segmentedYZ(-W/2+wl/2,yOff,z0+zOff,wl,sl,h,sectionLeftHoles,col,alpha);
      if(!cut)this.segmentedYZ(W/2-wr/2,yOff,z0+zOff,wr,sl,h,sectionRightHoles,col,alpha);
      if(R>.05){let corners=[[W/2-R,L/2-R+yOff,0,Math.PI/2,Math.max(wr,wb),'back_right'],[-W/2+R,L/2-R+yOff,Math.PI/2,Math.PI,Math.max(wl,wb),'back_left'],[-W/2+R,-L/2+R+yOff,Math.PI,Math.PI*1.5,Math.max(wl,wf),'front_left'],[W/2-R,-L/2+R+yOff,Math.PI*1.5,Math.PI*2,Math.max(wr,wf),'front_right']];if(cut)corners=[corners[1]];for(const c of corners){const wraps=this.cornerWrapsFor(p,c[5]);this.segmentedCornerArc(c[0],c[1],R,Math.max(.1,R-c[4]),c[2],c[3],z0+zOff,h,wraps,col,alpha)}}
    };
    const edgeEven=(lo,hi,pitch,guard)=>{lo=Number(lo)||0;hi=Number(hi)||0;pitch=Math.max(.1,Number(pitch)||16);guard=Math.max(0,Number(guard)||0);let a=lo+guard,b=hi-guard;if(b<a)return[];const span=b-a;if(span<1e-6)return[(a+b)/2];const n=Math.max(1,Math.round(span/pitch));if(n===1)return[(a+b)/2];const step=span/n,out=[];for(let i=0;i<=n;i++)out.push(a+i*step);return out};
    const edgeRivet=(cx,cy,cz,ang,cfg)=>{const profile=String(cfg.edge_armor_rivet_profile||'DOME').toUpperCase(),d=Math.max(.5,this.num(cfg,'edge_armor_rivet_d',2.6)),r=d/2,total=Math.max(.1,this.num(cfg,'edge_armor_rivet_height',.8)),head=Math.max(0,Math.min(total,this.num(cfg,'edge_armor_rivet_head_height',.62))),base=Math.max(0,total-head),col=[.42,.46,.49],embed=Math.min(.06,total*.1),ux=Math.cos(ang),uy=Math.sin(ang);let off=-embed;if(base>.005){this.radialFrustum(cx+ux*off,cy+uy*off,cz,ang,r,r,base+embed,col,1,18);off+=base}if(profile==='DOME'){const h1=head*.32,h2=head*.36,h3=Math.max(.005,head-h1-h2);this.radialFrustum(cx+ux*off,cy+uy*off,cz,ang,r,r*.96,h1,col,1,18);off+=h1;this.radialFrustum(cx+ux*off,cy+uy*off,cz,ang,r*.96,r*.72,h2,col,1,18);off+=h2;this.radialFrustum(cx+ux*off,cy+uy*off,cz,ang,r*.72,r*.18,h3,col,1,18)}else if(profile==='COUNTERSUNK'){this.radialFrustum(cx+ux*off,cy+uy*off,cz,ang,r,r*.52,Math.max(head,.02),col,1,18)}else if(head>.005)this.radialFrustum(cx+ux*off,cy+uy*off,cz,ang,r,r,head,col,1,18)};
    const drawEdgeBody=(cfg,zMin=0,zMax=H,yOff=0,zOff=0)=>{if(!cfg||isRoundCase||R<.05)return;const aw=Math.max(.8,this.num(cfg,'edge_armor_width',5)),dep=Math.max(.12,this.num(cfg,'edge_armor_depth',.7)),style=String(cfg.edge_armor_style||'INDUSTRIAL').toUpperCase(),rv=cfg.edge_armor_rivets!==false,rd=Math.max(1,this.num(cfg,'edge_armor_rivet_d',2.6)),pitch=Math.max(5,this.num(cfg,'edge_armor_rivet_pitch',16)),col=style==='CLEAN'?[.39,.47,.54]:(style==='CRATE HEAVY'?[.29,.33,.37]:[.34,.40,.45]);const specs={front_left:[-W/2+R,-L/2+R,-1,-1,Math.PI*1.25],front_right:[W/2-R,-L/2+R,1,-1,Math.PI*1.75],back_left:[-W/2+R,L/2-R,-1,1,Math.PI*.75],back_right:[W/2-R,L/2-R,1,1,Math.PI*.25]},segMap=cfg.edge_armor_segments||{};for(const [name,sp] of Object.entries(specs)){const [cx0,cy0,sx,sy,amid]=sp,cx=cx0,cy=cy0+yOff,rows=Array.isArray(segMap[name])&&segMap[name].length?segMap[name]:[[0,H]];for(const rr of rows){const raw0=Number(rr[0])||0,raw1=Number(rr[1])||0,z0=Math.max(raw0,zMin),z1=Math.min(raw1,zMax),hh=z1-z0;if(hh<=.05)continue;let a0=0,a1=0;if(name==='front_left'){a0=Math.PI;a1=Math.PI*1.5}else if(name==='front_right'){a0=Math.PI*1.5;a1=Math.PI*2}else if(name==='back_left'){a0=Math.PI/2;a1=Math.PI}else{a0=0;a1=Math.PI/2}this.arcWall(cx,cy,R+dep,Math.max(.05,R-.02),a0,a1,z0+zOff,hh,col,.98,18);const wx=cx+(-sx)*aw/2,wy=cy+(-sy)*aw/2;if(sy<0)this.box(wx,-L/2-dep/2+.03+yOff,(z0+z1)/2+zOff,aw,dep+.06,hh,col,.98);else this.box(wx,L/2+dep/2-.03+yOff,(z0+z1)/2+zOff,aw,dep+.06,hh,col,.98);if(sx<0)this.box(-W/2-dep/2+.03,wy,(z0+z1)/2+zOff,dep+.06,aw,hh,col,.98);else this.box(W/2+dep/2-.03,wy,(z0+z1)/2+zOff,dep+.06,aw,hh,col,.98);if(rv){const zs=edgeEven(z0,z1,pitch,Math.max(rd*1.45,3.2)),angs=style==='CRATE HEAVY'?[amid-.314159,amid+.314159]:[amid];for(const aa of angs){const radial=R+dep-Math.min(.06,dep*.15),px=cx+Math.cos(aa)*radial,py=cy+Math.sin(aa)*radial;for(const zz of zs)edgeRivet(px,py,zz+zOff,aa,cfg)}}}}};
    const seamRivet=(cx,cy,cz,ang,cfg)=>{
      const q=Object.assign({},cfg,{
        edge_armor_rivet_profile:cfg.panel_seam_rivet_profile||'DOME',
        edge_armor_rivet_d:this.num(cfg,'panel_seam_rivet_d',2.6),
        edge_armor_rivet_height:this.num(cfg,'panel_seam_rivet_height',.82),
        edge_armor_rivet_head_height:this.num(cfg,'panel_seam_rivet_head_height',.64)
      });
      edgeRivet(cx,cy,cz,ang,q);
    };
    const drawPanelSeams=(cfg,zMin=0,zMax=H,yOff=0,zOff=0)=>{
      if(!cfg||isRoundCase)return;
      const levels=Array.isArray(cfg.panel_seam_levels)&&cfg.panel_seam_levels.length?cfg.panel_seam_levels:[this.num(cfg,'panel_seam_center_z',H/2)];
      const sh=Math.max(.2,this.num(cfg,'panel_seam_height',.9));
      const dep=Math.max(.05,this.num(cfg,'panel_seam_depth',.45));
      const mode=String(cfg.panel_seam_mode||'recess').toLowerCase();
      const col=mode==='raised'?[.42,.48,.53]:[.18,.22,.25];
      const alpha=mode==='raised'?.98:.92;
      const ko=Array.isArray(cfg.panel_seam_keepouts)?cfg.panel_seam_keepouts:[];
      const relevant=(k,zc)=>{
        const kz0=Number(k.z0),kz1=Number(k.z1);
        return !(Number.isFinite(kz0)&&Number.isFinite(kz1)&&(kz1<zc-sh/2||kz0>zc+sh/2));
      };
      const allowed=(wall,lo,hi,zc)=>{
        const cuts=[];
        for(const k of ko){
          if(String(k.wall||'').toLowerCase()!==wall||!relevant(k,zc))continue;
          const a=Number(k.a)||0,w=Math.max(0,Number(k.w)||0);
          cuts.push([a-w/2,a+w/2]);
        }
        cuts.sort((a,b)=>a[0]-b[0]);
        const out=[];let cur=lo;
        for(const c of cuts){
          const a=Math.max(lo,c[0]),b=Math.min(hi,c[1]);
          if(b<=a)continue;
          if(a>cur+.03)out.push([cur,a]);
          cur=Math.max(cur,b);
        }
        if(cur<hi-.03)out.push([cur,hi]);
        return out;
      };
      const blockedAt=(wall,a,zc)=>ko.some(k=>String(k.wall||'').toLowerCase()===wall&&relevant(k,zc)&&Math.abs(a-(Number(k.a)||0))<=(Number(k.w)||0)/2);
      const cornerBlocked=(name,zc)=>{
        const m={
          front_left:[['front',-W/2+R],['left',-L/2+R]],
          front_right:[['front',W/2-R],['right',-L/2+R]],
          back_left:[['back',-W/2+R],['left',L/2-R]],
          back_right:[['back',W/2-R],['right',L/2-R]]
        };
        return (m[name]||[]).some(q=>blockedAt(q[0],q[1],zc));
      };
      for(const rawZ of levels){
        const zc=Number(rawZ);
        if(!Number.isFinite(zc)||zc+sh/2<zMin||zc-sh/2>zMax)continue;
        const clip0=Math.max(zc-sh/2,zMin),clip1=Math.min(zc+sh/2,zMax),hh=clip1-clip0;
        if(hh<=.01)continue;
        const zz=(clip0+clip1)/2+zOff,od=mode==='raised'?dep:.06;
        for(const [a,b] of allowed('front',-W/2+R,W/2-R,zc))this.box((a+b)/2,-L/2-od/2+.02+yOff,zz,b-a,od+.04,hh,col,alpha);
        for(const [a,b] of allowed('back',-W/2+R,W/2-R,zc))this.box((a+b)/2,L/2+od/2-.02+yOff,zz,b-a,od+.04,hh,col,alpha);
        for(const [a,b] of allowed('left',-L/2+R,L/2-R,zc))this.box(-W/2-od/2+.02,(a+b)/2+yOff,zz,od+.04,b-a,hh,col,alpha);
        for(const [a,b] of allowed('right',-L/2+R,L/2-R,zc))this.box(W/2+od/2-.02,(a+b)/2+yOff,zz,od+.04,b-a,hh,col,alpha);
        if(R>.05){
          const outer=R+(mode==='raised'?dep:.035),inner=Math.max(.05,R-(mode==='raised'?.02:.035));
          const cs=[
            ['back_right',W/2-R,L/2-R+yOff,0,Math.PI/2],
            ['back_left',-W/2+R,L/2-R+yOff,Math.PI/2,Math.PI],
            ['front_left',-W/2+R,-L/2+R+yOff,Math.PI,Math.PI*1.5],
            ['front_right',W/2-R,-L/2+R+yOff,Math.PI*1.5,Math.PI*2]
          ];
          for(const c of cs)if(!cornerBlocked(c[0],zc))this.arcWall(c[1],c[2],outer,inner,c[3],c[4],clip0+zOff,hh,col,alpha,14);
        }
        if(cfg.panel_seam_rivets&&zc>=zMin-1e-6&&zc<=zMax+1e-6){
          const rd=Math.max(1,this.num(cfg,'panel_seam_rivet_d',2.6));
          const pitch=Math.max(5,this.num(cfg,'panel_seam_rivet_pitch',17));
          const guard=Math.max(3,rd*1.35),off=mode==='raised'?dep:.02;
          for(const x of edgeEven(-W/2+R,W/2-R,pitch,guard)){
            if(!blockedAt('front',x,zc))seamRivet(x,-L/2-off+.02+yOff,zz,-Math.PI/2,cfg);
            if(!blockedAt('back',x,zc))seamRivet(x,L/2+off-.02+yOff,zz,Math.PI/2,cfg);
          }
          for(const y of edgeEven(-L/2+R,L/2-R,pitch,guard)){
            if(!blockedAt('left',y,zc))seamRivet(-W/2-off+.02,y+yOff,zz,Math.PI,cfg);
            if(!blockedAt('right',y,zc))seamRivet(W/2+off-.02,y+yOff,zz,0,cfg);
          }
          if(R>.05){
            const rr=R+off-.02;
            const cs=[
              ['front_left',-W/2+R,-L/2+R,Math.PI*1.25],
              ['front_right',W/2-R,-L/2+R,Math.PI*1.75],
              ['back_left',-W/2+R,L/2-R,Math.PI*.75],
              ['back_right',W/2-R,L/2-R,Math.PI*.25]
            ];
            for(const c of cs)if(!cornerBlocked(c[0],zc))seamRivet(c[1]+Math.cos(c[3])*rr,c[2]+yOff+Math.sin(c[3])*rr,zz,c[3],cfg);
          }
        }
      }
    };
    if(bodyOn){
      // W trybie czystego BODY zawsze rysuj prawidłowe zaokrąglone dno.
      // Otwór klapki LiPo jest pokazywany wyłącznie w technicznym widoku złożenia/rozstrzelonym.
      if(isRoundCase)this.cylinder(0,0,0,W,bottom,bodyColor,alphaShell,64);else this.roundedSlab(0,0,0,W,L,bottom,R,bodyColor,alphaShell,18);
      // Z150: uchwyt osobnego ekranu od zewnętrznej strony dna, także bez elektroniki.
      if(p._web_display_workspace)this.surfaceHoleMarkers(this.cutHoles(bottomProjectHoles).filter(h=>h._display_module_id),-.025,[.018,.022,.026],1);
      // FIX278W1720L: markery otworów BOTTOM są wyłącznie warstwą techniczną.
      // W trybach Złożenie/Rozstrzelony tworzyły czarne punkty/igły nad modelem.
      if(bottomHoles.length&&['interior','cutaway','fitcheck'].includes(mode)){
        const bottomCuts=this.cutHoles(bottomHoles);
        this.surfaceHoleMarkers(bottomCuts,bottom+.12,[.035,.075,.11],.96);
      }
      for(const h of this.raisedHoles(bottomProjectHoles)){const d=Math.max(.35,this.num(h,'depth',1.2));this.roundedSlab(this.num(h,'x'),this.num(h,'y'),bottom+d/2,Math.max(.5,h.w),Math.max(.5,h.h),d,Math.min(this.num(h,'radius',1),h.w/2,h.h/2),[.78,.42,.10],.96,16)}
      const bodyWallTop=isTwoHalves?split:H;
      shellSection(bottom,Math.max(.1,bodyWallTop-bottom),bodyColor,alphaShell)
      drawEdgeBody(edgeBodyCfg,0,bodyWallTop,0,0);
      drawPanelSeams(panelSeamCfg,0,bodyWallTop,0,0);
      const bz0=bottom,bz1=Math.max(bottom,bodyWallTop);
      this.frontBackHoleMarkers(holesInZ(frontProjectHoles,bz0,bz1),-L/2,true);
      this.frontBackHoleMarkers(holesInZ(backProjectHoles,bz0,bz1),L/2,false);
      this.sideHoleMarkers(holesInZ(leftProjectHoles,bz0,bz1),-W/2,false);
      this.sideHoleMarkers(holesInZ(rightProjectHoles,bz0,bz1),W/2,true);
      if(!bodyOnly&&vis.join!==false){if(isRoundCase)this.arcWall(0,0,W/2,Math.max(.1,W/2-.42),0,Math.PI*2,split-.05,.16,[.05,.24,.42],.98,48);else this.roundedRim(split+.03,W,L,R,.42,[.05,.24,.42],.98,0,0,18);}
    }
    // FIX278W1720L: przegródki organizera w modelu konstrukcyjnym Mini 3D.
    // Powstają tylko, gdy projekt ma aktywne internal_dividers_enabled.
    if(bodyOn&&this.enabled(p,'internal_dividers_enabled',false)){
      const divX=Math.max(0,Math.floor(this.num(p,'internal_dividers_x',0)));
      const divY=Math.max(0,Math.floor(this.num(p,'internal_dividers_y',0)));
      const divTh=Math.max(.4,this.num(p,'internal_divider_th',1.6));
      const divMargin=Math.max(0,this.num(p,'internal_divider_margin',2));
      const divFloor=Math.max(0,this.num(p,'internal_divider_floor',0));
      const bodyTop=Math.max(bottom,Math.min(split,H-roof));
      const divH=Math.max(.4,Math.min(this.num(p,'internal_divider_h',bodyTop-bottom-divFloor),bodyTop-bottom-divFloor));
      const zc=bottom+divFloor+divH/2;
      const divColor=[.52,.60,.69];
      if(divH>.05){
        if(isRoundCase){
          const wall=Math.max(.2,this.num(p,'round_wall',Math.max(wf,wb,wl,wr)));
          const innerR=Math.max(.1,W/2-wall-divMargin);
          if(innerR>divTh/2){
            for(let i=1;i<=divX;i++){
              const x=-innerR+i*(2*innerR)/(divX+1);
              const chord=Math.max(.1,2*Math.sqrt(Math.max(0,innerR*innerR-x*x)));
              if(chord>divTh)this.box(x,0,zc,divTh,chord,divH,divColor,.92);
            }
            for(let j=1;j<=divY;j++){
              const y=-innerR+j*(2*innerR)/(divY+1);
              const chord=Math.max(.1,2*Math.sqrt(Math.max(0,innerR*innerR-y*y)));
              if(chord>divTh)this.box(0,y,zc,chord,divTh,divH,divColor,.92);
            }
          }
        }else{
          const innerW=Math.max(.1,W-wl-wr),innerL=Math.max(.1,L-wf-wb);
          const innerX=(wr-wl)/2,innerY=(wb-wf)/2;
          const usableW=Math.max(.1,innerW-2*divMargin),usableL=Math.max(.1,innerL-2*divMargin);
          if(usableW>divTh&&usableL>divTh){
            for(let i=1;i<=divX;i++){
              const x=innerX-usableW/2+i*usableW/(divX+1);
              this.box(x,innerY,zc,divTh,usableL,divH,divColor,.92);
            }
            for(let j=1;j<=divY;j++){
              const y=innerY-usableL/2+j*usableL/(divY+1);
              this.box(innerX,y,zc,usableW,divTh,divH,divColor,.92);
            }
          }
        }
      }
    }

    if((mode==='fitcheck'||mode==='interior'||mode==='cutaway')&&bodyOn){
      const iw=Math.max(.1,W-wl-wr),il=Math.max(.1,L-wf-wb),ih=Math.max(.1,H-bottom-roof);
      this.boxWire((wr-wl)/2,(wb-wf)/2,bottom+ih/2,iw,il,ih,[.02,.12,.18],.95,42);
    }
    if(lidOn){
      const shifted=lidHoles.map(h=>Object.assign({},h,{y:this.num(h,'y')+lidDy,z:this.num(h,'z')})),cuts=this.cutHoles(shifted),recesses=this.recessHoles(shifted),recessOut=recesses.filter(h=>!h.inside),recessIn=recesses.filter(h=>h.inside);
      const lidBaseZ=isTwoHalves?(H-roof+lidDz):(H+lidDz);
      const lidTopZ=lidBaseZ+roof;
      if(isRoundCase)this.cylinder(0,lidDy,lidBaseZ,W,roof,lidColor,alphaLid,64);else this.roundedSlabWithHoles(0,lidDy,lidBaseZ,W,L,roof,R,cuts,lidColor,alphaLid);
      if(edgeLidCfg&&!isRoundCase){const ew=Math.max(.8,this.num(edgeLidCfg,'edge_armor_width',5)),ed=Math.max(.12,this.num(edgeLidCfg,'edge_armor_depth',.7)),ins=Math.max(.45,ed*.35),style=String(edgeLidCfg.edge_armor_style||'INDUSTRIAL').toUpperCase(),col=style==='CLEAN'?[.39,.47,.54]:(style==='CRATE HEAVY'?[.29,.33,.37]:[.34,.40,.45]);this.roundedRim(lidTopZ-.025,W-2*ins,L-2*ins,Math.max(0,R-ins),ew,col,.94,lidDy,0,20,ed+.025);}
      // R9.2A1: zwykłe słupki LID i klasyczne zatrzaski muszą istnieć także
      // w szybkim WebGL, nie tylko w dokładnym SCAD/STL. Są pod spodem płyty LID.
      if(showLidPosts&&!isRoundCase){
        const pd=Math.max(.5,this.num(p,'lid_post_d',this.num(p,'post_d',6))),ph=Math.max(.2,this.num(p,'lid_post_h',5));
        for(const pt of lidPostPoints)this.cylinder(pt.x,pt.y+lidDy,lidBaseZ-ph,pd,ph,[.16,.40,.66],alphaLid,24);
      }
      if(showLidSnaps&&!isRoundCase){
        const sw=Math.max(.5,this.num(p,'lid_snap_w',8)),sd=Math.max(.2,this.num(p,'lid_snap_d',1.2)),sh=Math.max(.2,this.num(p,'lid_snap_h',2));
        // R9.2A3: zgodność FAST z dokładnym lid_snap_tabs(): środek
        // zatrzasku leży o pełną jego wysokość poniżej płaszczyzny LID.
        const zc=lidBaseZ-sh,col=[.14,.36,.60];
        this.box(0,-L/2+sd/2+lidDy,zc,sw,sd,sh,col,alphaLid);
        this.box(0,L/2-sd/2+lidDy,zc,sw,sd,sh,col,alphaLid);
        this.box(-W/2+sd/2,lidDy,zc,sd,sw,sh,col,alphaLid);
        this.box(W/2-sd/2,lidDy,zc,sd,sw,sh,col,alphaLid);
      }
      this.surfaceHoleMarkers(cuts.filter(h=>!h._tftOpening),lidTopZ+.025,[.018,.022,.026],.98);
      this.surfaceHoleMarkers(recessOut,lidTopZ+.03,[.20,.22,.24],.92);
      this.surfaceHoleMarkers(recessIn,lidBaseZ-.03,[.20,.22,.24],.92);
      for(const h of this.raisedHoles(shifted)){const d=Math.max(.35,this.num(h,'depth',1.2)),z0=h.inside?lidBaseZ-d:lidTopZ;this.roundedSlab(this.num(h,'x'),this.num(h,'y'),z0+d/2,Math.max(.5,h.w),Math.max(.5,h.h),d,Math.min(this.num(h,'radius',1),h.w/2,h.h/2),[.78,.42,.10],.96,16)}
      if(isTwoHalves){
        const wallTop=H-roof,lh=Math.max(.1,wallTop-split);
        shellSection(split,lh,lidColor,alphaLid,lidDy,lidDz);
        drawEdgeBody(edgeBodyCfg,split,H-roof,lidDy,lidDz);
        drawPanelSeams(panelSeamCfg,split,H-roof,lidDy,lidDz);
        const lz0=split,lz1=Math.max(split,H-roof);
        this.frontBackHoleMarkers(holesInZ(frontProjectHoles,lz0,lz1,lidDy,lidDz),-L/2+lidDy,true);this.frontBackHoleMarkers(holesInZ(backProjectHoles,lz0,lz1,lidDy,lidDz),L/2+lidDy,false);this.sideHoleMarkers(holesInZ(leftProjectHoles,lz0,lz1,lidDy,lidDz),-W/2,false);this.sideHoleMarkers(holesInZ(rightProjectHoles,lz0,lz1,lidDy,lidDz),W/2,true);
        if(!lidOnly&&vis.join!==false){if(isRoundCase)this.arcWall(0,lidDy,W/2,Math.max(.1,W/2-.36),0,Math.PI*2,split+lidDz,.16,[.08,.20,.34],.96,48);else this.roundedRim(split+lidDz+.08,W,L,R,.36,[.08,.20,.34],.96,lidDy,0,18)}
      }else{
        const rimH=Math.max(.1,this.num(p,'lid_rim_h',4));
        const rimWall=Math.max(.2,this.num(p,'lid_rim_wall',1.6));
        const gap=Math.max(0,this.num(p,'lid_gap',.3));
        const rimW=Math.max(.5,W-2*(Math.max(wl,wr)+gap));
        const rimL=Math.max(.5,L-2*(Math.max(wf,wb)+gap));
        const rimR=Math.max(0,Math.min(R-Math.max(wl,wr),rimW/2-.1,rimL/2-.1));
        const rimZ=H-rimH+lidDz;
        if(isRoundCase){const ro=Math.max(.5,W/2-Math.max(wf,wb,wl,wr)-gap),ri=Math.max(.1,ro-rimWall);this.arcWall(0,lidDy,ro,ri,0,Math.PI*2,rimZ,rimH,[.12,.36,.62],alphaLid,48)}else this.roundedRim(rimZ,rimW,rimL,rimR,rimWall,[.12,.36,.62],alphaLid,lidDy,0,18,rimH);
      }
    }

    // Z106: fizyczna wnęka USB-C LID INSIDE jest częścią szybkiego 3D.
    // SAFE Z46 pokazujemy mimo proceduralnego checkboxa OFF; przy niezgodnym
    // Z46 loader ustawia proceduralny fallback i ta sama geometria pozostaje.
    let fastUsbPocket=null;
    if(lidOn)fastUsbPocket=this.drawFastLidInsideUsbPocket(p,{W,L,H,roof,wb,wl,wr,isTwoHalves,lidDy,lidDz});

    // Z77: po wczytaniu projektu szybki WebGL znów pokazuje ruchomą klapkę
    // TFT pod zapisanym kątem wraz z obrysem 0°. Gdy pojawi się dokładny
    // LID z OpenSCAD, ten uproszczony zarys znika automatycznie.
    if(lidOn)this.drawWebTftReceiver(p,{W,L,H,roof,lidDy,lidDz,isTwoHalves});
    this.drawWebDisplayModules(p,{W,L,H,roof,lidDy,lidDz,lidOn,bodyOn,vis,isTwoHalves,split});
    let fastTftPreview=null;
    if(lidOn&&(vis.display!==false||vis.frames!==false)){
      fastTftPreview=this.drawFastTiltingTft(p,{W,L,H,roof,isTwoHalves,lidDy,lidDz,vis});
      if(fastTftPreview){
        const parts=fastTftPreview.showDisplay&&fastTftPreview.showFrame?'TFT+RAMKA':(fastTftPreview.showDisplay?'TFT':'RAMKA');
        this.fastTiltingTftBadge=`${parts} RUCHOMY ${fastTftPreview.angleDeg.toFixed(0)}° · szybki zarys`;
      }
    }

    // Pióro dolnej połówki i wizualizacja rowka górnej.
    if(isTwoHalves&&!isRoundCase&&!bodyOnly&&vis.join!==false&&this.num(p,'shell_joint_enabled',1)!==0){const jh=Math.max(.4,this.num(p,'shell_joint_h',this.num(p,'joint_h',2))),jt=Math.max(.35,this.num(p,'shell_joint_th',this.num(p,'joint_th',1.2))),clr=Math.max(0,this.num(p,'shell_joint_clearance',this.num(p,'joint_clearance',.3)));
      if(bodyOn){const col=[.08,.32,.58];this.box(0,-L/2+wf+jt/2,split+jh/2,W-2*(R+jt),jt,jh,col,1);this.box(0,L/2-wb-jt/2,split+jh/2,W-2*(R+jt),jt,jh,col,1);this.box(-W/2+wl+jt/2,0,split+jh/2,jt,L-2*(R+jt),jh,col,1);this.box(W/2-wr-jt/2,0,split+jh/2,jt,L-2*(R+jt),jh,col,1)}
      if(lidOn&&mode==='exploded'){const col=[.06,.18,.3];this.box(0,-L/2+wf+(jt+clr)/2+lidDy,split+lidDz+.08,W-2*(R+jt),jt+clr,.16,col,1);this.box(0,L/2-wb-(jt+clr)/2+lidDy,split+lidDz+.08,W-2*(R+jt),jt+clr,.16,col,1)}
    }

    if(!bodyOnly&&!lidOnly&&vis.pcb!==false&&pcbConfigured){
      const pcbRef=!pcbEnabled;
      if(pcbRef)this.referencePartsBadge.push('PCB OFF');
      const px=this.num(p,'pcb_board_x',this.num(p,'pcb_x')),py=this.num(p,'pcb_board_y',this.num(p,'pcb_y')),pz=this.num(p,'pcb_board_z',this.num(p,'pcb_z',8));
      const pw=this.num(p,'pcb_board_w',this.num(p,'pcb_w',65)),pl=this.num(p,'pcb_board_l',this.num(p,'pcb_l',80)),pt=this.num(p,'pcb_board_th',this.num(p,'pcb_th',1.6));
      const topH=Math.max(0,this.num(p,'pcb_components_top_h',this.num(p,'pcb_top_components_h',this.num(p,'pcb_component_top_h',2))));
      const botH=Math.max(0,this.num(p,'pcb_components_bottom_h',this.num(p,'pcb_bottom_components_h',this.num(p,'pcb_component_bottom_h',2))));
      if(isRoundCase){
        const pd=Math.max(.5,Math.min(pw,pl));
        const rpy=py+roundPcbDy,rpz=pz+roundPcbDz;
        if(pcbRef)this.withGeometryCategory('pcb_reference',()=>this.cylinder(px,rpy,rpz,pd,pt,[.10,.52,.28],.82,40));
        else this.cylinder(px,rpy,rpz,pd,pt,[.06,.48,.22],.96,40);
        if(!pcbRef&&topH>0)this.cylinder(px,rpy,rpz+pt,Math.max(.5,pd*.92),topH,[.12,.72,.40],.22,40);
        if(!pcbRef&&botH>0)this.cylinder(px,rpy,rpz-botH,Math.max(.5,pd*.92),botH,[.12,.42,.72],.20,40);
      }else{
        if(pcbRef){
          this.withGeometryCategory('pcb_reference',()=>{
            // Z101: PCB OFF pozostaje wyłącznie bryłą PODGLĄDOWĄ. Rysujemy je
            // w zapisanym Z i z normalnym testem głębokości — bez efektu rentgena
            // przez BODY/LID. Nie zmienia to master switcha ani eksportu STL.
            this.roundedSlab(px,py,pz,pw,pl,pt,1.2,[.12,.50,.28],1,8);
            this.boxWire(px,py,pz+pt/2,pw,pl,Math.max(pt,.35),[.05,.36,.18],.92,48,true);
          });
        }else{
          this.roundedSlab(px,py,pz,pw,pl,pt,1.2,[.06,.48,.22],.96,8);
          if(topH>0)this.roundedSlab(px,py,pz+pt,pw*.92,pl*.92,topH,1,[.12,.72,.40],.22,8);
          if(botH>0)this.roundedSlab(px,py,pz-botH,pw*.92,pl*.92,botH,1,[.12,.42,.72],.20,8);
        }
      }
      if(pcbRef&&isRoundCase)this.withGeometryCategory('pcb_reference',()=>this.boxWire(px,py+roundPcbDy,pz+roundPcbDz+pt/2,pw,pl,Math.max(pt,.35),[.05,.36,.18],.92,48,true));
    }
    const panelColor=[.92,.52,.12];
    // FIX278W1715I: przy aktywnym dokładnym FAST SCAD uproszczona część
    // jest celowo wyłączona (bodyOn/lidOn=false), ale nadal pozostaje widoczna
    // jako exact overlay. Zakres panelu musi więc wynikać z checkboxów części,
    // a nie tylko z obecności uproszczonej siatki konstrukcyjnej.
    const bodyRangeVisible=vis.body!==false&&!lidOnly;
    const lidRangeVisible=vis.lid!==false&&!bodyOnly;
    const visiblePanelRange=()=>{
      if(bodyRangeVisible&&lidRangeVisible)return [bottom,Math.max(bottom,H-roof)];
      if(bodyRangeVisible)return [bottom,Math.max(bottom,isTwoHalves?split:H)];
      if(lidRangeVisible)return [split,Math.max(split,H-roof)];
      return [0,0];
    };
    const clipPanel=(g)=>{
      const [vz0,vz1]=visiblePanelRange(),pz0=g.panelZ-g.panelH/2,pz1=g.panelZ+g.panelH/2;
      const z0=Math.max(pz0,vz0),z1=Math.min(pz1,vz1);
      if(z1-z0<.08)return null;
      const holes=g.holes.filter(h=>{const sh=this.panelHoleShape(h);return sh.z+sh.h/2>z0&&sh.z-sh.h/2<z1});
      return Object.assign({},g,{drawZ:(z0+z1)/2,drawH:z1-z0,holes});
    };
    const drawPanel=(g)=>{
      // FIX278W1715J: geometria osobnego panelu nie jest częścią BODY ani LID,
      // dlatego checkboxy tych połówek nie mogą przycinać jego wysokości.
      // Podział zakresu Z pozostaje wyłącznie w shellSection(), gdzie panel
      // warunkowo wycina odpowiedni fragment ściany dolnej i górnej połówki.
      const d=Object.assign({},g,{drawZ:g.panelZ,drawH:g.panelH,holes:[...g.holes]});
      const fullFaceY=d.renderY+(d.front?-d.panelTh/2-.02:d.panelTh/2+.02);
      const cleanOuterY=d.front?(-L/2-.018):(L/2+.018);
      const cleanFaceDepth=Math.max(.04,Math.min(.12,d.panelTh*.10));
      const cleanFaceY=cleanOuterY+(d.front?cleanFaceDepth/2:-cleanFaceDepth/2);
      const panelDrawY=cleanMode?cleanFaceY:d.renderY;
      const panelDrawDepth=cleanMode?cleanFaceDepth:d.panelTh;
      const cutHoles=this.cutHoles(d.holes),raisedHoles=this.raisedHoles(d.holes);
      this.segmentedPanelXZ(d.panelX,panelDrawY,d.drawZ,d.panelW,panelDrawDepth,d.drawH,Math.min(d.panelR,d.drawH/2),cutHoles,panelColor,1);
      const faceY=cleanMode?cleanOuterY:d.renderY+(d.front?-d.panelTh/2-.02:d.panelTh/2+.02);
      if(cleanMode){
        const seatGap=Math.max(.18,Math.min(.45,d.pocketClear||.25));
        const seatY=cleanOuterY+(d.front?-.024:.024);
        const panelR=Math.min(d.panelR,d.drawH/2);
        const seatR=Math.min(panelR+seatGap,d.drawH/2+seatGap);
        this.outlinePath(this.roundedRectPtsXZ(d.panelX,seatY,d.drawZ,d.panelW+2*seatGap,d.drawH+2*seatGap,seatR,18),[.045,.12,.18],.72,true,41,true);
        this.outlinePath(this.roundedRectPtsXZ(d.panelX,seatY+(d.front?-.012:.012),d.drawZ,d.panelW,d.drawH,panelR,18),[.05,.20,.31],.38,true,42,true);
      }
      if(this.technicalLines){
        this.outlinePath(this.roundedRectPtsXZ(d.panelX,faceY,d.drawZ,d.panelW,d.drawH,Math.min(d.panelR,d.drawH/2),18),[.32,.13,.015],1,true,44);
        if(['fitcheck','interior','cutaway','exploded'].includes(mode)){
          const fitColor=d.fitState==='collision'?[.92,.08,.06]:(d.fitState==='tight'?[.96,.58,.04]:(d.fitState==='good'?[.10,.78,.30]:[.18,.62,.96]));
          this.outlinePath(this.roundedRectPtsXZ(d.pocketX,faceY+(d.front?-.02:.02),d.pocketZ,d.pocketW,d.pocketH,d.panelR,14),fitColor,.95,true,45);
          if(mode==='fitcheck'){
            // Dwie krótkie belki pokazują realny luz X i Z bez zasłaniania panelu.
            const gaugeD=Math.max(.10,Math.min(.32,d.panelTh*.18));
            const gx=Math.max(.08,d.clearanceX),gz=Math.max(.08,d.clearanceZ);
            this.box(d.pocketX-d.panelW/2-gx/2,faceY+(d.front?-.05:.05),d.panelZ,gx,gaugeD,Math.max(.5,d.panelH*.18),fitColor,.95);
            this.box(d.panelX,faceY+(d.front?-.05:.05),d.pocketZ+d.panelH/2+gz/2,Math.max(.7,d.panelW*.18),gaugeD,gz,fitColor,.95);
          }
        }
      }
      if(!cleanMode)this.panelHoleWallsXZ(cutHoles,d.renderY,d.panelTh,d.front,[.10,.065,.025],1);
      this.simplePanelHoleMarksXZ(cutHoles,faceY+(d.front?-.012:.012),[.018,.022,.026]);
      for(const h of raisedHoles){
        const s=this.panelHoleShape(h),y=d.renderY+(d.front?1:-1)*(d.panelTh/2+Math.max(.35,this.num(h,'depth',1.2))/2);
        this.roundedPanelXZ(s.x,y,s.z,s.w,Math.max(.35,this.num(h,'depth',1.2)),s.h,Math.min(s.rr||1,s.w/2,s.h/2),[.78,.42,.10],.96,18);
      }
      if(['fitcheck','interior','cutaway','exploded'].includes(mode)&&this.enabled(p,'panel_press_tabs_enabled',false)){
        const tw=Math.max(.5,this.num(p,'panel_press_tab_w',2.4)),th=Math.max(.5,this.num(p,'panel_press_tab_h',2.4)),td=Math.max(.3,this.num(p,'panel_press_tab_depth',1.2)),count=Math.max(0,Math.round(this.num(p,'panel_press_tab_count',4))),pos=count<=2?[[-1,0],[1,0]]:[[-1,-1],[1,-1],[-1,1],[1,1]];
        for(const [sx,sz] of pos.slice(0,count)){const tz=d.panelZ+sz*(d.panelH/2-th/2);if(tz+th/2<d.drawZ-d.drawH/2||tz-th/2>d.drawZ+d.drawH/2)continue;this.box(d.panelX+sx*(d.panelW/2-tw/2),d.renderY+(d.front?1:-1)*(d.panelTh/2+td/2),tz,tw,td,th,[.78,.36,.08],1)}
      }
    };
    if(vis.panels!==false&&!bodyOnly&&!lidOnly){
      const activePanel=String(vis.activePanel||'').toLowerCase();
      const showFrontPanel=!activePanel||activePanel==='front';
      const showBackPanel=!activePanel||activePanel==='back';
      // W1746A5: udawany panel jest integralnym fragmentem BODY. Nie wolno
      // nakładać starego panelu WebGL na dokładny BODY — to powodowało
      // „wiszące” elementy panel_back/panel_front między BODY i LID.
      if(showFrontPanel&&frontPanel.enabled&&!frontPanel.integrated&&!exactPartSet.has('panel_front'))this.withGeometryCategory('panel_front',()=>drawPanel(frontPanel));
      if(showBackPanel&&backPanel.enabled&&!backPanel.integrated&&!exactPartSet.has('panel_back'))this.withGeometryCategory('panel_back',()=>drawPanel(backPanel));
    }

    // Prowadnice korzystają dokładnie z tej samej geometrii kieszeni co wycięcie.
    if(vis.panels!==false&&!bodyOnly&&!lidOnly&&['fitcheck','interior','cutaway','exploded'].includes(mode)){
      const drawRails=(g)=>{
        // W1746A5: zintegrowany panel nie ma osobnej kieszeni/prowadnic.
        if(!g.enabled||g.integrated||!g.slide)return;
        const d=clipPanel(g);if(!d)return;
        const leftOn=this.enabled(p,`${g.side}_slide_left_rail`,true),rightOn=this.enabled(p,`${g.side}_slide_right_rail`,true);
        const leftW=Math.max(.8,this.num(p,`${g.side}_slide_left_rail_w`,g.railWidth)),leftD=Math.max(.6,this.num(p,`${g.side}_slide_left_rail_d`,g.railDepth));
        const rightW=Math.max(.8,this.num(p,`${g.side}_slide_right_rail_w`,g.railWidth)),rightD=Math.max(.6,this.num(p,`${g.side}_slide_right_rail_d`,g.railDepth));
        const railColor=[.55,.28,.08],beamColor=[.49,.24,.07];
        const panelZ0=g.panelZ-g.panelH/2,panelZ1=g.panelZ+g.panelH/2;
        const pocketZ0=g.pocketZ-g.pocketH/2,pocketZ1=g.pocketZ+g.pocketH/2;
        const railZ0=Math.max(bottom,pocketZ0),railZ1=Math.min(H-roof,pocketZ1),railH=Math.max(.08,railZ1-railZ0),railCZ=(railZ0+railZ1)/2;
        if(leftOn&&railH>.08)this.box(g.pocketX-g.pocketW/2-leftW/2,g.front?(-L/2+wf+leftD/2):(L/2-wb-leftD/2),railCZ,leftW,leftD,railH,railColor,1);
        if(rightOn&&railH>.08)this.box(g.pocketX+g.pocketW/2+rightW/2,g.front?(-L/2+wf+rightD/2):(L/2-wb-rightD/2),railCZ,rightW,rightD,railH,railColor,1);
        // Dolna belka należy do BODY, górna do LID. Obie wynikają dokładnie z pocketZ/pocketH.
        const bottomBeamH=Math.max(.5,this.num(p,`${g.side}_slide_bottom_beam_h`,this.num(p,'panel_slide_bottom_beam_h',.9)));
        const topBeamH=Math.max(.5,this.num(p,`${g.side}_slide_top_beam_h`,this.num(p,'panel_slide_top_beam_h',.9)));
        if(bodyOn){const bz=Math.max(bottom+bottomBeamH/2,Math.min(split-bottomBeamH/2,pocketZ0+bottomBeamH/2));this.box(g.pocketX,g.railY,bz,g.pocketW,g.railDepth,bottomBeamH,beamColor,1)}
        if(lidOn){const tz=Math.min(H-roof-topBeamH/2,Math.max(split+topBeamH/2,pocketZ1-topBeamH/2));this.box(g.pocketX,g.railY+(mode==='exploded'?lidDy:0),tz+(mode==='exploded'?lidDz:0),g.pocketW,g.railDepth,topBeamH,beamColor,1)}
        if(mode==='fitcheck'){
          const fitColor=g.fitState==='collision'?[.92,.08,.06]:(g.fitState==='tight'?[.96,.58,.04]:(g.fitState==='good'?[.10,.78,.30]:[.18,.62,.96]));
          this.boxWire(g.pocketX,g.railY,g.pocketZ,g.pocketW,g.railDepth+Math.max(leftD,rightD),g.pocketH,fitColor,.95,46);
        }
      };
      const activePanel=String(vis.activePanel||'').toLowerCase();
      if(!activePanel||activePanel==='front')this.withGeometryCategory('panel_front_guides',()=>drawRails(frontPanel));
      if(!activePanel||activePanel==='back')this.withGeometryCategory('panel_back_guides',()=>drawRails(backPanel));
    }

    if(!bodyOnly&&!lidOnly&&vis.lipo!==false&&lipoConfigured){
      const lipoRef=!lipoEnabled;
      if(lipoRef)this.referencePartsBadge.push('LiPo OFF');
      this.withGeometryCategory(lipoRef?'lipo_reference':'lipo',()=>{
        // Z101: OFF oznacza brak geometrii produkcyjnej, ale w Mini3D bryła
        // referencyjna zachowuje realne położenie i normalną okluzję.
        this.roundedSlab(lipoX,lipoY,bottom+.3,lipoW,lipoL,lipoH,2,lipoRef?[.52,.22,.66]:[.62,.22,.72],lipoRef?1:((mode==='interior'||fitCheck)?.50:.86),10);
        if(lipoRef){
          this.boxWire(lipoX,lipoY,bottom+lipoH/2,lipoW,lipoL,lipoH,[.42,.12,.62],.90,49,true);
          if(this.enabled(p,'battery_lipo_tray_enabled',false)){
            const gap=Math.max(0,this.num(p,'battery_lipo_tray_gap',.6)),wall=Math.max(.2,this.num(p,'battery_lipo_tray_wall',1.2));
            this.boxWire(lipoX,lipoY,bottom+.35,lipoW+2*(gap+wall),lipoL+2*(gap+wall),.7,[.58,.28,.76],.82,48,true);
          }
        }else{
          const wall=Math.max(1,this.num(p,'battery_lipo_pocket_wall',this.num(p,'lipo_pocket_wall',2))),z=bottom+lipoH/2;
          this.box(lipoX-lipoW/2-wall/2,lipoY,z,wall,lipoL+2*wall,lipoH,[.45,.16,.5],.62);
          this.box(lipoX+lipoW/2+wall/2,lipoY,z,wall,lipoL+2*wall,lipoH,[.45,.16,.5],.62);
          this.box(lipoX,lipoY-lipoL/2-wall/2,z,lipoW,wall,lipoH,[.45,.16,.5],.62);
          this.box(lipoX,lipoY+lipoL/2+wall/2,z,lipoW,wall,lipoH,[.45,.16,.5],.62);
          if(lipoPocketEnabled)this.roundedSlab(lipoX,lipoY,bottom+lipoH,lipoW+2*wall,lipoL+2*wall,.35,2,[.36,.12,.42],.38,10);
        }
      });
    }
    // Klapka LiPo: w czystym BODY pokazuj ją osadzoną i zlicowaną ze spodem,
    // aby podgląd przedstawiał zamkniętą obudowę. W widoku rozstrzelonym
    // pozostaje osobną częścią odsuniętą od korpusu.
    if(vis.bottomCover!==false&&lipoHatchConfigured&&!exactPartSet.has('battery_cover')){
      const coverRef=!lipoHatchEnabled;
      if(coverRef)this.referencePartsBadge.push('klapka dolna OFF');
      const cw=this.num(p,'battery_lipo_hatch_cover_w',this.num(p,'lipo_cover_w',lipoW+12));
      const cl=this.num(p,'battery_lipo_hatch_cover_l',this.num(p,'lipo_cover_l',lipoL+12));
      const ct=this.num(p,'battery_lipo_hatch_cover_th',this.num(p,'lipo_cover_th',1.2));
      if(bodyOnly){
        // Klapka licuje z dolną powierzchnią BODY. Minimalne przesunięcie
        // zapobiega migotaniu dwóch współpłaszczyznowych powierzchni.
        if(coverRef)this.withGeometryCategory('bottom_cover_reference',()=>{this.roundedSlab(lipoX,lipoY,.015,cw,cl,Math.min(ct,bottom),2,[.38,.42,.48],.86,10);this.boxWire(lipoX,lipoY,.015+Math.max(.25,Math.min(ct,bottom))/2,cw,cl,Math.max(.25,Math.min(ct,bottom)),[.22,.25,.30],.90,50,true)});
        else this.roundedSlab(lipoX,lipoY,.015,cw,cl,Math.min(ct,bottom),2,bodyColor,1,10);
      }else{
        const coverDrop=mode==='exploded'?Math.max(4,explode*.28):.15;
        if(coverRef)this.withGeometryCategory('bottom_cover_reference',()=>{this.roundedSlab(lipoX,lipoY,-ct-coverDrop,cw,cl,ct,2,[.38,.42,.48],.86,8);this.boxWire(lipoX,lipoY,-ct-coverDrop+ct/2,cw,cl,Math.max(.25,ct),[.22,.25,.30],.90,50,true)});
        else this.roundedSlab(lipoX,lipoY,-ct-coverDrop,cw,cl,ct,2,[.45,.48,.53],1,8);
      }
    }

    if(!bodyOnly&&p.lid_display_enabled&&String(p.lid_mode||"classic")!=="tilting_tft"&&lidOn){
      const dw=this.num(p,'lid_display_pocket_w',45),dh=this.num(p,'lid_display_pocket_h',60),dd=Math.max(.8,this.num(p,'lid_display_pocket_depth',2)),dx=this.num(p,'lid_display_x'),dy=this.num(p,'lid_display_y')+lidDy;
      const ww=this.num(p,'lid_display_window_w',dw*.75),wh=this.num(p,'lid_display_window_h',dh*.75);
      const boardW=Math.max(dw*.88,ww+4),boardH=Math.max(dh*.88,wh+4),boardT=Math.max(1.0,this.num(p,'lid_display_board_th',1.6));
      const frameColor=[.18,.28,.40], clampColor=[.32,.34,.38], postColor=[.18,.28,.40];
      const clampW=this.num(p,'lid_display_clamp_w',50),clampH=this.num(p,'lid_display_clamp_h',65),clampT=this.num(p,'lid_display_clamp_th',1.6);
      const postH=this.num(p,'lid_display_post_h',5);
      const frameHole=[{x:dx,y:dy,w:Math.max(ww+1.2,ww),h:Math.max(wh+1.2,wh),type:'rect'}];

      // FIX278W1740Q: w zwykłym podglądzie Mini3D pokazujemy wygląd bliższy wydrukowi.
      // Rezygnujemy z dużej przezroczystej tafli nad wyświetlaczem. Zamiast tego:
      // - TFT: ciemny ekran widoczny przez okno,
      // - Ramka: dyskretny element konstrukcyjny / docisk,
      // - pełna płytka i kieszeń tylko w technicznych widokach wnętrza.
      if(vis.display!==false){
        if(technicalInterior){
          this.roundedSlab(dx,dy,H-roof-dd-boardT+lidDz,boardW,boardH,boardT,1.3,[.06,.36,.26],.96,8);
          this.roundedSlab(dx,dy,H-roof-.42+lidDz,ww,wh,.36,1.0,[.02,.05,.06],.98,8);
        }else{
          this.roundedSlab(dx,dy,H-roof-.34+lidDz,ww,wh,.30,1.0,[.02,.04,.05],.99,8);
        }
      }

      if(vis.frames!==false){
        if(technicalInterior){
          if(p.lid_display_clamp_enabled&&!exactPartSet.has('display_clamp'))
            this.withGeometryCategory('display_clamp_fast',()=>this.roundedSlabWithHoles(dx,dy,H-roof-postH-clampT+lidDz,clampW,clampH,clampT,2,frameHole,clampColor,.96));
        }else{
          const bezelW=Math.max(ww+5.5, Math.min(dw, ww+9));
          const bezelH=Math.max(wh+5.5, Math.min(dh, wh+9));
          this.roundedSlabWithHoles(dx,dy,H-roof-.58+lidDz,bezelW,bezelH,.34,1.6,frameHole,frameColor,.98);
        }
      }

      if(vis.posts!==false&&p.lid_display_posts_enabled!==false){
        const sx=this.num(p,'lid_display_screw_spacing_x',dw-5),sy=this.num(p,'lid_display_screw_spacing_y',dh-5),pd=this.num(p,'lid_display_post_d',4.5),ph=this.num(p,'lid_display_post_h',5);
        for(const xx of [-1,1])for(const yy of [-1,1])this.cylinder(dx+xx*sx/2,dy+yy*sy/2,H-roof-ph+lidDz,pd,ph,postColor,.96,20)
      }
    }
    // Z103: dokładny/lekki docisk TFT ma jedno źródło geometrii powyżej.
    // Nie dokładamy drugiej, identycznej płytki w widoku technicznym.

    // R9.2B2: słupki BODY są geometrią wewnętrzną. W zamkniętym Złożeniu
    // mogą pozostać niewidoczne, ale w Rozstrzelonym pokrywka jest odsunięta,
    // więc słupki muszą być widoczne tak samo jak w dokładnym OpenSCAD.
    // Widoki techniczne wnętrza zachowują dotychczasowe zachowanie.
    const showInternalBodyPosts=['interior','cutaway','fitcheck','exploded'].includes(mode);
    if(!bodyOnly&&showInternalBodyPosts&&vis.posts!==false&&p.body_posts&&bodyOn){
      const d=Math.max(.5,this.num(p,'body_post_d',this.num(p,'post_d',5))),hh=Math.max(.2,this.num(p,'body_post_h',this.num(p,'post_h',8)));
      if(isRoundCase){
        let count=Math.round(this.num(p,'round_post_count',4));
        if(![3,4,6].includes(count))count=4;
        const wall=Math.max(.2,this.num(p,'round_wall',Math.max(wf,wb,wl,wr)));
        const requestedCircle=Math.max(0,this.num(p,'round_post_circle_d',Math.max(10,W-22)));
        const safeCircle=Math.max(0,W-2*(wall+d/2+.8));
        const circleD=Math.min(requestedCircle,safeCircle);
        const startDeg=count===4?45:0;
        for(let i=0;i<count;i++){
          if(count===4){const q=['fr','br','bl','fl'][i];if(p['post_enabled_'+q]===false)continue}
          const a=(startDeg+i*360/count)*Math.PI/180;
          const x=Math.cos(a)*circleD/2,y=Math.sin(a)*circleD/2;
          this.cylinder(x,y,bottom,d,hh,[.76,.64,.16],1,24);
        }
      }else{
        for(const q of ['fl','fr','bl','br'])if(p['post_enabled_'+q]!==false)this.cylinder(this.num(p,'post_'+q+'_x'),this.num(p,'post_'+q+'_y'),bottom,d,hh,[.76,.64,.16],1,24);
      }
    }
    const cantileverOn=!isRoundCase&&isTwoHalves&&this.num(p,'shell_joint_enabled',1)!==0&&this.num(p,'shell_cantilever_enabled',0)!==0;
    if(!isRoundCase&&!bodyOnly&&vis.snaps!==false&&bodyOn&&!cantileverOn&&this.num(p,'shell_snap_enabled',this.num(p,'snap_enabled',1))!==0){const sd=Math.max(.8,this.num(p,'shell_snap_d',this.num(p,'snap_d',1.6))),proj=Math.max(.1,this.num(p,'shell_snap_projection',this.num(p,'snap_projection',.45))),count=Math.max(1,Math.round(this.num(p,'shell_snap_side_count',2))),ridge=this.num(p,'shell_snap_ridge_enabled',0)!==0,jt=Math.max(.3,this.num(p,'shell_joint_th',1.2));for(let i=0;i<count;i++){const y=-L*.25+(count===1?0:i*(L*.50/(count-1)));if(ridge){const rh=Math.max(1.25,Math.min(this.num(p,'shell_joint_h',2)*.9,1.8));this.box(-W/2+wl-jt-proj/2,y,split+.1+rh/2,proj,sd,rh,[.9,.3,.16],1);this.box(W/2-wr+jt+proj/2,y,split+.1+rh/2,proj,sd,rh,[.9,.3,.16],1)}else{this.cylinder(-W/2+wl-proj/2,y,split-sd/2,sd,sd,[.9,.3,.16],1,16);this.cylinder(W/2-wr+proj/2,y,split-sd/2,sd,sd,[.9,.3,.16],1,16)}}}
    // W1746B3: lekka wizualizacja zewnętrznych języczków LID.
    if(cantileverOn&&!bodyOnly&&vis.snaps!==false&&lidOn){
      const sw=Math.max(2,this.num(p,'shell_cantilever_w',6)),st=Math.max(.55,this.num(p,'shell_cantilever_t',1.2)),sl=Math.max(3,this.num(p,'shell_cantilever_len',12)),ov=Math.max(this.num(p,'shell_cantilever_anchor',2),Math.max(.45,this.num(p,'shell_cantilever_hook_h',1.2))+.7),hook=Math.max(.1,this.num(p,'shell_cantilever_hook',.8)),hh=Math.max(.45,this.num(p,'shell_cantilever_hook_h',1.2));
      const items=[['left',1,this.num(p,'shell_cantilever_left_y1',-20)],['left',2,this.num(p,'shell_cantilever_left_y2',20)],['right',1,this.num(p,'shell_cantilever_right_y1',-20)],['right',2,this.num(p,'shell_cantilever_right_y2',20)]];
      const outward=this.num(p,'shell_cantilever_outward',1)!==0;const oldBodyCompat=this.num(p,'shell_cantilever_old_body_compat',0)!==0;
      for(const q of items){const side=q[0],idx=q[1],y=q[2];if(this.num(p,`shell_cantilever_${side}_${idx}_enabled`,1)===0)continue;const left=side==='left';if(outward){const wall=left?wl:wr,clr=Math.max(0,this.num(p,'shell_cantilever_clearance',.25)),receiverSkin=Math.min(Math.max(.35,wall*.15),Math.max(wall-.70,.30)),depthClr=Math.min(Math.max(clr*.25,.04),.08),td=Math.max(.50,Math.min(Math.max(st,.65),Math.max(wall*.40,.70),Math.max(wall-receiverSkin-depthClr-.14,.50))),outer=left?-W/2:W/2,inward=left?1:-1,neck=Math.min(sw,Math.max(3.5,oldBodyCompat?Math.min(sw*.66,4.6):Math.min(sw*.68,4.8))),hookW=Math.max(3.2,neck-.10);const flexH=Math.max(2,Math.min(sl,H-roof-.55-split)),hp=Math.min(hook,Math.max(wall-td-receiverSkin-depthClr-.02,.10));this.box(outer+inward*td/2,y+lidDy,split+lidDz+flexH/2,td,sw,flexH,[.95,.34,.10],1);this.box(outer+inward*td/2,y+lidDy,split+lidDz-ov/2,td,neck,ov,[.95,.34,.10],1);this.box(outer+inward*(td+hp/2),y+lidDy,split+lidDz-ov+hh/2,hp,hookW,hh,[1,.52,.10],1)}else{const face=left?-W/2+wl:W/2-wr,inward=left?1:-1,clr=Math.max(0,this.num(p,'shell_cantilever_clearance',.25)),beamGap=Math.min(Math.max(clr*.35,.04),.14),z0=Math.max(split-Math.max(.6,this.num(p,'shell_cantilever_anchor',2)),bottom+.15),zt=Math.min(z0+sl,H-roof-.65),bh=Math.max(1.2,zt-z0),zc=z0+bh/2,hz=zt-hh/2,beamFace=face+inward*beamGap;this.box(face+inward*(beamGap+st/2),y,zc,st,sw,bh,[.95,.34,.10],1);this.box(beamFace-inward*hook/2,y,hz,hook+beamGap,sw,hh,[1,.52,.10],1)}}
    }

    // W1746B3J: osobny przełączany model przezroczystej wkładki kontrolki.
    this.drawLightpipes(p,vis,{W,L,H,wf,wb,wl,wr,bottom,roof,isTwoHalves,split,lidDy,lidDz,bodyOnly,lidOnly});

    // W1715A: dokładna część FAST SCAD jest nakładana na pozostały model
    // konstrukcyjny. Uproszczony odpowiednik tej części jest wyłączony przez
    // vis.exactPart, więc nie powstają dwie nakładające się bryły.
    if((Array.isArray(vis.exactParts)&&vis.exactParts.length)||vis.exactPart)this.appendExactOverlay(vis);

    // FIX278W1735F: tekst pojawia się natychmiast jako lekka etykieta DOM.
    // Gdy dokładny mesh danej części jest gotowy, etykieta tej części znika,
    // dzięki czemu nie nakłada się na rzeczywistą geometrię napisu.
    this.collectTextLabels(p,W,L,H,wl,wr,wf,wb,roof,lidDy,lidDz,exactPartSet,vis);

    if(rid!==this.rebuildId)return;
    const sourceMeshCount=this.meshes.length;
    // R9.3A7: zapamiętaj rzeczywiste granice narysowanej geometrii PRZED batchingiem.
    // Dzięki temu FIT/centrowanie uwzględnia także elementy wystające, części
    // dokładne FAST SCAD, tryb rozstrzelony i pokrywy poniżej Z=0.
    this.sceneBounds=this.computeSceneBounds(this.meshes);
    this.finalizeOrderedBatches();
    this.lastSourceMeshCount=sourceMeshCount;
    this.lastBuildMs=performance.now()-buildStarted;
    this.lastTriangleCount=this.meshes.filter(m=>m.type!=='line').reduce((sum,m)=>sum+Math.floor(m.count/3),0);
    this.lastLineCount=this.meshes.filter(m=>m.type==='line').reduce((sum,m)=>sum+Math.floor(m.count/2),0);
    this.bounds={W,L:mode==='exploded'?L+explode*.34:L,H:mode==='exploded'?H+explode:H};
    if(!this.boundsInitialized){this.fit();this.boundsInitialized=true}else{this.draw()}
    this.overlay.style.display='none';this.updateInfo();
    // R9.5A: nie czekamy wyłącznie na następny RAF. To zamyka wyścig, w którym
    // po pierwszej zmianie trybu DOM/napisy były już nowe, ale natywny surface
    // Chromium nadal prezentował pustą/czarną klatkę WebGL.
    this.commitFrame();
  }
  updateInfo(){if(this.info&&this.bounds){const label=this.lastViewMode==='fitcheck'?'kontrola spasowania · ':(this.lastViewMode==='clean'?'czysty model · ':'');const tft=this.fastTiltingTftBadge?`${this.fastTiltingTftBadge} · `:'';const refs=Array.isArray(this.referencePartsBadge)&&this.referencePartsBadge.length?`PODGLĄD OFF: ${[...new Set(this.referencePartsBadge)].join(', ')} · `:'';const ms=this.lastBuildMs?` · budowa ${this.lastBuildMs.toFixed(0)} ms`:'';const batch=this.lastSourceMeshCount?` · batching ${this.lastSourceMeshCount}→${this.meshes.length}`:'';const zoom=Math.round(this.fitDistance/this.distance*100);const full=`Podgląd konstrukcyjny WebGL · ${tft}${refs}${label}${this.meshes.length} buf. · ${this.lastTriangleCount} trójkątów${this.lastLineCount?` · ${this.lastLineCount} linii`:''}${batch}${ms} · zoom ${zoom}%`;const embedded=(typeof document!=='undefined'&&document.body&&document.body.classList&&document.body.classList.contains('embedded'));const compact=`Podgląd konstrukcyjny · ${this.meshes.length}b · ${this.lastTriangleCount}t${this.lastBuildMs?` · ${Math.round(this.lastBuildMs)}ms`:''} · ${zoom}%`;const nativeTelemetry=`Podgląd konstrukcyjny WebGL · ${this.meshes.length}b · ${this.lastTriangleCount}t${this.lastBuildMs?` · ${Math.round(this.lastBuildMs)}ms`:''} · zoom ${zoom}%`;globalThis.__CASELAB_MINI3D_TELEMETRY=nativeTelemetry;this.info.textContent=embedded?compact:full;this.info.title=full}}
  computeSceneBounds(meshes=this.meshes){
    let minX=Infinity,minY=Infinity,minZ=Infinity,maxX=-Infinity,maxY=-Infinity,maxZ=-Infinity,count=0;
    for(const mesh of (Array.isArray(meshes)?meshes:[])){
      const v=mesh&&mesh.rawV;if(!v||!v.length)continue;
      for(let i=0;i+2<v.length;i+=3){
        const x=Number(v[i]),y=Number(v[i+1]),z=Number(v[i+2]);
        if(!Number.isFinite(x)||!Number.isFinite(y)||!Number.isFinite(z))continue;
        minX=Math.min(minX,x);maxX=Math.max(maxX,x);
        minY=Math.min(minY,y);maxY=Math.max(maxY,y);
        minZ=Math.min(minZ,z);maxZ=Math.max(maxZ,z);count++;
      }
    }
    return count?{minX,maxX,minY,maxY,minZ,maxZ,count}:null;
  }
  cameraSpaceCorners(){
    const b=this.sceneBounds;
    const fallback=this.bounds?{minX:-this.bounds.W/2,maxX:this.bounds.W/2,minY:-this.bounds.L/2,maxY:this.bounds.L/2,minZ:0,maxZ:this.bounds.H}:null;
    const q=b||fallback;if(!q)return[];
    const cx=Math.cos(this.rotX),sx=Math.sin(this.rotX),cy=Math.cos(this.rotY),sy=Math.sin(this.rotY),pts=[];
    for(const x of [q.minX,q.maxX])for(const y of [q.minY,q.maxY])for(const z of [q.minZ,q.maxZ]){
      // Dokładnie ta sama kolejność co draw(): Ry * Rx.
      const y1=y*cx-z*sx,z1=y*sx+z*cx;
      pts.push({x:x*cy+z1*sy,y:y1,z:-x*sy+z1*cy});
    }
    return pts;
  }
  solvePerspectiveCenter(points,distance,axis){
    if(!points.length)return 0;
    const coordinate=p=>axis==='x'?p.x:p.y;
    let extent=1;
    for(const p of points)extent=Math.max(extent,Math.abs(coordinate(p)));
    let lo=-Math.max(20,extent*4,distance*2),hi=-lo;
    const balance=pan=>{
      let mn=Infinity,mx=-Infinity;
      for(const p of points){
        const denom=Math.max(.1,distance-p.z),value=(coordinate(p)+pan)/denom;
        mn=Math.min(mn,value);mx=Math.max(mx,value);
      }
      return mn+mx;
    };
    // Funkcja jest monotoniczna względem pan; bisekcja centruje widoczne
    // skrajne punkty również przy perspektywie (bliższa ściana jest większa).
    for(let i=0;i<48;i++){
      const mid=(lo+hi)/2;
      if(balance(mid)>0)hi=mid;else lo=mid;
    }
    return (lo+hi)/2;
  }
  fit(){
    this.resize(false);
    if(!this.bounds)return;

    // R9.3A7: centrowanie jest liczone z rzeczywistej geometrii sceny,
    // a nie tylko z nominalnych W/L/H. Następnie korygujemy środek już w
    // perspektywie, więc model pozostaje optycznie na środku Mini3D.
    const aspect=this.viewportAspect||((this.canvas.width||1)/(this.canvas.height||1));
    const vf=Math.PI/4,hf=2*Math.atan(Math.tan(vf/2)*aspect);
    const tanV=Math.max(.01,Math.tan(vf/2)),tanH=Math.max(.01,Math.tan(hf/2));
    const points=this.cameraSpaceCorners();
    if(!points.length)return;

    let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity,maxZ=-Infinity;
    for(const p of points){minX=Math.min(minX,p.x);maxX=Math.max(maxX,p.x);minY=Math.min(minY,p.y);maxY=Math.max(maxY,p.y);maxZ=Math.max(maxZ,p.z)}
    const halfProjectedW=Math.max(.5,(maxX-minX)/2),halfProjectedH=Math.max(.5,(maxY-minY)/2);
    const margin=1.10,target=1/margin;
    let distance=Math.max(maxZ+Math.max(halfProjectedW/tanH,halfProjectedH/tanV)*margin,20);
    let panX=0,panY=0;

    // Dwa-trzy przebiegi wystarczają, aby uwzględnić perspektywę i zachować
    // ten sam bezpieczny margines po obu osiach.
    for(let pass=0;pass<4;pass++){
      panX=this.solvePerspectiveCenter(points,distance,'x');
      panY=this.solvePerspectiveCenter(points,distance,'y');
      let used=0;
      for(const p of points){
        const denom=Math.max(.1,distance-p.z);
        used=Math.max(used,Math.abs((p.x+panX)/denom)/tanH,Math.abs((p.y+panY)/denom)/tanV);
      }
      if(used<=target+1e-4)break;
      distance=Math.max(distance+1,(distance-maxZ)*used/target+maxZ);
    }

    this.fitDistance=distance;
    this.distance=distance;
    this.panX=panX;
    this.panY=panY;
    const vm=this.viewportMetrics||{};
    this._fitViewportCssSize=[Number(vm.cssWidth)||0,Number(vm.cssHeight)||0];
    this.updateInfo();
    this.draw();
  }
  reset(){this.viewLock=null;this.rotX=.68;this.rotY=-.72;this.fit()}
  applyViewAngles(name='iso'){
    const views={
      iso:[.68,-.72],
      top:[0,0],
      bottom:[Math.PI,0],
      front:[-Math.PI/2,0],
      back:[Math.PI/2,0],
      left:[Math.PI/2,Math.PI/2],
      right:[Math.PI/2,-Math.PI/2]
    };
    const v=views[name]||views.iso;
    this.rotX=v[0];this.rotY=v[1];
  }
  setView(name='iso'){
    this.viewLock=name;
    this.applyViewAngles(name);
    if(this.bounds)this.fit();else this.draw();
  }
  _handleViewportResize(){
    const changed=this.resize(false),m=this.viewportMetrics||{},fit=this._fitViewportCssSize;
    const current=[Number(m.cssWidth)||0,Number(m.cssHeight)||0];
    const moved=Array.isArray(fit)&&fit.length===2&&(Math.abs(current[0]-Number(fit[0]||0))>1||Math.abs(current[1]-Number(fit[1]||0))>1);
    // R7.8c: Edge/WebView2 może podczas startu przejść przez kilka kolejnych
    // rozmiarów przejściowych. Refit nie może być jednorazowy: kamera ma być
    // ponownie dopasowana po każdej realnej zmianie względem rozmiaru użytego
    // przez ostatni fit(). To nie przebudowuje geometrii ani buforów WebGL.
    if(this.bounds&&moved){
      this._viewportRefitPending=false;
      this.fit();
      return true;
    }
    this.draw();
    return changed;
  }
  resize(redraw=true){const metrics=CaseLabViewport.measure(this.canvas.parentElement||this.canvas,this.canvas,(typeof window!=='undefined'&&window.devicePixelRatio)||1);const changed=CaseLabViewport.applyCanvas(this.canvas,metrics);this.viewportMetrics=metrics;this.viewportAspect=metrics.aspect;if(this.gl)this.gl.viewport(0,0,metrics.pixelWidth,metrics.pixelHeight);if(redraw)this.draw();return changed}
  mul(a,b){const r=new Float32Array(16);for(let c=0;c<4;c++)for(let row=0;row<4;row++)for(let k=0;k<4;k++)r[c*4+row]+=a[k*4+row]*b[c*4+k];return r} persp(f,a,n,fa){const t=1/Math.tan(f/2),r=new Float32Array(16);r[0]=t/a;r[5]=t;r[10]=(fa+n)/(n-fa);r[11]=-1;r[14]=2*fa*n/(n-fa);return r} trans(x,y,z){return new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1])} rx(a){const c=Math.cos(a),s=Math.sin(a);return new Float32Array([1,0,0,0,0,c,s,0,0,-s,c,0,0,0,0,1])} ry(a){const c=Math.cos(a),s=Math.sin(a);return new Float32Array([c,0,-s,0,0,1,0,0,s,0,c,0,0,0,0,1])}
  commitFrame(){
    // R9.5A: pełny rebuild musi zostawić prawidłową klatkę od razu, nawet gdy
    // requestAnimationFrame jest chwilowo opóźniony podczas reparentingu/DWM.
    // Druga klatka w RAF pozostaje jako lekki commit kompozytora.
    if(!this.gl||this.contextLost||(typeof this.gl.isContextLost==='function'&&this.gl.isContextLost()))return false;
    this.drawNow();
    try{this.gl.flush()}catch(_e){}
    if(this.meshes.length){this.sceneReady=true;this.sceneFrameSerial++}
    requestAnimationFrame(()=>{try{this.drawNow();if(this.gl)this.gl.flush()}catch(_e){}});
    return true;
  }
  draw(){
    // Wszystkie szybkie zdarzenia myszy i formularza są scalane do jednej klatki.
    if(this.drawQueued)return;
    this.drawQueued=true;
    requestAnimationFrame(()=>{this.drawQueued=false;this.drawNow()});
  }
  drawNow(){
    const g=this.gl;if(!g||this.contextLost||(typeof g.isContextLost==='function'&&g.isContextLost()))return;
    g.viewport(0,0,this.canvas.width,this.canvas.height);g.colorMask(true,true,true,true);g.depthMask(true);g.clearDepth(1.0);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
    if(!this.meshes.length)return;
    const model=this.mul(this.ry(this.rotY),this.rx(this.rotX)),view=this.trans(this.panX,this.panY,-this.distance),proj=this.persp(Math.PI/4,this.viewportAspect||((this.canvas.width||1)/(this.canvas.height||1)),.1,this.distance+1000),modelView=this.mul(view,model),mvp=this.mul(proj,modelView);
    this.projectTextLabels(mvp,modelView);
    // Z150: kategoria przesuwanego wyświetlacza dostaje tylko dodatkową translację
    // model-space. Pozostałe bufory używają dokładnie tych samych macierzy co wcześniej.
    const matrixCache=new Map();
    const matricesFor=m=>{
      const category=String(m?.category||''),offset=this.categoryPreviewOffsets?.get(category);
      if(!offset)return{model,mvp};
      if(matrixCache.has(category))return matrixCache.get(category);
      const movedModel=this.mul(model,this.trans(offset.x,offset.y,offset.z));
      const pair={model:movedModel,mvp:this.mul(proj,this.mul(view,movedModel))};matrixCache.set(category,pair);return pair;
    };
    const colorFor=m=>this.categoryHighlights?.get(String(m?.category||''))||m.color;
    g.useProgram(this.pr);
    const paint=m=>{
      const mm=matricesFor(m);g.uniformMatrix4fv(this.umodel,false,mm.model);g.uniformMatrix4fv(this.umvp,false,mm.mvp);
      g.bindBuffer(g.ARRAY_BUFFER,m.bp);g.enableVertexAttribArray(this.ap);g.vertexAttribPointer(this.ap,3,g.FLOAT,false,0,0);g.bindBuffer(g.ARRAY_BUFFER,m.bn);g.enableVertexAttribArray(this.an);g.vertexAttribPointer(this.an,3,g.FLOAT,false,0,0);g.uniform3fv(this.ucolor,colorFor(m));g.uniform1f(this.ualpha,m.alpha);g.drawArrays(g.TRIANGLES,0,m.count)
    };
    const tris=this.meshes.filter(m=>m.type!=='line');
    const lines=this.meshes.filter(m=>m.type==='line').sort((a,b)=>(a.layer||0)-(b.layer||0));
    const depthLines=lines.filter(m=>m.depthTest);
    const overlayLines=lines.filter(m=>!m.depthTest);
    const opaqueBase=tris.filter(m=>m.alpha>=.999&&(m.layer||0)<20);
    const transparent=tris.filter(m=>m.alpha<.999);
    const overlay=tris.filter(m=>m.alpha>=.999&&(m.layer||0)>=20).sort((a,b)=>(a.layer||0)-(b.layer||0));
    g.disable(g.BLEND);g.depthMask(true);for(const m of opaqueBase)paint(m);
    if(transparent.length){g.enable(g.BLEND);g.blendFunc(g.SRC_ALPHA,g.ONE_MINUS_SRC_ALPHA);g.depthMask(false);for(const m of transparent)paint(m);g.depthMask(true);g.disable(g.BLEND)}
    for(const m of overlay)paint(m);
    if(lines.length){
      const paintLine=m=>{const mm=matricesFor(m);g.uniformMatrix4fv(this.lineUmvp,false,mm.mvp);g.bindBuffer(g.ARRAY_BUFFER,m.bp);g.enableVertexAttribArray(this.lineAp);g.vertexAttribPointer(this.lineAp,3,g.FLOAT,false,0,0);g.uniform3fv(this.lineUcolor,colorFor(m));g.uniform1f(this.lineUalpha,m.alpha);g.drawArrays(g.LINES,0,m.count)};
      g.useProgram(this.linePr);g.enable(g.BLEND);g.blendFunc(g.SRC_ALPHA,g.ONE_MINUS_SRC_ALPHA);g.depthMask(false);
      g.enable(g.DEPTH_TEST);for(const m of depthLines)paintLine(m);
      g.disable(g.DEPTH_TEST);for(const m of overlayLines)paintLine(m);
      g.enable(g.DEPTH_TEST);g.depthMask(true);g.disable(g.BLEND);
    }
  }
}
