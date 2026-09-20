import random

# Daftar versi rilis stabil resmi Google Chrome (Windows NT 10.0; Win64; x64)
CHROME_VERSIONS = [
    # Chrome 124
    "124.0.6367.60", "124.0.6367.78", "124.0.6367.91", "124.0.6367.118",
    "124.0.6367.155", "124.0.6367.201", "124.0.6367.207", "124.0.6367.208",
    # Chrome 125
    "125.0.6422.60", "125.0.6422.76", "125.0.6422.112", "125.0.6422.141",
    "125.0.6422.142", "125.0.6422.175", "125.0.6422.176",
    # Chrome 126
    "126.0.6478.55", "126.0.6478.61", "126.0.6478.114", "126.0.6478.126",
    "126.0.6478.127", "126.0.6478.182", "126.0.6478.183",
    # Chrome 127
    "127.0.6533.72", "127.0.6533.88", "127.0.6533.99", "127.0.6533.100",
    "127.0.6533.119", "127.0.6533.120",
    # Chrome 128
    "128.0.6613.84", "128.0.6613.85", "128.0.6613.113", "128.0.6613.114",
    "128.0.6613.119", "128.0.6613.137", "128.0.6613.138",
    # Chrome 129
    "129.0.6668.42", "129.0.6668.58", "129.0.6668.70", "129.0.6668.89",
    "129.0.6668.90", "129.0.6668.100", "129.0.6668.101",
    # Chrome 130
    "130.0.6723.58", "130.0.6723.69", "130.0.6723.70", "130.0.6723.91",
    "130.0.6723.92", "130.0.6723.116", "130.0.6723.117",
    # Chrome 131
    "131.0.6778.69", "131.0.6778.70", "131.0.6778.85", "131.0.6778.86",
    "131.0.6778.108", "131.0.6778.140", "131.0.6778.204", "131.0.6778.205",
    # Chrome 132
    "132.0.6834.83", "132.0.6834.84", "132.0.6834.110", "132.0.6834.111",
    "132.0.6834.160", "132.0.6834.196", "132.0.6834.197",
    # Chrome 133
    "133.0.6943.53", "133.0.6943.54", "133.0.6943.98", "133.0.6943.99",
    "133.0.6943.126", "133.0.6943.127", "133.0.6943.141", "133.0.6943.142",
]

# Cabang rilis resmi Google Chrome (Major, Build, Patch Min, Patch Max)
CHROME_BRANCHES = [
    (124, 6367, 60, 210),
    (125, 6422, 60, 180),
    (126, 6478, 55, 185),
    (127, 6533, 70, 125),
    (128, 6613, 80, 140),
    (129, 6668, 40, 105),
    (130, 6723, 55, 120),
    (131, 6778, 65, 210),
    (132, 6834, 80, 200),
    (133, 6943, 50, 150),
]

import sys

def get_random_chrome_version() -> str:
    """Mengembalikan versi Chrome acak dari rilis asli atau cabang resmi yang valid."""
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
    """Mengekstrak versi major dari User-Agent string."""
    try:
        return user_agent.split("Chrome/")[1].split(".")[0]
    except Exception:
        return "131"

def get_sec_ch_ua_headers(user_agent: str) -> dict[str, str]:
    """Menghasilkan HTTP Client Hints header yang selaras dengan User-Agent."""
    major = get_chrome_major_version(user_agent)
    platform_name = "Linux" if "Linux" in user_agent else "Windows"
    return {
        "sec-ch-ua": f'"Google Chrome";v="{major}", "Chromium";v="{major}", "Not_A Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": f'"{platform_name}"',
    }

