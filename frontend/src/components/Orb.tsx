import { Appearance } from './Appearance'
import { useContext, useEffect, useRef } from 'react'

type State = 'SLEEPING' | 'LISTENING' | 'THINKING' | 'SPEAKING'
const tau = Math.PI * 2

// Orthographic projection of a rotating, rippling shell inside a machined iris.
function paint(c: CanvasRenderingContext2D, t: number, state: State, design:string) {
  const active = state !== 'SLEEPING'
  const speed = state === 'THINKING' ? 2.4 : active ? 1.35 : .42
  const pulse = Math.sin(t * (state === 'SPEAKING' ? 11 : active ? 5 : 1.7))
  const radius = 78 + (active ? 6 : 2) * pulse
  c.save()
  c.clearRect(-180,-180,360,360)
  const ring = (r: number, width: number, ink: string | CanvasGradient, a=0, b=tau) => {
    c.beginPath(); c.arc(0,0,r,a,b); c.lineWidth=width; c.strokeStyle=ink; c.stroke()
  }
  const glow = (r: number, colors: string[]) => {
    const g=c.createRadialGradient(0,0,0,0,0,r)
    colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v))
    c.fillStyle=g; c.beginPath(); c.arc(0,0,r,0,tau); c.fill()
  }
  glow(179,['#ff320b88','#ff181261','#ec120e22','#ff131000'])
  const metal=c.createLinearGradient(-58,-120,60,120)
  ;['#f0f4fa','#5b606a','#191d24','#898f9a','#282832','#101117','#9ea9b7','#26272d'].forEach((s,i)=>metal.addColorStop(i/7,s))
  if (design==='Halo') {
    for(let i=0;i<6;i++){
      const angle=t*speed*(i%2?1:-1)*.5+i
      ring(106+i*8,1.4,'#ff725aab')
      ring(106+i*8,3,'#ffb699',angle,angle+1.2)
    }
  } else if(design==='Plasma'){
    c.scale(1.42,1.42)
  } else {
  ring(148,.6,'#cc716957')
  for(let i=0;i<180;i++){
    const a=i*tau/180
    ring(i%15===0?148:146,i%15===0?11:i%5===0?6:2.5,i%15===0?'#ff674a':'#acaaa991',a,a+.006)
  }
  for (let j=0;j<3;j++) {
    const a=t*speed*.21+j*tau/3
    ring(139,1,'#ff4936',a,a+1.1)
    ring(139,3,'#ffa18a',a,a+.09)
    ring(139,1,'#6c6f76',a+1.2,a+1.93)
  }
  ring(114,37,'#090a0e')
  for(let i=0;i<12;i++){
    const a=i*tau/12-t*speed*.065
    const b=a+tau/12-.033
    ring(125,13,metal,a,b)
    ring(131,.9,'#f2ede899',a+.01,b)
    ring(123,8,'#08090e99',a+.04,b-.03)
    ring(119,1.4,'#ff452c',a+.08,b-.14)
    ring(112,9,metal,a+.09,b+.105)
    ring(112,6,'#101014c9',a+.09,b+.105)
    ring(105,2,'#ff3e23',a+.14,b+.11)
    ring(105,1,'#ffe0b9',a+.14,b-.09)
  }
  for(let i=0;i<96;i++){
    const a=i*tau/96+t*speed*.15
    ring(99,6,i%4===0?'#ff6344':'#783934',a,a+.033)
  }
  }
  glow(98,['#ffdfaa','#ff3924','#990906','#2b0206','#070309'])
  c.globalCompositeOperation='lighter'
  const phase=t*speed
  for(let j=0;j<43;j++){
    const v=(j/42-.5)*2.9
    c.beginPath()
    for(let i=0;i<=108;i++){
      const a=tau*i/108
      const r=radius+5*Math.sin(5*a+3*v+phase*2)+3*Math.cos(7*v-3*a+phase)
      const lat=v+.09*Math.sin(4*a+v*3+phase*2)
      const x=r*Math.cos(lat)*Math.cos(a+phase*.35)
      const y=r*Math.sin(lat), z=r*Math.cos(lat)*Math.sin(a+phase*.35)
      const tilt=.85+.25*Math.sin(phase)
      const h=y*Math.cos(tilt)-z*Math.sin(tilt)
      c.lineTo(.91*x-.415*h,.415*x+.91*h)
    }
    c.strokeStyle=j%5===0?'#ff643b93':'#ff321c61'; c.lineWidth=j%5===0?1:.6; c.stroke()
  }
  for(let i=0;i<360;i++){
    const a=i*2.39996+phase*.33
    const r=12+75*Math.sqrt((i*37%359)/359)
    const size=.45+1.15*(1+Math.sin(i+phase*3))*.5
    c.fillStyle=i%7===0?'#fff4be':'#ff5332'
    c.fillRect(Math.cos(a)*r,Math.sin(a)*r,size,size)
  }
  glow(54+pulse*5,['#fffad8','#ff7945','#ff2c1066','#ff220000'])
  const flare=c.createLinearGradient(-151,0,151,0)
  ;['#ff230000','#ff482e99','#fff8d7','#ff482e99','#ff230000'].forEach((s,i)=>flare.addColorStop(i/4,s))
  c.fillStyle=flare; c.fillRect(-151,-.65,302,1.3)
  c.globalCompositeOperation='source-over'
  c.restore()
}

export default function Orb({state,onClick,preview,label}:{label?:string,state:State,onClick:()=>void,preview?:boolean}) {
  const {design,hue,size}=useContext(Appearance)
  const ref=useRef<HTMLCanvasElement>(null)
  useEffect(()=>{
    const canvas=ref.current!
    const ctx=canvas.getContext('2d')
    if(!ctx) return
    const scale=Math.min(2,window.devicePixelRatio||1)
    canvas.width=canvas.height=360*scale
    ctx.setTransform(scale,0,0,scale,180*scale,180*scale)
    const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
    let frame=0, last=-100
    const render=(now:number)=>{
      if(now-last>=(state==='SLEEPING'?50:30)){ paint(ctx,now/1000,state,design); last=now }
      if(!reduced) frame=requestAnimationFrame(render)
    }
    render(performance.now())
    return ()=>cancelAnimationFrame(frame)
  },[state,design])
  return <button disabled={preview} aria-hidden={preview} style={{filter:`hue-rotate(${hue}deg)`,scale:size/100}} className="reactor" onClick={onClick} title={label} aria-label={label || (state==='SLEEPING'?'Start voice input':'Stop')}>
    <canvas ref={ref} aria-hidden="true"/>
  </button>
}
