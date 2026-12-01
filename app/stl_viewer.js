class CaseLabSTLViewer {
  constructor(canvas, overlay, info) {
    this.canvas=canvas; this.overlay=overlay; this.info=info;
    const contextResult=CaseLabWebGL.createContext(this.canvas);
    this.gl=contextResult.gl; this.glProfile=contextResult.profile; this.glContextAttributes=contextResult.attributes;
    this.contextLost=false; this.contextReloadTimer=0;
    canvas.addEventListener('webglcontextlost',e=>{
      e.preventDefault(); this.contextLost=true;
      if(this.overlay){this.overlay.textContent='Utracono kontekst WebGL STL — oczekiwanie na odzyskanie…';this.overlay.style.display='flex'}
      clearTimeout(this.contextReloadTimer); this.contextReloadTimer=setTimeout(()=>location.reload(),2500);
    },false);
    canvas.addEventListener('webglcontextrestored',()=>this._restoreContextResources(),false);
    this.vertices=null; this.normals=null; this.center=[0,0,0]; this.radius=1;
    this.rotX=-0.65; this.rotY=0.75; this.panX=0; this.panY=0; this.distance=3;
    this.fitDistance=3; this.minDistance=0.75; this.maxDistance=100;
    this.drag=false; this.mode='rotate'; this.last=[0,0];
    this.drawQueued=false; this.viewportAspect=1; this.viewportMetrics=null; this.viewportObserver=null;
    if(!this.gl){overlay.textContent='WebGL nie jest dostępny w tej przeglądarce';return;}
    this.initGL(); this.bind();
    this.viewportObserver=CaseLabViewport.observe(this.canvas.parentElement||this.canvas,()=>this.resize());
    this.resize(); this.draw();
  }
  _restoreContextResources(){
    clearTimeout(this.contextReloadTimer);this.contextReloadTimer=0;this.contextLost=false;
    if(!this.gl)return;
    try{
      // vertices/normals są kopiami CPU, więc po odzyskaniu kontekstu możemy
      // utworzyć program i bufory od nowa bez ponownego pobierania STL.
      this.pr=null;this.bp=null;this.bn=null;this.drawQueued=false;
      this.initGL();
      if(this.vertices&&this.normals){
        const g=this.gl;
        g.bindBuffer(g.ARRAY_BUFFER,this.bp);g.bufferData(g.ARRAY_BUFFER,this.vertices,g.STATIC_DRAW);
        g.bindBuffer(g.ARRAY_BUFFER,this.bn);g.bufferData(g.ARRAY_BUFFER,this.normals,g.STATIC_DRAW);
      }
      this.resize(false);this.draw();
      if(this.overlay)this.overlay.style.display='none';
    }catch(_e){
      clearTimeout(this.contextReloadTimer);this.contextReloadTimer=setTimeout(()=>location.reload(),250);
    }
  }
  shader(type,src){const g=this.gl,s=g.createShader(type);g.shaderSource(s,src);g.compileShader(s);if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw new Error(g.getShaderInfoLog(s));return s}
  initGL(){const g=this.gl;
    const vs=`attribute vec3 p;attribute vec3 n;uniform mat4 mvp;uniform mat4 model;varying vec3 vn;varying vec3 vp;void main(){vec4 wp=model*vec4(p,1.0);vp=wp.xyz;vn=mat3(model)*n;gl_Position=mvp*vec4(p,1.0);}`;
    const fs=`precision mediump float;varying vec3 vn;varying vec3 vp;void main(){vec3 N=normalize(vn);vec3 L=normalize(vec3(.45,.65,1.0));float d=max(dot(N,L),0.0);float a=.28+d*.72;gl_FragColor=vec4(vec3(.18,.52,.82)*a+vec3(.08),1.0);}`;
    const pr=g.createProgram();g.attachShader(pr,this.shader(g.VERTEX_SHADER,vs));g.attachShader(pr,this.shader(g.FRAGMENT_SHADER,fs));g.linkProgram(pr);if(!g.getProgramParameter(pr,g.LINK_STATUS))throw new Error(g.getProgramInfoLog(pr));
    this.pr=pr;this.ap=g.getAttribLocation(pr,'p');this.an=g.getAttribLocation(pr,'n');this.umvp=g.getUniformLocation(pr,'mvp');this.umodel=g.getUniformLocation(pr,'model');
    this.bp=g.createBuffer();this.bn=g.createBuffer();g.enable(g.DEPTH_TEST);g.enable(g.CULL_FACE);g.cullFace(g.BACK);g.clearColor(.965,.975,.985,1);
  }
  bind(){this.canvas.addEventListener('contextmenu',e=>e.preventDefault());
    this.canvas.addEventListener('mousedown',e=>{this.drag=true;this.last=[e.clientX,e.clientY];this.mode=(e.button===2||e.shiftKey)?'pan':'rotate'});
    window.addEventListener('mouseup',()=>this.drag=false);window.addEventListener('mousemove',e=>{if(!this.drag)return;const dx=e.clientX-this.last[0],dy=e.clientY-this.last[1];this.last=[e.clientX,e.clientY];if(this.mode==='rotate'){this.rotY+=dx*.01;this.rotX+=dy*.01}else{this.panX+=dx/this.canvas.clientHeight*this.distance;this.panY-=dy/this.canvas.clientHeight*this.distance}this.draw()});
    this.canvas.addEventListener('wheel',e=>{
      e.preventDefault();
      // Różne myszy i touchpady wysyłają bardzo różne wartości deltaY.
      // Normalizacja oraz ograniczenie jednego kroku zapobiegają „przeskoczeniu”
      // kamery przez model, po którym zoom sprawiał wrażenie zablokowanego.
      let delta=e.deltaY;
      if(e.deltaMode===1) delta*=16;
      else if(e.deltaMode===2) delta*=this.canvas.clientHeight;
      delta=Math.max(-180,Math.min(180,delta));
      const factor=Math.exp(delta*0.0018); // w dół = oddal, w górę = przybliż
      this.distance=Math.max(this.minDistance,Math.min(this.maxDistance,this.distance*factor));
      this.updateInfo();
      this.draw();
    },{passive:false});
  }
  parse(buf){const dv=new DataView(buf);let binary=false,count=0;if(buf.byteLength>=84){count=dv.getUint32(80,true);binary=84+count*50===buf.byteLength}
    const v=[],n=[];if(binary){let o=84;for(let i=0;i<count;i++,o+=50){const nx=dv.getFloat32(o,true),ny=dv.getFloat32(o+4,true),nz=dv.getFloat32(o+8,true);for(let j=0;j<3;j++){const q=o+12+j*12;v.push(dv.getFloat32(q,true),dv.getFloat32(q+4,true),dv.getFloat32(q+8,true));n.push(nx,ny,nz)}}}
    else{const text=new TextDecoder().decode(buf),re=/facet\s+normal\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)[\s\S]*?vertex\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)[\s\S]*?vertex\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)[\s\S]*?vertex\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)/g;let m;while((m=re.exec(text))){const nn=[+m[1],+m[2],+m[3]];for(let j=0;j<3;j++){v.push(+m[4+j*3],+m[5+j*3],+m[6+j*3]);n.push(...nn)}}}
    if(!v.length)throw new Error('Nie udało się odczytać trójkątów STL');return {v:new Float32Array(v),n:new Float32Array(n)};
  }
  async load(url,name='model.stl'){this.currentName=name;this.overlay.textContent='Wczytywanie STL…';this.overlay.style.display='flex';const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw new Error('Nie udało się pobrać STL');const data=this.parse(await r.arrayBuffer());this.vertices=data.v;this.normals=data.n;this.computeBounds();const g=this.gl;g.bindBuffer(g.ARRAY_BUFFER,this.bp);g.bufferData(g.ARRAY_BUFFER,this.vertices,g.STATIC_DRAW);g.bindBuffer(g.ARRAY_BUFFER,this.bn);g.bufferData(g.ARRAY_BUFFER,this.normals,g.STATIC_DRAW);this.fit();this.overlay.style.display='none';this.updateInfo();this.draw()}
  computeBounds(){let mn=[Infinity,Infinity,Infinity],mx=[-Infinity,-Infinity,-Infinity];for(let i=0;i<this.vertices.length;i+=3)for(let j=0;j<3;j++){const x=this.vertices[i+j];mn[j]=Math.min(mn[j],x);mx[j]=Math.max(mx[j],x)}this.center=mn.map((x,j)=>(x+mx[j])/2);this.radius=Math.max(1,Math.hypot(mx[0]-mn[0],mx[1]-mn[1],mx[2]-mn[2])/2)}
  fit(){
    this.resize(false);
    this.panX=this.panY=0;
    // Dopasowanie do całego modelu musi uwzględniać nie tylko promień bryły,
    // ale także proporcje aktualnego okna WebGL. Przy wąskim lub niskim panelu
    // poprzednie stałe 2.7*r zostawiało część modelu poza kadrem.
    const aspect=this.viewportAspect||((this.canvas.width||1)/(this.canvas.height||1));
    const vFov=Math.PI/4;
    const hFov=2*Math.atan(Math.tan(vFov/2)*aspect);
    const limitingFov=Math.max(0.12,Math.min(vFov,hFov));
    const margin=1.18; // około 15% wolnej ramki wokół całego STL
    this.fitDistance=Math.max((this.radius/Math.sin(limitingFov/2))*margin,1);
    this.minDistance=Math.max(this.radius*0.85,0.25);
    this.maxDistance=Math.max(this.radius*100,this.fitDistance*25);
    this.distance=this.fitDistance;
    this.updateInfo();
    this.draw();
  }
  updateInfo(){
    if(!this.info||!this.vertices)return;
    const zoom=Math.round(this.fitDistance/this.distance*100);
    const tris=(this.vertices.length/9).toLocaleString('pl-PL');
    this.info.textContent=`${this.currentName||'model.stl'} · ${tris} trójkątów · zoom ${zoom}%`;
  }
  reset(){this.rotX=-.65;this.rotY=.75;this.fit()}
  resize(redraw=true){const metrics=CaseLabViewport.measure(this.canvas.parentElement||this.canvas,this.canvas,(typeof window!=='undefined'&&window.devicePixelRatio)||1);const changed=CaseLabViewport.applyCanvas(this.canvas,metrics);this.viewportMetrics=metrics;this.viewportAspect=metrics.aspect;if(this.gl)this.gl.viewport(0,0,metrics.pixelWidth,metrics.pixelHeight);if(redraw)this.draw();return changed}
  mul(a,b){const r=new Float32Array(16);for(let c=0;c<4;c++)for(let row=0;row<4;row++)for(let k=0;k<4;k++)r[c*4+row]+=a[k*4+row]*b[c*4+k];return r}
  persp(f,a,n,fa){const t=1/Math.tan(f/2),r=new Float32Array(16);r[0]=t/a;r[5]=t;r[10]=(fa+n)/(n-fa);r[11]=-1;r[14]=2*fa*n/(n-fa);return r}
  trans(x,y,z){const r=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1]);return r}
  rx(a){const c=Math.cos(a),s=Math.sin(a);return new Float32Array([1,0,0,0,0,c,s,0,0,-s,c,0,0,0,0,1])}
  ry(a){const c=Math.cos(a),s=Math.sin(a);return new Float32Array([c,0,-s,0,0,1,0,0,s,0,c,0,0,0,0,1])}
  draw(){if(this.drawQueued)return;this.drawQueued=true;requestAnimationFrame(()=>{this.drawQueued=false;this.drawNow()})}
  drawNow(){const g=this.gl;if(!g||this.contextLost||(typeof g.isContextLost==='function'&&g.isContextLost()))return;this.resizeGuard=true;g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);if(!this.vertices)return;g.useProgram(this.pr);g.bindBuffer(g.ARRAY_BUFFER,this.bp);g.enableVertexAttribArray(this.ap);g.vertexAttribPointer(this.ap,3,g.FLOAT,false,0,0);g.bindBuffer(g.ARRAY_BUFFER,this.bn);g.enableVertexAttribArray(this.an);g.vertexAttribPointer(this.an,3,g.FLOAT,false,0,0);
    let model=this.mul(this.ry(this.rotY),this.rx(this.rotX));model=this.mul(model,this.trans(-this.center[0],-this.center[1],-this.center[2]));let view=this.trans(this.panX,this.panY,-this.distance);const near=Math.max(0.01,this.distance-this.radius*1.8);const far=Math.max(near+10,this.distance+this.radius*8);let proj=this.persp(Math.PI/4,this.viewportAspect||((this.canvas.width||1)/(this.canvas.height||1)),near,far);let mvp=this.mul(proj,this.mul(view,model));g.uniformMatrix4fv(this.umodel,false,model);g.uniformMatrix4fv(this.umvp,false,mvp);g.drawArrays(g.TRIANGLES,0,this.vertices.length/3)}
}
