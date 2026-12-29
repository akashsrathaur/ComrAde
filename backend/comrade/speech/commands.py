"""Direct speech intents. Only an installed app name can reach Launch Services."""
import re
import subprocess
from pathlib import Path
from comrade.control import check

ROOTS = (Path('/Applications'), Path('/System/Applications'),
         Path('/System/Applications/Utilities'), Path.home()/'Applications',
         Path('/System/Library/CoreServices/Finder.app').parent)
ALIASES = {
    'chrome': 'Google Chrome', 'brave': 'Brave Browser', 'edge': 'Microsoft Edge',
    'teams': 'Microsoft Teams', 'vs code': 'Visual Studio Code',
    'settings': 'System Settings', 'chat gpt': 'ChatGPT',
}


def after_wake(text, word):
    name = re.escape(word)
    if word.casefold() == 'comrade':
        name = r'(?:com[\s-]?rade?|komrade|comrades)'
    match = re.match(r'^[\s,!.?]*(?:(?:hey|okay|ok|hi|hello)[,\s!]+)?'
                     + name + r'(?=$|[\s,.!?:-])', text, re.I)
    return text[match.end():].strip(' ,.!?:-') if match else None


def target(text):
    text = re.sub(r'\s+', ' ', text.strip(' ,.!?')).casefold()
    text = re.sub(r'^(?:hey |hi )?comrade[, ]+', '', text)
    text = re.sub(r'^(?:(?:can|could|would) you |please )+', '', text)
    text = re.sub(r'[, ]+please$', '', text)
    match = re.fullmatch(r'(?:open|launch|start) (.+)', text)
    if not match:
        return None
    name = match[1].strip(' ,')
    return ALIASES.get(name, name)


def launch(name):
    def key(value):
        return re.sub(r'[ .-]', '', value.casefold())
    if not name or any(c in name for c in '/:\\') or not key(name):
        return None
    for root in ROOTS:
        for path in root.glob('*.app'):
            if root == ROOTS[-1] and path.stem != 'Finder':
                continue
            if key(path.stem) != key(name) or path.is_symlink() or not path.is_dir():
                continue
            check()
            try:
                result = subprocess.run(['/usr/bin/open', str(path)], timeout=8, capture_output=True)
                return path.stem if result.returncode == 0 else None
            except (OSError, subprocess.TimeoutExpired):
                return None
    return None


def acknowledgement(app):
    return f'Opening {app}.' if app else "I couldn’t open that app on this Mac."
