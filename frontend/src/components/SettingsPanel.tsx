import Channels from './Channels'
import { OrbSettings, defaults } from './Appearance'
import { useState, useEffect } from 'react'
import { invoke } from '@tauri-apps/api/core'

interface Settings {
  engine: string; model: string; voiceEnabled: boolean; voiceBackend: string
  voiceId: string; wakeWord: string; autoStart: boolean; showOrb: boolean
}

export default function SettingsPanel({onClose,onSetup,update}: {update:(look:typeof defaults)=>void;onClose: () => void;onSetup:()=>void}) {
  const [settings, setSettings] = useState<Settings>({
    engine: 'ollama', model: 'qwen3.5:4b', voiceEnabled: false,
    voiceBackend: 'macos-say', voiceId: 'Samantha', wakeWord: 'comrade', autoStart: false, showOrb: true
  })
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState('')
  useEffect(() => {
    invoke<Settings>('get_settings').then(setSettings).catch(e => setFeedback(String(e))).finally(() => setLoading(false))
  }, [])
  const change = <K extends keyof Settings>(key: K, value: Settings[K]) => setSettings(prev => ({ ...prev, [key]: value }))
  const save = async () => {
    setSaving(true); setFeedback('')
    try { await invoke('save_settings', {settings}); setFeedback('Settings saved. Backend restarting…') }
    catch (e) { setFeedback(String(e)) }
    finally { setSaving(false) }
  }
  return <div className="settings-panel">
    <header className="settings-header"><h2 className="settings-title">Settings</h2><button className="settings-close" onClick={onClose} aria-label="Close settings">×</button></header>
    <div className="settings-content">
      <button className="settings-action" onClick={onSetup}>Permissions and startup voice</button>
      <Channels/>
      <OrbSettings update={update}/>
      {loading ? <p>Loading…</p> : <>
        <section className="settings-section">
          <h3 className="settings-section-title">Engine & Model</h3>
          <label className="setting-item"><span className="setting-label">Inference engine</span><select className="settings-select" value={settings.engine} onChange={e => change('engine', e.target.value)}>
            <option value="ollama">Ollama</option><option value="mlx">MLX</option><option value="llamacpp">llama.cpp</option>
          </select></label>
          <label className="setting-item"><span className="setting-label">Installed model ID</span><input className="settings-select" value={settings.model} onChange={e => change('model', e.target.value)} /></label>
        </section>
        <section className="settings-section">
          <h3 className="settings-section-title">Voice</h3>
          <label className="setting-item"><span className="setting-label">Speak typed replies</span><input type="checkbox" checked={settings.voiceEnabled} onChange={e => change('voiceEnabled', e.target.checked)} /></label>
          <label className="setting-item"><span className="setting-label">TTS backend</span><select className="settings-select" value={settings.voiceBackend} onChange={e => {
            const v = e.target.value
            setSettings(prev => ({...prev, voiceBackend: v, voiceId: 'Samantha'}))
          }}><option value="macos-say">Local speech</option></select></label>
          <label className="setting-item"><span className="setting-label">Voice ID · af_heart or Samantha</span><input className="settings-select" value={settings.voiceId} onChange={e => change('voiceId', e.target.value)} /></label>
          <label className="setting-item"><span className="setting-label">Wake word</span><input className="settings-select" value={settings.wakeWord} onChange={e => change('wakeWord', e.target.value)} /></label>
        </section>
        <section className="settings-section"><h3 className="settings-section-title">Data</h3>
          <div className="setting-item"><span className="setting-label">Conversation</span><button className="settings-action" onClick={() => invoke('clear_chat').catch(e => setFeedback(String(e)))}>New chat</button></div>
          <div className="setting-item"><span className="setting-label">Long-term memory</span><button className="settings-action" onClick={() => {
            if (window.confirm('Permanently clear stored memory facts?')) invoke('clear_memory').then(() => setFeedback('Memory clear requested. See chat for result.')).catch(e => setFeedback(String(e)))
          }}>Clear facts</button></div>
        </section>
        <button className="settings-save" disabled={saving || !settings.model.trim() || !settings.wakeWord.trim()} onClick={save}>{saving ? 'Saving…' : 'Save & restart backend'}</button>
        <p role="status" className="settings-feedback">{feedback}</p>
      </>}
    </div>
  </div>
}
