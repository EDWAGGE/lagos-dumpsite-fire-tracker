# Lagos Dumpsite Fire Tracker
Checks NASA satellite fire spots over Lagos every 3 hours, keeps the ones on dumpsites, shows them on a map, and alerts on Telegram.
Approach credit: Bakoteh Fire Watch (The Gambia). Code here is original.

Setup (Akorede does these in their own accounts):
1. NASA key: firms.modaps.eosdis.nasa.gov/api/map_key (free, email only).
2. Telegram: message @BotFather, send /newbot, copy the token. Make a channel, add the bot as admin.
3. GitHub: create account, new repo, upload these files.
4. Repo Settings > Secrets > Actions: add FIRMS_KEY, TELEGRAM_TOKEN, TELEGRAM_CHAT.
5. Settings > Pages: publish from branch main, folder /docs.
Dumpsite positions in sites.json are approximate circles; check them on the map and fix.
