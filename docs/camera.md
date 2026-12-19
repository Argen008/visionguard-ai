# Camera integration (Phase 2)

- Hikvision main/sub: `/Streaming/Channels/<ch>01` and `<ch>02`
- Dahua main/sub: `/cam/realmonitor?channel=<ch>&subtype=0|1`
- Passwords in RTSP URLs are masked in logs
- Camera status becomes `online` only after a decoded frame
