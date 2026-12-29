import AppKit
import ApplicationServices

func report(_ message:String, _ key:String = "error") {
    FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject:[key:message])+Data([10]))
}
func fail(_ message:String) -> Never {report(message); exit(0)}
func attr(_ e:AXUIElement,_ key:String) -> CFTypeRef? {
    var value:CFTypeRef?
    guard AXUIElementCopyAttributeValue(e,key as CFString,&value) == .success else {return nil}
    return value
}
func element(_ e:AXUIElement,_ key:String) -> AXUIElement? {
    guard let v=attr(e,key), CFGetTypeID(v)==AXUIElementGetTypeID() else {return nil}
    return (v as! AXUIElement)
}
func str(_ e:AXUIElement,_ key:String) -> String {attr(e,key) as? String ?? ""}
func label(_ e:AXUIElement) -> String {
    for key in ["AXTitle","AXDescription","AXHelp"] {
        let text=str(e,key).trimmingCharacters(in:.whitespacesAndNewlines)
        if !text.isEmpty {return text}
    }
    return ""
}
func button(_ e:AXUIElement) -> Bool {
    ["AXButton","AXMenuButton","AXPopUpButton"].contains(str(e,"AXRole")) && attr(e,"AXEnabled") as? Bool == true
}
func find(_ window:AXUIElement, _ name:String) -> AXUIElement {
    if name.isEmpty {
        guard let pt=CGEvent(source:nil)?.location else {fail("Point at a button first.")}
        var hit:AXUIElement?
        AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(),Float(pt.x),Float(pt.y),&hit)
        for _ in 0..<8 {
            guard let e=hit else {break}
            if button(e) {return e}
            hit=element(e,"AXParent")
        }
        fail("Point at an accessible button or tell me its label.")
    }
    var queue=[window], matches=[AXUIElement]()
    var index=0
    while index < queue.count && index<1500 {
        let e=queue[index]; index+=1
        if button(e) && label(e).caseInsensitiveCompare(name) == .orderedSame { matches.append(e) }
        if matches.count>1 {fail("Several buttons match. Point to one and say click this button.")}
        if let children=attr(e,"AXChildren") as? [AXUIElement] {queue.append(contentsOf:children)}
    }
    guard index==queue.count, let only=matches.first else {fail("I couldn't identify one button. Point at it and say click this button.")}
    return only
}
func editable(_ e:AXUIElement) -> Bool {
    let role=str(e,"AXRole")
    return ["AXTextArea","AXTextField","AXComboBox"].contains(role)
        && !str(e,"AXSubrole").lowercased().contains("secure")
        && attr(e,"AXEnabled") as? Bool == true
        && attr(e,"AXSelectedTextRange") != nil
}
func request() -> [String:String] {
    guard let line=readLine(), let data=try? JSONSerialization.jsonObject(with:Data(line.utf8)) as? [String:String] else {exit(0)}
    return data
}
func run(_ requiredPID:pid_t? = nil) {
    guard AXIsProcessTrusted() else {fail("This build of ComrAde needs Accessibility access. Enable the copy in your Applications folder.")}
    let req=request()
    guard let mode=req["mode"], ["type","click"].contains(mode), let text=req["text"],
          text.count<=2000, text.rangeOfCharacter(from:.controlCharacters)==nil else {fail("Use a single line of plain text.")}
    guard let app=NSWorkspace.shared.frontmostApplication, app.bundleIdentifier != "com.akashsinghrathaur.comrade",
          requiredPID == nil || app.processIdentifier == requiredPID else {fail("Focus the target app first and use the wake word.")}
    let root=AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(root,0.6)
    guard let window=element(root,"AXFocusedWindow") else {fail("Choose a window first.")}
    let target:AXUIElement
    if mode=="type" {
        guard !text.isEmpty, let field=element(root,"AXFocusedUIElement"), editable(field) else {fail("Click inside a regular editable text box first. Password fields are excluded.")}
        target=field
    } else {target=find(window,text)}
    func sameWindow() -> Bool {
        guard let w=element(root,"AXFocusedWindow"), let owner=element(target,"AXWindow") else {return false}
        return CFEqual(w,window) && CFEqual(owner,window) && attr(w,"AXMinimized") as? Bool != true
    }
    guard sameWindow() else {fail("Choose a control in the active window.")}
    let title=str(window,"AXTitle"), name=label(target)
    let old=mode=="type" ? str(target,"AXValue") : ""
    let range=attr(target,"AXSelectedTextRange")
    if mode=="click" {
        guard !name.isEmpty, name.count<150, name.rangeOfCharacter(from:.controlCharacters)==nil else {fail("I can't verify that button's label.")}
        if name.range(of:"\\b(send|submit|post|publish|reply|forward|share|allow|approve|confirm)\\b",options:[.regularExpression,.caseInsensitive]) != nil {
            fail("Please use the message review or press that button yourself.")
        }
    }
    let action=mode=="type" ? "Insert at the current selection without pressing Return:\n\(text)" : "Press the button “\(name)”?"
    report("\(app.localizedName ?? "App") · \(title.prefix(120))\n\(action)","preview")
    guard request()["decision"]=="approve" else {exit(0)}
    let front=NSWorkspace.shared.frontmostApplication
    guard front?.processIdentifier==app.processIdentifier || front?.bundleIdentifier=="com.akashsinghrathaur.comrade",
          sameWindow(), str(window,"AXTitle")==title else {fail("The target window changed. Please try again.")}
    if mode=="click" {
        guard button(target), label(target)==name, AXUIElementPerformAction(target,"AXPress" as CFString) == .success else {fail("The button changed or didn't accept the press.")}
        report("Pressed \(name).","result")
    } else {
        if !app.isActive {
            app.activate(options:[])
            for _ in 0..<20 where !app.isActive {Thread.sleep(forTimeInterval:0.03)}
        }
        guard app.isActive, sameWindow(), let focused=element(root,"AXFocusedUIElement"), CFEqual(focused,target),
              editable(target), old==str(target,"AXValue"), let range, let current=attr(target,"AXSelectedTextRange"), CFEqual(range,current)
        else {fail("The text field or selection changed. Nothing typed.")}
        var canSet=DarwinBoolean(false)
        AXUIElementIsAttributeSettable(target,"AXSelectedText" as CFString,&canSet)
        if canSet.boolValue {
            guard AXUIElementSetAttributeValue(target,"AXSelectedText" as CFString,text as CFString) == .success else {fail("The editor rejected insertion. Check the text box.")}
        } else {
            // Some web editors expose a caret but no writable AXSelectedText.
            guard text.utf16.count <= 250, let event=CGEvent(keyboardEventSource:nil,virtualKey:0,keyDown:true) else {fail("This editor needs shorter dictation.")}
            let units=Array(text.utf16)
            event.flags=[]
            event.keyboardSetUnicodeString(stringLength:units.count,unicodeString:units)
            guard app.isActive, let f=element(root,"AXFocusedUIElement"), CFEqual(f,target) else {fail("Focus changed.")}
            event.postToPid(app.processIdentifier)
        }
        for _ in 0..<15 {
            Thread.sleep(forTimeInterval:0.04)
            let now=str(target,"AXValue")
            if now != old && now.contains(text) {report("Inserted the text.","result");return}
        }
        fail("I couldn't verify insertion. Check the field before retrying.")
    }
}

// This isolated window has no outbound actions. Test clients are pinned to its PID.
final class TestTarget:NSObject {
    let box=NSTextField(frame:NSRect(x:24,y:70,width:290,height:26))
    @objc func clicked(_ sender:NSButton) {
        if box.stringValue=="ComrAde test" { print("verified"); fflush(stdout) }
    }
}
func fixture() {
    let app=NSApplication.shared
    app.setActivationPolicy(.accessory)
    let win=NSWindow(contentRect:NSRect(x:0,y:0,width:340,height:130),styleMask:[.titled],backing:.buffered,defer:false)
    win.title="ComrAde control test"
    let target=TestTarget()
    let button=NSButton(title:"Test Button",target:target,action:#selector(TestTarget.clicked(_:)))
    button.frame=NSRect(x:24,y:15,width:150,height:35)
    win.contentView!.addSubview(target.box)
    win.contentView!.addSubview(button)
    win.center()
    win.makeKeyAndOrderFront(nil)
    win.makeFirstResponder(target.box)
    app.activate(ignoringOtherApps:true)
    DispatchQueue.main.asyncAfter(deadline:.now()+15){ exit(0) }
    withExtendedLifetime(target){app.run()}
}
func test() {
    guard AXIsProcessTrusted() else {fail("Accessibility is not available to this build.")}
    let child=Process(), pipe=Pipe()
    child.executableURL=URL(fileURLWithPath:CommandLine.arguments[0])
    child.arguments=["fixture"]
    child.standardOutput=pipe
    do {try child.run()} catch {fail("Could not start the test window.")}
    defer {if child.isRunning {child.terminate()}}
    Thread.sleep(forTimeInterval:1.0)
    for (mode,text) in [("type","ComrAde test"),("click","Test Button")] {
        let client=Process(), input=Pipe(), out=Pipe()
        client.executableURL=child.executableURL
        client.arguments=["test-client",String(child.processIdentifier)]
        client.standardInput=input;client.standardOutput=out
        do {try client.run()} catch {report("Test client failed.");return}
        input.fileHandleForWriting.write(Data("{\"mode\":\"\(mode)\",\"text\":\"\(text)\"}\n{\"decision\":\"approve\"}\n".utf8))
        input.fileHandleForWriting.closeFile()
        let reply=String(decoding:out.fileHandleForReading.readDataToEndOfFile(),as:UTF8.self)
        if !reply.contains("\"result\"") {
            let last=reply.split(separator:"\n").last.map(String.init) ?? ""
            let err=(try? JSONSerialization.jsonObject(with:Data(last.utf8))) as? [String:String]
            report(err?["error"] ?? "The \(mode) test failed.");return
        }
    }
    Thread.sleep(forTimeInterval:0.4)
    if child.isRunning {child.terminate()}
    let output=pipe.fileHandleForReading.readDataToEndOfFile()
    if String(decoding:output,as:UTF8.self).contains("verified"){print("{\"ok\":true}")}
    else {report("The test button did not confirm the typed text.")}
}
switch CommandLine.arguments.dropFirst().first {
case "fixture":fixture()
case "test":test()
case "test-client":
    guard let p=Int32(CommandLine.arguments.last!),p>0 else {exit(1)}
    run(p)
default:run()
}
