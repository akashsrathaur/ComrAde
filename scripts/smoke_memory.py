"""Exercise actual restart, consent and recall via isolated desktop subprocesses."""
import json, os, subprocess, sys, tempfile

with tempfile.TemporaryDirectory() as home:
    env = {**os.environ, "COMRADE_HOME":home, "COMRADE_WORKSPACE":home,
           "COMRADE_VOICE_ENABLED":"false"}
    def exchange(text, approve=False):
        proc=subprocess.Popen([sys.executable,"-u","-m","comrade","serve"],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env)
        try:
            print(json.dumps(dict(type="message",content=text)),file=proc.stdin,flush=True)
            for line in proc.stdout:
                event=json.loads(line)
                if event["type"]=="confirmation":
                    print(json.dumps(dict(type="confirmation_response",id=event["id"],approved=approve)),
                          file=proc.stdin,flush=True)
                if event["type"]=="error":
                    raise RuntimeError(event)
                if event["type"]=="new_message":
                    print(event["content"])
                    return event["content"]
            raise RuntimeError("No reply")
        finally:
            proc.stdin.close()
            proc.wait(timeout=12)
    assert exchange("/memory add My preferred notebook color is marigold.",True)=="Saved."
    assert "marigold" in exchange("Which notebook color do I prefer? Answer with the color alone.").lower()
    assert "updated" in exchange("/memory forget 1",True)
    assert "marigold" not in exchange("/memory list").lower()
