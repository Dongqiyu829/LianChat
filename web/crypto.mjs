import * as pgp from './vendor/openpgp.min.mjs'
pgp.config.maxDecompressedMessageSize=128*1024
const utf8 = new TextEncoder(), decoder = new TextDecoder()
export const random = (n=16) => crypto.getRandomValues(new Uint8Array(n))
export const hex = bytes => Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('')
export const id = () => hex(random())
export function encode(bytes) {
  let s = ''
  for(let i=0;i<bytes.length;i+=32768) s+=String.fromCharCode(...bytes.subarray(i,i+32768))
  return btoa(s)
}
function decode(s) {
  const bin=atob(s), out=new Uint8Array(bin.length)
  for(let i=0;i<bin.length;i++) out[i]=bin.charCodeAt(i)
  return out
}
async function aes(raw) {
  return crypto.subtle.importKey('raw',raw,'AES-GCM',false,['encrypt','decrypt'])
}
async function vaultKey(password,salt) {
  const source=await crypto.subtle.importKey('raw',utf8.encode(password),'PBKDF2',false,['deriveKey'])
  return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},source,
    {name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
export async function wrap(account,password) {
  const salt=random(), iv=random(12), scope=account.scope
  const cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:utf8.encode(scope)},
    await vaultKey(password,salt),utf8.encode(JSON.stringify(account)))
  return JSON.stringify({v:1,scope,iv:encode(iv),salt:encode(salt),cipher:encode(new Uint8Array(cipher))})
}
export async function unwrap(vault,password,scope) {
  const obj=JSON.parse(vault)
  if(obj.scope!==scope||obj.v!==1) throw Error('备份与当前服务器不匹配')
  try {
    const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(obj.iv),additionalData:utf8.encode(scope)},
      await vaultKey(password,decode(obj.salt)),decode(obj.cipher))
    const a=JSON.parse(decoder.decode(plain))
    if(a.scope!==scope) throw Error()
    return a
  } catch { throw Error('解锁失败，请检查密码或备份文件') }
}
export async function identity(scope,name) {
  const user=id()
  const keys=await pgp.generateKey({type:'ecc',curve:'curve25519Legacy',userIDs:[{name:user}],format:'armored'})
  return {scope,name,id:user,token:hex(random(32)),pub:keys.publicKey,priv:keys.privateKey}
}
export async function signer(a) {
  const key=await pgp.readPrivateKey({armoredKey:a.priv})
  if(key.toPublic().getFingerprint()!==(await publicKey(a.pub)).getFingerprint()) throw Error('账号密钥不匹配')
  return key
}
const cache=new Map()
export async function publicKey(pub) {
  if(!cache.has(pub)) {
    const k=await pgp.readKey({armoredKey:pub})
    if(k.isPrivate()) throw Error('公钥格式错误')
    cache.set(pub,k)
  }
  return cache.get(pub)
}
export async function fingerprint(pub) {
  return hex(new Uint8Array(await crypto.subtle.digest('SHA-256',utf8.encode(pub))))
}
export async function encryptFile(bytes,mid) {
  const key=random(32), iv=random(12)
  const cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:utf8.encode(mid)},await aes(key),bytes)
  return {file:encode(new Uint8Array(cipher)),info:{key:encode(key),iv:encode(iv),size:bytes.byteLength}}
}
export async function decryptFile(bytes,mid,info) {
  const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(info.iv),additionalData:utf8.encode(mid)},await aes(decode(info.key)),bytes)
  if(plain.byteLength!==info.size) throw Error('文件长度异常')
  return plain
}
async function context(account,room,users,sender,mid,signal) {
  const members=await Promise.all([...room.members].sort().map(async m=>[m,await fingerprint(users[m].pub)]))
  if(!room.members.includes(sender)||!room.members.includes(account.id)) throw Error('成员不匹配')
  return JSON.stringify(['lian/1',account.scope,room.id,room.kind,room.title,members,sender,mid,!!signal])
}
export async function seal(a,privateKey,room,users,payload,mid,signal=false) {
  const ctx=await context(a,room,users,a.id,mid,signal)
  return pgp.encrypt({
    message:await pgp.createMessage({text:JSON.stringify({ctx,payload})}),
    encryptionKeys:await Promise.all(room.members.map(m=>publicKey(users[m].pub))),
    signingKeys:privateKey
  })
}
export async function open(a,privateKey,room,users,event) {
  const ctx=await context(a,room,users,event.sender,event.id,event.signal)
  const {data,signatures}=await pgp.decrypt({
    message:await pgp.readMessage({armoredMessage:event.box}),decryptionKeys:privateKey,
    verificationKeys:await publicKey(users[event.sender].pub),expectSigned:true
  })
  if(signatures.length!==1) throw Error('签名数量异常')
  await signatures[0].verified
  const decoded=JSON.parse(data)
  if(decoded.ctx!==ctx) throw Error('会话校验失败')
  const p=decoded.payload
  if(!p || !Number.isSafeInteger(p.time) || (event.signal ? p.type!=='call' :
      event.hasFile ? p.type!=='file'||typeof p.name!=='string'||!Number.isSafeInteger(p.size)
      : p.type!=='text'||typeof p.text!=='string')) throw Error('消息格式异常')
  return p
}
