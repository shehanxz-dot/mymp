#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-https://mpcheck.uk}"
BASE_URL="${BASE_URL%/}"

echo "Running MPCheckUK post-deploy checks against ${BASE_URL}..."

check_status() {
  local url="$1"
  local expected="$2"
  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" "${url}")
  if [[ "${code}" != "${expected}" ]]; then
    echo "FAIL: ${url} returned HTTP ${code}, expected ${expected}" >&2
    exit 1
  fi
}

check_redirect() {
  local url="$1"
  local expected_loc="$2"
  local out code loc
  out=$(curl -s -o /dev/null -w "%{http_code} %{redirect_url}" "${url}")
  code="${out%% *}"
  loc="${out#* }"
  if [[ "${code}" != "301" || "${loc}" != "${expected_loc}" ]]; then
    echo "FAIL: ${url} -> HTTP ${code} Location=${loc}, expected 301 ${expected_loc}" >&2
    exit 1
  fi
}

# 1. Core HTML & privacy wording
home_html=$(curl -sS "${BASE_URL}/")
meth_html=$(curl -sS "${BASE_URL}/methodology.html")
mp_html=$(curl -sS "${BASE_URL}/mp/1427")

[[ "${home_html}" == *"members-api.parliament.uk"* ]] || { echo "FAIL: homepage missing portrait privacy wording" >&2; exit 1; }
[[ "${meth_html}" == *"members-api.parliament.uk"* ]] || { echo "FAIL: methodology.html missing portrait privacy wording" >&2; exit 1; }
[[ "${mp_html}" == *'data-prerendered-mp-id="1427"'* ]] || { echo "FAIL: /mp/1427 missing pre-rendered profile" >&2; exit 1; }
[[ "${mp_html}" == *'<link rel="canonical" href="https://mpcheck.uk/mp/1427"'* ]] || { echo "FAIL: /mp/1427 missing canonical" >&2; exit 1; }

# 2. 301 Redirects & query-string preservation
check_redirect "${BASE_URL}/directory" "${BASE_URL}/directory/"
check_redirect "${BASE_URL}/directory/party/labour/index.html?x=1" "${BASE_URL}/directory/party/labour/?x=1"
check_redirect "${BASE_URL}/mp/1427/?ref=check" "${BASE_URL}/mp/1427?ref=check"
check_redirect "${BASE_URL}/mp/andy-burnham?utm=1" "${BASE_URL}/mp/1427?utm=1"
check_redirect "${BASE_URL}/constituency/makerfield?utm=1" "${BASE_URL}/mp/1427?utm=1"

# 3. JSON API (200s + strict 404s)
check_status "${BASE_URL}/api/v1/mps.json" "200"
check_status "${BASE_URL}/api/v1/mp/1427.json" "200"
check_status "${BASE_URL}/api/v1/nonexistent.json" "404"
check_status "${BASE_URL}/api/v1" "404"

# 4. RSS Feeds & OG Image
feed_ct=$(curl -s -o /dev/null -w "%{http_code} %{content_type}" "${BASE_URL}/mp/1427/feed.xml?format=xml")
[[ "${feed_ct}" == 200*application/rss+xml* ]] || { echo "FAIL: /mp/1427/feed.xml?format=xml -> ${feed_ct}" >&2; exit 1; }
check_status "${BASE_URL}/feed.xml" "200"
check_status "${BASE_URL}/party/labour/feed.xml" "200"

og_ct=$(curl -s -o /dev/null -w "%{http_code} %{content_type}" "${BASE_URL}/mp/1427/og.png")
[[ "${og_ct}" == 200*image/png* ]] || { echo "FAIL: /mp/1427/og.png -> ${og_ct}" >&2; exit 1; }

og_def_ct=$(curl -s -o /dev/null -w "%{http_code} %{content_type}" "${BASE_URL}/og-default.png")
[[ "${og_def_ct}" == 200*image/png* ]] || { echo "FAIL: /og-default.png -> ${og_def_ct}" >&2; exit 1; }

# 5. Sitemap URLs spot-check (all non-MP + sample MPs)
sitemap=$(curl -sS "${BASE_URL}/sitemap.xml")
urls=$(echo "${sitemap}" | grep -oE '<loc>[^<]+</loc>' | sed -E 's/<\/?loc>//g')
count=0
mp_idx=0
for u in ${urls}; do
  path="${u#https://mpcheck.uk}"
  if [[ "${path}" != /mp/* ]]; then
    check_status "${BASE_URL}${path}" "200"
    count=$((count + 1))
  else
    if [[ "${path}" == "/mp/1427" || $((mp_idx % 65)) -eq 0 ]]; then
      check_status "${BASE_URL}${path}" "200"
      count=$((count + 1))
    fi
    mp_idx=$((mp_idx + 1))
  fi
done

echo "PASS: All post-deploy checks succeeded (verified ${count} sitemap routes + API/RSS/OG/301s/privacy)."
