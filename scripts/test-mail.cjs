// The JXA entry point is never run. No access to Apple events or real accounts.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const ctx = vm.createContext({})
vm.runInContext(fs.readFileSync(__dirname+'/../native/Mail.js','utf8'),ctx)
const run=ctx.handleMail
const src={id:()=>1,messageId:()=>'id1',sender:()=>'A <a@example.invalid>',replyTo:()=>'a@example.invalid',
           subject:()=>'Hello',content:()=>'test text'}
const inbox=[src]
inbox.byId=id=>{assert.equal(id,1);return src}
inbox.whose=query=>{assert.equal(query.readStatus,false);return inbox}
let sends=0
function outgoing({subject,content}){
  return {toRecipients:[],ccRecipients:[],bccRecipients:[],
    get content(){return ()=>content},set content(v){content=v},
    get subject(){return ()=>subject},set subject(v){subject=v}}
}
const mail={accounts:[{}],inbox:{messages:inbox},OutgoingMessage:outgoing,outgoingMessages:[],
    ToRecipient:({address})=>({address:()=>address}),
    reply:()=>{const d=outgoing({});d.toRecipients.push(mail.ToRecipient({address:src.replyTo()}));return d},
    send:d=>{sends++;return true}}
assert.equal(run(mail,{action:'setup'}).ok,true)
const ref=run(mail,{action:'list',unread:true})[0]
assert.equal(run(mail,{action:'read',ref}).body,'test text')
const payload={action:'deliver',subject:'Re: Hello',body:'Test only.',to:src.replyTo()}
assert.throws(()=>run(mail,payload))
assert.equal(sends,0)
payload.approved=true
assert.equal(run(mail,payload).ok,true)
assert.equal(run(mail,{...payload,ref}).ok,true)
assert.match(run(mail,{...payload,ref,to:'different@example.invalid'}).error,/Nothing was sent/)
assert.throws(()=>run(mail,{...payload,ref:{...ref,uid:'changed'}}))
mail.reply=()=>{const d=outgoing({});d.toRecipients.push(mail.ToRecipient({address:src.replyTo()}));d.ccRecipients.push({});return d}
assert.match(run(mail,{...payload,ref}).error,/Nothing was sent/)
assert.equal(sends,2)
console.log('Mail mock passed. No app launched.')
