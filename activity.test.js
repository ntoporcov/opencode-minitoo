import test from 'node:test'
import assert from 'node:assert/strict'
import {snapshot} from './activity.js'

const row = (id, updated, extra={}) => ({id, title:id, time:{updated}, outcome:'succeeded', ...extra})

test('pending requests outrank active work, including sessions outside the recent page', async () => {
  const result = await snapshot({
    session:{
      active:async () => ({build:{}, review:{}, approve:{}}),
      list:async () => ({data:[row('build',9), row('review',6), row('recent',10)]}),
      get:async ({sessionID}) => row(sessionID,5),
      form:{list:async ({sessionID}) => sessionID === 'review' ? [{}] : []}
    },
    permission:{list:async ({sessionID}) => sessionID === 'approve' ? [{}] : []}
  })
  assert.equal(result.waiting,2)
  assert.equal(result.running,1)
  assert.deepEqual(result.rows.map(r=>[r.title,r.status]),[['review','ASK'],['approve','ASK'],['build','RUN']])
})

test('idle dashboard excludes archived, empty and completed child sessions', async () => {
  const data = [row('child',10,{parentID:'root'}),row('archive',11,{time:{archived:12}}),
    row('empty',9,{outcome:undefined}),row('old',1),row('done',2),
    row('error',4,{outcome:'failed'}),row('stop',3,{outcome:'interrupted'})]
  const result = await snapshot({session:{active:async()=>({}),list:async()=>({data})}})
  assert.deepEqual(result.rows.map(r=>r.status),['ERR','STOP','DONE'])
})
