import {useEffect,useState,useRef} from 'react'
import {invoke} from '@tauri-apps/api/core'

type Result={contacts?:boolean;whatsapp?:boolean;ok?:boolean;error?:string;accounts?:number}
export default function Channels({autoCheck=false}:{autoCheck?:boolean}){
  const checked=useRef(false)
  const [status,setStatus]=useState<Result>({})
  const [mail,setMail]=useState('Not checked this session')
  const [note,setNote]=useState('')
  const [busy,setBusy]=useState('')
  useEffect(()=>{
    const refresh=()=>{invoke<Result>('setup_channel',{channel:'status'}).then(setStatus).catch(()=>{})}
    refresh()
    window.addEventListener('focus',refresh)
    return ()=>window.removeEventListener('focus',refresh)
  },[])
  async function setup(channel:string) {
    if(channel==='mail'||channel==='contacts') localStorage.setItem('resume-setup','yes')
    setBusy(channel)
    setNote('')
    try{
      const data=await invoke<Result>('setup_channel',{channel})
      if(!autoCheck && !document.querySelector('.first-run') && data.ok) localStorage.removeItem('resume-setup')
      if(channel==='mail'){
        setMail(data.ok?'Account access verified':data.error||'No account configured')
      }
      if(data.error) throw Error(data.error)
      if(channel==='contacts'){
        setStatus(s=>({...s,contacts:data.ok}))
        setNote(data.ok?'Contacts authorized.':'Allow Contacts for ComrAde in System Settings.')
      } else if(channel==='mail'){
        setNote(data.ok?'Apple Mail connected. Try “Read my unread emails”.':'Add an account in Apple Mail, then check again.')
      } else setNote(data.ok?'Link your phone in WhatsApp if prompted. Review and send drafts there.':'Open WhatsApp and link your phone.')
    }catch(e){if(channel==='mail')setMail(String(e)); setNote(String(e))}finally{setBusy('')}
  }
  useEffect(()=>{
    if(!autoCheck || checked.current) return
    checked.current=true
    void (async()=>{
      await setup('contacts')
      await setup('mail')
    })()
  },[autoCheck])
  return <section className="channels settings-section">
    <h3 className="settings-section-title">Communications</h3>
    <p>Mail sends only after you approve each message. WhatsApp opens a draft for you to send. Local 10-digit numbers use +91.</p>
    {[
      ['contacts','Contacts',status.contacts===undefined?'Checking…':status.contacts?'Allowed':'Not granted',status.contacts?'Check':'Enable'],
      ['mail','Apple Mail',mail,'Check'],
      ['openWhatsApp','WhatsApp',status.whatsapp===undefined?'Checking…':status.whatsapp?'Installed · phone link unverified':'Not detected','Open']
    ].map(([key,label,hint,button])=><div key={key} className="permission">
      <div><strong>{label}</strong><p>{hint}</p></div>
      <button disabled={!!busy} onClick={()=>setup(key)}>{busy===key?'Checking…':button}</button>
    </div>)}
    <p role="status">{note||'Try “WhatsApp Alex saying I’ll be there at six” or “Draft a reply to email one”.'}</p>
  </section>
}
