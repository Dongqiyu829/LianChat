// Device-only adapter. No sockets, native bridge or shared remote credentials.
import {id,hex} from './crypto.mjs'
const demo=location.origin==='https://demo.lianchat.invalid'
const dbName=demo?'lian-demo':'lian-local'
const request=req=>new Promise((resolve,reject)=>{
  req.onsuccess=()=>resolve(req.result)
  req.onerror=()=>reject(req.error)
})
async function init(){
  if(demo&&!sessionStorage.getItem('test-session')) {
    await request(indexedDB.deleteDatabase(dbName))
    sessionStorage.setItem('test-session',id())
  }
  const r=indexedDB.open(dbName,1)
  r.onupgradeneeded=()=>{
    for(const k of ['meta','users','rooms','files'])r.result.createObjectStore(k)
    const ev=r.result.createObjectStore('events',{keyPath:'seq',autoIncrement:true})
    ev.createIndex('message','id',{unique:true})
    r.transaction.objectStore('meta').put(id(),'server')
  }
  return request(r)
}
const ready=init()
const fail=message=>{throw Error(message)}
const check=(ok,message='本地数据格式错误')=>{if(!ok)fail(message)}
const bytes=new TextEncoder()
async function digest(token){
  return hex(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes.encode(token))))
}
const publicUser=({id,name,pub})=>({id,name,pub})
export async function localApi(path,a,b) {
  const db=await ready
  const token=a?.token||b?.token
  const auth=token?await digest(token):null
  const tx=db.transaction(['meta','users','rooms','events','files'],b?'readwrite':'readonly',{durability:'strict'})
  const done=new Promise((resolve,reject)=>{
    tx.oncomplete=resolve
    tx.onabort=()=>reject(tx.error||Error('本地操作已取消'))
  })
  const get=k=>tx.objectStore(k)
  const users=get('users'),rooms=get('rooms'),events=get('events'),files=get('files')
  async function run(){
    const server=await request(get('meta').get('server'))
    if(path==='info')return {server,demo,origin:location.origin}
    if(b)check(b.server===server,'数据来源错误')
    if(path==='register'){
      check(b.name&&b.name.length<=18&&auth&&b.pub.startsWith('-----BEGIN PGP PUBLIC KEY BLOCK-----'))
      const existing=await request(users.getAll())
      check(demo||!existing.length,'本机已有账号，请解锁或导入此设备的账号备份')
      check(!existing.some(u=>u.name===b.name),'名称已被使用')
      await request(users.add({...publicUser(b),auth},b.id))
      const assistant=id()
      await request(rooms.add({id:assistant,kind:'assistant',title:'',members:[b.id]},assistant))
      return {id:b.id,assistant}
    }
    const me=await request(users.get(a.id))
    check(me&&me.auth===auth,'本机账号校验失败')
    const mine=r=>r&&r.members.includes(me.id)
    if(path==='rooms'&&demo){
      const members=[me.id,...b.members].sort()
      check(members.length>=2&&members.length<=12&&new Set(members).size===members.length)
      for(const u of members)check(await request(users.get(u)))
      const dm=members.length===2
      if(dm){
        const old=(await request(rooms.getAll())).find(r=>r.kind==='dm'&&r.members.join()===members.join())
        if(old)return {room:old.id}
      }
      const room=id()
      await request(rooms.add({id:room,kind:dm?'dm':'group',members,title:dm?'':b.title},room))
      return {room}
    }
    if(path==='send'){
      check(mine(await request(rooms.get(b.room)))&&!b.signal)
      check(b.box?.startsWith('-----BEGIN PGP MESSAGE-----')&&b.box.length<=64000)
      const hasFile=b.file!==undefined
      if(hasFile){
        const data=Uint8Array.fromBase64?Uint8Array.fromBase64(b.file):Uint8Array.from(atob(b.file),c=>c.charCodeAt(0))
        check(data.length>=16&&data.length<=8388624)
        await request(files.add(data.buffer,b.id))
      }
      const seq=await request(events.add({id:b.id,room:b.room,box:b.box,sender:me.id,ts:Date.now(),signal:0,hasFile}))
      return {seq}
    }
    if(path.startsWith('files/')){
      const mid=path.slice(6)
      const ev=await request(events.index('message').get(mid))
      check(ev?.hasFile&&mine(await request(rooms.get(ev.room))))
      return request(files.get(mid))
    }
    if(path.split('?')[0]==='sync'){
      const params=new URLSearchParams(path.split('?')[1])
      const after=Number(params.get('after')??-1),before=Number(params.get('before'))
      const all=(await request(rooms.getAll())).filter(mine)
      const ids=new Set(all.map(r=>r.id))
      const rev=String(all.length)+'-'+await request(users.count())
      const result={rev,events:[]}
      if(!before&&params.get('rev')!==rev){
        result.users=(await request(users.getAll())).map(publicUser)
        result.rooms=all
      }
      const backward=before>0||after<0
      const range=before?IDBKeyRange.upperBound(before,true):after>=0?IDBKeyRange.lowerBound(after,true):null
      const cursor=events.openCursor(range,backward?'prev':'next')
      for(let c=await request(cursor);c;){
        const row=c.value
        if(ids.has(row.room)&&(!before||row.room===params.get('room')))result.events.push(row)
        if(result.events.length===(before?30:40))break
        c.continue()
        c=await request(cursor)
      }
      if(backward)result.events.reverse()
      return result
    }
    fail('本机模式不支持此操作')
  }
  try {
    const result=await run()
    await done
    return result
  } catch(e){
    try{tx.abort()}catch{}
    await done.catch(()=>{})
    if(e.name==='QuotaExceededError')fail('磁盘可用空间不足，文件未保存')
    throw e
  }
}
