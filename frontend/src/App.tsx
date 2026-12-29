import Brand from './components/Brand'
import { Appearance, readLook } from './components/Appearance'
import { useState, useEffect, useRef } from 'react'
import { listen } from '@tauri-apps/api/event'
import { invoke } from '@tauri-apps/api/core'
import Setup from './components/Setup'
import Orb from './components/Orb'
import ChatWindow from './components/ChatWindow'
import SettingsPanel from './components/SettingsPanel'

type State = 'SLEEPING' | 'LISTENING' | 'THINKING' | 'SPEAKING'
interface Message { role: 'user' | 'assistant' | 'system'; content: string; timestamp: number }
interface Approval { id: string; prompt: string; delivery?: "Email" | "WhatsApp" }

export default function App() {
  const [look,setLook]=useState(readLook)
  const control=(action:string)=>invoke('window_control',{action}).catch(e=>report(String(e)))
  const [state, setState] = useState<State>('SLEEPING')
  const [messages, setMessages] = useState<Message[]>([])
  const [showChat, setShowChat] = useState(false)
  const [connectApps,setConnectApps]=useState(false)
  const [setup,setSetup] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [statusText, setStatusText] = useState('Connecting to ComrAde…')
  const [approval, setApproval] = useState<Approval | null>(null)
  const [island, setIsland] = useState<'open'|'closing'|'compact'>('open')
  const expand = () => {
    setIsland('open')
    invoke('island', {compact:false}).catch(e => report(String(e)))
  }
  useEffect(() => {
    if (island !== 'closing') return
    const timer = window.setTimeout(() => {
      setIsland('compact')
      invoke('island', {compact:true}).catch(e => { expand(); report(String(e)) })
    }, 320)
    return () => clearTimeout(timer)
  }, [island])
  const [dissolve,setDissolve]=useState(false)
  const [revealed,setRevealed]=useState(false)
  const [hover,setHover]=useState(false)
  const returned = useRef(false)
  const [armed,setArmed]=useState(false)
  const busy = !armed && state !== "SLEEPING"
  useEffect(()=>{
    setDissolve(false)
    if(island!=='compact' || hover || busy) return
    // The backend has already waited five seconds after an unanswered wake or a reply.
    const timer = window.setTimeout(()=>setDissolve(true),returned.current ? 80 : 5000)
    return ()=>clearTimeout(timer)
  },[island,hover,busy])
  useEffect(()=>{
    if(!dissolve || island!=='compact' || hover || busy) return
    const timer=window.setTimeout(async ()=>{
      await invoke('hide_window')
      setDissolve(false)
    },430)
    return ()=>clearTimeout(timer)
  },[dissolve,island,hover,busy])
  const stayOpen=useRef(false)
  const nextRequest=useRef<null|(()=>void)>(null)
  const [automatic, setAutomatic] = useState(false)

  useEffect(() => {
    if (!automatic || state !== 'SLEEPING' || setup || approval || showSettings) return
    const timer = window.setTimeout(() => {
      startVoice(true)
    }, 0)
    return () => clearTimeout(timer)
  }, [automatic, state, showSettings, setup, approval])

  const report = (message: string) => {
    setMessages(prev => [...prev, {role: 'system', content: message, timestamp: Date.now()}])
    setShowChat(true)
  }

  useEffect(() => {
    const subs = [
      listen<[boolean,boolean]>('notch_hover', ({payload:[over,reveal]})=>{
        returned.current=false
        setHover(over)
        setRevealed(reveal)
        if(over) setDissolve(false)
      }),
      listen('reveal_notch',()=>{returned.current=false;setHover(false);setDissolve(false)}),
      listen('wake_armed', () => {
        setArmed(true)
        if(!stayOpen.current) {
          setShowChat(false)
          setIsland(prev=>prev==='compact' ? prev : 'closing')
        }
      }),
      listen('wake_detected', () => {
        stayOpen.current=false
        returned.current=true
        setArmed(false); setState('LISTENING')
        setRevealed(true); setDissolve(false)
        setIsland('compact'); setShowSettings(false)
      }),
      listen<{state: State; message: string}>('state_changed', e => {
        if(e.payload.state==='SLEEPING'){
          setArmed(false)
          const pending=nextRequest.current
          nextRequest.current=null
          if(pending){ pending(); return }
        }
        setState(e.payload.state); setStatusText(e.payload.message)
      }),
      listen<Message>('new_message', e => {
        setMessages(prev => [...prev, e.payload]); if (e.payload.role === 'assistant') setShowChat(true)
      }),
      listen<{ model: string }>('ready', e => {
        setStatusText('Ready · ' + e.payload.model)
        setArmed(false); setState('SLEEPING')
      }),
      listen<{ message: string }>('error', e => { setArmed(false); setAutomatic(false); expand(); report(e.payload.message); setState('SLEEPING') }),
      listen<{ message: string }>('backend_exit', e => {
        setArmed(false); setAutomatic(false); expand(); setState('SLEEPING'); setStatusText(e.payload.message); setApproval(null)
      }),
      listen<{ message: string }>('notice', e => report(e.payload.message)),
      listen<{id: string}>('approval_closed', e => setApproval(a => a?.id === e.payload.id ? null : a)),
      listen<{actions: string[]}>('cancelled', e => {
        setArmed(false); setApproval(null)
        if(!nextRequest.current) expand()
        if (e.payload.actions.length) report('Stopped. Check these actions that already started: ' + e.payload.actions.join(', '))
      }),
      listen<Approval>('confirmation', e => {expand(); setApproval(e.payload)}),
      listen<{tool: string}>('tool_activity', e => setStatusText('Running ' + e.payload.tool.replace(/_/g, ' '))),
      listen<{count: number}>('cleared', e => report('Cleared ' + e.payload.count + ' memory facts.')),
      listen('chat_cleared', () => setMessages([])),
    ]
    let alive = true
    Promise.all(subs).then(async () => {
      const status = await invoke<string>('get_backend_status')
      if (!alive) return
      setStatusText(status)
      const test = await invoke<boolean>('ui_test_enabled')
      if (!alive) return
      if (!test) {
        const choice=localStorage.getItem('onboarding-v1')
        const permissions=await invoke<Record<string,boolean> | null>('permissions',{action:'status'})
        if (!alive) return
        if(permissions?.connectApps || localStorage.getItem('resume-setup')==='yes'){
          setConnectApps(true)
          setSetup(true)
          return
        }
        if (permissions?.enableWake && permissions.mic) {
          localStorage.setItem('onboarding-v1','voice')
          setAutomatic(true)
        }
        else if (permissions && !permissions.mic && (choice!=='text' || permissions.enableWake)) setSetup(true)
        else if (permissions?.mic && !choice) {
          localStorage.setItem('onboarding-v1','voice')
          setAutomatic(true)
        }
        else setAutomatic(choice!=='text')
      }
      if (test) {
        const settle = () => new Promise(resolve=>setTimeout(resolve,250))
        const requireUI = (selector:string) => {
          const node=document.querySelector<HTMLElement>(selector)
          if(!node) throw new Error('Missing UI '+selector)
          return node
        }
        requireUI('.creator-a').dispatchEvent(new MouseEvent('mouseover',{bubbles:true}))
        await settle()
        if(document.querySelectorAll('.profiles button').length!==4) throw new Error('Missing creator links')
        requireUI('.creator-a').dispatchEvent(new MouseEvent('mouseout',{bubbles:true}))
        window.dispatchEvent(new KeyboardEvent('keydown',{key:',',metaKey:true}))
        await settle()
        requireUI('.channels')
        requireUI('.preview canvas')
        requireUI('.spectrum')
        requireUI('.settings-close').click()
        await settle()
        requireUI('[aria-label="Send to notch"]').click()
        await settle(); await settle(); await settle()
        if(innerWidth!==234) throw new Error('Send to notch failed')
        requireUI('.island-pill [title="Open ComrAde"]').click()
        await settle()
        if(Number(innerWidth)!==400) throw new Error('Open full window failed')
        await invoke('hide_window')
        await invoke('ui_test_wake')
        await settle()
        if(Number(innerWidth)!==234 || !document.querySelector('.app[data-island="compact"]'))
          throw new Error('Wake did not stay in the mini window')
        requireUI('.island-pill [title="Open ComrAde"]').click()
        await settle()
        const width=Number(innerWidth)
        await invoke('window_control',{action:'zoom'})
        await settle()
        if(innerWidth<=width) throw new Error('Zoom failed')
        await invoke('window_control',{action:'zoom'})
        await settle()
        if(innerWidth!==width) throw new Error('Restore failed')
        for(const content of ['Email demo@example.invalid: Approval test','WhatsApp +12025550100: Approval test']){
          await invoke('send_message',{content})
          for(let k=0;k<30 && !document.querySelector('.approval-card');k++) await settle()
          if(!requireUI('.approval-card p').textContent?.includes('Approval test')) throw Error('Missing message review')
          requireUI('.approval-card .deny').click()
          await settle()
          if(document.querySelector('.approval-card')) throw Error('Denial failed')
        }
        await send("What is 17 plus 25? Reply only with the number. No tools.")
      }
    }).catch(e => {setStatusText(String(e));invoke('ui_test_failure',{reason:String(e)})})
    return () => { alive = false; subs.forEach(p => p.then(fn => fn()).catch(() => {})) }
  }, [])
  useEffect(() => {
    if (messages[messages.length-1]?.role === 'assistant' && Array.from(document.querySelectorAll('.message.assistant .message-content')).pop()?.textContent?.trim() === '42') {
      invoke('ui_test_passed').catch(()=>{})
    }
  }, [messages])
  const stop = () => {
    returned.current=false; setHover(false)
    setStatusText('Stopping…')
    invoke('cancel_turn').catch(e => report(String(e)))
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if(e.metaKey && !e.altKey && !e.ctrlKey){
        if(e.key===',' && !setup && !approval && (!busy || island==='compact')){
          e.preventDefault()
          openSettings()
        }
        if(!e.shiftKey && e.key==='m'){e.preventDefault(); void control('minimize')}
        if(e.key==='w'){e.preventDefault(); void invoke('hide_window')}
        if(e.shiftKey && e.key.toLowerCase()==='m' && island==='open'){e.preventDefault();void control('zoom')}
        return
      }
      if (e.key !== 'Escape') return
      if (busy) stop()
      else if (showSettings) setShowSettings(false)
      else setShowChat(false)
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [busy, armed, showSettings,setup,approval,island])

  // Wait for the background recorder to release the microphone before
  // starting a foreground request. Never queue a second wake loop.
  const foreground=(run:()=>void)=>{
    if(!armed){run();return}
    if(nextRequest.current) return
    nextRequest.current=run
    invoke('cancel_turn').catch(e=>{nextRequest.current=null;report(String(e))})
  }
  const send = async (content: string, mode = 'chat') => {
    if (busy) return
    stayOpen.current=true
    foreground(()=>{
      setShowChat(true)
      setMessages(prev => [...prev, {role: 'user', content, timestamp: Date.now()}])
      setState('THINKING'); setStatusText('Thinking…')
      invoke(mode === 'chat' ? 'send_message' : 'textedit', {content, mode})
        .catch(error=>{report(String(error));setState('SLEEPING');setStatusText('Backend unavailable')})
    })
  }
  const startVoice = (wake: boolean) => {
    if (busy || (wake && armed)) return
    foreground(()=>{
      setState('LISTENING'); setStatusText(wake ? 'Waiting for wake word…' : 'Listening…')
      invoke('listen_voice', {wake}).catch(error=>{
        setAutomatic(false); report(String(error)); setState('SLEEPING')
      })
    })
  }
  const openPanel=()=>{
    stayOpen.current=true
    returned.current=false
    setHover(false); setRevealed(false); expand()
  }
  const openSettings=()=>{
    if(island!=='open') openPanel()
    if(armed) stop()
    setShowSettings(true)
  }
  const sendToNotch=()=>{
    stayOpen.current=false
    returned.current=false
    setShowChat(false)
    setIsland('closing')
  }
  const toggleWake=()=>{
    const enable=!automatic
    localStorage.setItem('onboarding-v1',enable?'voice':'text')
    setAutomatic(enable)
    if(!enable){
      openPanel()
      if(armed) stop()
    } else sendToNotch()
  }
  const tapOrb=()=>{
    if(busy){stop();return}
    openPanel()
    stayOpen.current=false
    startVoice(false)
  }
  const respond = async (approved: boolean) => {
    if (!approval) return
    try { await invoke('confirm_action', {id: approval.id, approved}); setApproval(null) }
    catch (error) { report(String(error)); setApproval(null) }
  }
  return (
    <Appearance.Provider value={look}>
    {island !== 'open' && <div className="island-pill" data-dissolve={dissolve} data-revealed={revealed}>
      <Orb state={state} label={busy?'Stop':'Click to speak'} onClick={tapOrb}/>
      <div><Brand compact/><button onClick={openPanel} title="Open ComrAde"><small>{armed?'Listening':busy?state[0]+state.slice(1).toLowerCase():'Manual'}</small></button></div>
      <button aria-label={busy?'Stop':automatic?'Pause voice wake':'Enable voice wake'}
        title={busy?'Stop':automatic?'Pause voice wake':'Enable voice wake'}
        onClick={busy?stop:toggleWake}>{busy?'■':automatic?'Ⅱ':'▶'}</button>
    </div>}
    <div data-island={island} className={`app ${showChat ? "chat-open" : ""}`} data-state={state}>
      <header className="topbar" data-tauri-drag-region>
        <div className="lights">
          <button title="Close · ⌘W · ⇧⌘C to reopen" aria-label="Close window" onClick={()=>invoke('hide_window')}>×</button>
          <button title="Minimize · keep voice wake active when enabled · ⌘M" aria-label="Minimize" onClick={()=>control('minimize')}>−</button>
          <button title="Maximize or restore · ⇧⌘M" aria-label="Maximize or restore" onClick={()=>control('zoom')}>+</button>
        </div>
        <Brand/>
        <div className="window-tools">
        <button className="icon" aria-label="Send to notch" title="Send to notch" disabled={!!approval} onClick={sendToNotch}>
          <svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="6" rx="3"/><path d="M12 21v-8m-4 4 4-4 4 4"/></svg>
        </button>
        <button className="icon" title="Settings · ⌘," aria-label="Settings" disabled={busy} onClick={openSettings}>
          <svg viewBox="0 0 24 24"><path d="M3 7h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="7" r="2.4"/><circle cx="15" cy="17" r="2.4"/></svg>
        </button>
        </div>
      </header>
      <section className="core">
        {island !== 'compact' && <Orb state={state} onClick={tapOrb}/>}
        <div className="status" role="status"><i/>{statusText}</div>
        {!showChat && <div className="hint">{busy ? 'Tap the orb to stop' : armed ? 'Say “Comrade” or click the orb' : automatic ? 'Starting wake listening…' : 'Manual mode · click the orb to speak'}</div>}
      </section>
      <nav className="controls">
        <button onClick={()=>setShowChat(!showChat)}>{showChat ? 'Collapse chat' : 'Conversation'}{messages.length > 0 && !showChat ? ' · '+messages.length : ''}</button>
        {busy ? <button className="stop" onClick={stop}>Stop · ⇧⌘.</button> :
          <button onClick={toggleWake}>{automatic ? 'Pause voice wake' : 'Enable voice wake'}</button>}
      </nav>
      <ChatWindow expanded={showChat} messages={messages} onSendMessage={send} state={armed?"SLEEPING":state}/>
      {setup && <Setup connectApps={connectApps} finish={voice=>{
        setConnectApps(false)
        stayOpen.current=false
        localStorage.removeItem('resume-setup')
        localStorage.setItem('onboarding-v1',voice?'voice':'text')
        setSetup(false); setAutomatic(voice)
      }}/>}
      {showSettings && <SettingsPanel update={value=>{setLook(value);localStorage.setItem('orb-v1',JSON.stringify(value))}} onSetup={()=>{setAutomatic(false);setShowSettings(false);setSetup(true)}} onClose={() => setShowSettings(false)} />}
      {approval && <div className="approval-overlay" role="alertdialog" aria-label="Approve action">
        <div className="approval-card"><h3>{approval.delivery==='Email'?'Send this email?':approval.delivery==='WhatsApp'?'Open this WhatsApp draft?':'Approve action?'}</h3>
        <p dir="auto">{approval.prompt}</p>
        <div><button onClick={stop}>Stop</button><button className="deny" onClick={() => respond(false)}>Deny</button><button onClick={() => respond(true)}>{approval.delivery==='Email'?'Send once':approval.delivery==='WhatsApp'?'Open draft':'Approve once'}</button></div></div>
      </div>}
    </div>
    </Appearance.Provider>
  )
}
