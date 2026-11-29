import html
from typing import Optional


def build_responsive_email_html(
    title: str,
    preheader: str,
    greeting_name: str,
    body_paragraphs: list[str],
    cta_button_text: Optional[str] = None,
    cta_button_url: Optional[str] = None,
    metadata_fields: Optional[dict[str, str]] = None,
    footer_note: Optional[str] = None,
) -> str:
    """Generates a responsive, DayFlow-branded HTML email template with safe escaping."""
    safe_title = html.escape(title)
    safe_preheader = html.escape(preheader)
    safe_greeting = html.escape(greeting_name)

    paragraphs_html = "".join(f"<p style=\"color: #334155; font-size: 15px; line-height: 24px; margin: 0 0 16px 0;\">{html.escape(p)}</p>" for p in body_paragraphs)

    metadata_html = ""
    if metadata_fields:
        rows = "".join(
            f"<tr><td style=\"padding: 8px 12px; font-weight: 600; color: #475569; font-size: 13px; border-bottom: 1px solid #e2e8f0; width: 35%;\">{html.escape(k)}</td>"
            f"<td style=\"padding: 8px 12px; color: #0f172a; font-size: 14px; border-bottom: 1px solid #e2e8f0;\">{html.escape(str(v))}</td></tr>"
            for k, v in metadata_fields.items()
        )
        metadata_html = f"""
        <table style=\"width: 100%; border-collapse: collapse; background-color: #f8fafc; border-radius: 8px; margin: 20px 0; border: 1px solid #e2e8f0;\">
            {rows}
        </table>
        """

    cta_html = ""
    if cta_button_text and cta_button_url:
        cta_html = f"""
        <div style=\"text-align: center; margin: 28px 0 20px 0;\">
            <a href=\"{html.escape(cta_button_url)}\" style=\"background-color: #3b82f6; color: #ffffff; padding: 12px 28px; font-size: 15px; font-weight: 600; text-decoration: none; border-radius: 6px; display: inline-block; box-shadow: 0 2px 4px rgba(59, 130, 246, 0.25);\">
                {html.escape(cta_button_text)}
            </a>
        </div>
        """

    safe_footer = html.escape(footer_note) if footer_note else "You are receiving this notification because you have active notifications enabled on DayFlow."

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_title}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #f1f5f9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
    <span style="display: none !important; visibility: hidden; mso-hide: all; font-size: 1px; color: #f1f5f9; line-height: 1px; max-height: 0px; max-width: 0px; opacity: 0; overflow: hidden;">
        {safe_preheader}
    </span>
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color: #f1f5f9; padding: 32px 16px;">
        <tr>
            <td align="center">
                <table role="presentation" width="100%" style="max-width: 580px; background-color: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03);">
                    <!-- Brand Header -->
                    <tr>
                        <td style="background-color: #0f172a; padding: 24px 32px; text-align: left;">
                            <table role="presentation" width="100%">
                                <tr>
                                    <td>
                                        <span style="font-size: 22px; font-weight: 800; color: #ffffff; letter-spacing: -0.5px;">DayFlow</span>
                                        <span style="font-size: 13px; color: #94a3b8; margin-left: 8px;">Productivity & Intelligence</span>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>
                    <!-- Main Content -->
                    <tr>
                        <td style="padding: 32px;">
                            <h1 style="color: #0f172a; font-size: 20px; font-weight: 700; margin: 0 0 16px 0; letter-spacing: -0.3px;">{safe_title}</h1>
                            <p style="color: #334155; font-size: 15px; line-height: 24px; margin: 0 0 16px 0;">Hello {safe_greeting},</p>
                            {paragraphs_html}
                            {metadata_html}
                            {cta_html}
                        </td>
                    </tr>
                    <!-- Footer -->
                    <tr>
                        <td style="background-color: #f8fafc; padding: 20px 32px; border-top: 1px solid #e2e8f0; text-align: center;">
                            <p style="color: #64748b; font-size: 12px; line-height: 18px; margin: 0 0 8px 0;">{safe_footer}</p>
                            <p style="color: #94a3b8; font-size: 11px; margin: 0;">&copy; DayFlow Productivity System</p>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
    </table>
</body>
</html>"""
