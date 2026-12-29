import {useState} from 'react'
import {invoke} from '@tauri-apps/api/core'

export default function Brand({compact=false}:{compact?:boolean}){
  const [open,setOpen]=useState(false)
  const [error,setError]=useState(false)
  return <span className="brand" onMouseLeave={()=>setOpen(false)}
    onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setOpen(false)}}
    onKeyDown={e=>{if(e.key==='Escape'){e.stopPropagation();setOpen(false)}}}>
    Comr<button className="creator-a" aria-label="About Akash Rathaur" aria-expanded={open}
      onMouseEnter={()=>setOpen(true)} onFocus={()=>setOpen(true)} onClick={()=>setOpen(true)}>A</button>de
    {open && <span className="creator-card" role="group" aria-label="Creator profiles">
      <b>Akash Rathaur</b>
      <span>{compact?'Creator of ComrAde':'I built ComrAde to keep your AI assistant on your Mac.'}</span>
      {!compact && <span>@akashsrathaur</span>}
      <span className="profiles">{['Instagram','LinkedIn','GitHub','X'].map(site=>
        <button key={site} title={site+' · @akashsrathaur'} onClick={()=>invoke('creator_link',{site}).catch(()=>setError(true))}>{site}</button>)}</span>
      {error && <span>Couldn’t open browser.</span>}
    </span>}
  </span>
}
