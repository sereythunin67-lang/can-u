import * as THREE from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {BokehPass} from 'three/addons/postprocessing/BokehPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
export {THREE};
export const W=1920,H=1080;
let seed=11;export const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647;};
export function setup({bg=0x05020a,fog=0x14081f,fogD=0.03,exposure=1.25,bloom=[0.5,0.4,0.78],aperture=0.00012,maxblur=0.008}={}){
  const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
  renderer.setSize(W,H);renderer.setPixelRatio(1);renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=exposure;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;document.body.appendChild(renderer.domElement);
  const scene=new THREE.Scene();scene.background=new THREE.Color(bg);scene.fog=new THREE.FogExp2(fog,fogD);
  const camera=new THREE.PerspectiveCamera(35,W/H,0.1,300);
  const composer=new EffectComposer(renderer);composer.addPass(new RenderPass(scene,camera));
  const bokeh=new BokehPass(scene,camera,{focus:10,aperture,maxblur});composer.addPass(bokeh);
  composer.addPass(new UnrealBloomPass(new THREE.Vector2(W,H),...bloom));composer.addPass(new OutputPass());
  return {renderer,scene,camera,composer,bokeh};
}
// pixel texture from palette
export function pix(pal,{size=16,fn=null}={}){const c=document.createElement('canvas');c.width=c.height=size;const g=c.getContext('2d');
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){g.fillStyle=pal[Math.floor(rnd()*pal.length)];g.fillRect(x,y,1,1);} if(fn)fn(g,size);
  const t=new THREE.CanvasTexture(c);t.magFilter=THREE.NearestFilter;t.minFilter=THREE.NearestFilter;t.colorSpace=THREE.SRGBColorSpace;return t;}
export const PAL={
 blackstone:['#2a2530','#231f29','#302a36','#1c1922','#36303c'],
 deepslate:['#3d3d43','#45454c','#36363b','#4d4d54','#2f2f34'],
 crying:['#200a3a','#3a1466','#5b1f9e','#14072a','#7a32c8'],
 gold:['#f8d74a','#e9b92c','#fff08a','#c9961c','#f2c838'],
 stone:['#7a7a7a','#6e6e6e','#868686','#626262','#8f8f8f'],
 lava:['#ff7a00','#ffb000','#e84a00','#ffd34a','#c83200'],
 netherite:['#3b3437','#443c40','#322c2f','#4d4448','#2a2427'],
 iron:['#c8c8c8','#b0b0b0','#d8d8d8','#9a9a9a'],
 oak:['#9c7f4e','#a88a59','#8f7345','#b4945f'],
};
const texCache={};export function mat(name,{emis=0,rough=0.92,metal=0}={}){const k=name+emis;if(texCache[k])return texCache[k];
  const t=pix(PAL[name]);const m=new THREE.MeshStandardMaterial({map:t,roughness:rough,metalness:metal});if(emis){m.emissiveMap=t;m.emissive=new THREE.Color(0xffffff);m.emissiveIntensity=emis;}
  return texCache[k]=m;}
const BOX=new THREE.BoxGeometry(1,1,1);
export function block(parent,x,y,z,m,s=1){const b=new THREE.Mesh(BOX,m);b.position.set(x,y,z);b.scale.setScalar(s);b.castShadow=b.receiveShadow=true;parent.add(b);return b;}
export function cuboid(parent,x,y,z,w,h,d,m){const b=new THREE.Mesh(BOX,m);b.position.set(x,y,z);b.scale.set(w,h,d);b.castShadow=b.receiveShadow=true;parent.add(b);return b;}
// Minecraft-proportioned character with pixel face. units: 1 block = 16px
export function character(o){
  const px=1/16;const g=new THREE.Group();
  const solid=(pal)=>{const t=pix(pal,{size:8});return new THREE.MeshStandardMaterial({map:t,roughness:0.85});};
  const skinM=solid(o.skin);const bodyM=solid(o.body);const legM=solid(o.legs||o.body);const armM=solid(o.arms||o.body);
  // face texture 8x8
  const faceC=document.createElement('canvas');faceC.width=faceC.height=8;const fg=faceC.getContext('2d');
  for(let y=0;y<8;y++)for(let x=0;x<8;x++){fg.fillStyle=o.skin[Math.floor(rnd()*o.skin.length)];fg.fillRect(x,y,1,1);}
  if(o.hair){fg.fillStyle=o.hair;fg.fillRect(0,0,8,2);fg.fillRect(0,2,1,2);fg.fillRect(7,2,1,2);}
  if(o.brow){fg.fillStyle=o.brow;fg.fillRect(1,3,2,1);fg.fillRect(5,3,2,1);}
  fg.fillStyle=o.eyeWhite||'#ffffff';fg.fillRect(1,4,2,1);fg.fillRect(5,4,2,1);
  fg.fillStyle=o.pupil||'#2a1a5a';fg.fillRect(2,4,1,1);fg.fillRect(5,4,1,1);
  if(o.mouth){fg.fillStyle=o.mouth;fg.fillRect(3,6,2,1);}
  const faceT=new THREE.CanvasTexture(faceC);faceT.magFilter=faceT.minFilter=THREE.NearestFilter;faceT.colorSpace=THREE.SRGBColorSpace;
  const faceM=new THREE.MeshStandardMaterial({map:faceT,roughness:0.85});
  if(o.glowEyes){const e=document.createElement('canvas');e.width=e.height=8;const eg=e.getContext('2d');eg.fillStyle='#000';eg.fillRect(0,0,8,8);eg.fillStyle='#fff';eg.fillRect(1,4,2,1);eg.fillRect(5,4,2,1);
    const et=new THREE.CanvasTexture(e);et.magFilter=et.minFilter=THREE.NearestFilter;faceM.emissiveMap=et;faceM.emissive=new THREE.Color(o.glowEyes);faceM.emissiveIntensity=3;}
  const head=new THREE.Group();head.position.y=24*px;g.add(head);
  const headSide=o.hood?solid(o.hood):skinM;
  const hm=new THREE.Mesh(BOX,[headSide,headSide,o.hood?headSide:skinM,skinM,faceM,headSide]);hm.scale.setScalar(8*px);hm.position.y=4*px;hm.castShadow=true;head.add(hm);
  const body=cuboid(g,0,18*px,0,8*px,12*px,4*px,bodyM);
  const mkLimb=(x,y,m)=>{const p=new THREE.Group();p.position.set(x,y,0);g.add(p);cuboid(p,0,-6*px,0,4*px,12*px,4*px,m);return p;};
  const armL=mkLimb(-6*px,24*px,armM),armR=mkLimb(6*px,24*px,armM);
  const legL=mkLimb(-2*px,12*px,legM),legR=mkLimb(2*px,12*px,legM);
  // hands skin tips
  [armL,armR].forEach(a=>cuboid(a,0,-11*px,0,4.1*px,2*px,4.1*px,skinM));
  if(o.robe){cuboid(g,0,7*px,0,9*px,14*px,5*px,bodyM);legL.visible=legR.visible=false;}
  if(o.crown){const gm=mat('gold',{emis:0.25,rough:0.4,metal:0.6});cuboid(head,0,8.6*px,0,8.6*px,1.4*px,8.6*px,gm);
    for(const [x,z] of [[-3.5,-3.5],[3.5,-3.5],[-3.5,3.5],[3.5,3.5],[0,4],[0,-4],[4,0],[-4,0]])cuboid(head,x*px,10*px,z*px,1.4*px,2.2*px,1.4*px,gm);
    const gem=new THREE.MeshStandardMaterial({color:0xff1040,emissive:0xff1040,emissiveIntensity:2.5});cuboid(head,0,8.6*px,4.4*px,1.5*px,1.5*px,0.4*px,gem);}
  if(o.cape){const cm=solid(o.cape);const c=new THREE.Group();c.position.set(0,24*px,-2.4*px);g.add(c);cuboid(c,0,-10*px,0,10*px,20*px,0.8*px,cm);g.userData.cape=c;}
  if(o.armor){const am=mat('netherite',{rough:0.45,metal:0.7});cuboid(g,0,18*px,0,9*px,12.5*px,5*px,am);[armL,armR].forEach(a=>cuboid(a,0,-3*px,0,4.8*px,6*px,4.8*px,am));
    const hl=new THREE.Mesh(BOX,[am,am,am,am,new THREE.MeshStandardMaterial({color:0,transparent:true,opacity:0}),am]);}
  g.traverse(m=>{if(m.isMesh){m.castShadow=true;m.receiveShadow=true;}});
  Object.assign(g.userData,{head,armL,armR,legL,legR,body});return g;
}
export function signTex(text,{w=256,h=128,bg='#8a6a3c',fg='#111'}={}){const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d');
  for(let y=0;y<h;y+=8)for(let x=0;x<w;x+=8){g.fillStyle=PAL.oak[Math.floor(rnd()*4)];g.fillRect(x,y,8,8);}
  g.fillStyle=fg;g.font='bold 38px monospace';g.textAlign='center';g.textBaseline='middle';text.split('\n').forEach((l,i,a)=>g.fillText(l,w/2,h/2+(i-(a.length-1)/2)*42));
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=8;return t;}
export function particles(scene,n,{color=0xc090ff,size=0.08,box=[40,24,40]}={}){const pos=new Float32Array(n*3),base=[];for(let i=0;i<n;i++)base.push([(rnd()-.5)*box[0],(rnd()-.5)*box[1],(rnd()-.5)*box[2],0.2+rnd()*0.6]);
  const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.BufferAttribute(pos,3));const p=new THREE.Points(geo,new THREE.PointsMaterial({color,size,transparent:true,opacity:0.85,depthWrite:false}));scene.add(p);
  return t=>{for(let i=0;i<n;i++){const b=base[i];pos[i*3]=b[0]+Math.sin(t*0.5+i)*0.3;pos[i*3+1]=((b[1]+t*b[3]+box[1]/2)%box[1])-box[1]/2;pos[i*3+2]=b[2];}geo.attributes.position.needsUpdate=true;};}
export const ease=t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;
export const shake=(t,a=0.02)=>[Math.sin(t*7.3)*a+Math.sin(t*13.1)*a*0.4,Math.sin(t*6.1+1)*a+Math.sin(t*11.7)*a*0.4];
export function sun(scene,{color=0xffe0c0,int=2.4,pos=[6,12,8],size=12}={}){const l=new THREE.DirectionalLight(color,int);l.position.set(...pos);l.castShadow=true;l.shadow.mapSize.set(2048,2048);
  const c=l.shadow.camera;c.left=c.bottom=-size;c.right=c.top=size;c.near=0.5;c.far=60;l.shadow.bias=-0.0005;scene.add(l);return l;}
