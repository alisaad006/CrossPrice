class ScrapeIncomplete(Exception):
    """Raise when a run can't be trusted (CAPTCHA, HTTP error)."""
