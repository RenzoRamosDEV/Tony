# Spec Delta

## REMOVED Requirements

### Requirement: Voice level event
**Reason**: Its only consumer was the orb, removed by `simple-chat-ui`; the core published about 20 events per second that the page ignores.
**Migration**: None needed. The microphone button still reflects `voice_state` (`listening`), and speech playback is unchanged. A page that still receives an old `voice_level` ignores it like any unknown event.
