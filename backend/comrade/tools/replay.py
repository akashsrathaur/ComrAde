"""Validate saved skill steps before the first side effect."""
import json
from comrade.offline import LOCAL_TOOLS


def prepare(steps, tools, inputs):
    if not isinstance(inputs, dict) or any(not isinstance(v,str) for v in inputs.values()):
        raise ValueError("Skill inputs must be named strings")
    available = {t.spec.name:t.spec for t in tools}
    outputs = set()
    plan = []
    for i, step in enumerate(steps,1):
        name = step["tool_name"]
        if name not in LOCAL_TOOLS or name not in available or name in {"run_skill","delegate_task","skill_manage"}:
            raise ValueError(f"{name} unavailable under offline policy")
        schema = available[name].parameters
        args = json.loads(step.get("arguments_template","{}"))
        if not isinstance(args,dict) or set(schema.get("required",[]))-args.keys():
            raise ValueError(f"Missing arguments for {name}")
        types = {"string":str,"array":list,"integer":int,"boolean":bool,"object":dict,"number":(int,float)}
        for k,v in args.items():
            spec = schema.get("properties",{}).get(k)
            if spec is None:
                raise ValueError(f"Unknown argument {k}")
            if isinstance(v,str) and v.startswith("$input."):
                if v[7:] not in inputs:
                    raise ValueError(f"Missing input {v}")
                v=inputs[v[7:]]
                args[k]=v
            elif isinstance(v,str) and v.startswith("$"):
                if v[1:] not in outputs or spec.get("type")!="string":
                    raise ValueError(f"Invalid reference {v}")
                args[k] = (v[1:],)
                continue
            kind=spec.get("type")
            if kind in types and (not isinstance(v,types[kind]) or (isinstance(v,bool) and kind!="boolean")):
                raise ValueError(f"Wrong type for {k}")
            if "enum" in spec and v not in spec["enum"]:
                raise ValueError(f"Invalid value for {k}")
        key=step.get("output_key") or str(i)
        if key in outputs:
            raise ValueError("Duplicate step output")
        outputs.add(key)
        plan.append((name,args,key))
    return plan


def command(session, content):
    from comrade.control import check
    from comrade.tools.skill_tools import SkillManageTool
    from comrade.tools.advanced import SkillRunTool
    parts=content.split(maxsplit=3)
    if len(parts)<3:
        return "Use /skill save NAME or /skill run NAME followed by a JSON object of inputs."
    _,action,name=parts[:3]
    if action=="save":
        if not session.last_steps:
            return "Complete a local file workflow first."
        steps=[]
        for i,(tool,args) in enumerate(session.last_steps,1):
            template={k:f"$input.{i}_{k}" if isinstance(v,str) else v for k,v in args.items()}
            steps.append({"tool_name":tool,"arguments_template":json.dumps(template)})
        store=SkillManageTool()
        if store.execute("load",name).success:
            return "Choose a new skill name."
        if not session.confirm(f"Save {name} with these parameterized steps?\n"+json.dumps(steps,indent=2)):
            return "No skill saved."
        check()
        result=store.execute("create",name,steps=steps)
        return (result.content+"\n"+json.dumps(steps,indent=2)) if result.success else result.content
    if action=="run":
        inputs=json.loads(parts[3]) if len(parts)>3 else {}
        result=SkillRunTool(session.agent._tools,session.confirm).execute(name,inputs)
        return result.content if result.success else result.error
    return "Unknown skill command."
