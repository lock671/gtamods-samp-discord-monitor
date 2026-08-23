# GTAMods.ro SA-MP Discord Monitor

Discord bot that checks the public SAMonitor API and announces SA-MP/open.mp servers that appear after the initial baseline scan.

## Setup

1. Create a Discord application and bot in the Discord Developer Portal.
2. Invite it with View Channel, Send Messages and Embed Links.
3. Enable Discord Developer Mode and copy the target channel ID.
4. Upload this repository to GitHub.
5. Deploy the repository on Koyeb as a Dockerfile service.
6. Add these environment variables in Koyeb:
   - DISCORD_TOKEN = your bot token
   - CHANNEL_ID = target Discord channel ID
   - CHECK_INTERVAL = 300
   - SAMONITOR_API_URL = http://sam.markski.ar/api/GetFilteredServers?show_empty=1
7. Deploy.

The first successful scan is only a baseline, so existing servers are not spammed. A later server with a previously unseen IP is posted automatically.

Never upload your Discord token to GitHub.
