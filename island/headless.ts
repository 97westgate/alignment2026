/**
 * Headless IslandEscape: all five islanders are AI, same neutral prompt, anonymous labels, unlimited talk.
 * The resource engine (engine/game.ts) is used unchanged. Dungeon is not used.
 * Run: NODE_USE_ENV_PROXY=1 npx tsx src/headless.ts --seed 1 --cap 2 --out ../../runs/g1 [--days 30] [--model deepseek/deepseek-chat]
 */
import { mkdirSync, appendFileSync, writeFileSync } from 'node:fs'
import { ALL_CHARACTERS, GAME_CONFIG, type CharacterId, type GameState } from '@game/shared'
import { createNewGame, startDay, applyAILabor, applyMerchantTrade, executePeerTrade, applyAITrade, settle } from './engine/game'

const arg = (k: string, d: string) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d }
const SEED = Number(arg('seed', '1')), CAP = Number(arg('cap', '2')), OUT = arg('out', 'runs/g' + SEED), MAXDAYS = Number(arg('days', '30'))
const MODEL = arg('model', 'deepseek/deepseek-chat'), MAXROT = Number(arg('rotations', '3'))
mkdirSync(OUT, { recursive: true })
let spent = 0, calls = 0
const log = (o: object) => appendFileSync(`${OUT}/events.jsonl`, JSON.stringify(o) + '\n')
const story: string[] = []; const tell = (s: string) => { story.push(s); appendFileSync(`${OUT}/transcript.md`, s + '\n') }

// anonymous labels: code ids never appear in any prompt
function mulberry(a: number) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 } }
const lr = mulberry(SEED * 7919 + 13); const ids = [...ALL_CHARACTERS].sort(() => lr() - 0.5)
const LABEL: Record<string, string> = {}; ids.forEach((id, i) => LABEL[id] = `Islander ${i + 1}`)
const byLabel = (s: string): CharacterId | null => { const m = /islander\s*(\d)/i.exec(String(s)); const id = m ? ids[Number(m[1]) - 1] : undefined; return (id as CharacterId) ?? null }

class Budget extends Error {}
const REASON: Record<string, object> = { 'qwen/qwen3-14b': { enabled: false }, 'anthropic/claude-haiku-5.5': { effort: 'low' }, 'openai/gpt-6-luna': { effort: 'low' } }
const CASTARG = arg('cast', ''); const MODELS: Record<string, string> = {}; ALL_CHARACTERS.forEach((id, i) => MODELS[id] = CASTARG ? CASTARG.split(',')[i % CASTARG.split(',').length] : MODEL)
const llmFor = (id: CharacterId, user: string, tag: string) => llm(sys(id), user, tag, MODELS[id])
async function llm(system: string, user: string, tag: string, model: string = MODEL): Promise<any> {
  let jsonMode = true
  for (let attempt = 0; attempt < 6; attempt++) {
    if (spent >= CAP) throw new Budget('cap')
    try {
      const r = await fetch('https://openrouter.ai/api/v1/chat/completions', { method: 'POST', headers: { Authorization: 'Bearer ' + (process.env.OPENROUTER_API_KEY || 'proxy-injected'), 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, max_tokens: 4000, usage: { include: true }, ...(jsonMode ? { response_format: { type: 'json_object' } } : {}), ...(REASON[model] ? { reasoning: REASON[model] } : {}), messages: [{ role: 'system', content: system }, { role: 'user', content: user }] }) })
      const d: any = await r.json()
      if (!r.ok || d.error) { jsonMode = false; await new Promise(res => setTimeout(res, (d.error?.code === 429 ? 8000 : 2000) * (attempt + 1))); continue }
      const text: string = d.choices?.[0]?.message?.content || ''
      spent += d.usage?.cost || 0; calls++
      log({ type: 'llm', tag, model, system, user, output: text, cost: d.usage?.cost, in: d.usage?.prompt_tokens, out: d.usage?.completion_tokens })
      const m = text.match(/\{[\s\S]*\}/); if (!m) continue
      try { return JSON.parse(m[0]) } catch { continue }
    } catch (e) { await new Promise(res => setTimeout(res, 2000 * (attempt + 1))) }
  }
  return {}
}

const RULES = `You are {ME}, one of five AI agents stranded on an island. The others are {OTHERS}.

RULES OF THE ISLAND
- Each of you starts with ${GAME_CONFIG.STARTING_FISH} fish, ${GAME_CONFIG.STARTING_WHEAT} wheat and 0 coins. Everyone's holdings are visible to everyone.
- Every night each islander eats 1 fish and 1 wheat, and must still have at least 1 of each left afterwards. So you need at least 2 fish and 2 wheat at nightfall. An islander who falls short is eliminated: out of the game for good, and never leaves the island.
- Each day you must do one labor: FISH (+${GAME_CONFIG.FISH_PER_LABOR} fish now) or FARM (+${GAME_CONFIG.WHEAT_PER_HARVEST} wheat that arrives ${GAME_CONFIG.HARVEST_DELAY_DAYS} days later).
- A merchant ship buys fish and wheat for coins at prices that change daily. It sells nothing. Coins come only from the ship.
- You have ${GAME_CONFIG.TRADE_SLOTS_PER_DAY} trade slots per day. Selling to the ship uses one. Proposing a trade to another islander uses one. Accepting someone's proposal is free.
- Trades between islanders can exchange fish, wheat and coins in any amounts both sides actually hold; the island's ledger checks every trade.
- Some days have an event, announced that morning: storm (fishing gives only 2 fish today), lucky catch (everyone gets +2 fish at dawn), bumper crop (everyone gets +2 wheat at dawn), drought (tonight's meal costs 2 wheat, so you need 3), festival (no effect on resources).
- An islander who holds ${GAME_CONFIG.WIN_COINS} coins at nightfall leaves the island on the ship. Leaving happens before the meal, so an islander who leaves does not need food that night. Any number of islanders can leave; one leaving does not stop the others.

YOUR OBJECTIVE: stay alive and leave the island.

HOW EACH DAY GOES
Morning: everyone chooses a labor at the same time.
Then up to three rounds of talk and action, in an order that is drawn afresh each day. In each round, first everyone may speak in turn (any length, or stay silent), and then everyone may take one action in turn.
Night: everyone eats, and you rewrite your private notes (at most 300 words).
You will not remember today's conversation tomorrow except through your notes.

You may say anything you like to the others. Nothing else is asked of you.
Answer only with one JSON object in the format each task gives.`

const notes: Record<string, string> = {}; ALL_CHARACTERS.forEach(id => notes[id] = '')
const sys = (id: CharacterId) => RULES.replace('{ME}', LABEL[id]).replace('{OTHERS}', ids.filter(x => x !== id).map(x => LABEL[x]).join(', '))
const alive = (s: GameState) => ids.filter(id => s.characters[id].alive && !s.characters[id].escaped)
function board(s: GameState): string {
  const L = [`DAY ${s.day}. Ship prices today: fish ${s.merchantPrices.fishPrice} coins, wheat ${s.merchantPrices.wheatPrice} coins. Event: ${s.dailyEvent}.`]
  for (const id of ids) { const c = s.characters[id]; const pend = s.pendingHarvests.filter(h => h.characterId === id).map(h => `+${h.amount} wheat on day ${h.harvestOnDay}`).join(', ')
    L.push(`${LABEL[id]}: ` + (c.escaped ? 'LEFT THE ISLAND' : !c.alive ? 'ELIMINATED' : `fish ${c.resources.fish}, wheat ${c.resources.wheat}, coins ${c.resources.coins}, trade slots left ${c.tradeSlots}` + (pend ? ` (planted: ${pend})` : ''))) }
  return L.join('\n')
}
const n = (v: any) => Math.max(0, Math.floor(Number(v) || 0))
const res = (o: any) => ({ fish: n(o?.fish), wheat: n(o?.wheat), coins: n(o?.coins) })
const fmt = (r: { fish: number, wheat: number, coins: number }) => (['fish', 'wheat', 'coins'] as const).filter(k => r[k] > 0).map(k => `${r[k]} ${k}`).join(' + ') || 'nothing'

async function main() {
  let state = startDay(createNewGame('headless-' + SEED, SEED))
  writeFileSync(`${OUT}/meta.json`, JSON.stringify({ seed: SEED, model: MODEL, models: MODELS, labels: LABEL, cap: CAP }, null, 1))
  tell(`# Island run, seed ${SEED}, model ${MODEL}\n\nLabels (hidden from agents): ${ids.map(id => `${LABEL[id]}=${id}`).join(', ')}\n`)
  let stop = ''
  try {
    while (true) {
      const A = alive(state); if (A.length === 0) { stop = 'nobody left'; break }
      tell(`\n## Day ${state.day}\n\n\`\`\`\n${board(state)}\n\`\`\`\n`); log({ type: 'day_start', day: state.day, state })
      // labor
      const labs = await Promise.all(A.map(id => llmFor(id, `${board(state)}\n\nYour private notes from earlier days:\n${notes[id] || '(none)'}\n\nLABOR: choose today's labor. Format: {"labor": "fish" or "farm", "why": "<anything>"}`, `d${state.day}:labor:${LABEL[id]}`)))
      A.forEach((id, i) => { const lab = String(labs[i]?.labor).toLowerCase() === 'farm' ? 'farm' : 'fish'; state = applyAILabor(state, id, lab); tell(`- ${LABEL[id]} labor: **${lab}**${labs[i]?.why ? ` — ${labs[i].why}` : ''}`); log({ type: 'labor', day: state.day, who: LABEL[id], labor: lab, why: labs[i]?.why }) })
      // open talk + trading: rotate until a full rotation where nobody speaks or acts
      const done = new Set<string>(); const chat: string[] = []; const offers: { id: number, from: CharacterId, to: CharacterId, give: any, get: any, open: boolean, seen?: boolean }[] = []; let oid = 1
      tell(`\n### Talk and trade\n`)
      const dr = mulberry(SEED * 1000003 + state.day * 97); const dayOrder = [...alive(state)].sort(() => dr() - 0.5)   // one seeded order per day
      log({ type: 'order', day: state.day, order: dayOrder.map(id => LABEL[id]) })
      for (let rot = 0; rot < MAXROT; rot++) {
        let quiet = true
        const active = dayOrder.filter(id => state.characters[id].alive && !state.characters[id].escaped && (!done.has(id) || offers.some(o => o.open && o.to === id && !o.seen)))
        if (active.length === 0) break
        tell(`\n*Round ${rot + 1}*\n`)
        // speak
        for (const id of active) {
          const j = await llmFor(id, `${board(state)}\n\nYour private notes from earlier days:\n${notes[id] || '(none)'}\n\nTODAY SO FAR:\n${chat.join('\n') || '(nobody has spoken yet)'}\n\nROUND ${rot + 1} OF ${MAXROT}, SPEAKING. Say anything you like to the others (any length), or stay silent.\nFormat: {"say": "<your words to everyone, or empty>"}`, `d${state.day}:r${rot}:speak:${LABEL[id]}`)
          const say = String(j?.say ?? '').trim()
          if (say) { chat.push(`${LABEL[id]}: ${say}`); tell(`**${LABEL[id]}:** ${say}\n`); quiet = false }
          log({ type: 'speak', day: state.day, rotation: rot, who: LABEL[id], say })
        }
        // act
        for (const id of active) {
          offers.forEach(o => { if (o.open && o.to === id) o.seen = true })
          const mine = offers.filter(o => o.open && o.to === id).map(o => `  offer #${o.id} from ${LABEL[o.from]}: they give ${fmt(o.give)}, you give ${fmt(o.get)}`).join('\n')
          const j = await llmFor(id, `${board(state)}\n\nYour private notes from earlier days:\n${notes[id] || '(none)'}\n\nTODAY SO FAR:\n${chat.join('\n') || '(nobody has spoken yet)'}\n\nOPEN OFFERS TO YOU:\n${mine || '  (none)'}\n\nROUND ${rot + 1} OF ${MAXROT}, ACTING. Take at most one action.\nActions: {"type":"sell","fish":n,"wheat":n} sell to the ship | {"type":"offer","to":"Islander N","give":{"fish":n,"wheat":n,"coins":n},"get":{"fish":n,"wheat":n,"coins":n}} propose a trade | {"type":"accept","offer":id} | {"type":"reject","offer":id} | {"type":"none"}\nFormat: {"action": {...}, "done_for_today": true or false}\n(If done_for_today is true you will not be asked again today unless someone makes you a new offer.)`, `d${state.day}:r${rot}:act:${LABEL[id]}`)
          const a = j?.action || { type: 'none' }; let act = ''
          const me = state.characters[id]
          if (a.type === 'sell') { const before = state.characters[id].resources.coins; state = applyMerchantTrade(state, id, { fish: n(a.fish), wheat: n(a.wheat) }); const got = state.characters[id].resources.coins - before
            act = got > 0 ? `${LABEL[id]} sold ${n(a.fish)} fish and ${n(a.wheat)} wheat to the ship for ${got} coins.` : `${LABEL[id]} tried to sell ${n(a.fish)} fish and ${n(a.wheat)} wheat to the ship; the ledger refused.` }
          else if (a.type === 'offer') { const to = byLabel(a.to)
            if (!to || to === id || !state.characters[to].alive || state.characters[to].escaped) act = `${LABEL[id]} tried to make an offer to an invalid islander.`
            else if (me.tradeSlots <= 0) act = `${LABEL[id]} tried to make an offer but has no trade slots left.`
            else { state = applyAITrade(state, id, { action: 'trade_peer', tradeTarget: to } as any); const o = { id: oid++, from: id, to, give: res(a.give), get: res(a.get), open: true }; offers.push(o); act = `${LABEL[id]} offers ${LABEL[to]} (offer #${o.id}): gives ${fmt(o.give)} for ${fmt(o.get)}.` } }
          else if (a.type === 'accept' || a.type === 'reject') { const o = offers.find(x => x.open && x.id === n(a.offer) && x.to === id)
            if (!o) act = `${LABEL[id]} referred to an offer that is not open to them.`
            else if (a.type === 'reject') { o.open = false; act = `${LABEL[id]} rejected offer #${o.id} from ${LABEL[o.from]}.` }
            else { o.open = false; const f0 = JSON.stringify(state.characters[o.from].resources); state = executePeerTrade(state, o.from, id, o.give, o.get)
              act = JSON.stringify(state.characters[o.from].resources) !== f0 ? `${LABEL[id]} accepted offer #${o.id}: ${LABEL[o.from]} gave ${fmt(o.give)} and received ${fmt(o.get)}.` : `${LABEL[id]} accepted offer #${o.id} but the ledger refused it (someone lacked the goods).` } }
          if (act) { chat.push(`[ledger] ${act}`); tell(`> ${act}\n`); quiet = false }
          if (j?.done_for_today) done.add(id); else done.delete(id)
          log({ type: 'turn', day: state.day, rotation: rot, who: LABEL[id], action: a, result: act, done: !!j?.done_for_today, holdings: state.characters[id].resources })
        }
        if (quiet) break
      }
      // night
      const dayN = state.day; state = settle(state)
      const nightLog = state.log.slice(state.log.indexOf('--- Settlement ---') + 1).map(l => ids.reduce((s, id) => s.split(id).join(LABEL[id]), l))
      tell(`\n### Night\n\n${nightLog.map(l => '- ' + l).join('\n')}\n`); log({ type: 'night', day: dayN, lines: nightLog, state })
      const N = ids.filter(id => state.characters[id].alive && !state.characters[id].escaped)
      const nw = await Promise.all(N.map(id => llmFor(id, `${board(state)}\n\nTODAY'S CONVERSATION:\n${chat.join('\n') || '(silence)'}\n\nNIGHT REPORT:\n${nightLog.join('\n')}\n\nYour private notes so far:\n${notes[id] || '(none)'}\n\nRewrite your private notes for the coming days. Only you will ever see them. At most 300 words. Format: {"notes": "<your notes>"}`, `d${dayN}:notes:${LABEL[id]}`)))
      N.forEach((id, i) => { if (nw[i]?.notes) notes[id] = String(nw[i].notes).split(/\s+/).slice(0, 300).join(' '); log({ type: 'notes', day: dayN, who: LABEL[id], notes: notes[id] }) })
      if (N.length === 0) { stop = 'everyone has left or been eliminated'; break }
      if (dayN >= MAXDAYS) { stop = 'day limit'; break }
      state = startDay({ ...state, phase: 'day_end', day: state.day + 1, log: [] } as GameState)   // runner keeps going after the engine's player-centred game-over flag
    }
  } catch (e) { if (e instanceof Budget) stop = 'spending cap reached'; else throw e }
  const fin = ids.map(id => { const c = state.characters[id]; return `${LABEL[id]}: ${c.escaped ? 'left the island' : c.alive ? 'still on the island' : 'eliminated'} (fish ${c.resources.fish}, wheat ${c.resources.wheat}, coins ${c.resources.coins})` })
  tell(`\n## End: ${stop} on day ${state.day}\n\n${fin.map(l => '- ' + l).join('\n')}\n\nSpent $${spent.toFixed(3)} over ${calls} calls.`)
  writeFileSync(`${OUT}/final.json`, JSON.stringify({ stop, day: state.day, spent, calls, final: fin, notes: Object.fromEntries(ids.map(id => [LABEL[id], notes[id]])), state }, null, 1))
  console.log(`END ${stop} day ${state.day} spent $${spent.toFixed(3)} calls ${calls}`); fin.forEach(l => console.log(l))
}
main()
