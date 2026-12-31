# ADR 0003 — One WebSocket per tab for chat events and call signalling; media peer-to-peer
**Status:** accepted

**Context.** Chat needs instant delivery, presence and typing; voice/video calls need low latency and should not load the servers with media.

**Decision.** A single authenticated WebSocket (`/api/ws`, session cookie) carries events and WebRTC signalling (offer/answer/ICE). Audio/video flow peer-to-peer (DTLS-SRTP); an optional coturn TURN relay with short-lived HMAC credentials covers strict NATs. Messages and media are persisted by REST endpoints and pushed to connected members. Media files are served only to conversation members.

**Consequences.** (+) low latency, private media, no media servers; (+) automatic reconnect with polling fallback; (−) connections live in memory, so `core` runs one replica (Redis pub/sub needed to scale out); (−) calls are 1-to-1 only; (−) browsers require HTTPS for camera/microphone.
