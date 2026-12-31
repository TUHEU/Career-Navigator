import chromium from '@sparticuz/chromium'
import puppeteer from 'puppeteer-core'
const browser = await puppeteer.launch({ args: [...chromium.args, '--no-sandbox', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], executablePath: await chromium.executablePath(), headless: true })
const BASE = process.env.BASE || 'http://127.0.0.1:8000'; const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); const errs = []; const res = []
const ok = (c, m) => { res.push((c ? 'PASS  ' : 'FAIL  ') + m); if (!c) { console.log(res.join('\n')); throw new Error('FAILED: ' + m) } }
async function open(label, vp) {
  const ctx = await browser.createBrowserContext(); await ctx.overridePermissions(BASE, ['camera', 'microphone', 'geolocation'])
  const page = await ctx.newPage(); await page.setViewport(vp)
  await page.evaluateOnNewDocument(() => sessionStorage.setItem('cn-splash', '1'))
  page.on('pageerror', (e) => errs.push(`${label}: ${e.message}`))
  page.on('console', (m) => { if (m.type() === 'error' && !/ERR_NAME|ERR_INTERNET|401|Failed to load resource|stun|STUN/i.test(m.text())) errs.push(`${label} console: ${m.text().slice(0, 140)}`) })
  await page.goto(BASE + '/', { waitUntil: 'networkidle0' })
  for (const b of await page.$$('button')) { if ((await b.evaluate((e) => e.textContent)) === label) { await b.click(); break } }
  await page.waitForSelector('.shell'); return page
}
const hasText = (page, t) => page.evaluate((x) => document.body.innerText.includes(x), t)
const waitFor = async (page, fn, arg, ms = 12000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (await page.evaluate(fn, arg)) return true; await sleep(200) } return false }
const clickBtn = (page, label) => page.evaluate((l) => { const b = [...document.querySelectorAll('button')].find((x) => x.getAttribute('aria-label') === l || x.textContent.trim() === l); if (!b) return false; b.click(); return true }, label)

const A = await open('Job seeker', { width: 1280, height: 860 }), B = await open('Mentor', { width: 1280, height: 860 })
// open the seeded mentorship thread on both sides
for (const p of [A, B]) { await p.evaluate(() => { location.hash = '#/messages' }); await sleep(1200); await p.evaluate(() => document.querySelector('.chat-list .item')?.click()); await sleep(1200) }
ok(await waitFor(A, () => !!document.querySelector('.chat-pane .chat-input'), null), 'seeker opened the conversation')
ok(await waitFor(A, () => document.body.innerText.includes('Live'), null), 'live socket connected (badge shows "Live")')
ok(await waitFor(A, () => !!document.querySelector('.chat-head .dot.on'), null), 'presence: mentor shown as online to the seeker')
// ---- live text message A -> B (no reload)
await A.type('.chat-input input.input', 'Hello from the E2E test 👋'); await B.evaluate(() => {})
await A.keyboard.press('Enter')
ok(await waitFor(B, () => document.body.innerText.includes('Hello from the E2E test'), null), 'text message appears live on the other side')
ok(await waitFor(A, () => !!document.querySelector('.bubble.mine small svg'), null), 'sent/read tick shown')
// ---- reply from B
await B.type('.chat-input input.input', 'Got it! Welcome.'); await B.keyboard.press('Enter')
ok(await waitFor(A, () => document.body.innerText.includes('Got it! Welcome.'), null), 'reply arrives live')
// ---- typing indicator
await sleep(2400); await B.type('.chat-input input.input', 'typing now', { delay: 90 }); 
ok(await waitFor(A, () => document.body.innerText.includes('typing…'), null, 5000), 'typing indicator shown')
await B.evaluate(() => { const i = document.querySelector('.chat-input input.input'); const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; set.call(i, ''); i.dispatchEvent(new Event('input', { bubbles: true })) })
// ---- voice note (fake microphone)
ok(await clickBtn(A, 'Record voice note'), 'voice-note button present'); await sleep(2200); await clickBtn(A, 'Send')
ok(await waitFor(B, () => !!document.querySelector('.bubble audio'), null, 15000), 'voice note delivered and playable on the other side')
const audioOk = await B.evaluate(async () => { const a = document.querySelector('.bubble audio'); const r = await fetch(a.src, { credentials: 'include' }); return r.status + ':' + (await r.blob()).size }); ok(audioOk.startsWith('200:'), `voice file served to participant (${audioOk})`)
await A.screenshot({ path: './call_chat.png' })
// ---- video call
ok(await clickBtn(A, 'Video call'), 'seeker presses the video-call button')
ok(await waitFor(B, () => !!document.querySelector('.call-incoming'), null), 'mentor sees the incoming call screen')
await B.screenshot({ path: './call_incoming.png' })
ok(await waitFor(A, () => !!document.querySelector('.call-screen'), null), 'caller sees the outgoing call screen (ringing)')
ok(await clickBtn(B, 'Accept'), 'mentor accepts')
const connected = async (p) => waitFor(p, () => { const v = document.querySelector('video.call-remote'); return !!v && !v.classList.contains('hidden') && v.videoWidth > 0 }, null, 25000)
const cA = await connected(A); if (!cA) { for (const [n, p] of [['A', A], ['B', B]]) console.log('DEBUG', n, JSON.stringify(await p.evaluate(() => { const c = window.__cnPeer; return c ? { conn: c.connectionState, ice: c.iceConnectionState, gather: c.iceGatheringState, sig: c.signalingState, local: c.localDescription?.type, remote: c.remoteDescription?.type } : 'no peer' }))) }
ok(cA, 'WebRTC connected: caller receives the mentor\'s live video')
ok(await connected(B), 'WebRTC connected: mentor receives the caller\'s live video')
await sleep(1500); await A.screenshot({ path: './call_active_A.png' }); await B.screenshot({ path: './call_active_B.png' })
ok(await clickBtn(A, 'Mute'), 'mute toggles'); ok(await waitFor(A, () => !!document.querySelector('.call-btn.on[aria-label="Unmute"]'), null), 'mute state shown')
const timer = await A.evaluate(() => document.querySelector('.call-top span')?.textContent); ok(/\d+:\d\d/.test(timer || ''), `call timer running (${timer})`)
ok(await clickBtn(A, 'Hang up'), 'caller hangs up')
ok(await waitFor(B, () => !document.querySelector('.call-screen'), null, 8000), 'call screen closes for both sides')
ok(await waitFor(A, () => document.body.innerText.includes('Outgoing video call'), null), 'call logged in the conversation (caller)')
ok(await waitFor(B, () => document.body.innerText.includes('Incoming video call'), null), 'call logged in the conversation (mentor)')
// ---- decline flow + voice call
ok(await clickBtn(B, 'Voice call'), 'mentor starts a voice call')
ok(await waitFor(A, () => !!document.querySelector('.call-incoming'), null), 'seeker is ringing'); ok(await clickBtn(A, 'Decline'), 'seeker declines')
ok(await waitFor(B, () => !document.querySelector('.call-screen'), null, 8000), 'caller screen closes after decline')
ok(await waitFor(B, () => document.body.innerText.includes('Declined'), null), 'declined call logged')
console.log(res.join('\n')); console.log('PAGE ERRORS:', errs.length ? errs.join('\n') : 'none'); await browser.close()
