const assert = require("node:assert/strict");
const {createAllDesktops} = require("../desktop/all-desktops.cjs");
const handle = Buffer.alloc(8); handle.writeBigUInt64LE(123n);
const window = {isDestroyed:()=>false,getNativeWindowHandle:()=>handle};
let calls=0;
const pin = createAllDesktops({python:process.execPath,launch:(_python,args,options,done)=>{
  calls++;
  assert(args.includes("--inspect")); assert(options.windowsHide);
  assert(!("GH_TOKEN" in options.env));
  done(null,JSON.stringify({hwnd:"123",pid:process.pid,pinned:false,changed:false}),"");
}});
(async()=>{
  assert.equal((await pin(window,{inspect:true})).pinned,false);
  assert.equal(calls,1);
  let attempts=0;
  const failing = createAllDesktops({python:process.execPath,launch:(_p,_a,_o,done)=>{
    attempts++; done(Error("lost"),"","uncertain shell response");
  }});
  await assert.rejects(failing(window),/unconfirmed.*Inspect before retrying/);
  assert.equal(attempts,1);
  const invalid = createAllDesktops({python:process.execPath,launch:(_p,_a,_o,done)=>{
    done(null,JSON.stringify({hwnd:"999",pid:process.pid,pinned:true}),"");
  }});
  await assert.rejects(invalid(window),/Invalid owned pin confirmation/);
  console.log("Owned pin readback, sanitized worker, invalid identity and no mutation replay pass.");
})().catch(error=>{console.error(error);process.exitCode=1;});
