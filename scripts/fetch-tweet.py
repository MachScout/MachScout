#!/usr/bin/env python3
"""Save a static copy of a public post on X into an article bundle.

The `tweet` shortcode renders posts from these copies, so the site never loads
X's widget script, never depends on X at build time, and never shows live
counters. Run it once while writing an article:

    python3 scripts/fetch-tweet.py https://x.com/user/status/123 content/posts/my-post

It writes `tweets/<id>.json` plus the avatar and photos into the bundle. A
quoted post is stored inside the same JSON file. Re-run it to refresh a copy.

`--normalize FILE` prints the normalized JSON for a saved syndication response
without touching the network; the shell tests use it.
"""

import argparse
import html
import json
import math
import pathlib
import re
import subprocess
import sys
from datetime import datetime, timezone

SYNDICATION_URL = "https://cdn.syndication.twimg.com/tweet-result?id={id}&token={token}&lang=en"
USER_AGENT = "Mozilla/5.0 (static-blog-embed)"
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def post_id(value):
    if value.isdigit():
        return value
    match = re.search(r"/status(?:es)?/(\d+)", value)
    if not match:
        sys.exit(f"fetch-tweet: cannot find a post ID in {value!r}")
    return match.group(1)


def embed_token(tweet_id):
    """Token X's own embed code sends: (id / 1e15 * pi) in base 36, without zeros and dots."""
    number = int(tweet_id) / 1e15 * math.pi
    whole, fraction = int(number), number - int(number)
    out = ""
    while whole:
        whole, digit = divmod(whole, 36)
        out = DIGITS[digit] + out
    out = (out or "0") + "."
    for _ in range(12):
        fraction *= 36
        digit = int(fraction)
        out += DIGITS[digit]
        fraction -= digit
        if not fraction:
            break
    return re.sub(r"(0+|\.)", "", out)


def http_get(url):
    """Download with curl, which uses the system trust store on macOS."""
    result = subprocess.run(
        ["curl", "--fail", "--silent", "--show-error", "--location", "--max-time", "30", "--user-agent", USER_AGENT, url],
        capture_output=True,
    )
    if result.returncode:
        raise OSError(f"{url}: {result.stderr.decode().strip()}")
    return result.stdout


def fetch_json(tweet_id):
    data = json.loads(http_get(SYNDICATION_URL.format(id=tweet_id, token=embed_token(tweet_id))))
    if data.get("__typename") != "Tweet":
        sys.exit(f"fetch-tweet: post {tweet_id} is unavailable ({data.get('__typename') or 'no data'})")
    return data


def utf16_to_index(text, units):
    """Convert a UTF-16 code unit offset into a Python string index."""
    count = 0
    for index, char in enumerate(text):
        if count >= units:
            return index
        count += 2 if ord(char) > 0xFFFF else 1
    return len(text)


def visible_text(raw):
    """Post text without the trailing media/quote links, with t.co links expanded.

    X's syndication data mixes units: display_text_range counts UTF-16 code
    units, while entity indices count code points (Python string indices).
    """
    text = raw.get("text", "")
    start, end = (utf16_to_index(text, u) for u in raw.get("display_text_range", [0, len(text) * 2]))
    links, pieces, cursor = [], [], start
    for entity in sorted(raw.get("entities", {}).get("urls", []), key=lambda e: e["indices"][0]):
        a, b = entity["indices"]
        if a < start or b > end:
            continue
        pieces += [text[cursor:a], entity["display_url"]]
        links.append({"display": html.unescape(entity["display_url"]), "url": entity["expanded_url"]})
        cursor = b
    pieces.append(text[cursor:end])
    return html.unescape("".join(pieces)).strip(), links


def normalize(raw, nested=False):
    user = raw["user"]
    created = datetime.strptime(raw["created_at"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    text, links = visible_text(raw)
    media = []
    for item in raw.get("mediaDetails", []):
        info = item.get("original_info", {})
        media.append({
            "type": item.get("type", "photo"),
            "remote": item["media_url_https"],
            "width": info.get("width"),
            "height": info.get("height"),
            "alt": item.get("ext_alt_text") or "",
        })
    data = {
        "id": raw["id_str"],
        "url": f"https://x.com/{user['screen_name']}/status/{raw['id_str']}",
        "date": created.strftime("%Y-%m-%d"),
        "user": {
            "name": user["name"],
            "handle": user["screen_name"],
            "verified": bool(user.get("is_blue_verified") or user.get("verified")),
            "avatar_remote": user["profile_image_url_https"].replace("_normal.", "_200x200."),
        },
        "text": text,
        "links": links,
        "media": media,
    }
    if raw.get("quoted_tweet") and not nested:
        data["quoted"] = normalize(raw["quoted_tweet"], nested=True)
    return data


def download(url, path):
    path.write_bytes(http_get(url))


def localize(data, folder, prefix):
    """Download the avatar and photos next to the JSON and point the copy at them."""
    avatar_url = data["user"].pop("avatar_remote")
    avatar = f"avatar-{data['user']['handle'].lower()}{pathlib.Path(avatar_url).suffix or '.jpg'}"
    if not (folder / avatar).exists():
        try:
            download(avatar_url, folder / avatar)
        except OSError:  # Some accounts only serve the small size.
            download(avatar_url.replace("_200x200.", "_normal."), folder / avatar)
    data["user"]["avatar"] = f"tweets/{avatar}"
    for index, item in enumerate(data["media"], start=1):
        remote = item.pop("remote")
        name = f"{prefix}-media-{index}{pathlib.Path(remote).suffix or '.jpg'}"
        download(f"{remote}?name=large" if "pbs.twimg.com/media/" in remote else remote, folder / name)
        item["src"] = f"tweets/{name}"
    if "quoted" in data:
        localize(data["quoted"], folder, f"{prefix}-quote")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("post", nargs="?", help="post URL or numeric ID")
    parser.add_argument("bundle", nargs="?", help="article bundle directory, e.g. content/posts/my-post")
    parser.add_argument("--normalize", metavar="FILE", help="print normalized JSON for a saved response and exit")
    args = parser.parse_args()

    if args.normalize:
        raw = json.loads(pathlib.Path(args.normalize).read_text())
        json.dump(normalize(raw), sys.stdout, ensure_ascii=False, indent=2)
        print()
        return
    if not args.post or not args.bundle:
        parser.error("post and bundle are required")

    bundle = pathlib.Path(args.bundle)
    if not (bundle / "index.md").is_file():
        sys.exit(f"fetch-tweet: {bundle} is not an article bundle (no index.md)")
    tweet_id = post_id(args.post)
    data = normalize(fetch_json(tweet_id))
    folder = bundle / "tweets"
    folder.mkdir(exist_ok=True)
    localize(data, folder, tweet_id)
    (folder / f"{tweet_id}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"saved {folder / (tweet_id + '.json')}")
    print(f'use: {{{{< tweet id="{tweet_id}" >}}}}')


if __name__ == "__main__":
    main()
