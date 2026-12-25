import {test} from 'node:test'
import assert from 'node:assert/strict'
import * as c from '../web/crypto.mjs'

const scope='https://example.invalid/'+c.id()
const [a,b,other]=await Promise.all(['甲','乙','丙'].map(n=>c.identity(scope,n)))
const [ka,kb,kc]=await Promise.all([a,b,other].map(c.signer))
const users=Object.fromEntries([a,b,other].map(u=>[u.id,{pub:u.pub}]))
const room={members:[a.id,b.id],title:'',id:c.id(),kind:'dm'}
const mid=c.id()
const p={type:'text',time:Date.now(),text:'模拟消息 secret marker'}
const box=await c.seal(a,ka,room,users,p,mid)
const event={sender:a.id,id:mid,box}

test('only intended recipients with a valid sender signature',async()=>{
  assert.ok(!box.includes(p.text))
  for(const [u,k] of [[a,ka],[b,kb]])assert.deepEqual(await c.open(u,k,room,users,event),p)
  await assert.rejects(c.open(b,kc,room,users,event))
  await assert.rejects(c.open(b,kb,room,users,{...event,sender:b.id}))
  const forged=await c.seal(a,kc,room,users,p,mid)
  await assert.rejects(c.open(b,kb,room,users,{...event,box:forged}))
})
test('corruption, replacement and context replay fail closed',async()=>{
  const flip=Math.floor(box.length/2)
  const corrupt=box.slice(0,flip)+(box[flip]==='X'?'Y':'X')+box.slice(flip+1)
  for(const changes of [{box:corrupt},{id:c.id()},{signal:true},{hasFile:true}])
    await assert.rejects(c.open(b,kb,room,users,{...event,...changes}))
  for(const changes of [{members:room.members.concat(other.id)},{id:c.id()},{title:'new'}])
    await assert.rejects(c.open(b,kb,{...room,...changes},users,event))
  await assert.rejects(c.open({...b,scope:'other'},kb,room,users,event))
  await assert.rejects(c.open(b,kb,room,{...users,[a.id]:users[other.id]},event))
})
test('8 MiB file, modified ciphertext and wrong attachment ID',async()=>{
  const bytes=new Uint8Array(8388608)
  bytes.set(c.random(32))
  const {file,info}=await c.encryptFile(bytes,mid)
  const ciphertext=Buffer.from(file,'base64')
  assert.deepEqual(new Uint8Array(await c.decryptFile(ciphertext,mid,info)),bytes)
  await assert.rejects(c.decryptFile(ciphertext,c.id(),info))
  ciphertext[10]^=1
  await assert.rejects(c.decryptFile(ciphertext,mid,info))
})
test('vault password and server binding',async()=>{
  const raw=await c.wrap(a,'example-only')
  assert.ok(!raw.includes(a.token)&&!raw.includes('PRIVATE KEY'))
  assert.deepEqual(await c.unwrap(raw,'example-only',scope),a)
  await assert.rejects(c.unwrap(raw,'example-only','other'))
  await assert.rejects(c.unwrap(raw,'invalid',scope))
})
