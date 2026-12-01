(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  if(root)root.CaseLabWebGL=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  // R7.8h: wspólny profil kontekstu dla FAST i STL.
  // Viewer jest nieprzezroczysty, dlatego alpha pozostaje false — zmniejsza to
  // liczbę ścieżek kompozytora. preserveDrawingBuffer pomaga WebView2 utrzymać
  // statyczną klatkę po reparentingu/ukryciu/ponownym pokazaniu okna.
  function contextAttributes(antialias=true,withPowerPreference=true){
    const attrs={
      antialias:!!antialias,
      alpha:false,
      depth:true,
      stencil:false,
      preserveDrawingBuffer:true,
      failIfMajorPerformanceCaveat:false,
    };
    if(withPowerPreference)attrs.powerPreference='default';
    return attrs;
  }

  function tryContext(canvas,type,attrs){
    try{return canvas&&typeof canvas.getContext==='function'?canvas.getContext(type,attrs):null}catch(_e){return null}
  }

  function createContext(canvas){
    const primary=contextAttributes(true,true);
    let gl=tryContext(canvas,'webgl',primary);
    if(gl)return{gl,profile:'default-msaa',attributes:primary};

    // Starsze / zintegrowane GPU potrafią odrzucić kontekst z MSAA albo hintem
    // powerPreference. Druga próba pozostawia depth buffer, ale wyłącza oba
    // elementy opcjonalne.
    const compat=contextAttributes(false,false);
    gl=tryContext(canvas,'webgl',compat);
    if(gl)return{gl,profile:'compat-no-msaa',attributes:compat};

    // Ostatni fallback dla starszych implementacji WebGL1.
    gl=tryContext(canvas,'experimental-webgl',compat);
    if(gl)return{gl,profile:'experimental-webgl',attributes:compat};
    return{gl:null,profile:'unavailable',attributes:compat};
  }

  return{contextAttributes,createContext};
});
