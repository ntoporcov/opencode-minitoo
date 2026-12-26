export async function snapshot(ctx) {
  const [page, active] = await Promise.all([ctx.session.list({limit: 40}), ctx.session.active()])
  const sessions = new Map(page.data.map(s => [s.id, s]))
  const running = Object.keys(active)
  const waiting = new Set()
  await Promise.all(running.map(async sessionID => {
    const input = {sessionID}
    if (!sessions.has(sessionID)) sessions.set(sessionID, await ctx.session.get(input))
    const [permissions, forms] = await Promise.all([ctx.permission.list(input), ctx.session.form.list(input)])
    if (permissions.length || forms.length) waiting.add(sessionID)
  }))
  const rows = []
  for (const s of sessions.values()) {
    if (s.time.archived) continue
    const live = !!active[s.id]
    const updated = s.time.idle ?? s.time.updated
    if (!live && (!s.outcome || s.parentID)) continue
    const status = waiting.has(s.id) ? 'ASK' : live ? 'RUN' : ({succeeded:'DONE', failed:'ERR', interrupted:'STOP'})[s.outcome]
    const title = s.title?.replace(/\s+/g,' ').trim() || s.agent || 'Untitled'
    rows.push({title, status, projectID:s.projectID, folder:s.location?.directory?.split('/').pop(), updated:live ? s.time.updated : updated,
      rank: status === 'ASK' ? 0 : live ? 1 : 2})
  }
  rows.sort((a,b) => a.rank-b.rank || b.updated-a.updated)
  return {running:running.length-waiting.size, waiting:waiting.size, rows:rows.slice(0,3).map(r => ({
    title:r.title.slice(0,64), status:r.status, projectID:r.projectID, folder:r.folder
  }))}
}
