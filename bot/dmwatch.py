"""Fast DM responder: polls ESPN direct messages every run and replies at once. launchd runs it every 2 minutes."""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

if __name__ == "__main__":
    from bot.chat import Chat
    from bot.trades import answer_incoming
    try:
        res = answer_incoming()          # grades new offers, declines underpays on ESPN, DMs the manager
        for r in res:
            print(f"trade from {r['from']}: severity={r.get('severity')} declined={r.get('declined')} accept_recommended={r.get('accept')}")
    except Exception as ex:
        print("trade check error:", str(ex)[:200])
    try:
        n = Chat().poll_dms()
        if n:
            print(f"replied to {n} DM thread(s)")
    except Exception as ex:
        print("dmwatch error:", str(ex)[:200])
