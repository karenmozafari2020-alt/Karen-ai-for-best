import re
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode
from ddgs import DDGS

STOP = {"چیست","چیه","کیست","کیه","چطور","چگونه","برای","درباره","است","هست","های","یک","این","اون","آن","را","از","به","در","با","و","یا","من","می","شود","کنم","کن"}
ALIASES = {"ماینکرافت":"Minecraft game","ماینکرفت":"Minecraft game","ماین کرافت":"Minecraft game","روبلاکس":"Roblox game","روبلوکس":"Roblox game","وردباکس":"WorldBox game","ورلدباکس":"WorldBox game"}
SOCIAL = {"instagram.com","facebook.com","tiktok.com","pinterest.com","x.com","twitter.com","threads.net"}
SOCIAL_TERMS = {"اینستاگرام","instagram","توییتر","twitter","تیکتاک","tiktok"}

def normalize(text):
    text = (text or "").lower().replace("ي","ی").replace("ك","ک").replace("‌"," ")
    return re.sub(r"\s+", " ", text).strip()

def words(text):
    return [w for w in re.findall(r"[\w+#.-]{2,}", normalize(text)) if w not in STOP]

def expand_query(query):
    q = normalize(query)
    variants = [q]
    for key, alias in ALIASES.items():
        if key in q and alias.lower() not in q:
            variants.append(q + " " + alias)
            break
    return list(dict.fromkeys(variants))[:2]

def clean_url(url):
    try:
        p = urlparse(url)
        if p.scheme != "https" or not p.hostname:
            return ""
        host = p.hostname.lower().removeprefix("www.")
        tracking = {"fbclid","gclid","mc_cid","mc_eid"}
        query = [(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in tracking]
        return urlunparse(("https",host,p.path.rstrip("/") or "/","",urlencode(query),""))
    except Exception:
        return ""

def domain_of(url):
    return (urlparse(url).hostname or "").lower().removeprefix("www.")

def relevance(query,title,snippet):
    q = set(words(query))
    if not q:
        return 0.0
    t, b = set(words(title)), set(words(snippet))
    return min(1.0, (len(q&t)/len(q))*0.62 + (len(q&b)/len(q))*0.32 +
               (0.18 if normalize(query) in normalize(title) else 0.0))

def is_social(domain):
    return any(domain == d or domain.endswith("." + d) for d in SOCIAL)

def search_web(query,max_results=8):
    errors, found = [], {}
    variants = expand_query(query)
    backends = ("all","auto","bing","brave","duckduckgo","google","mojeek","yahoo")
    for variant in variants:
        for backend in backends:
            try:
                with DDGS(timeout=12) as client:
                    rows = client.text(variant,max_results=max(8,max_results),
                                       backend=backend,region="wt-wt",safesearch="moderate")
                for row in rows or []:
                    url = clean_url(row.get("href") or row.get("url") or "")
                    if not url:
                        continue
                    title = str(row.get("title") or "").strip()[:300]
                    snippet = str(row.get("body") or row.get("snippet") or "").strip()[:1800]
                    if not title and not snippet:
                        continue
                    score = max(relevance(query,title,snippet),relevance(variant,title,snippet))
                    domain = domain_of(url)
                    if is_social(domain) and not any(x in normalize(query) for x in SOCIAL_TERMS):
                        score -= 0.28
                    if score < 0.08:
                        continue
                    candidate = {"title":title or "بدون عنوان","url":url,"snippet":snippet,
                                 "score":round(max(0.0,score),3),"domain":domain}
                    if url not in found or candidate["score"] > found[url]["score"]:
                        found[url] = candidate
                if found:
                    break
            except Exception as exc:
                errors.append(f"{backend}: {str(exc).replace(chr(10),' ')[:140]}")
        if len(found) >= max_results*2:
            break
    ranked = sorted(found.values(),key=lambda x:x["score"],reverse=True)
    results, counts = [], {}
    for item in ranked:
        if counts.get(item["domain"],0) >= 2:
            continue
        results.append(item)
        counts[item["domain"]] = counts.get(item["domain"],0)+1
        if len(results) >= max_results:
            break
    return results, {"engine":"DDGS","strategy":"all -> auto -> individual fallback",
                     "query_variants":variants,"candidate_count":len(found),
                     "returned_count":len(results),"errors":errors[:8]}
