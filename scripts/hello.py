"""An example script. Say "run the hello script" and the assistant asks you, then runs it and reads you the output.
Put your own automations here (.py, .bat or .ps1). Files starting with _ are hidden from the assistant."""
import datetime, platform
print(f"Hello from your scripts folder! It's {datetime.datetime.now():%H:%M} on {platform.node()}.")
