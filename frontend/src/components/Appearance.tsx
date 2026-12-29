import {createContext, useContext} from 'react'
import Orb from './Orb'

export const defaults = {design:'Reactor', hue:0, size:100}
export const Appearance = createContext(defaults)
export function readLook(){
  try { return {...defaults,...JSON.parse(localStorage.getItem('orb-v1') || '{}')} }
  catch { return defaults }
}
export function OrbSettings({update}:{update:(look:typeof defaults)=>void}){
  const look=useContext(Appearance)
  return <section className="settings-section">
    <h3 className="settings-section-title">Orb appearance · saves automatically</h3>
    <div className="preview"><Orb state="SLEEPING" onClick={()=>{}} preview/></div>
    <label className="setting-item">Design<select className="settings-select" value={look.design} onChange={e=>update({...look,design:e.target.value})}>
      {['Reactor','Halo','Plasma'].map(x=><option key={x}>{x}</option>)}
    </select></label>
    <label className="setting-item">Color<input className="spectrum" type="range" max="360" value={look.hue} onChange={e=>update({...look,hue:+e.target.value})}/></label>
    <label className="setting-item">Size · {look.size}%<input type="range" min="65" max="110" step="5" value={look.size} onChange={e=>update({...look,size:+e.target.value})}/></label>
    <button className="settings-action" onClick={()=>update(defaults)}>Restore original orb</button>
  </section>
}
