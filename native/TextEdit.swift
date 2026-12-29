import AppKit
import ApplicationServices

// The helper retains the original AX objects. Python cannot supply element IDs or coordinates.
struct Failure: Error {
    let reason: String
    init(_ reason: String) { self.reason = reason }
}
func attribute(_ element: AXUIElement, _ name: String) -> CFTypeRef? {
    var value: CFTypeRef?
    guard AXUIElementCopyAttributeValue(element, name as CFString, &value) == .success else { return nil }
    return value
}
func element(_ parent: AXUIElement, _ key: String) throws -> AXUIElement {
    guard let value = attribute(parent, key), CFGetTypeID(value) == AXUIElementGetTypeID()
    else { throw Failure("No focused TextEdit document. Select a paragraph and try again.") }
    return value as! AXUIElement
}
func send(_ value: [String: Any]) {
    if let data = try? JSONSerialization.data(withJSONObject: value) {
        FileHandle.standardOutput.write(data + Data([10]))
    }
}
struct Snapshot {
    let window: AXUIElement
    let field: AXUIElement
    let range: NSRange
    let text: String
    let selected: String
    let title: String
    let bounds: CGRect
    init(_ app: AXUIElement) throws {
        guard let session = CGSessionCopyCurrentDictionary() as? [String: Any],
              session["CGSSessionScreenIsLocked"] as? Bool != true,
              session["kCGSSessionOnConsoleKey"] as? Bool == true
        else { throw Failure("Unlock this Mac to continue.") }
        window = try element(app, kAXFocusedWindowAttribute)
        field = try element(app, kAXFocusedUIElementAttribute)
        guard CFEqual(try element(field, kAXWindowAttribute), window),
              attribute(field, kAXRoleAttribute) as? String == "AXTextArea",
              attribute(field, kAXSubroleAttribute) as? String != "AXSecureTextField",
              attribute(window, kAXMinimizedAttribute) as? Bool == false,
              attribute(window, kAXDocumentAttribute) == nil,
              let name = attribute(window, kAXTitleAttribute) as? String,
              let value = attribute(field, kAXValueAttribute) as? String,
              value.utf16.count <= 100000,
              let selection = attribute(field, kAXSelectedTextAttribute) as? String,
              let raw = attribute(field, kAXSelectedTextRangeAttribute),
              CFGetTypeID(raw) == AXValueGetTypeID()
        else { throw Failure("Use a new, unsaved TextEdit document with a text selection.") }
        var r = CFRange()
        guard AXValueGetValue(raw as! AXValue, .cfRange, &r), r.location >= 0,
              (1...3000).contains(r.length), r.location <= value.utf16.count - r.length
        else { throw Failure("Select 1–3000 characters in TextEdit.") }
        let span = NSRange(location:r.location, length:r.length)
        guard (value as NSString).substring(with: span) == selection else { throw Failure("Selection changed.") }
        title = name
        selected = selection
        text = value
        range = span
        var rawRect: CFTypeRef?
        var rect = CGRect.zero
        if AXUIElementCopyParameterizedAttributeValue(field, kAXBoundsForRangeParameterizedAttribute as CFString,
                                                     raw, &rawRect) == .success,
           let rawRect, CFGetTypeID(rawRect) == AXValueGetTypeID() {
            _ = AXValueGetValue(rawRect as! AXValue, .cgRect, &rect)
        }
        bounds = rect
    }
    func matches(_ other: Snapshot) -> Bool {
        CFEqual(window, other.window) && CFEqual(field, other.field) &&
        range == other.range && text.utf16.elementsEqual(other.text.utf16) &&
        title == other.title && bounds == other.bounds
    }
}
func run() throws {
    guard AXIsProcessTrusted() else { throw Failure("Accessibility permission is required for TextEdit. No document was read.") }
    let apps = NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.TextEdit")
    guard apps.count == 1, let target = apps.first,
          target.bundleURL?.path == "/System/Applications/TextEdit.app", !target.isHidden
    else { throw Failure("Open one visible TextEdit app and select text in an unsaved document.") }
    let app = AXUIElementCreateApplication(target.processIdentifier)
    AXUIElementSetMessagingTimeout(app, 1)
    let original = try Snapshot(app)
    let started = ProcessInfo.processInfo.systemUptime
    send(["selection": original.selected, "title": original.title, "pid": target.processIdentifier,
          "location": original.range.location, "length": original.range.length])
    guard let line = readLine(), let data = line.data(using: .utf8),
          let request = try JSONSerialization.jsonObject(with: data) as? [String: String],
          let replacement = request["replace"], (1...6000).contains(replacement.utf16.count),
          !target.isTerminated, !target.isHidden, ProcessInfo.processInfo.systemUptime - started < 120,
          original.matches(try Snapshot(app))
    else { throw Failure("The document or selection changed, or the preview expired. No edit made.") }
    guard AXUIElementSetAttributeValue(original.field, kAXSelectedTextAttribute as CFString,
                                       replacement as CFString) == .success else {
        throw Failure("Edit unverified. Inspect TextEdit before trying again.")
    }
    let expected = (original.text as NSString).replacingCharacters(in: original.range, with: replacement)
    guard let actual = attribute(original.field, kAXValueAttribute) as? String,
          expected.utf16.elementsEqual(actual.utf16)
    else { throw Failure("Edit unverified. Inspect TextEdit before trying again.") }
    send(["verified": true])
}
if CommandLine.arguments.contains("--check") {
    send(["accessibility": AXIsProcessTrusted()])
    exit(0)
}
do { try run() } catch let failure as Failure { send(["error": failure.reason]) }
catch { send(["error":"TextEdit request failed."]) }
