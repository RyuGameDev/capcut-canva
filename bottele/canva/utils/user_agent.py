import random

CHROME_VERSIONS = [
    "128.0.6613.84", "128.0.6613.85", "128.0.6613.113", "128.0.6613.114",
    "129.0.6668.42", "129.0.6668.58", "129.0.6668.70", "129.0.6668.89",
    "130.0.6723.58", "130.0.6723.69", "130.0.6723.70", "130.0.6723.91",
    "131.0.6778.69", "131.0.6778.70", "131.0.6778.85", "131.0.6778.86",
    "132.0.6834.83", "132.0.6834.84", "132.0.6834.110", "132.0.6834.111",
    "133.0.6943.53", "133.0.6943.54", "133.0.6943.98", "133.0.6943.99",
]

CHROME_BRANCHES = [
    (128, 6613, 80, 140),
    (129, 6668, 40, 105),
    (130, 6723, 55, 120),
    (131, 6778, 65, 210),
    (132, 6834, 80, 200),
    (133, 6943, 50, 150),
]

import sys

def get_random_chrome_version() -> str:
    if random.random() < 0.5:
        return random.choice(CHROME_VERSIONS)
    major, build, p_min, p_max = random.choice(CHROME_BRANCHES)
    patch = random.randint(p_min, p_max)
    return f"{major}.0.{build}.{patch}"

def get_random_user_agent() -> str:
    """Menghasilkan User-Agent acak realistis Chrome yang selaras dengan OS (Linux jika di Linux, Windows jika di Windows)."""
    ver = get_random_chrome_version()
    if sys.platform.startswith("linux"):
        return (
            f"Mozilla/5.0 (X11; Linux x86_64) "
            f"AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{ver} Safari/537.36"
        )
    return (
        f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        f"AppleWebKit/537.36 (KHTML, like Gecko) "
        f"Chrome/{ver} Safari/537.36"
    )

def get_chrome_major_version(user_agent: str) -> str:
    try:
        return user_agent.split("Chrome/")[1].split(".")[0]
    except Exception:
        return "133"

def get_sec_ch_ua_headers(user_agent: str) -> dict[str, str]:
    major = get_chrome_major_version(user_agent)
    platform_name = "Linux" if "Linux" in user_agent else "Windows"
    return {
        "sec-ch-ua": f'"Google Chrome";v="{major}", "Chromium";v="{major}", "Not_A Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": f'"{platform_name}"',
    }
