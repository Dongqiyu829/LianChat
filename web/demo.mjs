import {api,register,offline} from './api.mjs'
import {identity,signer,seal,id,encryptFile} from './crypto.mjs'

// Local, disposable accounts only. This module never loads on private servers.
export async function seed(info,scope) {
  if(!info.demo||(!offline&&location.hostname!=='127.0.0.1')) throw Error('模拟环境不可用')
  const storage=offline?sessionStorage:localStorage
  const store='demo-'+scope, old=storage.getItem(store)
  if(old) return JSON.parse(old)
  const server=info.server, accounts=[],keys=[]
  const randomSuffix=(await api('info')).server.slice(-3)
  for(const name of ['沈舟','林夏','周野','陈默']) {
    const a=await identity(scope,name)
    try {await register(server,a)}
    catch(e) {
      if(e.message!=='名称已被使用') throw e
      a.name+=randomSuffix+id().slice(-3)
      await register(server,a)
    }
    accounts.push(a)
    keys.push(await signer(a))
  }
  const me=accounts[0]
  const make=async (which,title='')=>(await api('rooms',me,{server,title,members:which.map(i=>accounts[i].id)})).room
  const group=await make([1,2,3],'周末漫游计划'),dm=await make([1]),photo=await make([2]),work=await make([3])
  const {rooms,users}=await api('sync',me)
  const assistant=rooms.find(r=>r.kind==='assistant').id
  const all=Object.fromEntries(users.map(a=>[a.id,a]))
  async function say(r,index,text,min,fileName) {
    const a=accounts[index], mid=id(), time=Date.now()-60000*min
    let p={type:'text',text,time},file
    if(fileName) {
      const enc=await encryptFile(new TextEncoder().encode(text),mid)
      p={type:'file',name:fileName,time,...enc.info}
      file=enc.file
    }
    const box=await seal(a,keys[index],rooms.find(x=>x.id===r),all,p,mid)
    await api('send',a,{server,room:r,id:mid,box,file})
  }
  await say(work,3,'那就下次见，路上小心！',116)
  await say(photo,2,'相机充好电了，等一个好天气 📷',83)
  await say(assistant,0,'随身清单\n水、防晒、充电宝、耳机、相机。',41,'出行清单.txt')
  await say(dm,1,'记得把上次拍的照片发我一份～',19)
  await say(group,1,'周六去海边吧，天气预报说会放晴。',12)
  await say(group,2,'好呀！我们走哪条路线？',11)
  await say(group,0,'沿着海岸线走，傍晚刚好能到灯塔。',9)
  await say(group,1,'09:30 地铁站 A 口\n10:00 海岸步道\n12:30 午饭\n16:30 灯塔看日落\n带好饮用水，记得防晒。',7,'海岸徒步路线.txt')
  await say(group,1,'路线整理好了，大家看看。',6)
  await say(group,0,'收到，周六见！',2)
  const result={accounts,group}
  storage.setItem(store,JSON.stringify(result))
  return result
}
