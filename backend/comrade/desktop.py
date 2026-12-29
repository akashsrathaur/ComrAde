"""Direct, single-action voice commands. Never registered as model tools."""
import json
import os
import re
import selectors
import subprocess

from comrade.control import check, interruptible
from comrade.offline import ROOT


def intent(content):
    text=re.sub(r"^(?:(?:hey |hi )?comrade[\s,:.-]+|(?:please|can you|could you|would you|i want you to)[\s,]+)+","",content.strip(),flags=re.I)
    field=r"(?:(?:in|into|on) )?(?:(?:this|the|my|that|current|open|opened|focused|active|selected|whatsapp|chat ?gpt) )*(?:(?:text|chat|message|input) ?)?(?:box|field|area)"
    click=re.fullmatch(r"(?:click|press|tap)(?: on)? (.+)",text.rstrip(' .!?'),re.I)
    if click:
        name=re.sub(r" (?:on (?:the )?screen|please)$","",click[1],flags=re.I)
        if re.fullmatch(r"(?:this|that|the|current|highlighted)(?: button)?|button|here|it",name,re.I):
            return "click",""
        name=re.sub(r"^(?:the |a )?(?:button (?:called |named |labelled |labeled )?)?","",name,flags=re.I)
        return "click",re.sub(r" button$","",name,flags=re.I).strip(" '\"“”")
    match=re.fullmatch(r"(type|write|insert|dictate)(?: down)?[, :]+(.+)",text,re.I|re.S)
    if not match:
        return None
    value=match[2]
    before=re.fullmatch(field+r"[, :]+(?:(?:saying|that|the following)[:,]? +)?(.+)",value,re.I)
    after=re.fullmatch(r"(.+?) (?:in|into|on) "+field+r"[.!?]?",value,re.I)
    if before or after:
        value=(before or after)[1]
    elif re.fullmatch(field,value.rstrip(" .!?"),re.I):
        return "type",""
    elif match[1].lower()=="write" and not re.match(r'^(?:here |["“])',value,re.I):
        return None
    return "type",re.sub(r"^here[:,]? +","",value,flags=re.I).strip().strip('"“”')


def read(proc):
    with selectors.DefaultSelector() as selector:
        selector.register(proc.stdout,selectors.EVENT_READ)
        if not selector.select(10):
            raise TimeoutError()
    check()
    return json.loads(proc.stdout.readline())


def perform(session,action):
    mode,text=action
    if mode=="type" and not text:
        return "Tell me the text, for example, type hello there."
    if os.environ.get("COMRADE_UI_TEST")=="1":
        return "Desktop actions disabled in UI tests."
    try:
        with subprocess.Popen([str(ROOT/"bin/desktop")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
            try:
                with interruptible(proc.terminate):
                    print(json.dumps(dict(mode=mode,text=text)),file=proc.stdin,flush=True)
                    result=read(proc)
                    if "error" in result:
                        return result["error"]
                    if session.confirm(result["preview"]) is not True:
                        return "Cancelled."
                    check()
                    print('{"decision":"approve"}',file=proc.stdin,flush=True)
                    result=read(proc)
                    return result.get("result") or result["error"]
            finally:
                if proc.poll() is None:
                    proc.terminate()
    except (OSError,ValueError,KeyError):
        return "I lost contact with the desktop helper. Check the window before retrying."
