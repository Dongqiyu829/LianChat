import {test} from 'node:test'
import assert from 'node:assert/strict'
import {newer,latest,parseTag} from '../windows/release-version.mjs'
const here='v0.1.0-beta.3'
const item=tag_name=>({tag_name,draft:false,published_at:'2026-12-25',prerelease:tag_name.includes('-beta.')})
test('numeric ordering, release after beta, no stable-to-beta nudges',()=>{
  assert.ok(newer('v0.1.0-beta.10',here))
  assert.ok(newer('v0.1.0',here))
  assert.ok(!newer('v0.1.1-beta.1','v0.1.0'))
  assert.ok(!newer('v0.1.0-beta.2',here))
  assert.ok(!newer(here,here))
  for(const values of [['v0.1.0','v0.1.1-beta.1'],['v0.1.1-beta.1','v0.1.0']])
    assert.equal(latest(values.map(item),here),'v0.1.1-beta.1')
  assert.equal(latest(['v0.1.0-beta.10','v0.1.0-beta.9','v0.1.0-beta.3'].map(item),here),'v0.1.0-beta.10')
})
test('bad metadata and unpublished drafts are ignored',()=>{
  for(const bad of [null,12,'v01.0.0','0.1.0','v1.2.3-alpha','v1.2.3-beta.0','v1.2.3#url','v1.2.3<script>'])
    assert.equal(parseTag(bad),null)
  assert.equal(latest([null,{},item('v0.0.8'),{...item('v9.0.0'),draft:true},{...item('v4.0.0'),published_at:null}],here),'')
  assert.throws(()=>latest({message:'down'},here))
})
