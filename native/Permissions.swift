import AppKit
import AVFoundation
import ApplicationServices

func settings(_ pane:String) {
    NSWorkspace.shared.open(URL(string:"x-apple.systempreferences:com.apple.preference.security?Privacy_"+pane)!)
}
let command = CommandLine.arguments.last!
switch command {
case "mic":
    if AVCaptureDevice.authorizationStatus(for:.audio) == .notDetermined {
        AVCaptureDevice.requestAccess(for:.audio) { _ in exit(0) }
        RunLoop.main.run()
    } else {settings("Microphone")}
case "screen":
    if !CGRequestScreenCaptureAccess() { settings("ScreenCapture") }
case "access":
    let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String:true]
    if !AXIsProcessTrustedWithOptions(options as CFDictionary) {settings("Accessibility")}
default:
    let values = ["mic":AVCaptureDevice.authorizationStatus(for:.audio) == .authorized,
                  "screen":CGPreflightScreenCaptureAccess(), "access":AXIsProcessTrusted()]
    FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject:values))
}
