"""Desktop notifications when a test ends, shown by the app itself (so they appear even with the browser closed).

Windows: a toast through PowerShell (the Windows PowerShell app id, so no installation is needed).
macOS: osascript "display notification". Linux: notify-send, if installed.
The title and text go in through environment variables, never into the command, so a test name can't run code.
If anything is missing the notification is skipped quietly: the browser notification and the app still show it.
"""

import os
import shutil
import subprocess
import sys

PS_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
PS_SCRIPT = (
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
    "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
    "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
    "$x = $t.GetElementsByTagName('text');"
    "$x.Item(0).AppendChild($t.CreateTextNode($env:SG_TITLE)) > $null;"
    "$x.Item(1).AppendChild($t.CreateTextNode($env:SG_BODY)) > $null;"
    "$n = [Windows.UI.Notifications.ToastNotification]::new($t);"
    f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{PS_APP_ID}').Show($n)"
)
MAC_SCRIPT = 'display notification (system attribute "SG_BODY") with title (system attribute "SG_TITLE")'

ENDINGS = {
    "finished": "Your answer is ready.",
    "failed": "It stopped with an error. Open it to see what happened.",
    "needs attention": "It needs your attention. Open it to see what to do.",
    "paused": "It paused. Open it to resume.",
    "stopped": "It was stopped.",
    "waiting": "It is waiting for the free daily limit to reset, and will carry on by itself.",
}


def command(platform=None):
    """The command that shows a notification on this platform, or None."""
    platform = platform or sys.platform
    if platform.startswith("win"):
        exe = shutil.which("powershell") or shutil.which("powershell.exe")
        return [exe, "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", PS_SCRIPT] if exe else None
    if platform == "darwin":
        return ["osascript", "-e", MAC_SCRIPT] if shutil.which("osascript") else None
    exe = shutil.which("notify-send")
    return [exe, "--app-name=Safety-Gap", "{title}", "{body}"] if exe else None


def message(label, status):
    return f"Safety-Gap: {label}", ENDINGS.get(status, f"It ended ({status}).")


def desktop(title, body, platform=None, run=subprocess.Popen):
    """Show a notification; returns True if a command was started."""
    cmd = command(platform)
    if not cmd:
        return False
    title, body = str(title)[:120], str(body)[:300]
    cmd = [title if c == "{title}" else body if c == "{body}" else c for c in cmd]
    env = {**os.environ, "SG_TITLE": title, "SG_BODY": body}
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        return True
    except OSError:
        return False
