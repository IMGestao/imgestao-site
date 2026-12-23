import {useEffect,useRef} from "react";

// Geographic crops are derived from the same supplied map artwork. Colour
// selection removes neighbouring continents, including their islands.
const masks={
  NA:[[0,0,.43,.53],(h,s)=>h>=12&&h<=65&&s>.29],
  CA:[[.12,.39,.333,.585],(h,s)=> (h>=325||h<13)&&s>.30],
  SA:[[.14,.49,.39,.925],(h,s)=>h>=266&&h<330&&s>.23],
  EU:[[.315,0,.665,.425],(h,s)=>h>65&&h<167&&s>.27],
  AF:[[.305,.375,.615,.855],(h,s)=>h>=188&&h<259&&s>.32],
  AS:[[.53,0,1,.70],(h,s)=>(h>=326||h<13)&&s>.27],
  OC:[[.73,.53,1,.925],(h,s)=>h>=143&&h<190&&s>.27],
  AN:[[0,.84,1,1],(h,s)=>h>=185&&h<=245&&s>=.12&&s<.43]
};
function hue(r,g,b){
  const max=Math.max(r,g,b),min=Math.min(r,g,b),d=max-min;
  if(!d)return [0,0];
  const h=max===r?(g-b)/d:max===g?2+(b-r)/d:4+(r-g)/d;
  return [((h*60)+360)%360,d/max];
}
export default function IsolatedContinent({code,name,subject}){
  const canvas=useRef(null);
  useEffect(()=>{
    if(!masks[code])return;
    let cancelled=false;
    const image=new Image();
    image.onload=()=>{
      if(cancelled||!canvas.current)return;
      const [[left,top,right,bottom],keep]=masks[code];
      const x=Math.floor(image.naturalWidth*left),y=Math.floor(image.naturalHeight*top);
      const w=Math.ceil(image.naturalWidth*right)-x,h=Math.ceil(image.naturalHeight*bottom)-y;
      const temp=document.createElement("canvas");
      temp.width=w;temp.height=h;
      const ctx=temp.getContext("2d",{willReadFrequently:true});
      if(!ctx)return;
      ctx.drawImage(image,x,y,w,h,0,0,w,h);
      const pixels=ctx.getImageData(0,0,w,h),p=pixels.data;
      let minX=w,minY=h,maxX=0,maxY=0;
      for(let i=0;i<p.length;i+=4){
        const [angle,saturation]=hue(p[i],p[i+1],p[i+2]);
        if(keep(angle,saturation)){
          const px=(i/4)%w,py=Math.floor(i/4/w);
          minX=Math.min(px,minX);maxX=Math.max(px,maxX);minY=Math.min(py,minY);maxY=Math.max(py,maxY);
        }else{p[i]=p[i+1]=p[i+2]=255;}
      }
      if(minX>maxX||minY>maxY)return;
      ctx.putImageData(pixels,0,0);
      const pad=Math.ceil(Math.max(maxX-minX,maxY-minY)*.055);
      const cutW=maxX-minX+1,cutH=maxY-minY+1;
      const output=canvas.current;
      output.width=cutW+2*pad;output.height=cutH+2*pad;
      const dest=output.getContext("2d");
      if(!dest)return;
      dest.fillStyle="#fff";dest.fillRect(0,0,output.width,output.height);
      dest.drawImage(temp,minX,minY,cutW,cutH,pad,pad,cutW,cutH);
      output.dataset.ready="true";
    };
    image.src="/observatorio/market/mundo.jpg";
    return ()=>{cancelled=true};
  },[code]);
  if(code==="XX")return <div className="region-no-map"><span aria-hidden="true">?</span><p>{subject?"Localização não determinada":"Origem editorial não identificada"}</p></div>;
  return <canvas ref={canvas} role="img" aria-label={"Mapa isolado de "+name} width="300" height="220"/>;
}
