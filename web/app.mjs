import {api,register,desktop,offline} from './api.mjs'
import {identity,signer,wrap,unwrap,fingerprint,seal,open,encryptFile,decryptFile,id} from './crypto.mjs'
import {$,el,btn,toast,guard,icon,avatar,modal,close,save,switchServer} from './ui.mjs'
import {createCalls} from './calls.mjs'

let info,scope,storage,a,key,active,rev='',after=-1,pending,calls,demo,vault,imported,timer
const users={},rooms={},drafts={},seen=new Set(), history=new Map()
const main=$('main'), list=$('#rooms'), messages=$('#messages'), input=$('#text')
const title=r=>r.kind==='assistant'?'文件传输助手':r.kind==='group'?r.title:users[r.members.find(m=>m!==a.id)].name
const mini=t=>new Date(t).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false})
const preview=p=>p.type==='file'?'[文件] '+p.name:p.text
const describe=n=>n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KB':(n/1048576).toFixed(1)+' MB'
const narrow=()=>matchMedia('(max-width: 720px)').matches
const isReading=r=>r===active&&(!narrow()||main.classList.contains('reading'))&&!document.hidden
const latest=r=>r.log.at(-1)
const sorted=()=>Object.values(rooms).sort((x,y)=>(latest(y)?.seq||0)-(latest(x)?.seq||0))
const fingerprintText=u=>u.fp.match(/.{1,8}/g).join(' ').toUpperCase()
const pinId=u=>scope+':pin:'+a.id+':'+u.id
const body=data=>({server:info.server,...data})
function gate(useLocal=true) {
  vault=useLocal?localStorage.getItem(storage):null
  imported=null
  $('#login').hidden=false
  $('#password').value=''
  $('#newFields').hidden=!!vault
  $('#unlock').textContent=vault?'解锁信道':'创建账号'
  $('#hint').textContent=vault?'本设备已保存加密账号。':'密码只在本地使用，创建后请导出加密备份。'
  $('#resetGate').textContent=vault?'创建其他账号':'返回本机账号'
  $('#resetGate').hidden=offline||!localStorage.getItem(storage)
  if(offline)$('#hint').textContent=vault?'解锁本机的加密笔记和文件。':'本机仅支持一个账号。密码无法找回，请妥善保管。'
}
$('#resetGate').onclick=()=>gate(!vault)
const chooseServer=desktop?()=>location.replace('https://home.lianchat.invalid/'):switchServer
if(desktop)$('.switch').textContent=offline?'返回首页':'切换服务器或离线使用'
$('.switch').onclick=chooseServer
$('#importBtn').onclick=()=>$('#backupFile').click()
$('#backupFile').onchange=guard(async e=>{
  const file=e.target.files[0]
  if(!file)return
  e.target.value=''
  if(file.size>48000) throw Error('备份文件过大')
  const raw=await file.text()
  if(JSON.parse(raw).scope!==scope) throw Error('请在原服务器导入')
  vault=imported=raw
  $('#newFields').hidden=true
  $('#unlock').textContent='导入并解锁'
  $('#hint').textContent='请输入备份密码。成功后替换本设备当前账号，请确保已备份。'
})
$('#login').onsubmit=guard(async e=>{
  e.preventDefault()
  const password=$('#password').value
  $('#unlock').disabled=true
  try {
    if(vault) a=await unwrap(vault,password,scope)
    else {
      const name=$('#username').value.trim()
      if(!name)throw Error('请输入显示名称')
      if(localStorage.getItem(storage)&&!confirm('将替换本设备的当前账号，请确认已导出备份。'))return
      a=await identity(scope,name)
      const data=await wrap(a,password)
      localStorage.setItem(storage+'-pending',data)
      try {await register(info.server,a,$('#invite').value)}
      catch(e) {
        if(e.name==='Error')localStorage.removeItem(storage+'-pending')
        throw e
      }
      vault=data
      localStorage.setItem(storage,data)
      localStorage.removeItem(storage+'-pending')
    }
    if(imported&&localStorage.getItem(storage)&&!confirm('确认替换本机账号？请先确保原账号已备份。'))return
    await api('sync',a)
    if(imported) {
      localStorage.setItem(storage,vault)
      localStorage.removeItem(storage+'-pending')
    }
    e.target.reset()
    await enter()
  } finally {$('#unlock').disabled=false}
})

async function start() {
  if(!crypto.subtle)throw Error('请通过 HTTPS 或本机地址访问')
  if(desktop&&!offline)$('#server').textContent='正在连接 '+location.host+'…'
  info=await api('info')
  if(info?.origin!==location.origin||typeof info.server!=='string'||!/^[0-9a-f]{32}$/.test(info.server)||typeof info.demo!=='boolean')
    throw Error('服务器身份不匹配')
  if(desktop&&!offline&&info.demo)throw Error('在线连接不接受模拟服务器')
  scope=info.origin+'/'+info.server
  storage='lian:'+scope
  $('#server').textContent=offline?'本机文件助手':location.host
  if(offline){
    $('#invite').parentElement.hidden=true
    $('#dial').hidden=true
    if(!info.demo){
      $('#contacts').hidden=true
      $('#newChat').hidden=true
      $('#inbox header b').textContent='本机'
    }
  }
  if(!info.demo) {
    if(!localStorage.getItem(storage)&&localStorage.getItem(storage+'-pending')) {
      const data=localStorage.getItem(storage+'-pending')
      gate()
      vault=imported=data
      $('#newFields').hidden=true
      $('#resetGate').hidden=false
      $('#unlock').textContent='恢复上次注册'
      $('#hint').textContent='上次注册被中断，可尝试恢复或创建其他账号。'
      return
    }
    return gate()
  }
  for(const k of Object.keys(localStorage)) {
    if(k.startsWith('demo-'+location.origin+'/')&&k!=='demo-'+scope)localStorage.removeItem(k)
  }
  $('#server').textContent='正在准备本机模拟会话…'
  demo=await (await import('./demo.mjs')).seed(info,scope)
  a=demo.accounts[Number(sessionStorage.getItem('demo-index'))]||demo.accounts[0]
  await enter()
}
async function enter() {
  key=await signer(a)
  calls=createCalls({send:post,ice:()=>api('ice',a),users,me:a.id,title})
  await sync()
  $('#gate').hidden=true
  main.hidden=false
  $('#profile').replaceChildren(avatar(a.name))
  $('#badge').textContent=demo?'模拟':''
  $('#badge').hidden=!demo
  show(rooms[demo?.group]||sorted()[0],false)
  if(offline)status(true)
  else poll()
}
function status(ok) {
  $('#host').classList.toggle('offline',!ok)
  $('#host span').textContent=ok?(demo?'本机模拟环境':offline?'仅保存在此电脑':location.host):'已断开 · 正在重连'
}
async function poll() {
  clearTimeout(timer)
  try {await sync();status(true)} catch {status(false)}
  timer=setTimeout(poll,document.hidden&&!calls.busy()?8000:calls.busy()?650:2000)
}
function sync() {
  if(!pending)pending=update().finally(()=>pending=null)
  return pending
}
async function update() {
  const initial=after<0
  const data=await api('sync?after='+after+'&rev='+rev,a)
  if(data.users) {
    for(const u of data.users) {
      u.fp=await fingerprint(u.pub)
      const pin=localStorage.getItem(pinId(u))
      if(u.id===a.id&&u.pub!==a.pub)throw Error('本机与服务器公钥不符')
      if(pin&&pin!==u.fp) {u.changed=true;toast('公钥变更，已阻止收发，请线下核实')}
      if(!pin&&!demo)localStorage.setItem(pinId(u),u.fp)
      users[u.id]=u
    }
    for(const r of data.rooms) {
      if(!r.members.includes(a.id)||r.members.some(m=>!users[m])) throw Error('异常会话')
      if(rooms[r.id]&&JSON.stringify(rooms[r.id].members)!==JSON.stringify(r.members)) throw Error('会话成员变更')
      rooms[r.id]??={...r,log:[],unread:0}
    }
    if(initial&&data.events.length<40)for(const r of Object.values(rooms))r.end=true
    rev=data.rev
  }
  if(initial)after=0
  let redraw=false
  for(const e of data.events) {
    const r=rooms[e.room]
    if(!seen.has(e.id)&&r) {
      const p=await read(r,e)
      seen.add(e.id)
      if(e.signal) {
        if(p.type==='call'&&e.sender!==a.id) await calls.receive(r,e.sender,p).catch(()=>toast('通话协商失败，请重试'))
      } else {
        const {box,...meta}=e
        r.log.push({...meta,p})
        // Keep a bounded live window. Older entries remain available from history.
        if(r.log.length>240&&r!==active) {
          for(const x of r.log.splice(0,r.log.length-120))seen.delete(x.id)
          r.end=false
        }
        if(!initial&&!isReading(r)&&e.sender!==a.id) r.unread++
        if(r===active)redraw=true
      }
    }
    after=e.seq
  }
  if(data.rooms||data.events.length)renderList()
  if(redraw)renderThread(false)
}
async function read(r,e) {
  try {
    if(r.members.some(m=>users[m].changed))throw Error()
    return await open(a,key,r,users,e)
  } catch {return {type:'error',text:'无法验证此消息，内容已隐藏',time:e.ts}}
}
async function earlier(r) {
  if(history.get(r.id))return
  history.set(r.id,true)
  try {
    const before=r.log[0]?.seq||Number.MAX_SAFE_INTEGER
    const data=await api('sync?room='+r.id+'&before='+before,a)
    const more=[]
    for(const e of data.events) if(!seen.has(e.id)) {
      more.push({...e,p:await read(r,e)})
      seen.add(e.id)
    }
    r.log.unshift(...more)
    r.end=data.events.length<30
    if(active===r)renderThread(false,true)
    renderList()
  } finally {history.delete(r.id)}
}
function renderList() {
  const term=$('#filter').value.toLowerCase().trim()
  list.replaceChildren()
  for(const r of sorted()) {
    const last=latest(r)
    let match=last
    if(term&&!title(r).toLowerCase().includes(term)) {
      match=r.log.findLast(x=>preview(x.p).toLowerCase().includes(term))
      if(!match)continue
    }
    const item=btn('',()=>{show(r);if(term&&match)document.getElementById('m'+match.id)?.scrollIntoView({block:'center'})},'item'+(r===active?' selected':''))
    const text=el('div','grow'), name=el('div','row')
    name.append(el('strong','grow',title(r)),el('time','',match?mini(match.p.time):''))
    const snippet=el('div','row')
    const draft=r!==active&&drafts[r.id]
    snippet.append(el('span','grow',draft?'[草稿] '+draft:match?preview(match.p):'暂无消息'))
    if(r.unread)snippet.append(el('em','',r.unread>99?'99+':r.unread))
    text.append(name,snippet)
    item.append(avatar(title(r),r.kind),text)
    list.append(item)
  }
  if(!list.children.length)list.append(el('p','empty','未找到会话或已加载的消息'))
}
function show(r,reading=true) {
  if(active) {
    drafts[active.id]=input.value
    if(active!==r&&active.log.length>240) {
      for(const x of active.log.splice(0,active.log.length-120))seen.delete(x.id)
      active.end=false
    }
  }
  active=r
  if(reading)main.classList.add('reading')
  if(isReading(r))r.unread=0
  $('#title').textContent=title(r)
  $('#subtitle').textContent=r.kind==='group'?r.members.length+' 位成员':r.kind==='assistant'?'在自己的设备间传输文件':'私聊 · AI 已禁用'
  if(offline&&!demo)$('#subtitle').textContent='仅保存在此电脑'
  $('#dial').hidden=offline||r.kind==='assistant'||r.members.length>4
  input.value=drafts[r.id]||''
  renderList()
  renderThread(true)
  if(!r.end&&!r.log.length)guard(earlier)(r)
}
function renderThread(bottom,prepend=false) {
  const old=messages.scrollHeight, top=messages.scrollTop
  const stick=bottom||old-top-messages.clientHeight<90
  const fragment=document.createDocumentFragment()
  if(!active.end) fragment.append(btn('查看更早的消息',()=>earlier(active),'earlier'))
  let prev=0
  for(const e of active.log) {
    const p=e.p, mine=e.sender===a.id, who=users[e.sender]?.name||'未知'
    if(Math.abs(p.time-prev)>5*60000) {
      const d=new Date(p.time)
      fragment.append(el('time','stamp',(d.toDateString()===new Date().toDateString()?'今天':d.toLocaleDateString())+' '+mini(p.time)))
    }
    prev=p.time
    const line=el('div','line'+(mine?' mine':''))
    line.id='m'+e.id
    const col=el('div','col')
    if(active.kind==='group'&&!mine)col.append(el('small','sender',who))
    let bubble
    if(p.type==='file') {
      bubble=btn('',()=>download(e),'bubble document')
      const file=el('span','paper'), wrap=el('div','grow')
      file.append(icon('file'))
      wrap.append(el('strong','',p.name),el('small','',describe(p.size)))
      bubble.append(file,wrap,icon('download'))
      bubble.title='解密并保存文件'
    }else bubble=el('div','bubble '+p.type,p.text)
    bubble.title=(bubble.title+' '+mini(p.time)).trim()
    col.append(bubble)
    line.append(avatar(who),col)
    fragment.append(line)
  }
  if(!active.log.length)fragment.append(el('p','empty',active.kind==='assistant'?'把文件拖到这里，或给自己留条消息。':'聊点什么吧'))
  messages.replaceChildren(fragment)
  messages.scrollTop=prepend?top+messages.scrollHeight-old:stick?messages.scrollHeight:top
}
async function download(e) {
  const raw=await api('files/'+e.id,a)
  const bytes=await decryptFile(raw,e.id,e.p)
  save(bytes,e.p.name)
}
async function post(r,p,file,mid=id()) {
  if(r.members.some(m=>users[m].changed))throw Error('成员公钥变更，已阻止发送')
  const signal=p.type==='call'
  const box=await seal(a,key,r,users,{...p,time:Date.now()},mid,signal)
  await api('send',a,body({room:r.id,id:mid,box,signal,file}))
  if(!signal) {
    if(pending)await pending
    await sync()
    if(active===r)messages.scrollTop=messages.scrollHeight
  }
}
async function sendText() {
  const text=input.value.trim(),r=active
  if(!text||$('#send').disabled)return
  if(new TextEncoder().encode(text).length>16000)throw Error('消息太长')
  $('#send').disabled=true
  const original=input.value
  try {
    await post(r,{type:'text',text})
    if(active===r&&input.value===original)input.value=''
    if(drafts[r.id]===original)drafts[r.id]=''
    if(!narrow())input.focus()
  } finally {$('#send').disabled=false}
}
function sendFile(file) {
  if(!file)return
  if(file.size>8388608)return toast('单个文件最大 8 MiB')
  const r=active
  const send=btn('加密并发送',async()=>{
    send.disabled=true
    try {
      const mid=id(),enc=await encryptFile(await file.arrayBuffer(),mid)
      await post(r,{type:'file',name:file.name,...enc.info},enc.file,mid)
      close()
      toast('文件已发送')
    } finally {send.disabled=false}
  },'primary')
  modal('发送给 '+title(r),el('p','',file.name+' · '+describe(file.size)),send)
}
function createRoom() {
  const choices=el('div'), titleInput=el('input')
  titleInput.placeholder='群聊名称（选择多人时填写）'
  titleInput.maxLength=32
  const selected=new Set()
  const submit=btn('发起聊天',async()=>{
    if(!selected.size)throw Error('请至少选择一位联系人')
    if(selected.size>11)throw Error('群聊上限 12 人')
    if(selected.size>1&&!titleInput.value.trim())throw Error('请输入群聊名称')
    submit.disabled=true
    try {
      const res=await api('rooms',a,body({members:[...selected],title:titleInput.value.trim()}))
      if(pending)await pending
      await sync()
      $('#filter').value=''
      show(rooms[res.room])
      close()
    } finally {submit.disabled=false}
  },'primary')
  for(const u of Object.values(users))if(u.id!==a.id) {
    const label=el('label','contact'),check=el('input')
    check.type='checkbox'
    check.disabled=!!u.changed
    check.onchange=()=>{
      if(check.checked)selected.add(u.id)
      else selected.delete(u.id)
      titleInput.hidden=selected.size<2
      submit.textContent=selected.size>1?'创建群聊':'发起聊天'
    }
    label.append(avatar(u.name),el('span','grow',u.name),check)
    choices.append(label)
  }
  titleInput.hidden=true
  if(!choices.children.length)return modal('联系人',el('p','','还没有其他成员。请让好友在同一服务器注册。'))
  modal('发起聊天',el('small','','选一人私聊，选多人建群。'),choices,titleInput,submit)
}
function details() {
  const r=active
  const content=modal(title(r),el('p','',r.kind==='group'?'群审核关闭 · 固定成员群':'AI 已禁用'),
    el('small','','首次连接自动记录公钥。请通过可信渠道与对方核对以下 SHA-256 指纹。'))
  for(const m of r.members)content.append(el('strong','',users[m].name+(m===a.id?'（我）':'')),el('code','',fingerprintText(users[m])))
}
async function settings() {
  const box=modal('账号与服务器',el('strong','',a.name),el('small','',offline?(demo?'模拟体验':'本机文件助手'):info.origin),el('code','',fingerprintText(users[a.id])))
  if(!demo) {
    if(offline)box.append(el('small','','账号备份只含凭据，不包含文件和笔记。请另存重要内容。'))
    box.append(btn('导出加密账号备份',()=>save(vault,'信道-'+a.id.slice(0,8)+'.lian'),'primary'),
      btn('锁定账号',()=>location.reload()))
  } else {
    box.append(el('small','',offline?'模拟角色仅供体验，关闭窗口后重置。':'模拟数据仅供体验。可在另一个标签页切换角色测试通话。'))
    demo.accounts.forEach((u,i)=>box.append(btn('切换为 '+u.name,()=>{sessionStorage.setItem('demo-index',i);location.reload()})))
  }
  box.append(btn(desktop?'锁定并返回首页':'连接其他服务器',chooseServer))
  if(!demo&&!offline) {
    const {items}=await (await fetch('/integration/v1/services',{credentials:'omit',redirect:'error'})).json()
    for(const item of items) {
      if(new URL(item.url).protocol!=='https:')continue
      if(desktop){
        const url=el('input')
        url.readOnly=true
        url.value=item.url
        url.onclick=()=>url.select()
        box.append(el('small','','服务器推荐 · '+item.title+'（复制到浏览器打开）'),url)
        continue
      }
      const link=el('a','',item.title+' ↗')
      link.href=item.url;link.rel='noreferrer noopener';link.target='_blank'
      box.append(el('small','','服务器推荐服务'),link)
    }
  }
}
$('#newChat').onclick=$('#contacts').onclick=createRoom
$('#details').onclick=details
$('#filter').oninput=renderList
$('#home').onclick=$('#back').onclick=()=>{main.classList.remove('reading');$('#filter').value='';renderList()}
for(const b of document.querySelectorAll('.settings'))b.onclick=guard(settings)
$('#emoji').onclick=()=>{
  const emojis=el('div','emojis')
  for(const x of ['😀','😄','😂','🥹','😎','🤔','🙌','👍','👌','👏','🎉','❤️','🍀','☕','🌊','📷'])emojis.append(btn(x,()=>{
    input.setRangeText(x,input.selectionStart,input.selectionEnd,'end');close();input.focus()
  }))
  modal('表情',emojis)
}
$('#send').onclick=guard(sendText)
input.onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229&&!narrow()) {
    e.preventDefault()
    guard(sendText)()
  }
}
$('#attach').onclick=()=>$('#file').click()
$('#file').onchange=e=>{sendFile(e.target.files[0]);e.target.value=''}
$('#thread').ondragover=e=>e.preventDefault()
$('#thread').ondrop=e=>{e.preventDefault();sendFile(e.dataTransfer.files[0])}
input.onpaste=e=>{if(e.clipboardData.files.length){e.preventDefault();sendFile(e.clipboardData.files[0])}}
$('#dial').onclick=guard(()=>calls.dial(active))
document.addEventListener('visibilitychange',()=>{
  if(!document.hidden&&active&&!offline) {
    if(isReading(active))active.unread=0
    renderList()
    poll()
  }
})
window.addEventListener('pagehide',()=>calls?.stop())
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
start().catch(e=>{
  $('#server').textContent=desktop&&!offline?'无法连接或验证 '+location.host+'，请检查服务器地址和网络。':'启动失败 · '+e.message
  if(desktop&&!offline) {
    const retry=btn('重新连接',()=>location.reload(),'primary')
    retry.id='retry'
    $('.switch').before(retry)
  }
  console.error(e)
})
