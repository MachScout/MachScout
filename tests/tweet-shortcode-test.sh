#!/bin/sh
set -eu
. "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/lib/hugo-test.sh"

output_dir=$(build_fixture tweet-shortcode)
failure_dir=$(mktemp -d)
trap 'rm -rf "$output_dir" "$failure_dir"' EXIT

page="$output_dir/posts/tweet/index.html"
stylesheet=$(find "$output_dir/css" -name '*.css' -type f | head -n 1)

assert_file "$page"
assert_file "$output_dir/posts/tweet/tweets/avatar-example_user.png"
assert_file "$output_dir/posts/tweet/tweets/1234567890-media-1.png"
assert_contains "$page" '<figure class="tweet-card">'
assert_contains "$page" '<blockquote class="tweet-card__post" cite="https://x.com/example_user/status/1234567890">'
assert_contains "$page" 'class="tweet-card__avatar" src="/posts/tweet/tweets/avatar-example_user.png" width="48" height="48" alt=""'
assert_contains "$page" '<span class="tweet-card__name">Example Person</span>'
assert_contains "$page" 'aria-label="Verified account"'
assert_contains "$page" '<span class="tweet-card__handle">@example_user</span>'
assert_contains "$page" 'icon icon--x'
assert_contains "$page" '<p class="tweet-card__text">First line &amp; more.<br><br>Read <a href="https://example.test/post" rel="noopener">example.test/post</a></p>'
assert_contains "$page" '<img class="tweet-card__media" src="/posts/tweet/tweets/1234567890-media-1.png" width="16" height="9" alt="Image 1 attached to the post by Example Person"'
# The quoted post is nested and links to itself.
assert_contains "$page" '<div class="tweet-card__quote">'
assert_contains "$page" '<a class="tweet-card__name tweet-card__stretched" href="https://x.com/other_user/status/999" rel="noopener" aria-label="Quoted post by Other Person on X">Other Person</a>'
assert_contains "$page" '<p class="tweet-card__text">Quoted text.</p>'
# The whole card links to the post; only the date is shown, no counters.
assert_contains "$page" '<a class="tweet-card__stretched" href="https://x.com/example_user/status/1234567890" rel="noopener" aria-label="Post by Example Person on X, September 21, 2026"><time datetime="2026-09-21">Sep 21, 2026</time></a>'
assert_not_contains "$page" 'platform.twitter.com'
assert_not_contains "$page" 'twitter-tweet'
assert_contains "$stylesheet" '.tweet-card__stretched::after{content:"";position:absolute;inset:0'
assert_contains "$stylesheet" '.tweet-card__quote{position:relative;z-index:1'

# A thread: one card, each post links to itself, date in the header, X mark once.
thread="$output_dir/posts/thread/index.html"
assert_contains "$thread" '<figure class="tweet-card tweet-card--thread">'
assert_contains "$thread" '<blockquote class="tweet-card__post tweet-card__post--thread" cite="https://x.com/example_user/status/111">'
assert_contains "$thread" '<blockquote class="tweet-card__post tweet-card__post--thread" cite="https://x.com/example_user/status/222">'
assert_contains "$thread" '<div class="tweet-card__rail"><img class="tweet-card__avatar"'
assert_contains "$thread" '<span class="tweet-card__date"><a class="tweet-card__stretched" href="https://x.com/example_user/status/111" rel="noopener" aria-label="Post by Example Person on X, January 14, 2025"><time datetime="2025-01-14">Jan 14, 2025</time></a></span>'
assert_contains "$thread" '<p class="tweet-card__text">Second in thread.</p>'
assert_not_contains "$thread" 'tweet-card__footer'
test "$(grep -o 'icon icon--x' "$thread" | wc -l | tr -d ' ')" = 1 || { printf 'expected one X mark in a thread\n' >&2; exit 1; }
assert_contains "$stylesheet" '.tweet-card__post--thread:not(:last-child) .tweet-card__rail::after{'

assert_build_fails() {
  fixture=$1
  message=$2
  log_file="$failure_dir/$fixture.log"
  if hugo --source "$repo_dir" \
    --contentDir "$repo_dir/tests/fixtures/$fixture/content" \
    --destination "$failure_dir/$fixture" \
    --baseURL "https://example.test/" >"$log_file" 2>&1; then
    printf 'expected Hugo build to fail for %s\n' "$fixture" >&2
    exit 1
  fi
  assert_contains "$log_file" "$message"
  assert_contains "$log_file" 'posts/bad/index.md'
}

assert_build_fails invalid-media-tweet-id 'tweet shortcode: id must be a numeric post ID'
assert_build_fails invalid-media-tweet-data 'tweet shortcode: tweets/1234567890.json not found'

# scripts/fetch-tweet.py: normalize a saved response without the network.
if command -v python3 >/dev/null 2>&1; then
  normalized="$failure_dir/normalized.json"
  python3 -I "$repo_dir/scripts/fetch-tweet.py" --normalize "$repo_dir/tests/fixtures/tweet-fetch/raw.json" >"$normalized"
  # Trailing media link removed (UTF-16 range), t.co link expanded, entities unescaped.
  assert_contains "$normalized" '"text": "Emoji first 📲🔓 then a link example.test/post & more"'
  assert_contains "$normalized" '"url": "https://x.com/example_user/status/42"'
  assert_contains "$normalized" '"date": "2026-09-21"'
  assert_contains "$normalized" '"avatar_remote": "https://pbs.twimg.com/profile_images/1/a_200x200.png"'
  assert_contains "$normalized" '"alt": "A table"'
  assert_contains "$normalized" '"text": "Quoted 🧵"'
  # Live counters are never copied.
  assert_not_contains "$normalized" 'favorite'
  assert_not_contains "$normalized" 'conversation'
fi
