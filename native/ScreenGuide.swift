import AppKit
import ScreenCaptureKit
import Vision
import PDFKit

struct Label {
    let text: String
    let rect: CGRect
}

func recognize(_ image: CGImage) throws -> [Label] {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    try VNImageRequestHandler(cgImage: image).perform([request])
    return (request.results ?? []).compactMap { obs in
        guard let item = obs.topCandidates(1).first, item.confidence >= 0.4 else {return nil}
        return Label(text:item.string,rect:obs.boundingBox)
    }
}

func mapped(_ box: CGRect, _ frame: CGRect, _ top: CGFloat) -> CGRect {
    CGRect(x:frame.minX + box.minX*frame.width, y:top-frame.maxY + box.minY*frame.height,
           width:box.width*frame.width, height:box.height*frame.height)
}

@available(macOS 14.0, *)
@MainActor final class Guide: NSObject, NSWindowDelegate {
    let panel = NSPanel(contentRect: NSRect(x:0,y:0,width:394,height:386),
                        styleMask:[.titled,.closable,.nonactivatingPanel],backing:.buffered,defer:false)
    let picker = NSPopUpButton()
    let share = NSButton()
    let status = NSTextField(labelWithString:"Choose a visible window. Nothing is shared yet.")
    let region = NSPopUpButton()
    var latest:CGImage?
    let query = NSTextField()
    let answer = NSTextField(wrappingLabelWithString:"")
    var choices:[SCWindow] = []
    var selected: SCWindow?
    var labels:[Label] = []
    var overlays:[NSWindow] = []
    var revision = 0
    var generation = 0
    var reading = false
    var process:Process?
    var lastImage:Data?
    var sourceFrame = CGRect.zero
    let parent = getppid()

    func add(_ view:NSView,_ y:CGFloat,_ h:CGFloat,_ x:CGFloat=18,_ w:CGFloat=358) {
        view.frame = CGRect(x:x,y:y,width:w,height:h)
        panel.contentView!.addSubview(view)
    }
    func button(_ title:String,_ action:Selector)->NSButton {
        NSButton(title:title,target:self,action:action)
    }
    func start(){
        panel.title="ComrAde   ·   Screen Guide"
        panel.isReleasedWhenClosed=false
        panel.level = .floating
        panel.delegate=self
        panel.appearance=NSAppearance(named:.darkAqua)
        panel.backgroundColor=NSColor(calibratedRed:0.07,green:0.06,blue:0.07,alpha:1)
        region.addItems(withTitles:["Text only","Image · top half","Image · bottom half","Image · left half","Image · right half","Image · center"])
        add(region,264,30)
        add(picker,336,30,16,270)
        add(button("Refresh",#selector(refresh)),336,30,288,90)
        share.title="Share window"
        share.bezelStyle = .rounded
        share.target=self
        share.action = #selector(toggle)
        add(share,298,32)
        status.font = .systemFont(ofSize:12)
        status.textColor = .systemOrange
        add(status,233,22)
        query.placeholderString="Ask a question or enter a label to find"
        query.target=self
        query.action = #selector(ask)
        add(query,194,30)
        add(button("Ask locally",#selector(ask)),154,32,16,180)
        add(button("Highlight text",#selector(findText)),154,32,198,180)
        answer.font = .systemFont(ofSize:14)
        answer.isSelectable=true
        add(answer,10,136)
        panel.center()
        panel.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        refresh()
        Timer.scheduledTimer(withTimeInterval:1,repeats:true){_ in
            Task { @MainActor in
                if getppid() != self.parent { NSApp.terminate(nil) }
                await self.sample()
            }
        }
    }
    func windowWillClose(_ notification:Notification){ stop(); NSApp.terminate(nil) }
    @objc func refresh(){
        guard selected == nil else {return}
        picker.removeAllItems()
        choices=[]
        share.isEnabled=false
        Task {
            do {
                let list = try await SCShareableContent.excludingDesktopWindows(true,onScreenWindowsOnly:true)
                guard selected == nil else {return}
                choices=list.windows.filter{ w in
                    guard let owner=w.owningApplication else {return false}
                    return w.windowLayer==0 && owner.processID != getpid() &&
                      owner.bundleIdentifier != "com.akashsinghrathaur.comrade" &&
                      owner.applicationName.lowercased() != "comrade" && w.frame.width>100 && w.frame.height>80
                }
                picker.removeAllItems()
                picker.addItem(withTitle:"Select a window…")
                for w in choices {
                    picker.addItem(withTitle:"\(w.owningApplication?.applicationName ?? "App") · \(w.title ?? "")  #\(w.windowID)")
                }
                share.isEnabled=true
            } catch {status.stringValue="Allow Screen Recording for ComrAde, then refresh."}
        }
    }
    func clear(){
        for o in overlays {o.orderOut(nil)}
        overlays=[]
    }
    func invalidate(){
        revision += 1
        clear()
        labels=[]
        answer.stringValue=""
        process?.terminateIfRunning()
        process=nil
        latest=nil
        lastImage=nil
    }
    func stop(){
        generation += 1
        selected=nil
        region.selectItem(at:0)
        invalidate()
        picker.isEnabled=true
        share.title="Share window"
        status.stringValue="Sharing off"
    }
    @objc func toggle(){
        if selected != nil {stop();return}
        let i=picker.indexOfSelectedItem-1
        guard choices.indices.contains(i) else {status.stringValue="Select a window first.";return}
        selected=choices[i]
        picker.isEnabled=false
        share.title="Stop sharing"
        status.stringValue="Sharing · reading locally…"
        Task {await sample()}
    }
    func visible(_ w:SCWindow)->CGRect? {
        guard let session=CGSessionCopyCurrentDictionary() as? [String:Any],
              session["CGSSessionScreenIsLocked"] as? Bool != true,
              session["kCGSSessionOnConsoleKey"] as? Bool == true,
              let list=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]],
              let row=list.first(where: { $0[kCGWindowNumber as String] as? UInt32 == w.windowID }),
              row[kCGWindowOwnerPID as String] as? Int32 == w.owningApplication?.processID,
              let bounds=row[kCGWindowBounds as String] as? NSDictionary else {return nil}
        return CGRect(dictionaryRepresentation:bounds)
    }
    func sample() async {
        guard !reading, let w=selected else {return}
        guard let frame=visible(w) else {stop();return}
        let epoch=generation
        reading=true
        defer {reading=false}
        if frame != sourceFrame { invalidate(); sourceFrame=frame }
        do {
            let filter=SCContentFilter(desktopIndependentWindow:w)
            let config=SCStreamConfiguration()
            config.showsCursor=false
            config.ignoreShadowsSingleWindow=true
            let scale=min(CGFloat(filter.pointPixelScale),1800/max(frame.width,frame.height))
            config.width=Int(frame.width*scale)
            config.height=Int(frame.height*scale)
            let image=try await SCScreenshotManager.captureImage(contentFilter:filter,configuration:config)
            guard generation==epoch,visible(w)==frame else {return}
            let data=image.dataProvider?.data as Data?
            if let data, data==lastImage {return}
            clear()
            let found=try await Task.detached {try recognize(image)}.value
            guard generation==epoch,visible(w)==frame else {return}
            if found.map({$0.text}) != labels.map({$0.text}) {invalidate()}
            labels=found
            latest=image
            lastImage=data
            status.stringValue="Sharing locally · \(labels.count) text regions"
        } catch {if generation==epoch {stop();status.stringValue="Capture stopped. Check screen permission."}}
    }
    @objc func findText(){
        clear()
        let key=query.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
        guard !key.isEmpty,let w=selected,visible(w)==sourceFrame,let top=NSScreen.screens.first?.frame.maxY else {return}
        let matches=labels.filter{$0.text.localizedCaseInsensitiveContains(key)}
        for item in matches.prefix(12) {
            let r=mapped(item.rect,sourceFrame,top).insetBy(dx:-5,dy:-4)
            let o=NSWindow(contentRect:r,styleMask:.borderless,backing:.buffered,defer:false)
            o.ignoresMouseEvents=true
            o.isOpaque=false
            o.backgroundColor=NSColor.systemOrange.withAlphaComponent(0.14)
            o.contentView?.wantsLayer=true
            o.contentView?.layer?.borderWidth=2
            o.contentView?.layer?.borderColor=NSColor.systemOrange.cgColor
            o.level = .floating
            o.orderFrontRegardless()
            overlays.append(o)
        }
        answer.stringValue="\(matches.count) matches · \(overlays.count) highlighted. No clicks performed."
        let batch=overlays
        DispatchQueue.main.asyncAfter(deadline:.now()+4){for o in batch {o.orderOut(nil)}}
    }
    @objc func ask(){
        guard let w=selected,visible(w)==sourceFrame,latest != nil,(!labels.isEmpty || region.indexOfSelectedItem>0),!query.stringValue.isEmpty else {
            answer.stringValue="Share a readable window and enter a question first.";return
        }
        process?.terminateIfRunning()
        let rev=revision
        let p=Process(), input=Pipe(), output=Pipe()
        p.executableURL=URL(fileURLWithPath:CommandLine.arguments[1])
        p.arguments=["-m","comrade.screen"]
        p.standardInput=input
        p.standardOutput=output
        process=p
        answer.stringValue="Reading with the local model…"
        do {
            var payload:[String:Any]=["question":query.stringValue,"lines":Array(labels.prefix(100)).map{$0.text}]
            let index=region.indexOfSelectedItem
            if index>0,let image=latest {
                let x=CGFloat(image.width)/2, y=CGFloat(image.height)/2
                let areas=[CGRect(x:0,y:0,width:2*x,height:y),CGRect(x:0,y:y,width:2*x,height:y),
                    CGRect(x:0,y:0,width:x,height:2*y),CGRect(x:x,y:0,width:x,height:2*y),
                    CGRect(x:x/2,y:y/2,width:x,height:y)]
                guard let crop=image.cropping(to:areas[index-1]),
                      let jpeg=NSBitmapImageRep(cgImage:crop).representation(using:.jpeg,properties:[.compressionFactor:0.84])
                else {answer.stringValue="Image crop unavailable.";return}
                payload["image"]=jpeg.base64EncodedString()
                payload["lines"]=[String]()
            }
            let bytes=try JSONSerialization.data(withJSONObject:payload)
            try p.run()
            Task.detached {
                try? input.fileHandleForWriting.write(contentsOf:bytes)
                try? input.fileHandleForWriting.close()
                let data=output.fileHandleForReading.readDataToEndOfFile()
                await MainActor.run {
                    guard self.process===p,rev==self.revision,self.visible(w)==self.sourceFrame else {return}
                    self.process=nil
                    self.answer.stringValue=data.isEmpty ? "No answer. Check the local model." : String(decoding:data,as:UTF8.self)
                }
            }
        } catch {answer.stringValue="Cannot start the local model client."}
    }
}
extension Process {
    func terminateIfRunning(){ if isRunning {terminate()} }
}
MainActor.assumeIsolated {
if #available(macOS 14.0, *) {
    let app=NSApplication.shared
    app.setActivationPolicy(.accessory)
    let guide=Guide()
    if CommandLine.arguments.contains("--fixture") {
        let form=NSWindow(contentRect:CGRect(x:100,y:160,width:540,height:300),styleMask:.borderless,backing:.buffered,defer:false)
        form.backgroundColor = .white
        let field=NSTextField(labelWithString:"Delivery address")
        field.font = .systemFont(ofSize:28)
        field.textColor = .black
        field.frame=CGRect(x:35,y:160,width:400,height:45)
        form.contentView!.addSubview(field)
        form.orderFrontRegardless()
        Task { @MainActor in
            do {
                try await Task.sleep(nanoseconds:500000000)
                let list=try await SCShareableContent.excludingDesktopWindows(true,onScreenWindowsOnly:true)
                guard let w=list.windows.first(where:{$0.windowID==form.windowNumber && $0.owningApplication?.processID==getpid()}) else {exit(2)}
                guide.selected=w
                await guide.sample()
                print("OCR:",guide.labels.map{$0.text})
                guide.query.stringValue="Delivery"
                guide.findText()
                guard let overlay=guide.overlays.first, overlay.ignoresMouseEvents,
                      overlay.frame.intersects(field.frame.offsetBy(dx:form.frame.minX,dy:form.frame.minY)) else {exit(3)}
                field.stringValue="Order number"
                try await Task.sleep(nanoseconds:400000000)
                await guide.sample()
                guard guide.overlays.isEmpty,guide.labels.contains(where:{$0.text.contains("Order")}) else {exit(4)}
                let page = NSView(frame:form.contentView!.bounds)
                let line = NSTextField(labelWithString:"Delivery date: Friday")
                line.font = .systemFont(ofSize:26)
                line.textColor = .black
                line.frame=CGRect(x:30,y:160,width:460,height:40)
                page.addSubview(line)
                let pdf=PDFView(frame:page.bounds)
                pdf.document=PDFDocument(data:page.dataWithPDF(inside:page.bounds))
                pdf.autoScales=true
                form.contentView=pdf
                try await Task.sleep(nanoseconds:800000000)
                await guide.sample()
                print("PDF:",guide.labels.map{$0.text})
                guard guide.labels.contains(where:{$0.text.contains("Friday")}) else {exit(6)}
                if CommandLine.arguments[1] != "--fixture" {
                    guide.query.stringValue="Which day is the delivery? Reply with the weekday."
                    guide.ask()
                    for _ in 0..<60 {
                        try await Task.sleep(nanoseconds:500000000)
                        if guide.process==nil {break}
                    }
                    print("Answer:",guide.answer.stringValue)
                    guard guide.answer.stringValue.contains("Friday") else {exit(7)}
                    guide.region.addItems(withTitles:["Text","Top"])
                    guide.region.selectItem(at:1)
                    guide.ask()
                    for _ in 0..<80 {
                        try await Task.sleep(nanoseconds:500000000)
                        if guide.process==nil {break}
                    }
                    print("Vision:",guide.answer.stringValue)
                    guard guide.answer.stringValue.contains("Friday") else {exit(8)}
                }
                form.orderOut(nil)
                try await Task.sleep(nanoseconds:300000000)
                await guide.sample()
                guard guide.selected==nil,guide.labels.isEmpty else {exit(5)}
                print("Highlight, change and hidden-window tests passed")
                exit(0)
            } catch {print(error);exit(1)}
        }
    } else { guide.start() }
    app.run()
}
}
