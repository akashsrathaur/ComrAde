import AppKit
import Contacts

func output(_ value: Any) -> Never {
    if let data = try? JSONSerialization.data(withJSONObject:value) {
        FileHandle.standardOutput.write(data)
    }
    exit(0)
}
func fail(_ text:String) -> Never { output(["error":text]) }
func input() -> [String:String] {
    guard let data = try? JSONSerialization.jsonObject(with:FileHandle.standardInput.readDataToEndOfFile()) as? [String:String] else { fail("Invalid request.") }
    return data
}
func available() -> Bool {
    let status = CNContactStore.authorizationStatus(for:.contacts)
    return status == .authorized
}
let workspace=NSWorkspace.shared
let waID="net.whatsapp.WhatsApp"
let waApp=workspace.urlForApplication(withBundleIdentifier:waID)
func chatURL(_ number:String,_ body:String) -> URL {
    guard number.range(of:"^[1-9][0-9]{7,14}$",options:.regularExpression) != nil,
          !body.isEmpty, body.count <= 2000 else {fail("Use a full international number and a message up to 2,000 characters.")}
    var parts=URLComponents()
    parts.scheme="whatsapp"
    parts.host="send"
    parts.queryItems=[URLQueryItem(name:"phone",value:number),URLQueryItem(name:"text",value:body)]
    parts.percentEncodedQuery=parts.percentEncodedQuery?.replacingOccurrences(of:"+",with:"%2B")
    guard let url=parts.url else {fail("Could not prepare the WhatsApp draft.")}
    return url
}
switch CommandLine.arguments.last {
case "status":
    let url=URL(string:"whatsapp://send")!
    output(["contacts":available(), "whatsapp":waApp != nil && workspace.urlForApplication(toOpen:url) != nil])
case "contacts":
    if available(){output(["ok":true])}
    if CNContactStore.authorizationStatus(for:.contacts) == .notDetermined {
        CNContactStore().requestAccess(for:.contacts){ok,_ in output(["ok":ok])}
        RunLoop.main.run()
    }
    workspace.open(URL(string:"x-apple.systempreferences:com.apple.preference.security?Privacy_Contacts")!)
    output(["ok":false])
case "find":
    guard available() else {fail("Allow Contacts in ComrAde settings first.")}
    let request=input()
    guard let name=request["name"], !name.isEmpty, name.count<=80 else {fail("Give a contact name.")}
    let isPhone=request["field"]=="phone"
    let keys=[CNContactGivenNameKey,CNContactFamilyNameKey,CNContactOrganizationNameKey,
              isPhone ? CNContactPhoneNumbersKey : CNContactEmailAddressesKey] as [CNKeyDescriptor]
    do {
        let contacts=try CNContactStore().unifiedContacts(matching:CNContact.predicateForContacts(matchingName:name),keysToFetch:keys)
        output(contacts.prefix(12).map { c -> [String:Any] in
            let label=[c.givenName,c.familyName].filter{!$0.isEmpty}.joined(separator:" ")
            let values = isPhone ? c.phoneNumbers.map{$0.value.stringValue} : c.emailAddresses.map{$0.value as String}
            return ["name":label.isEmpty ? c.organizationName : label,"values":values]
        })
    } catch {fail("Contacts lookup failed. Check the Contacts permission.")}
case "openWhatsApp":
    guard let app=waApp else {fail("Install WhatsApp Desktop first.")}
    workspace.openApplication(at:app,configuration:.init()) { running,_ in
        output(["ok":running != nil])
    }
    RunLoop.main.run()
case "draft","checkURL":
    let data=input()
    let url=chatURL(data["phone"] ?? "",data["body"] ?? "")
    if CommandLine.arguments.last=="checkURL" {output(["url":url.absoluteString])}
    guard let app=waApp else {fail("Install WhatsApp Desktop first.")}
    workspace.open([url],withApplicationAt:app,configuration:.init()) { running,_ in
        if running == nil {fail("Could not open WhatsApp. Check that it is installed and linked.")}
        output(["ok":true])
    }
    RunLoop.main.run()
default: fail("Unknown action.")
}
