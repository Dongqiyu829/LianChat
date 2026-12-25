// Runs on an isolated internal origin. The only external request is anonymous metadata.
import {current,latest} from './release-version.mjs'
const endpoint='https://api.github.com/repos/Dongqiyu829/LianChat/releases?per_page=15'
async function check(){
  const controller=new AbortController()
  const timer=setTimeout(()=>controller.abort(),6500)
  try {
    const response=await fetch(endpoint,{signal:controller.signal,credentials:'omit',
      referrerPolicy:'no-referrer',cache:'no-store',redirect:'error'})
    if(!response.ok||!response.headers.get('content-type')?.startsWith('application/json'))throw Error()
    const reader=response.body.getReader(), decoder=new TextDecoder()
    let length=0, raw=''
    for(;;){
      const {value,done}=await reader.read()
      if(done)break
      length+=value.byteLength
      if(length>1024*1024){controller.abort();throw Error()}
      raw+=decoder.decode(value,{stream:true})
    }
    return latest(JSON.parse(raw+decoder.decode()),current)
  } finally {clearTimeout(timer)}
}
if(parent!==window){
  // A version tag or null is the entire response. No native objects are exposed.
  parent.postMessage({xindaoRelease:await check().catch(()=>null)},'*')
}
