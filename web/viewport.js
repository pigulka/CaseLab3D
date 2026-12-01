(function(root){
  'use strict';

  function finitePositive(value, fallback=1){
    const n=Number(value);
    return Number.isFinite(n)&&n>0?n:fallback;
  }

  function measure(container, canvas, rawPixelRatio){
    const host=container||canvas||{};
    const cssWidth=Math.max(1,Math.floor(finitePositive(host.clientWidth,finitePositive(canvas&&canvas.clientWidth,1))));
    const cssHeight=Math.max(1,Math.floor(finitePositive(host.clientHeight,finitePositive(canvas&&canvas.clientHeight,1))));
    const sourceRatio=rawPixelRatio==null
      ? finitePositive((typeof window!=='undefined'&&window.devicePixelRatio)||1,1)
      : finitePositive(rawPixelRatio,1);
    // R7.8: Retina/HiDPI without unbounded GPU fill-rate cost.
    const pixelRatio=Math.min(sourceRatio,2);
    const pixelWidth=Math.max(1,Math.round(cssWidth*pixelRatio));
    const pixelHeight=Math.max(1,Math.round(cssHeight*pixelRatio));
    return {cssWidth,cssHeight,pixelRatio,pixelWidth,pixelHeight,aspect:cssWidth/cssHeight};
  }

  function applyCanvas(canvas, metrics){
    if(!canvas||!metrics)return false;
    if(canvas.style){
      canvas.style.width='100%';
      canvas.style.height='100%';
      // R7.8f: visibility belongs to CSS / caller. In particular, the hidden
      // exactViewer canvas must remain display:none while it is resized.
    }
    const changed=canvas.width!==metrics.pixelWidth||canvas.height!==metrics.pixelHeight;
    if(canvas.width!==metrics.pixelWidth)canvas.width=metrics.pixelWidth;
    if(canvas.height!==metrics.pixelHeight)canvas.height=metrics.pixelHeight;
    return changed;
  }

  function observe(container, callback){
    if(!container||typeof callback!=='function')return{disconnect(){}};
    let frame=0;
    const schedule=()=>{
      if(frame&&typeof cancelAnimationFrame==='function')cancelAnimationFrame(frame);
      if(typeof requestAnimationFrame==='function')frame=requestAnimationFrame(()=>{frame=0;callback()});
      else callback();
    };
    let observer=null;
    if(typeof ResizeObserver!=='undefined'){
      observer=new ResizeObserver(schedule);
      observer.observe(container);
    }
    if(typeof window!=='undefined'&&window.addEventListener)window.addEventListener('resize',schedule,{passive:true});
    schedule();
    return{
      disconnect(){
        if(frame&&typeof cancelAnimationFrame==='function')cancelAnimationFrame(frame);
        frame=0;
        if(observer)observer.disconnect();
        if(typeof window!=='undefined'&&window.removeEventListener)window.removeEventListener('resize',schedule);
      }
    };
  }

  const api={measure,applyCanvas,observe};
  root.CaseLabViewport=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:this);
