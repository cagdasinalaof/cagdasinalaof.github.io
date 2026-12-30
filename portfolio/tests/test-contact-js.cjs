"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const js = fs.readFileSync(path.join(__dirname,"../src/assets/portfolio-contact.js"),"utf8");
const endpoint="https://www.cagdasinal.com.tr/wp-json/portfolio-contact/v1/message";
const validData={name:"A", email:"a@example.test", subject:"Test", message:"Hi", website:""};
let passed=0;
function check(name,condition){assert.ok(condition,name);passed++;console.log("PASS",name)}
function setup(fetcher, changes={}){
    let handler, reset=0, calls=[];
    const status={dataset:{},textContent:""};
    const button={disabled:true}, fields={disabled:false};
    const form={dataset:{endpoint:changes.endpoint||endpoint,pending:"pending",accepted:"accepted",invalid:"invalid",failed:"failed",limited:"limited"},
      values:{...validData},addEventListener:(k,h)=>{handler=h;},checkValidity:()=>changes.invalid!==true,reset:()=>{reset++;}};
    const doc={getElementById:(id)=>({"portfolio-contact-form":form,"contact-submit":button,"contact-fields":fields,"contact-status":status})[id]};
    class FakeFormData{constructor(f){this.values=f.values}get(k){return this.values[k]}}
    const sandbox={document:doc,AbortController,FormData:FakeFormData,setTimeout,clearTimeout,fetch: fetcher && ((...args)=>{calls.push(args);return fetcher(...args)})};
    vm.runInNewContext(js,sandbox);
    return {status,button,fields,form,calls,reset:()=>reset,submit:()=>handler?.({preventDefault(){}})};
}
const reply=(status,code)=>({status,json:async()=>({code})});
(async()=>{
    let s=setup(async()=>reply(202,"accepted"));
    check("JS enables only known endpoint form",s.button.disabled===false);
    await s.submit();
    check("exact one POST",s.calls.length===1&&s.calls[0][0]===endpoint&&s.calls[0][1].method==="POST");
    check("no credentials, redirects or referrer", s.calls[0][1].credentials==="omit"&&s.calls[0][1].redirect==="error"&&s.calls[0][1].referrerPolicy==="no-referrer");
    check("exact five-field JSON",JSON.stringify(JSON.parse(s.calls[0][1].body))===JSON.stringify(validData));
    check("true transport acceptance resets",s.reset()===1&&s.status.textContent==="accepted"&&!s.fields.disabled);
    for(const [status,code,expected] of [[200,"accepted","failed"],[202,"unknown","failed"],[400,"invalid","invalid"],[413,"too_large","invalid"],[415,"unsupported_media_type","invalid"],[429,"rate_limited","limited"],[503,"unavailable","failed"]]){
        s=setup(async()=>reply(status,code));await s.submit();
        check("status "+status+"/"+code+" preserves input",s.reset()===0&&s.status.textContent===expected&&!s.fields.disabled);
    }
    s=setup(async()=>{throw Error("network")});await s.submit();
    check("network uncertainty preserves input, no retry",s.calls.length===1&&s.reset()===0&&s.status.textContent==="failed");
    s=setup(async()=>({status:202,json:async()=>{throw Error("bad JSON")}}));await s.submit();
    check("malformed response fails closed",s.reset()===0&&s.status.textContent==="failed");
    let resolve;
    s=setup(()=>new Promise(r=>{resolve=r}));
    let first=s.submit();await s.submit();
    check("double-click not duplicated",s.calls.length===1&&s.fields.disabled&&s.status.textContent==="pending");
    resolve(reply(202,"accepted"));await first;
    check("pending controls restored",s.fields.disabled===false);
    s=setup(async()=>reply(202,"accepted"),{endpoint:"https://evil.test"});
    check("unknown endpoint disabled",s.button.disabled&&s.calls.length===0);
    s=setup(undefined);check("no fetch remains disabled",s.button.disabled);
    s=setup(async()=>reply(202,"accepted"),{invalid:true});await s.submit();
    check("invalid native form does not post",s.calls.length===0);
    console.log(passed+" JS mock checks passed");
})().catch(e=>{console.error(e);process.exitCode=1});
