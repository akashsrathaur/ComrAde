// JXA. Inputs are JSON on stdin. Never interpolate mail or dictation into executable code.
function handleMail(mail, req) {
    if (req.action === "setup") {
        const count = mail.accounts.length
        if (!count) return {ok:false,accounts:0}
        // Permission check reads an aggregate count, never subjects or bodies.
        const available = count > 0
        return {ok:available, accounts:count}
    }
    const inbox = mail.inbox.messages
    function header(m) {
        return {id:m.id(), uid:m.messageId() || "", sender:m.sender() || "",
                replyTo:m.replyTo() || "", subject:m.subject() || ""}
    }
    if (req.action === "list") {
        const items = req.unread ? inbox.whose({readStatus:false}) : inbox
        const n = Math.min(5, items.length)
        const rows = []
        for (let i=0;i<n;i++) rows.push(header(items[i]))
        return rows
    }
    function source(ref) {
        const m = inbox.byId(ref.id)
        const h = header(m)
        for (const key of ["id","uid","sender","replyTo","subject"]) {
            if (h[key] !== ref[key]) throw Error("Source changed")
        }
        return m
    }
    if (req.action === "read") {
        const text = String(source(req.ref).content() || "")
        return {body:text.slice(0,8000), truncated:text.length > 8000}
    }
    if (req.action !== "deliver" || req.approved !== true ||
        !req.to || !req.subject || !req.body || /[\r\n]/.test(req.to+req.subject)) throw Error("Invalid send")
    let draft
    if (req.ref) {
        draft = mail.reply(source(req.ref), {openingWindow:false, replyToAll:false})
        draft.subject = req.subject
        draft.content = req.body
    } else {
        draft = mail.OutgoingMessage({subject:req.subject,content:req.body,visible:false})
        mail.outgoingMessages.push(draft)
        draft.toRecipients.push(mail.ToRecipient({address:req.to}))
    }
    // Do not send if Mail added recipients, quoted content, or a signature.
    const plain = s => String(s).replace(/\r\n?/g,"\n").trim()
    if (draft.toRecipients.length !== 1 || draft.ccRecipients.length || draft.bccRecipients.length ||
        draft.toRecipients[0].address() !== req.to || draft.subject() !== req.subject ||
        plain(draft.content()) !== plain(req.body)) {
        return {error:"Mail changed the draft or recipients. Nothing was sent. Check Mail drafts."}
    }
    return {ok:mail.send(draft) === true}
}

function run(argv) {
    ObjC.import("Foundation")
    try {
        const req = argv[0] === "setup" ? {action:"setup"} :
            JSON.parse(ObjC.unwrap($.NSString.alloc.initWithDataEncoding(
                $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile, $.NSUTF8StringEncoding)))
        if (req.action === "testInput") return JSON.stringify({ok:true})
        return JSON.stringify(handleMail(Application("Mail"),req))
    } catch (e) {
        const code = Number(e.errorNumber || e.number || 0)
        if (code === -1743)
            return JSON.stringify({error:"macOS denied this build’s Mail access (−1743). Check Automation → ComrAde → Mail and retry."})
        if (argv[0] === "setup")
            return JSON.stringify({error:"Open Mail, finish account setup and reconnect. Mail error " + code})
        return JSON.stringify({error:"Mail could not complete the request. Check your account and Automation permission. Check Sent before retrying a send."})
    }
}
