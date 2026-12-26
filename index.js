import {Plugin} from '@opencode/plugin'
import {spawn,execFile} from 'node:child_process'
import {promisify} from 'node:util'
import {existsSync,readFileSync,writeFileSync} from 'node:fs'
import {dirname} from 'node:path'
import {fileURLToPath} from 'node:url'
import {snapshot} from './activity.js'

const cwd = fileURLToPath(new URL('.', import.meta.url))
export default Plugin.define({
  id:'minitoo',
  setup(ctx) {
    if (process.platform !== 'darwin' || !existsSync(cwd+'send') || !existsSync(cwd+'.venv/bin/python')) {
      console.error('MiniToo requires macOS. Run npm run setup in the plugin directory.')
      return
    }
    const saved = existsSync(cwd+'.cli') && readFileSync(cwd+'.cli','utf8').trim()
    const cli = ctx.options?.cli || (saved && existsSync(saved) ? saved : 'opencode')
    const env = {...process.env, MINITOO_CLI:cli, MINITOO_ADDRESS:ctx.options?.address || ''}
    if (cli.startsWith('/')) env.PATH = dirname(cli)+':'+process.env.PATH
    let child, timer, disposed = false, busy = false, dirty = false
    async function api(path) {
      const {stdout} = await promisify(execFile)(cli,['api','get','/api/'+path],{cwd,env,timeout:8000,maxBuffer:4000000})
      return JSON.parse(stdout)
    }
    const session = {
      list: ({limit}) => api('session?limit='+limit), get: input => ctx.session.get(input),
      form:{list:async ({sessionID}) => (await api(`session/${sessionID}/form`)).data},
      active:async () => (await api('session/active')).data
    }
    const permission = {list:async ({sessionID}) => (await api(`session/${sessionID}/permission`)).data}
    async function tick() {
      if (disposed) return
      if (busy) { dirty = true; return }
      busy = true
      try {
        if (!child) {
          child = spawn(cwd+'.venv/bin/python', ['display.py'], {cwd,env,stdio:['pipe','pipe','inherit']})
          child.stdin.on('error', () => {})
          child.on('error', console.error)
          const acquired = await new Promise(resolve => {
            child.stdout.once('data', () => resolve(true))
            child.once('close', () => { child = undefined; resolve(false) })
          })
          if (!acquired || disposed) return
        }
        const state = await snapshot({session,permission})
        if (!disposed) child?.stdin.write(JSON.stringify(state)+'\n')
      } catch (e) {
        writeFileSync(cwd+'error.log',new Date().toISOString()+' '+e.name+' reading OpenCode API', {mode:0o600})
      } finally {
        busy = false
        clearTimeout(timer)
        if (!disposed) timer = setTimeout(tick, dirty ? 600 : child ? 60000 : 90000)
        dirty = false
      }
    }
    timer = setTimeout(tick, 500)
    const ctrl = new AbortController()
    void (async () => {
      for await (const e of ctx.event.subscribe({signal:ctrl.signal})) {
        if (/^(session\.execution\.|session\.renamed|project\.updated|permission\.|form\.)/.test(e.type)) {
          if (busy) dirty = true
          else { clearTimeout(timer); timer=setTimeout(tick,600) }
        }
      }
    })().catch(()=>{})
    return () => { disposed = true; ctrl.abort(); clearTimeout(timer); child?.stdin.end() }
  }
})
