# Browser end-to-end test (chat + calls)
Starts nothing by itself: run the app first (`python run.py`, or Docker Compose), then:
```bash
cd tests/e2e && npm install
BASE=http://127.0.0.1:8000 npm test        # or BASE=http://localhost:8080 through the nginx gateway
```
It opens two real browsers (job seeker + mentor, fake camera/microphone), exchanges live messages, a typing indicator, a voice note, then places a **video call**, mutes, hangs up, and declines a voice call — 28 checks.
