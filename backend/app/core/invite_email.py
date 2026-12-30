from html import escape

# Email programs ignore most stylesheets, so the layout is tables and the styles are inline.
TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f4f6f9;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f6f9;">
<tr><td align="center" style="padding:32px 16px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border:1px solid #e3e6ea;border-radius:12px;font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:#191919;">
<tr><td style="padding:40px 36px;">
<p style="margin:0 0 24px;font-size:15px;font-weight:700;color:#1b64be;">Class Check-in</p>
<h1 style="margin:0 0 16px;font-size:28px;line-height:1.25;">You&#39;re invited</h1>
<p style="margin:0 0 28px;font-size:18px;line-height:1.55;">You have been invited to Class Check-in as <strong>{who}</strong>. Set your password to get started.</p>
<table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td style="border-radius:8px;background:#1b64be;">
<a href="{link}" style="display:inline-block;padding:16px 32px;font-size:18px;font-weight:600;color:#ffffff;text-decoration:none;">Set your password</a>
</td></tr></table>
<p style="margin:28px 0 0;font-size:15px;line-height:1.55;color:#666666;">The button works for {days} days. If you weren&#39;t expecting this invite, you can ignore this email.</p>
<p style="margin:24px 0 0;padding-top:20px;border-top:1px solid #e3e6ea;font-size:13px;line-height:1.55;color:#666666;">Button not working? Copy this address into your browser:<br><a href="{link}" style="color:#1b64be;word-break:break-all;">{link}</a></p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>
"""


def invite_email(role: str, link: str, days: int) -> tuple[str, str]:
    """The invite as plain text and as HTML."""
    who = "an admin" if role == "admin" else "a teacher"
    text = (
        f"You have been invited to Class Check-in as {who}.\n\n"
        f"Set your password here:\n{link}\n\n"
        f"The link works for {days} days. If you weren't expecting this invite, you can ignore this email."
    )
    return text, TEMPLATE.format(who=who, link=escape(link), days=days)
