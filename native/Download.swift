import AppKit

let app = NSApplication.shared
app.setActivationPolicy(.regular)
app.activate(ignoringOtherApps: true)
let prompt = NSAlert()
prompt.messageText = "Set up ComrAde on this Mac"
prompt.informativeText = "Download Qwen, Whisper and Kokoro once (about 4.3 GB). Chat, listening and speech then run offline. You can also choose a folder containing models, whisper and voices."
prompt.addButton(withTitle:"Download models")
prompt.addButton(withTitle:"Use local files…")
prompt.addButton(withTitle:"Later")
var args = ["-IB", "assets.py"]
switch prompt.runModal() {
case .alertFirstButtonReturn: args.append("download")
case .alertSecondButtonReturn:
    let picker = NSOpenPanel()
    picker.canChooseDirectories = true
    picker.canChooseFiles = false
    guard picker.runModal() == .OK, let url = picker.url else { exit(1) }
    args += ["import", url.path]
default: exit(1)
}
let progress = NSAlert()
progress.messageText = args[2] == "download" ? "Downloading local models" : "Importing local models"
progress.informativeText = "ComrAde will open after verification."
let bar = NSProgressIndicator(frame:NSRect(x:0,y:0,width:290,height:18))
bar.isIndeterminate = false
progress.accessoryView = bar
progress.addButton(withTitle:"Cancel")
let job = Process()
job.executableURL = URL(fileURLWithPath:ProcessInfo.processInfo.environment["COMRADE_PYTHON"]!)
job.arguments = args
let pipe = Pipe()
job.standardOutput = pipe
pipe.fileHandleForReading.readabilityHandler = { handle in
    let data = handle.availableData
    if data.isEmpty { handle.readabilityHandler = nil; return }
    if let line = String(decoding:data,as:UTF8.self).split(separator:"\n").last, let value = Double(line) {
        DispatchQueue.main.async { bar.doubleValue = value }
    }
}
job.terminationHandler = { _ in DispatchQueue.main.async { NSApp.stopModal(withCode:.OK) } }
try job.run()
if progress.runModal() != .OK {
    if job.isRunning { job.terminate() }
    exit(1)
}
progress.window.orderOut(nil)
if job.terminationStatus != 0 {
    let error = NSAlert()
    error.messageText = "Model setup didn’t finish"
    error.informativeText = "Check the source folder or connection and free disk space. Reopen ComrAde to retry. Verified files will be reused."
    error.runModal()
    exit(1)
}
