use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Settings {
    pub engine: String,
    pub model: String,
    pub voice_enabled: bool,
    pub voice_backend: String,
    pub voice_id: String,
    pub wake_word: String,
    pub auto_start: bool,
    pub show_orb: bool,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            engine: "ollama".to_string(),
            model: "qwen3.5:4b".to_string(),
            voice_enabled: false,
            voice_backend: "macos-say".to_string(),
            voice_id: "af_heart".to_string(),
            wake_word: "comrade".to_string(),
            auto_start: false,
            show_orb: true,
        }
    }
}

impl Settings {
    pub fn to_env_vars(&self) -> HashMap<String, String> {
        let mut vars = HashMap::new();
        vars.insert("COMRADE_ENGINE".to_string(), self.engine.clone());
        vars.insert("COMRADE_MODEL".to_string(), self.model.clone());
        vars.insert("COMRADE_VOICE_ENABLED".to_string(), self.voice_enabled.to_string());
        vars.insert("COMRADE_VOICE_BACKEND".to_string(), self.voice_backend.clone());
        vars.insert("COMRADE_VOICE_ID".to_string(), self.voice_id.clone());
        vars.insert("COMRADE_WAKE_WORD".to_string(), self.wake_word.clone());
        vars
    }
}