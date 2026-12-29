import Channels from './Channels'
import { useEffect, useState, useRef } from 'react'
import { invoke } from '@tauri-apps/api/core'

type Access = Record<string,boolean>
const rows = [
  ['mic','Microphone','Listen for “Comrade” and speak hands-free.'],
  ['screen','Screen Recording','Read only the window you choose in Screen Guide.'],
  ['access','Accessibility','Type in focused fields and press buttons after review.']
]

export default function Setup({finish,connectApps}:{connectApps:boolean;finish:(voice:boolean)=>void}) {
  const [access,setAccess]=useState<Access>({})
  const [error,setError]=useState('')
  const [test,setTest]=useState('')
  const verify=async()=>{
    setTest('Testing…')
    try {
      const r=await invoke<{ok?:boolean,error?:string}>('setup_channel',{channel:'controls'})
      setTest(r.ok?'Typing and button press verified.':r.error||'Test failed.')
    } catch(e){setTest(String(e))}
  }
  const tested=useRef(false)
  useEffect(()=>{
    if(connectApps && access.access && !tested.current){
      tested.current=true
      void verify()
    }
  },[connectApps,access.access])
  const refresh = async (action='status') => {
    try {
      const result=await invoke<Access>('permissions',{action})
      if(!result) throw Error('Permission helper unavailable.')
      setAccess(result)
      if(!result.access) setTest('')
      setError('')
    } catch(e){setError(String(e))}
  }
  useEffect(()=>{
    localStorage.setItem('resume-setup','yes')
    const update=()=>{void refresh()}
    update()
    const timer=setInterval(update,3500)
    window.addEventListener('focus',update)
    return ()=>{clearInterval(timer);window.removeEventListener('focus',update)}
  },[])
  return <section className="first-run" role="dialog" aria-label="Set up ComrAde">
    <small>COMRADE &nbsp; / &nbsp; ON THIS MAC</small>
    <h2>Set up ComrAde</h2>
    <p>AI runs on this Mac. Mail and WhatsApp use your existing accounts and their own internet connections.</p>
    <p>Setup stays open across restarts until you choose a voice mode. <button onClick={()=>refresh()}>Refresh</button></p>
    {rows.map(([key,title,description])=><div className="permission" key={key}>
      <div><strong>{title} · <span className={access[key]?'allowed':''}>{access[key]===undefined?'Checking…':access[key]?'Allowed':'Not granted'}</span></strong><p>{description}</p></div>
      <button disabled={access[key]} onClick={()=>refresh(key)}>{access[key]?'Allowed':'Enable'}</button>
    </div>)}
    <button disabled={!access.access || test==='Testing…'} onClick={verify}>Test typing and clicking in a sample window</button>
    <p role="status">{access.access && (test||'Controls not tested yet.')}</p>
    <Channels autoCheck={connectApps}/>
    <p>{error || 'In System Settings, allow ComrAde. macOS may ask you to reopen the app. You can change these choices later in Settings.'}</p>
    <button className="settings-save" disabled={!access.mic} onClick={()=>finish(true)}>Hands-free · say “Comrade”</button>
    <button className="text-only" onClick={()=>finish(false)}>Manual · click the orb or type</button>
  </section>
}
