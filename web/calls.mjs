import {$,el,avatar,guard,toast} from './ui.mjs'
import {id} from './crypto.mjs'

// Mesh voice only. Every member sees signed signaling; no server media endpoint.
export function createCalls({send,ice,users,me,title}) {
  const dialog=$('#phone'), state=$('#phone p'), mute=$('#mute'), accept=$('#accept')
  let call
  const signal=(c,action,extra={})=>send(c.room,{type:'call',call:c.id,action,...extra})
  function refresh(c) {
    if(call!==c||!c.stream)return
    const count=[...c.peers.values()].filter(p=>p.connectionState==='connected').length
    state.textContent=count?'通话中 · '+(count+1)+' 人':'正在等待对方接听…'
    if(count)clearTimeout(c.timeout)
  }
  function closePeer(c,who) {
    const pc=c.peers.get(who)
    if(pc) {
      c.peers.delete(who)
      pc.onconnectionstatechange=null
      pc.close()
      document.getElementById('audio'+who)?.remove()
    }
  }
  function stop(notify=true) {
    const c=call
    if(!c)return
    call=null
    clearTimeout(c.timeout)
    for(const who of c.peers.keys())closePeer(c,who)
    c.stream?.getTracks().forEach(t=>t.stop())
    dialog.close()
    if(notify)signal(c,c.stream?'leave':'reject').catch(()=>{})
  }
  function start(room,callId,caller) {
    const c={room,id:callId,caller,peers:new Map(),rejected:new Set()}
    call=c
    c.timeout=setTimeout(()=>{if(call===c){stop();toast('通话超时')}},45000)
    $('#callAvatar').replaceChildren(avatar(title(room),room.kind))
    $('#phone h2').textContent=title(room)
    state.textContent=caller===me?'正在连接…':users[caller].name+' 邀请你语音通话'
    accept.hidden=caller===me
    mute.hidden=true
    mute.textContent='静音'
    dialog.showModal()
    return c
  }
  async function answer(c) {
    accept.hidden=true
    try {
      if(!navigator.mediaDevices?.getUserMedia||!window.RTCPeerConnection)throw Error()
      const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false})
      if(call!==c){stream.getTracks().forEach(t=>t.stop());return}
      c.stream=stream
      c.config=await ice()
      if(call!==c)return
      mute.hidden=false
      refresh(c)
      await signal(c,c.caller===me?'invite':'join')
    } catch {
      if(call===c)stop()
      toast('无法建立语音通话，请检查麦克风权限和网络')
    }
  }
  function peer(c,who) {
    closePeer(c,who)
    const pc=new RTCPeerConnection(c.config)
    c.peers.set(who,pc)
    for(const t of c.stream.getTracks())pc.addTrack(t,c.stream)
    pc.ontrack=e=>{
      if(call!==c)return
      const audio=el('audio')
      audio.id='audio'+who
      audio.autoplay=true
      audio.srcObject=e.streams[0]
      $('#sounds').append(audio)
      audio.play().catch(()=>{audio.controls=true})
    }
    pc.onconnectionstatechange=()=>{
      if(pc.connectionState==='failed'||pc.connectionState==='closed') {
        closePeer(c,who)
        if(!c.peers.size&&call===c){stop();toast('网络连接中断')}
      }
      refresh(c)
    }
    return pc
  }
  async function transmit(c,pc,who,description) {
    await pc.setLocalDescription(description)
    if(pc.iceGatheringState!=='complete')await new Promise(resolve=>{
      const finish=()=>{clearTimeout(timeout);pc.onicegatheringstatechange=null;resolve()}
      const timeout=setTimeout(finish,5500)
      pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==='complete')finish()}
    })
    if(call===c&&c.peers.get(who)===pc)await signal(c,'sdp',{to:who,desc:pc.localDescription.toJSON()})
  }
  async function receive(r,from,p) {
    if(Math.abs(Date.now()-p.time)>45000||r.members.length>4||r.kind==='assistant'||!r.members.includes(from))return
    if(p.action==='invite') {
      if(!call)start(r,p.call,from)
      return
    }
    const c=call
    if(!c||c.id!==p.call||c.room!==r)return
    if(['leave','reject'].includes(p.action)) {
      c.rejected.add(from)
      closePeer(c,from)
      if((!c.stream&&from===c.caller)||r.kind==='dm'||c.rejected.size===r.members.length-1||
         (p.action==='leave'&&!c.peers.size&&c.stream))stop(false)
      else refresh(c)
      return
    }
    if(!c.stream||!c.config)return
    // A join is broadcast after accepting. Only existing participants initiate offers.
    if(p.action==='join'&&!c.peers.has(from)) {
      const pc=peer(c,from)
      await transmit(c,pc,from,await pc.createOffer())
    }
    if(p.action==='sdp'&&p.to===me) {
      if(p.desc?.type==='offer') {
        const pc=peer(c,from)
        await pc.setRemoteDescription(p.desc)
        await transmit(c,pc,from,await pc.createAnswer())
      } else if(p.desc?.type==='answer') {
        const pc=c.peers.get(from)
        if(pc?.signalingState==='have-local-offer')await pc.setRemoteDescription(p.desc)
      }
    }
  }
  accept.onclick=guard(()=>answer(call))
  $('#hangup').onclick=()=>stop()
  dialog.oncancel=e=>{e.preventDefault();stop()}
  mute.onclick=()=>{
    const t=call.stream.getAudioTracks()[0]
    t.enabled=!t.enabled
    mute.textContent=t.enabled?'静音':'取消静音'
  }
  return {busy:()=>!!call,stop,receive,dial:r=>{if(!call&&r.kind!=='assistant'&&r.members.length<=4)return answer(start(r,id(),me))}}
}
